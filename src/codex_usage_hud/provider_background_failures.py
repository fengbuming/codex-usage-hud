"""Short-lived model availability notices shared by the relay and renderer."""

from contextlib import closing
import sqlite3
import time

from .runtime_paths import runtime_file_path

BACKGROUND_FAILURE_TTL = 120


def background_failure_path(runtime_dir=None):
    return runtime_file_path("provider-background-failures.sqlite3", runtime_dir=runtime_dir)


def record_background_failure(provider, task, model, attempted_model):
    path = background_failure_path()
    now = int(time.time())
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=0.25)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS failures (
                provider TEXT, task TEXT, model TEXT, attempted_model TEXT, occurred_at INTEGER,
                PRIMARY KEY (provider, task, model, attempted_model)
            )
        """)
        db.execute(
            "INSERT OR REPLACE INTO failures VALUES (?, ?, ?, ?, ?)",
            (provider, task, model, attempted_model, now),
        )
        db.execute("DELETE FROM failures WHERE occurred_at < ?", (now - BACKGROUND_FAILURE_TTL,))
        db.execute("DELETE FROM failures WHERE rowid IN (SELECT rowid FROM failures ORDER BY rowid DESC LIMIT -1 OFFSET 32)")


def recent_background_failures(path):
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.25)) as db:
        rows = db.execute(
            "SELECT provider, task, model, attempted_model FROM failures WHERE occurred_at >= ? ORDER BY rowid",
            (int(time.time()) - BACKGROUND_FAILURE_TTL,),
        ).fetchall()
    return [
        dict(provider=provider, task=task, model=model, attemptedModel=attempted)
        for provider, task, model, attempted in rows
    ]
