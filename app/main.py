"""Flop7 HTTP API, SSE stream and static hosting (spec section 4)."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import subprocess
import threading
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, insert, select, text, update
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from starlette.background import BackgroundTask

from app import engine as rules
from app.db import create_db_engine, games, get_database_url, moves, seats
from app.migrate import apply_migrations
from app.ratelimit import RateLimiter
from app.security import (
    BAD_NAMES,
    DUPLICATE_NAMES,
    GAME_NOT_FOUND,
    SECURITY_HEADERS,
    STALE_WRITE,
    TOKEN_REQUIRED,
    hash_token,
    new_game_id,
    new_seat_token,
    token_matches,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
REPO_ROOT = Path(__file__).resolve().parent.parent
BOT_DELAY_SECONDS = 1.5
SSE_POLL_SECONDS = 1.0
MAX_SSE_SECONDS = 55
RATE_LIMITED = "rate limit exceeded; try again shortly"
CREATE_WINDOW_SECONDS = 60.0
logger = logging.getLogger("flop7")


class CreateGameBody(BaseModel):
    players: list[str] = Field(max_length=6)
    bot: bool = False
    bot_difficulty: str = "normal"


class MoveBody(BaseModel):
    seat: int = Field(ge=0, le=5)
    version: int = Field(ge=0)


class TargetBody(MoveBody):
    target: int = Field(ge=0, le=5)


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def resolve_revision() -> str | None:
    """The deployed commit, read once at startup instead of on every request.

    ``APP_REVISION`` wins for containers without a checkout; otherwise the
    process reads its own checkout a single time when the app is created.
    """
    override = os.environ.get("APP_REVISION")
    if override:
        return override
    try:
        result = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except OSError, subprocess.SubprocessError:
        return None
    revision = result.stdout.strip()
    return revision if result.returncode == 0 and revision else None


def client_key(request: Request) -> str:
    """The visitor's peer address as resolved by the server.

    Uvicorn replaces the peer with ``X-Forwarded-For`` only when the direct
    peer is listed in ``--forwarded-allow-ips``. The app never parses proxy
    headers itself, so a spoofed header from an untrusted client cannot pick
    the rate-limit bucket.
    """
    return request.client.host if request.client else "unknown"


def _state_view(state: dict[str, Any], game_id: str, version: int) -> dict[str, Any]:
    """Public view (spec 2.5) plus the id and version needed by clients."""
    view = rules.public_view(state)
    view["id"] = game_id
    view["version"] = version
    return view


def create_app(
    *,
    database_url: str | None = None,
    rng: Any | None = None,
    migrate_on_start: bool | None = None,
    rate_limiter: RateLimiter | None = None,
    revision: str | None = None,
    max_games: int | None = None,
) -> FastAPI:
    """Application factory; tests inject a temporary database and a deterministic rng."""
    url = database_url or get_database_url()
    app_revision = resolve_revision() if revision is None else revision
    should_migrate = (
        (os.environ.get("MIGRATE_ON_START") == "1") if migrate_on_start is None else migrate_on_start
    )
    db_engine = create_db_engine(url)
    bot_rng = rng if rng is not None else random.SystemRandom()
    limiter = rate_limiter if rate_limiter is not None else RateLimiter()
    create_limit = int(os.environ.get("RATE_CREATE_PER_MIN", "30"))
    sse_limit = int(os.environ.get("RATE_SSE_MAX_PER_IP", "10"))
    games_limit = max_games if max_games is not None else int(os.environ.get("MAX_GAMES_TOTAL", "10000"))
    # One lock per app: every process still relies on the version-guarded
    # UPDATE, but threads in this process must not race to commit a bot decision.
    bot_lock = threading.Lock()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if should_migrate:
            apply_migrations(url)
        yield
        db_engine.dispose()

    app = FastAPI(title="Flop7", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.db_engine = db_engine

    @app.middleware("http")
    async def harden_headers(request, call_next):
        retry_after = None
        if create_limit > 0 and request.method == "POST" and request.url.path == "/api/games":
            retry_after = limiter.check(client_key(request), create_limit, CREATE_WINDOW_SECONDS)
        if retry_after is not None:
            response = JSONResponse(
                status_code=429,
                content={"detail": RATE_LIMITED},
                headers={"Retry-After": str(retry_after)},
            )
        else:
            response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers[name] = value
        path = request.url.path
        if path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        elif path == "/" or path.startswith("/static/"):
            # Revalidate on every navigation: cheap 304s, but deploys show up
            # without a hard reload (spec 4.4).
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request, exc: RequestValidationError):
        errors = exc.errors()
        if errors and errors[0].get("type") in {"too_long", "greater_than_equal", "less_than_equal"}:
            detail = "invalid request"
        else:
            detail = errors[0].get("msg", "invalid request") if errors else "invalid request"
        return JSONResponse(status_code=422, content={"detail": detail})

    def load_row(connection, game_id: str):
        return connection.execute(select(games).where(games.c.id == game_id)).first()

    def require_token(connection, game_id: str, seat: int, token: str | None) -> None:
        if token is None:
            raise HTTPException(status_code=403, detail=TOKEN_REQUIRED)
        expected = connection.execute(
            select(seats.c.token_hash).where(seats.c.game_id == game_id, seats.c.seat == seat)
        ).scalar_one_or_none()
        if not token_matches(token, expected):
            raise HTTPException(status_code=403, detail=TOKEN_REQUIRED)

    def drive_bot(game_id: str) -> None:
        """Poll-driven bot decisions: one committed version per decision (spec 2.4)."""
        with bot_lock:
            for _ in range(3):
                try:
                    with db_engine.connect() as connection:
                        row = load_row(connection, game_id)
                    if row is None:
                        return
                    state = json.loads(row.state)
                    seat = rules.bot_seat(state)
                    if seat is None or state.get("winner") is not None or state["round_over"]:
                        return
                    decision = rules.bot_action(state)
                    if decision["action"] == "wait" or time.time() < state.get("bot_due_at", 0):
                        return
                    new_state = rules.bot_move(state, bot_rng)
                    new_state["bot_due_at"] = time.time() + BOT_DELAY_SECONDS
                except rules.IllegalMove:
                    logger.debug("bot move rejected for game %s", game_id, exc_info=True)
                    return  # e.g. no cards left; the next poll can try again

                try:
                    with db_engine.begin() as connection:
                        result = connection.execute(
                            update(games)
                            .where(games.c.id == game_id, games.c.version == row.version)
                            .values(
                                state=json.dumps(new_state),
                                version=row.version + 1,
                                winner=new_state["winner"],
                            )
                        )
                        if result.rowcount != 1:
                            continue  # another viewer/instance committed first
                        connection.execute(
                            insert(moves).values(
                                game_id=game_id,
                                seat=seat,
                                action=decision["action"],
                                target=decision.get("target"),
                                round=new_state["round"],
                                created_at=_now(),
                            )
                        )
                    return
                except OperationalError:
                    logger.warning("bot commit failed for game %s", game_id, exc_info=True)
                    return  # SQLite write lock lost; the next poll sees the winner's version

    def commit_move(game_id: str, version: int, seat: int, action: str, target, new_state) -> dict[str, Any]:
        # The guarded UPDATE is the single write path for state (spec 7).
        try:
            with db_engine.begin() as connection:
                result = connection.execute(
                    update(games)
                    .where(games.c.id == game_id, games.c.version == version)
                    .values(state=json.dumps(new_state), version=version + 1, winner=new_state["winner"])
                )
                if result.rowcount != 1:
                    raise HTTPException(status_code=409, detail=STALE_WRITE)
                connection.execute(
                    insert(moves).values(
                        game_id=game_id,
                        seat=seat,
                        action=action,
                        target=target,
                        round=new_state["round"],
                        created_at=_now(),
                    )
                )
        except OperationalError:
            logger.warning("commit failed for game %s", game_id, exc_info=True)
            raise
        return _state_view(new_state, game_id, version + 1)

    def do_move(game_id: str, body: MoveBody, action: str, token: str | None, target=None) -> dict[str, Any]:
        with db_engine.connect() as connection:
            row = load_row(connection, game_id)
            if row is None:
                raise HTTPException(status_code=404, detail=GAME_NOT_FOUND)
            require_token(connection, game_id, body.seat, token)
            if row.version != body.version:
                raise HTTPException(status_code=409, detail=STALE_WRITE)
            state = json.loads(row.state)
            try:
                if action == "hit":
                    new_state = rules.hit(state, body.seat, bot_rng)
                elif action == "stay":
                    new_state = rules.stay(state, body.seat)
                elif action == "next":
                    new_state = rules.start_round(rules.next_round(state), bot_rng)
                elif action == "rematch":
                    new_state = rules.rematch(state, bot_rng)
                    if any(player["bot"] for player in new_state["players"]):
                        new_state["bot_due_at"] = time.time() + BOT_DELAY_SECONDS
                else:
                    new_state = rules.target(state, body.seat, target, bot_rng)
            except rules.IllegalMove as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
        return commit_move(game_id, body.version, body.seat, action, target, new_state)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "revision": app_revision}

    @app.get("/api/ready")
    def ready() -> dict[str, Any]:
        try:
            with db_engine.connect() as connection:
                connection.execute(text("SELECT 1"))
                connection.execute(select(games).limit(1))
        except SQLAlchemyError as exc:
            logger.warning("readiness check failed", exc_info=True)
            raise HTTPException(status_code=503, detail="not ready") from exc
        return {"ok": True, "revision": app_revision}

    @app.post("/api/games", status_code=201)
    def create_game(body: CreateGameBody) -> dict[str, Any]:
        names = [name.strip() for name in body.players]
        if not 2 <= len(names) + int(body.bot) <= 6:
            raise HTTPException(status_code=422, detail=rules.BAD_PLAYER_COUNT)
        if any(not 1 <= len(name) <= 20 for name in names):
            raise HTTPException(status_code=422, detail=BAD_NAMES)
        display_names = names + (["Bot"] if body.bot else [])
        if len(set(display_names)) != len(display_names):
            raise HTTPException(status_code=422, detail=DUPLICATE_NAMES)

        if games_limit > 0:
            with db_engine.connect() as connection:
                count = connection.execute(select(func.count()).select_from(games)).scalar_one()
            if count >= games_limit:
                raise HTTPException(status_code=429, detail=RATE_LIMITED, headers={"Retry-After": "3600"})

        try:
            state = rules.start_round(
                rules.new_game(names, bot=body.bot, bot_difficulty=body.bot_difficulty, rng=bot_rng),
                bot_rng,
            )
        except rules.IllegalMove as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if body.bot:
            state["bot_due_at"] = time.time() + BOT_DELAY_SECONDS
        game_id = new_game_id()
        issued = [(seat, new_seat_token()) for seat in range(len(state["players"]))]
        with db_engine.begin() as connection:
            connection.execute(
                insert(games).values(
                    id=game_id, state=json.dumps(state), version=0, winner=None, created_at=_now()
                )
            )
            connection.execute(
                insert(seats),
                [
                    {"game_id": game_id, "seat": seat, "token_hash": hash_token(token)}
                    for seat, token in issued
                ],
            )

        view = _state_view(state, game_id, 0)
        view["seats"] = [
            {"seat": seat, "name": state["players"][seat]["name"], "token": token} for seat, token in issued
        ]
        return view  # the only response that ever contains seat tokens

    @app.post("/api/games/{game_id}/hit")
    def hit(
        game_id: str,
        body: MoveBody,
        x_seat_token: str | None = Header(default=None, alias="X-Seat-Token"),
    ) -> dict[str, Any]:
        return do_move(game_id, body, "hit", x_seat_token)

    @app.post("/api/games/{game_id}/stay")
    def stay(
        game_id: str,
        body: MoveBody,
        x_seat_token: str | None = Header(default=None, alias="X-Seat-Token"),
    ) -> dict[str, Any]:
        return do_move(game_id, body, "stay", x_seat_token)

    @app.post("/api/games/{game_id}/next")
    def next_round(
        game_id: str,
        body: MoveBody,
        x_seat_token: str | None = Header(default=None, alias="X-Seat-Token"),
    ) -> dict[str, Any]:
        return do_move(game_id, body, "next", x_seat_token)

    @app.post("/api/games/{game_id}/target")
    def target(
        game_id: str,
        body: TargetBody,
        x_seat_token: str | None = Header(default=None, alias="X-Seat-Token"),
    ) -> dict[str, Any]:
        return do_move(game_id, body, "target", x_seat_token, body.target)

    @app.post("/api/games/{game_id}/rematch")
    def rematch(
        game_id: str,
        body: MoveBody,
        x_seat_token: str | None = Header(default=None, alias="X-Seat-Token"),
    ) -> dict[str, Any]:
        return do_move(game_id, body, "rematch", x_seat_token)

    @app.get("/api/games/{game_id}")
    def get_game(game_id: str) -> dict[str, Any]:
        with db_engine.connect() as connection:
            if load_row(connection, game_id) is None:
                raise HTTPException(status_code=404, detail=GAME_NOT_FOUND)
        drive_bot(game_id)
        with db_engine.connect() as connection:
            row = load_row(connection, game_id)
        return _state_view(json.loads(row.state), game_id, row.version)

    @app.get("/api/games/{game_id}/history")
    def history(game_id: str) -> dict[str, Any]:
        with db_engine.connect() as connection:
            if load_row(connection, game_id) is None:
                raise HTTPException(status_code=404, detail=GAME_NOT_FOUND)
            entries = connection.execute(
                select(moves.c.seat, moves.c.action, moves.c.target, moves.c.round, moves.c.created_at)
                .where(moves.c.game_id == game_id)
                .order_by(moves.c.id.asc())
            ).all()
        return {
            "id": game_id,
            "moves": [
                {
                    "seat": entry.seat,
                    "action": entry.action,
                    "target": entry.target,
                    "round": entry.round,
                    "created_at": entry.created_at.isoformat() if entry.created_at is not None else None,
                }
                for entry in entries
            ],
        }

    @app.get("/api/games/{game_id}/events")
    async def events(
        request: Request,
        game_id: str,
        seconds: int = Query(default=MAX_SSE_SECONDS, ge=0, le=MAX_SSE_SECONDS),
    ) -> StreamingResponse:
        with db_engine.connect() as connection:
            if load_row(connection, game_id) is None:
                raise HTTPException(status_code=404, detail=GAME_NOT_FOUND)

        key = client_key(request)
        acquired = False
        if sse_limit > 0:
            acquired = limiter.acquire_slot(key, sse_limit)
            if not acquired:
                raise HTTPException(status_code=429, detail=RATE_LIMITED)

        async def stream():
            last_version = None
            deadline = time.monotonic() + seconds

            def poll():
                # Runs in a worker thread: SQLite and the bot engine are
                # synchronous and must not stall the event loop. Connection
                # lifetimes stay inside this function.
                drive_bot(game_id)
                with db_engine.connect() as connection:
                    row = load_row(connection, game_id)
                if row is None:
                    return None
                return row.version, _state_view(json.loads(row.state), game_id, row.version)

            try:
                yield "retry: 1000\n\n"
                while True:
                    result = await asyncio.to_thread(poll)
                    if result is None:
                        break
                    version, view = result
                    if version != last_version:
                        last_version = version
                        yield "data: " + json.dumps(view) + "\n\n"
                    if time.monotonic() >= deadline:
                        break
                    # tech-debt: one poll per viewer per second; move to a DB-notify
                    # mechanism at scale (spec 4.2 trade-off).
                    await asyncio.sleep(SSE_POLL_SECONDS)
            finally:
                pass

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
            background=BackgroundTask(limiter.release_slot, key) if acquired else None,
        )

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    # Mounted last so the API routes win. StaticFiles emits ETag/Last-Modified and
    # answers 304 to conditional requests — including the root index.html.
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="frontend")

    return app


app = create_app()
