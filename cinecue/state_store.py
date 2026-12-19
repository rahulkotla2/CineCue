from __future__ import annotations

import json
import sqlite3
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path

from cinecue.models import ShowRecord


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _shows_to_json(shows: list[ShowRecord]) -> str:
    return json.dumps([s.to_dict() for s in shows])


def _shows_from_json(raw: str | None) -> list[ShowRecord]:
    if not raw:
        return []
    items = json.loads(raw)
    return [ShowRecord(**item) for item in items]


class MonitorStateStore(ABC):
    @abstractmethod
    def get_known_keys(self, monitor_name: str, date_code: str) -> set[str] | None:
        raise NotImplementedError

    @abstractmethod
    def get_last_shows(self, monitor_name: str, date_code: str) -> list[ShowRecord] | None:
        raise NotImplementedError

    @abstractmethod
    def record_success(
        self, monitor_name: str, date_code: str, shows: list[ShowRecord]
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    def record_failure(
        self, monitor_name: str, date_code: str, error: str
    ) -> int:
        """Increment failure counter; return consecutive failure count."""
        raise NotImplementedError

    @abstractmethod
    def reset_monitor(self, monitor_name: str) -> None:
        raise NotImplementedError


class JsonStateStore:
    """Legacy JSON file store (milestone 1). Used only for one-time import."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> dict:
        if not self.path.exists():
            return {"version": 1, "dates": {}}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def get_known_keys(self, date_code: str) -> set[str] | None:
        data = self.load()
        entry = data.get("dates", {}).get(date_code)
        if entry is None:
            return None
        return set(entry.get("show_keys", []))

    def set_known_keys(self, date_code: str, show_keys: set[str]) -> None:
        data = self.load()
        data.setdefault("dates", {})[date_code] = {
            "show_keys": sorted(show_keys),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")


class SqliteMonitorStore(MonitorStateStore):
    SCHEMA = """
    CREATE TABLE IF NOT EXISTS date_state (
        monitor_name TEXT NOT NULL,
        date_code TEXT NOT NULL,
        show_keys_json TEXT NOT NULL,
        shows_snapshot_json TEXT NOT NULL,
        consecutive_failures INTEGER NOT NULL DEFAULT 0,
        last_success_at TEXT,
        last_error TEXT,
        updated_at TEXT NOT NULL,
        PRIMARY KEY (monitor_name, date_code)
    );
    CREATE TABLE IF NOT EXISTS notification_ledger (
        monitor_name TEXT NOT NULL,
        show_key TEXT NOT NULL,
        sent_at TEXT NOT NULL,
        PRIMARY KEY (monitor_name, show_key)
    );
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(self.SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def get_known_keys(self, monitor_name: str, date_code: str) -> set[str] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT show_keys_json FROM date_state
                WHERE monitor_name = ? AND date_code = ?
                """,
                (monitor_name, date_code),
            ).fetchone()
        if row is None:
            return None
        keys = json.loads(row["show_keys_json"])
        return set(keys)

    def get_last_shows(self, monitor_name: str, date_code: str) -> list[ShowRecord] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT shows_snapshot_json, last_success_at FROM date_state
                WHERE monitor_name = ? AND date_code = ? AND last_success_at IS NOT NULL
                """,
                (monitor_name, date_code),
            ).fetchone()
        if row is None:
            return None
        shows = _shows_from_json(row["shows_snapshot_json"])
        return shows

    def record_success(
        self, monitor_name: str, date_code: str, shows: list[ShowRecord]
    ) -> None:
        if not shows:
            existing = self.get_known_keys(monitor_name, date_code)
            if existing:
                return
        keys = sorted({s.show_key for s in shows})
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO date_state (
                    monitor_name, date_code, show_keys_json, shows_snapshot_json,
                    consecutive_failures, last_success_at, last_error, updated_at
                ) VALUES (?, ?, ?, ?, 0, ?, NULL, ?)
                ON CONFLICT(monitor_name, date_code) DO UPDATE SET
                    show_keys_json = excluded.show_keys_json,
                    shows_snapshot_json = excluded.shows_snapshot_json,
                    consecutive_failures = 0,
                    last_success_at = excluded.last_success_at,
                    last_error = NULL,
                    updated_at = excluded.updated_at
                """,
                (
                    monitor_name,
                    date_code,
                    json.dumps(keys),
                    _shows_to_json(shows),
                    now,
                    now,
                ),
            )

    def record_failure(self, monitor_name: str, date_code: str, error: str) -> int:
        now = _utc_now()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT show_keys_json, shows_snapshot_json, consecutive_failures,
                       last_success_at
                FROM date_state
                WHERE monitor_name = ? AND date_code = ?
                """,
                (monitor_name, date_code),
            ).fetchone()
            if row is None:
                failures = 1
                conn.execute(
                    """
                    INSERT INTO date_state (
                        monitor_name, date_code, show_keys_json, shows_snapshot_json,
                        consecutive_failures, last_success_at, last_error, updated_at
                    ) VALUES (?, ?, '[]', '[]', ?, NULL, ?, ?)
                    """,
                    (monitor_name, date_code, failures, error, now),
                )
                return failures

            failures = int(row["consecutive_failures"]) + 1
            conn.execute(
                """
                UPDATE date_state SET
                    consecutive_failures = ?,
                    last_error = ?,
                    updated_at = ?
                WHERE monitor_name = ? AND date_code = ?
                """,
                (failures, error, now, monitor_name, date_code),
            )
            return failures

    def reset_monitor(self, monitor_name: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM date_state WHERE monitor_name = ?",
                (monitor_name,),
            )
            conn.execute(
                "DELETE FROM notification_ledger WHERE monitor_name = ?",
                (monitor_name,),
            )

    def was_notified(self, monitor_name: str, show_key: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT 1 FROM notification_ledger
                WHERE monitor_name = ? AND show_key = ?
                """,
                (monitor_name, show_key),
            ).fetchone()
        return row is not None

    def filter_unnotified(
        self, monitor_name: str, shows: list[ShowRecord]
    ) -> list[ShowRecord]:
        return [s for s in shows if not self.was_notified(monitor_name, s.show_key)]

    def mark_notified(self, monitor_name: str, show_keys: list[str]) -> None:
        if not show_keys:
            return
        now = _utc_now()
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO notification_ledger (monitor_name, show_key, sent_at)
                VALUES (?, ?, ?)
                ON CONFLICT(monitor_name, show_key) DO NOTHING
                """,
                [(monitor_name, key, now) for key in show_keys],
            )

    def get_known_seat_keys(self, monitor_name: str, scope: str) -> set[str] | None:
        return self.get_known_keys(monitor_name, scope)

    def record_seat_snapshot(
        self, monitor_name: str, scope: str, seat_keys: set[str]
    ) -> None:
        now = _utc_now()
        keys = sorted(seat_keys)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO date_state (
                    monitor_name, date_code, show_keys_json, shows_snapshot_json,
                    consecutive_failures, last_success_at, last_error, updated_at
                ) VALUES (?, ?, ?, '[]', 0, ?, NULL, ?)
                ON CONFLICT(monitor_name, date_code) DO UPDATE SET
                    show_keys_json = excluded.show_keys_json,
                    consecutive_failures = 0,
                    last_success_at = excluded.last_success_at,
                    last_error = NULL,
                    updated_at = excluded.updated_at
                """,
                (monitor_name, scope, json.dumps(keys), now, now),
            )

    def record_seat_failure(self, monitor_name: str, scope: str, error: str) -> int:
        return self.record_failure(monitor_name, scope, error)

    def filter_unnotified_seats(
        self, monitor_name: str, seats: list
    ) -> list:
        return [s for s in seats if not self.was_notified(monitor_name, s.seat_key)]

    def import_json_baseline(
        self,
        monitor_name: str,
        json_store: JsonStateStore,
        date_codes: list[str],
    ) -> int:
        """Copy known keys from legacy JSON into SQLite (shows snapshot empty)."""
        imported = 0
        for dc in date_codes:
            keys = json_store.get_known_keys(dc)
            if keys is None:
                continue
            existing = self.get_known_keys(monitor_name, dc)
            if existing is not None:
                continue
            now = _utc_now()
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO date_state (
                        monitor_name, date_code, show_keys_json, shows_snapshot_json,
                        consecutive_failures, last_success_at, last_error, updated_at
                    ) VALUES (?, ?, ?, '[]', 0, ?, NULL, ?)
                    """,
                    (
                        monitor_name,
                        dc,
                        json.dumps(sorted(keys)),
                        now,
                        now,
                    ),
                )
            imported += 1
        return imported


def open_store(config: dict) -> SqliteMonitorStore:
    db_path = Path(config.get("database_path", "data/monitor.db"))
    store = SqliteMonitorStore(db_path)
    legacy = config.get("state_path")
    if legacy:
        json_path = Path(legacy)
        if json_path.exists():
            monitor_name = str(config.get("name", "default"))
            dates = list(config.get("dates") or [])
            store.import_json_baseline(
                monitor_name, JsonStateStore(json_path), dates
            )
    return store
