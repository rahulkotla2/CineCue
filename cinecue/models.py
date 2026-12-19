from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class SeatAlertRecord:
    seat_key: str
    row: str
    seat: str
    section_name: str
    section_monitor_key: str
    area_code: str
    price: str
    booking_url: str
    event_title: str = ""
    show_time_label: str = ""
    venue_name: str = ""
    show_date_label: str = ""
    language: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SeatCheckResult:
    monitor_name: str
    scope: str
    fetched_at: str
    available_seats: list[SeatAlertRecord] = field(default_factory=list)
    added: list[SeatAlertRecord] = field(default_factory=list)
    baseline_established: bool = False
    fetch_error: str | None = None
    fetch_failed: bool = False
    consecutive_failures: int = 0
    notified_seat_keys: list[str] = field(default_factory=list)
    notification_errors: list[str] = field(default_factory=list)
    layout_seats: list[dict[str, Any]] = field(default_factory=list)
    layout_area_order: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "monitor_name": self.monitor_name,
            "scope": self.scope,
            "fetched_at": self.fetched_at,
            "available_count": len(self.available_seats),
            "available_seats": [s.to_dict() for s in self.available_seats],
            "added": [s.to_dict() for s in self.added],
            "layout_seats": self.layout_seats,
            "layout_area_order": self.layout_area_order,
            "baseline_established": self.baseline_established,
            "fetch_error": self.fetch_error,
            "fetch_failed": self.fetch_failed,
            "consecutive_failures": self.consecutive_failures,
            "notified_seat_keys": self.notified_seat_keys,
            "notification_errors": self.notification_errors,
        }


@dataclass(frozen=True)
class ShowRecord:
    """Normalized showtime row for diffing and notifications."""

    show_key: str
    venue_code: str
    date_code: str
    movie_title: str
    event_code: str
    event_group: str
    language: str
    format: str
    show_time_label: str
    show_date_time: str
    session_id: str
    show_time_code: str
    avail_status: int
    screen_name: str
    booking_url: str
    movie_booking_url: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CheckResult:
    monitor_name: str
    date_code: str
    fetched_at: str
    shows: list[ShowRecord] = field(default_factory=list)
    added: list[ShowRecord] = field(default_factory=list)
    baseline_established: bool = False
    fetch_error: str | None = None
    fetch_failed: bool = False
    consecutive_failures: int = 0
    shows_from_cache: bool = False
    notified_show_keys: list[str] = field(default_factory=list)
    notification_errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "monitor_name": self.monitor_name,
            "date_code": self.date_code,
            "fetched_at": self.fetched_at,
            "shows": [s.to_dict() for s in self.shows],
            "added": [s.to_dict() for s in self.added],
            "baseline_established": self.baseline_established,
            "fetch_error": self.fetch_error,
            "fetch_failed": self.fetch_failed,
            "consecutive_failures": self.consecutive_failures,
            "shows_from_cache": self.shows_from_cache,
            "notified_show_keys": self.notified_show_keys,
            "notification_errors": self.notification_errors,
        }
