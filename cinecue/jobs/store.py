from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class JobRecord:
    id: str
    source_url: str
    label: str
    config: dict[str, Any]
    status: str
    interval_seconds: int
    movie_title_contains: str
    created_at: str
    last_check_at: str | None = None
    last_error: str | None = None
    last_result_json: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "source_url": self.source_url,
            "label": self.label,
            "status": self.status,
            "interval_seconds": self.interval_seconds,
            "movie_title_contains": self.movie_title_contains,
            "config": self.config,
            "created_at": self.created_at,
            "last_check_at": self.last_check_at,
            "last_error": self.last_error,
            "last_result": json.loads(self.last_result_json)
            if self.last_result_json
            else None,
        }


@dataclass
class JobEvent:
    id: int
    job_id: str
    phase: str
    message: str
    detail: dict[str, Any] | None
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "job_id": self.job_id,
            "phase": self.phase,
            "message": self.message,
            "detail": self.detail,
            "created_at": self.created_at,
        }


@dataclass
class NotificationLogEntry:
    id: int
    job_id: str
    show_key: str | None
    message: str
    success: bool
    error: str | None
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "job_id": self.job_id,
            "show_key": self.show_key,
            "message": self.message,
            "success": self.success,
            "error": self.error,
            "created_at": self.created_at,
        }


class JobStore:
    SCHEMA = """
    CREATE TABLE IF NOT EXISTS jobs (
        id TEXT PRIMARY KEY,
        source_url TEXT NOT NULL,
        label TEXT NOT NULL,
        config_json TEXT NOT NULL,
        status TEXT NOT NULL,
        interval_seconds INTEGER NOT NULL,
        movie_title_contains TEXT NOT NULL,
        created_at TEXT NOT NULL,
        last_check_at TEXT,
        last_error TEXT,
        last_result_json TEXT
    );
    CREATE TABLE IF NOT EXISTS job_notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id TEXT NOT NULL,
        show_key TEXT,
        message TEXT NOT NULL,
        success INTEGER NOT NULL,
        error TEXT,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS job_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id TEXT NOT NULL,
        phase TEXT NOT NULL,
        message TEXT NOT NULL,
        detail_json TEXT,
        created_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_job_events_job_id ON job_events(job_id, id);
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(self.SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _row_to_job(self, row: sqlite3.Row) -> JobRecord:
        return JobRecord(
            id=row["id"],
            source_url=row["source_url"],
            label=row["label"],
            config=json.loads(row["config_json"]),
            status=row["status"],
            interval_seconds=row["interval_seconds"],
            movie_title_contains=row["movie_title_contains"],
            created_at=row["created_at"],
            last_check_at=row["last_check_at"],
            last_error=row["last_error"],
            last_result_json=row["last_result_json"],
        )

    def create_job(
        self,
        *,
        source_url: str,
        label: str,
        config: dict[str, Any],
        interval_seconds: int,
        movie_title_contains: str,
        status: str = "running",
    ) -> JobRecord:
        job_id = str(config.get("name") or f"job-{uuid.uuid4().hex[:12]}")
        config = {**config, "name": job_id}
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs (
                    id, source_url, label, config_json, status,
                    interval_seconds, movie_title_contains, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    source_url,
                    label,
                    json.dumps(config),
                    status,
                    interval_seconds,
                    movie_title_contains,
                    now,
                ),
            )
        return self.get_job(job_id)

    def get_job(self, job_id: str) -> JobRecord:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
        if row is None:
            raise KeyError(job_id)
        return self._row_to_job(row)

    def list_jobs(self) -> list[JobRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM jobs ORDER BY created_at DESC"
            ).fetchall()
        return [self._row_to_job(r) for r in rows]

    def list_running_jobs(self) -> list[JobRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE status = 'running' ORDER BY created_at"
            ).fetchall()
        return [self._row_to_job(r) for r in rows]

    def set_status(self, job_id: str, status: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE jobs SET status = ? WHERE id = ?",
                (status, job_id),
            )

    def update_label(self, job_id: str, label: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE jobs SET label = ? WHERE id = ?",
                (label, job_id),
            )

    def update_movie_filter(self, job_id: str, movie_title_contains: str) -> None:
        job = self.get_job(job_id)
        config = dict(job.config)
        needle = movie_title_contains.strip()
        if needle:
            config["movie_title_contains"] = needle
        else:
            config.pop("movie_title_contains", None)
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE jobs SET config_json = ?, movie_title_contains = ? WHERE id = ?
                """,
                (json.dumps(config), needle, job_id),
            )

    def update_section_monitor_keys(
        self, job_id: str, section_monitor_keys: list[str]
    ) -> None:
        job = self.get_job(job_id)
        config = dict(job.config)
        config["section_monitor_keys"] = list(section_monitor_keys)
        with self._connect() as conn:
            conn.execute(
                "UPDATE jobs SET config_json = ? WHERE id = ?",
                (json.dumps(config), job_id),
            )

    def update_config(self, job_id: str, config: dict) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE jobs SET config_json = ? WHERE id = ?",
                (json.dumps(config), job_id),
            )

    def update_check_result(
        self,
        job_id: str,
        *,
        last_error: str | None,
        result_dict: dict[str, Any] | None,
    ) -> None:
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE jobs SET
                    last_check_at = ?,
                    last_error = ?,
                    last_result_json = ?
                WHERE id = ?
                """,
                (
                    now,
                    last_error,
                    json.dumps(result_dict) if result_dict else None,
                    job_id,
                ),
            )

    def delete_job(self, job_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM job_events WHERE job_id = ?", (job_id,))
            conn.execute("DELETE FROM job_notifications WHERE job_id = ?", (job_id,))
            conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))

    def clear_all_jobs(self) -> int:
        with self._connect() as conn:
            conn.execute("DELETE FROM job_events")
            conn.execute("DELETE FROM job_notifications")
            cur = conn.execute("DELETE FROM jobs")
            return int(cur.rowcount)

    def append_event(
        self,
        job_id: str,
        *,
        phase: str,
        message: str,
        detail: dict[str, Any] | None = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO job_events (job_id, phase, message, detail_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    phase,
                    message,
                    json.dumps(detail) if detail else None,
                    _utc_now(),
                ),
            )

    def list_events(
        self, job_id: str, *, limit: int = 200
    ) -> list[JobEvent]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM job_events
                WHERE job_id = ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (job_id, limit),
            ).fetchall()
        out: list[JobEvent] = []
        for r in rows:
            detail = json.loads(r["detail_json"]) if r["detail_json"] else None
            out.append(
                JobEvent(
                    id=r["id"],
                    job_id=r["job_id"],
                    phase=r["phase"],
                    message=r["message"],
                    detail=detail,
                    created_at=r["created_at"],
                )
            )
        return out

    def log_notification(
        self,
        job_id: str,
        *,
        show_key: str | None,
        message: str,
        success: bool,
        error: str | None = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO job_notifications (
                    job_id, show_key, message, success, error, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (job_id, show_key, message, 1 if success else 0, error, _utc_now()),
            )

    def list_notifications(
        self, job_id: str, *, limit: int = 50
    ) -> list[NotificationLogEntry]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM job_notifications
                WHERE job_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (job_id, limit),
            ).fetchall()
        return [
            NotificationLogEntry(
                id=r["id"],
                job_id=r["job_id"],
                show_key=r["show_key"],
                message=r["message"],
                success=bool(r["success"]),
                error=r["error"],
                created_at=r["created_at"],
            )
            for r in rows
        ]
