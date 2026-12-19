from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class CatalogCityRow:
    id: str
    name: str
    state: str
    bms_city_slug: str
    region_code: str | None
    phase: int
    last_synced_at: str | None
    venue_count: int
    last_error: str | None


@dataclass
class CatalogVenueRow:
    city_id: str
    venue_code: str
    venue_name: str
    venue_slug: str
    region_code: str
    address: str
    sub_region_code: str


class CatalogStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS catalog_cities (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    state TEXT NOT NULL,
                    bms_city_slug TEXT NOT NULL,
                    region_code TEXT,
                    phase INTEGER NOT NULL DEFAULT 2,
                    last_synced_at TEXT,
                    venue_count INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT
                );

                CREATE TABLE IF NOT EXISTS catalog_venues (
                    city_id TEXT NOT NULL,
                    venue_code TEXT NOT NULL,
                    venue_name TEXT NOT NULL,
                    venue_slug TEXT NOT NULL,
                    region_code TEXT NOT NULL,
                    address TEXT NOT NULL DEFAULT '',
                    sub_region_code TEXT NOT NULL DEFAULT '',
                    latitude TEXT,
                    longitude TEXT,
                    synced_at TEXT NOT NULL,
                    PRIMARY KEY (city_id, venue_code)
                );

                CREATE INDEX IF NOT EXISTS idx_catalog_venues_city
                    ON catalog_venues(city_id);
                CREATE INDEX IF NOT EXISTS idx_catalog_venues_name
                    ON catalog_venues(city_id, venue_name);
                """
            )

    def upsert_city_definition(
        self,
        *,
        city_id: str,
        name: str,
        state: str,
        bms_city_slug: str,
        region_code_hint: str,
        phase: int,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO catalog_cities (
                    id, name, state, bms_city_slug, region_code, phase
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    state = excluded.state,
                    bms_city_slug = excluded.bms_city_slug,
                    phase = excluded.phase,
                    region_code = COALESCE(catalog_cities.region_code, excluded.region_code)
                """,
                (
                    city_id,
                    name,
                    state,
                    bms_city_slug,
                    region_code_hint or None,
                    phase,
                ),
            )

    def replace_city_venues(
        self,
        city_id: str,
        venues: list[dict[str, Any]],
        *,
        region_code: str,
    ) -> int:
        now = _utc_now()
        with self._connect() as conn:
            conn.execute("DELETE FROM catalog_venues WHERE city_id = ?", (city_id,))
            for v in venues:
                conn.execute(
                    """
                    INSERT INTO catalog_venues (
                        city_id, venue_code, venue_name, venue_slug, region_code,
                        address, sub_region_code, latitude, longitude, synced_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        city_id,
                        v["venue_code"],
                        v["venue_name"],
                        v["venue_slug"],
                        v.get("region_code") or region_code,
                        v.get("address") or "",
                        v.get("sub_region_code") or "",
                        str(v.get("latitude") or "") or None,
                        str(v.get("longitude") or "") or None,
                        now,
                    ),
                )
            conn.execute(
                """
                UPDATE catalog_cities SET
                    last_synced_at = ?,
                    venue_count = ?,
                    last_error = NULL,
                    region_code = ?
                WHERE id = ?
                """,
                (now, len(venues), region_code, city_id),
            )
        return len(venues)

    def mark_city_sync_failed(self, city_id: str, error: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE catalog_cities SET
                    last_synced_at = ?,
                    last_error = ?
                WHERE id = ?
                """,
                (_utc_now(), error[:2000], city_id),
            )

    def list_cities(
        self, *, state: str | None = None, phase: int | None = None
    ) -> list[CatalogCityRow]:
        clauses: list[str] = []
        params: list[Any] = []
        if state:
            clauses.append("state = ?")
            params.append(state)
        if phase is not None:
            clauses.append("phase = ?")
            params.append(phase)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM catalog_cities {where} ORDER BY phase, name",
                params,
            ).fetchall()
        return [self._row_city(r) for r in rows]

    def list_venues(
        self, city_id: str, *, query: str | None = None, limit: int = 500
    ) -> list[CatalogVenueRow]:
        sql = """
            SELECT city_id, venue_code, venue_name, venue_slug, region_code,
                   address, sub_region_code
            FROM catalog_venues
            WHERE city_id = ?
        """
        params: list[Any] = [city_id]
        if query and query.strip():
            sql += " AND venue_name LIKE ?"
            params.append(f"%{query.strip()}%")
        sql += " ORDER BY venue_name LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [
            CatalogVenueRow(
                city_id=r["city_id"],
                venue_code=r["venue_code"],
                venue_name=r["venue_name"],
                venue_slug=r["venue_slug"],
                region_code=r["region_code"],
                address=r["address"],
                sub_region_code=r["sub_region_code"],
            )
            for r in rows
        ]

    def get_venue(self, city_id: str, venue_code: str) -> CatalogVenueRow | None:
        with self._connect() as conn:
            r = conn.execute(
                """
                SELECT city_id, venue_code, venue_name, venue_slug, region_code,
                       address, sub_region_code
                FROM catalog_venues
                WHERE city_id = ? AND venue_code = ?
                """,
                (city_id, venue_code.upper()),
            ).fetchone()
        if r is None:
            return None
        return CatalogVenueRow(
            city_id=r["city_id"],
            venue_code=r["venue_code"],
            venue_name=r["venue_name"],
            venue_slug=r["venue_slug"],
            region_code=r["region_code"],
            address=r["address"],
            sub_region_code=r["sub_region_code"],
        )

    @staticmethod
    def _row_city(row: sqlite3.Row) -> CatalogCityRow:
        return CatalogCityRow(
            id=row["id"],
            name=row["name"],
            state=row["state"],
            bms_city_slug=row["bms_city_slug"],
            region_code=row["region_code"],
            phase=row["phase"],
            last_synced_at=row["last_synced_at"],
            venue_count=row["venue_count"],
            last_error=row["last_error"],
        )
