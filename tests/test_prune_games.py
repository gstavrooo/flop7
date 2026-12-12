"""Dry-run and applied retention cleanup for abandoned games."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType

import pytest
from sqlalchemy import create_engine, func, insert, select

from app.db import games, moves, seats
from app.migrate import apply_migrations

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
NOW = datetime(2026, 1, 1, 12, 0, 0)


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prune_games = load("prune_games")


def stamp(days_ago: int) -> datetime:
    return NOW - timedelta(days=days_ago)


def add_game(engine, game_id: str, *, created: int, moved: int | None = None) -> None:
    with engine.begin() as connection:
        connection.execute(
            insert(games).values(id=game_id, state="{}", version=0, winner=None, created_at=stamp(created))
        )
        connection.execute(insert(seats).values(game_id=game_id, seat=0, token_hash="hash"))
        if moved is not None:
            connection.execute(
                insert(moves).values(
                    game_id=game_id,
                    seat=0,
                    action="hit",
                    target=None,
                    created_at=stamp(moved),
                )
            )


def counts(engine) -> tuple[int, int, int]:
    with engine.connect() as connection:
        return (
            connection.execute(select(func.count()).select_from(games)).scalar_one(),
            connection.execute(select(func.count()).select_from(seats)).scalar_one(),
            connection.execute(select(func.count()).select_from(moves)).scalar_one(),
        )


@pytest.fixture
def populated(tmp_path):
    url = f"sqlite:///{tmp_path / 'flop7.db'}"
    apply_migrations(url)
    engine = create_engine(url)
    add_game(engine, "abandoned-moves", created=60, moved=40)
    add_game(engine, "active-moves", created=60, moved=1)
    add_game(engine, "recent", created=1)
    add_game(engine, "abandoned-empty", created=60)
    add_game(engine, "old-move-recent-create", created=10, moved=50)
    yield engine, url
    engine.dispose()


def test_dry_run_lists_only_inactive_games_and_changes_nothing(populated) -> None:
    engine, _url = populated
    cutoff = prune_games.cutoff_for(30, now=NOW)
    before = counts(engine)
    assert prune_games.prune(engine, cutoff) == ["abandoned-empty", "abandoned-moves"]
    assert counts(engine) == before


def test_apply_keeps_recent_and_active_games_and_removes_dependents(populated) -> None:
    engine, _url = populated
    cutoff = prune_games.cutoff_for(30, now=NOW)
    assert prune_games.prune(engine, cutoff, apply=True) == [
        "abandoned-empty",
        "abandoned-moves",
    ]
    with engine.connect() as connection:
        remaining = set(connection.execute(select(games.c.id)).scalars())
        remaining_moves = set(connection.execute(select(moves.c.game_id)).scalars())
        remaining_seats = set(connection.execute(select(seats.c.game_id)).scalars())
    assert remaining == {"active-moves", "recent", "old-move-recent-create"}
    assert remaining_moves == {"active-moves", "old-move-recent-create"}
    assert remaining_seats == remaining


def test_backup_copies_the_database_before_apply(populated, tmp_path) -> None:
    _engine, url = populated
    destination = tmp_path / "backup" / "before.db"
    prune_games.backup_sqlite(url, destination)
    assert destination.is_file()
    backup = create_engine(f"sqlite:///{destination}")
    try:
        with backup.connect() as connection:
            assert connection.execute(select(func.count()).select_from(games)).scalar_one() == 5
    finally:
        backup.dispose()


def test_retention_must_be_positive() -> None:
    with pytest.raises(ValueError, match="at least one day"):
        prune_games.cutoff_for(0, now=NOW)


def test_cli_runs_as_a_script_from_any_directory(tmp_path) -> None:
    """Regression: `python scripts/prune_games.py` must import `app` without PYTHONPATH."""
    url = f"sqlite:///{tmp_path / 'flop7.db'}"
    apply_migrations(url)
    engine = create_engine(url)
    try:
        now = datetime.now(UTC).replace(tzinfo=None)
        with engine.begin() as connection:
            connection.execute(
                insert(games).values(
                    id="old", state="{}", version=0, winner=None, created_at=now - timedelta(days=60)
                )
            )
            connection.execute(
                insert(games).values(id="fresh", state="{}", version=0, winner=None, created_at=now)
            )
    finally:
        engine.dispose()

    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "prune_games.py"), "--days", "30"],
        cwd=tmp_path,
        env={**os.environ, "DATABASE_URL": url},
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "would delete 1 game(s)" in result.stdout
    assert "old" in result.stdout and "fresh" not in result.stdout
