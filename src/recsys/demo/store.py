"""Keep demo sessions in a local SQLite file, separate from KuaiRand data."""

import json
import sqlite3
import uuid
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, revision INTEGER NOT NULL DEFAULT 0,
    interests TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS requests (
    id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id), bundle TEXT NOT NULL,
    revision INTEGER NOT NULL, items TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id), event_id TEXT NOT NULL,
    video_id INTEGER NOT NULL, type TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (session_id, event_id));
"""


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                yield db
        finally:
            db.close()

    def create_session(self) -> str:
        session = uuid.uuid4().hex
        with self._connect() as db:
            db.execute("INSERT INTO sessions (id) VALUES (?)", (session,))
        return session

    def interests(self, session: str) -> tuple[dict[str, str], int] | None:
        """Return the saved interests and their revision, or None for an unknown session."""
        with self._connect() as db:
            row = db.execute("SELECT interests, revision FROM sessions WHERE id = ?", (session,)).fetchone()
        return (json.loads(row[0]), row[1]) if row else None

    def save_interests(self, session: str, interests: Mapping[str, str]) -> int:
        with self._connect() as db:
            return db.execute(
                "UPDATE sessions SET interests = ?, revision = revision + 1 WHERE id = ? RETURNING revision",
                (json.dumps(interests), session)).fetchone()[0]

    def add_event(self, session: str, event_id: str, video_id: int, kind: str) -> bool:
        """Record an event once. Return False when this event ID was already stored."""
        with self._connect() as db:
            return db.execute(
                "INSERT OR IGNORE INTO events (session_id, event_id, video_id, type) VALUES (?, ?, ?, ?)",
                (session, event_id, video_id, kind)).rowcount == 1

    def activity(self, session: str) -> tuple[set[int], list[tuple[int, str]]]:
        """Return shown videos and current feedback, with an unlike cancelling its like."""
        with self._connect() as db:
            rows = db.execute("SELECT video_id, type FROM events WHERE session_id = ? ORDER BY seq",
                              (session,)).fetchall()
        shown, signals = set(), {}
        for video_id, kind in rows:
            if kind == "shown":
                shown.add(video_id)
            elif kind == "unlike":
                signals.pop((video_id, "like"), None)
            else:
                signals[video_id, kind] = None
        return shown, list(signals)

    def log_request(self, session: str, bundle: str, revision: int, items: Sequence[dict]) -> str:
        request = uuid.uuid4().hex
        with self._connect() as db:
            db.execute("INSERT INTO requests (id, session_id, bundle, revision, items) VALUES (?, ?, ?, ?, ?)",
                       (request, session, bundle, revision, json.dumps(items)))
        return request
