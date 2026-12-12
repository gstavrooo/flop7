"""Delete abandoned games after an inactivity period; dry run by default.

"Inactive" means the newest of the game's creation time and its last recorded
move. A game created long ago but played recently is kept. Every move writes a
row, so a game with no moves is judged by its creation time.

Run a dry run first, keep a backup, then apply::

    python scripts/prune_games.py --days 30
    python scripts/prune_games.py --days 30 --apply --backup /tmp/flop7-before.db
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.engine import Engine, make_url

# Running this file as a script puts scripts/ on sys.path, not the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import create_db_engine, games, get_database_url, moves, seats


def cutoff_for(days: int, *, now: datetime | None = None) -> datetime:
    """The oldest activity that still counts as active (naive UTC, like the DB)."""
    if days < 1:
        raise ValueError("retention must be at least one day")
    current = now or datetime.now(UTC).replace(tzinfo=None)
    return current - timedelta(days=days)


def eligible_game_ids(connection, cutoff: datetime) -> list[str]:
    """Games whose creation and last move are both older than ``cutoff``."""
    last_move = (
        select(moves.c.game_id, func.max(moves.c.created_at).label("last_move"))
        .group_by(moves.c.game_id)
        .subquery()
    )
    query = (
        select(games.c.id)
        .outerjoin(last_move, last_move.c.game_id == games.c.id)
        .where(games.c.created_at < cutoff)
        .where((last_move.c.last_move.is_(None)) | (last_move.c.last_move < cutoff))
        .order_by(games.c.id)
    )
    return [row.id for row in connection.execute(query)]


def prune(engine: Engine, cutoff: datetime, *, apply: bool = False) -> list[str]:
    """Return the eligible game ids and, with ``apply``, delete them and their rows."""
    with engine.begin() as connection:
        ids = eligible_game_ids(connection, cutoff)
        if apply and ids:
            # Explicit child deletes keep this correct even if a deployment has
            # foreign-key cascades disabled.
            connection.execute(delete(moves).where(moves.c.game_id.in_(ids)))
            connection.execute(delete(seats).where(seats.c.game_id.in_(ids)))
            connection.execute(delete(games).where(games.c.id.in_(ids)))
    return ids


def backup_sqlite(database_url: str, destination: Path) -> None:
    """Copy a file-backed SQLite database before an applied cleanup."""
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        raise ValueError("--backup needs a file-backed SQLite database")
    if destination.exists():
        raise ValueError(f"backup target already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(url.database)
    target = sqlite3.connect(destination)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, required=True, help="inactivity retention period")
    parser.add_argument("--database-url", default=get_database_url())
    parser.add_argument("--apply", action="store_true", help="actually delete (default: dry run)")
    parser.add_argument("--backup", type=Path, help="SQLite backup path, required with --apply")
    args = parser.parse_args()

    if args.days < 1:
        parser.error("--days must be at least 1")
    if args.apply and not args.backup:
        parser.error("--apply requires --backup")
    cutoff = cutoff_for(args.days)
    if args.apply:
        backup_sqlite(args.database_url, args.backup)

    engine = create_db_engine(args.database_url)
    try:
        ids = prune(engine, cutoff, apply=args.apply)
    finally:
        engine.dispose()

    label = "deleted" if args.apply else "would delete"
    print(f"{label} {len(ids)} game(s) inactive since before {cutoff.isoformat()}Z")
    for game_id in ids:
        print(game_id)


if __name__ == "__main__":
    main()
