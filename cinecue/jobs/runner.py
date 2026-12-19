from __future__ import annotations

import logging
from typing import Any

from cinecue.bms_browser_session import shared_session
from cinecue.browser import (
    profile_is_initialized,
    refresh_session_from_storage,
    resolve_browser_profile_path,
)
from cinecue.runtime_env import bms_runtime_hint, resolve_bms_headless
from cinecue.engine import get_adapter, run_monitor_check
from cinecue.seat_engine import run_seat_monitor_check
from cinecue.adapters.bookmyshow_seat_layout import BookMyShowSeatLayoutAdapter
from cinecue.jobs.store import JobStore
from cinecue.notifiers.formatting import format_batch_message
from cinecue.notifiers.seat_formatting import format_seat_batch_message
from cinecue.state_store import open_store
from cinecue.url_safety import bookmyshow_venue_url

logger = logging.getLogger(__name__)

STATUS_DISCOVERING = "discovering"
STATUS_AWAITING_SCHEDULE = "awaiting_schedule"
STATUS_WARMING = "warming"
STATUS_RUNNING = "running"
STATUS_STOPPED = "stopped"
STATUS_ERROR = "error"


def discovery_succeeded(job) -> bool:
    if not job.last_result_json:
        return False
    import json

    data = json.loads(job.last_result_json)
    if data.get("phase") != "discovery" or data.get("failed"):
        return False
    if data.get("tracker_type") == "seat_layout" or job.config.get("adapter") == "bookmyshow_seat_layout":
        sections = data.get("sections") or []
        return len(sections) > 0
    if data.get("shows"):
        return True
    return int(data.get("show_count") or 0) > 0


def can_schedule_job(job) -> bool:
    if job.status == STATUS_AWAITING_SCHEDULE:
        return True
    if job.status == STATUS_WARMING:
        return True
    if job.status == STATUS_ERROR and discovery_succeeded(job):
        return True
    return False


def discover_job(job_store: JobStore, job_id: str) -> dict[str, Any]:
    """Stage 1: scrape BookMyShow once; do not write monitor baseline yet."""
    job = job_store.get_job(job_id)
    job_store.set_status(job_id, STATUS_DISCOVERING)
    job_store.append_event(
        job_id,
        phase="discover_started",
        message="Scraping BookMyShow for showtimes",
    )
    config = job.config
    if config.get("adapter") == "bookmyshow_seat_layout":
        return discover_seat_layout_job(job_store, job_id)

    date_code = str(config["dates"][0])

    try:
        adapter = get_adapter(config["adapter"])
        shows = adapter.fetch_shows(config, date_code)
        movies = sorted({s.movie_title for s in shows if s.movie_title})
        payload = {
            "phase": "discovery",
            "shows": [s.to_dict() for s in shows],
            "movies": movies,
            "show_count": len(shows),
        }
        job_store.update_check_result(job_id, last_error=None, result_dict=payload)
        job_store.set_status(job_id, STATUS_AWAITING_SCHEDULE)
        job_store.append_event(
            job_id,
            phase="discover_completed",
            message=f"Found {len(shows)} showtime(s) across {len(movies)} movie(s)",
            detail={"show_count": len(shows), "movies": movies},
        )
        return payload
    except Exception as exc:
        logger.exception("Discovery failed job_id=%s", job_id)
        msg = str(exc)
        hint = bms_runtime_hint()
        if hint and ("X server" in msg or "XServer" in msg or "chrome-linux" in msg):
            msg = f"{msg}\n\n{hint}"
        job_store.append_event(
            job_id,
            phase="discover_failed",
            message=msg,
        )
        job_store.update_check_result(
            job_id, last_error=str(exc), result_dict={"phase": "discovery", "failed": True}
        )
        job_store.set_status(job_id, STATUS_ERROR)
        raise


def discover_seat_layout_job(job_store: JobStore, job_id: str) -> dict[str, Any]:
    job = job_store.get_job(job_id)
    job_store.set_status(job_id, STATUS_DISCOVERING)
    job_store.append_event(
        job_id,
        phase="discover_started",
        message="Loading seat categories for this show",
    )
    config = dict(job.config)
    try:
        adapter = BookMyShowSeatLayoutAdapter()
        discovered = adapter.discover(config)
        sections = discovered["sections"]
        show_context = discovered["show_context"]
        config["section_catalog"] = sections
        config["show_context"] = show_context
        job_store.update_config(job_id, config)
        payload = {
            "phase": "discovery",
            "tracker_type": "seat_layout",
            "sections": sections,
            "show_context": show_context,
            "section_count": len(sections),
        }
        job_store.update_check_result(job_id, last_error=None, result_dict=payload)
        job_store.set_status(job_id, STATUS_AWAITING_SCHEDULE)
        title = show_context.get("event_title") or config.get("event_code")
        job_store.append_event(
            job_id,
            phase="discover_completed",
            message=f"Found {len(sections)} price section(s) for {title}",
            detail={"section_count": len(sections)},
        )
        return payload
    except Exception as exc:
        logger.exception("Seat discovery failed job_id=%s", job_id)
        msg = str(exc)
        hint = bms_runtime_hint()
        if hint and ("X server" in msg or "XServer" in msg or "chrome-linux" in msg):
            msg = f"{msg}\n\n{hint}"
        job_store.append_event(job_id, phase="discover_failed", message=msg)
        job_store.update_check_result(
            job_id,
            last_error=str(exc),
            result_dict={"phase": "discovery", "tracker_type": "seat_layout", "failed": True},
        )
        job_store.set_status(job_id, STATUS_ERROR)
        raise


def schedule_job(job_store: JobStore, job_id: str) -> dict[str, Any]:
    """Stage 2: warm browser session, baseline, then interval monitoring."""
    job = job_store.get_job(job_id)
    if job.status == STATUS_RUNNING:
        raise ValueError("This tracker is already monitoring.")
    if not can_schedule_job(job):
        raise ValueError(
            f"Job must be in '{STATUS_AWAITING_SCHEDULE}' before scheduling (got {job.status})"
        )

    config = job.config
    job_store.set_status(job_id, STATUS_WARMING)
    storage = config.get("storage_state_path")
    from pathlib import Path

    storage_path = Path(storage) if storage else Path("data/browser_state.json")
    url = config.get("source_url") or bookmyshow_venue_url(
        config["region_code"],
        config.get("venue_slug", "x"),
        config["venue_code"],
        str(config["dates"][0]),
    )

    profile_dir = resolve_browser_profile_path(config)
    live = shared_session()
    has_browser = (live is not None and live.is_running) or profile_is_initialized(
        profile_dir
    )

    if not has_browser and not storage_path.is_file():
        msg = (
            f"Missing BookMyShow browser session ({profile_dir} or {storage_path}). "
            "Run once on your machine: "
            "`cinecue warmup --config <your.yaml> --headed --wait 60` "
            "(wait until movie showtimes appear in the Chrome window), then schedule again."
        )
        job_store.append_event(job_id, phase="warm_failed", message=msg)
        job_store.update_check_result(job_id, last_error=msg, result_dict=None)
        job_store.set_status(job_id, STATUS_AWAITING_SCHEDULE)
        raise FileNotFoundError(msg)

    job_store.append_event(
        job_id,
        phase="warm_started",
        message="Warm start using saved browser session",
    )

    if live is not None and live.is_running:
        job_store.append_event(
            job_id,
            phase="warm_completed",
            message="Using shared BookMyShow browser",
        )
    else:
        try:
            logger.info("Warm start (reuse session) job_id=%s url=%s", job_id, url)
            refresh_session_from_storage(
                url,
                storage_path,
                venue_code=config["venue_code"],
                date_code=str(config["dates"][0]),
                profile_dir=profile_dir,
                headless=resolve_bms_headless(config),
                wait_seconds=8.0,
            )
        except Exception as exc:
            logger.exception("Warm start failed job_id=%s", job_id)
            job_store.append_event(
                job_id,
                phase="warm_failed",
                message=str(exc),
            )
            job_store.update_check_result(
                job_id, last_error=f"Warm start: {exc}", result_dict=None
            )
            job_store.set_status(job_id, STATUS_AWAITING_SCHEDULE)
            raise

        job_store.append_event(
            job_id,
            phase="warm_completed",
            message="Browser session ready",
        )

    try:
        job_store.set_status(job_id, STATUS_RUNNING)
        job_store.append_event(
            job_id,
            phase="monitoring_started",
            message=f"Polling every {job.interval_seconds}s",
            detail={"interval_seconds": job.interval_seconds},
        )
        return execute_job_check(job_store, job_id)
    except Exception:
        job = job_store.get_job(job_id)
        if job.status != STATUS_RUNNING:
            job_store.set_status(job_id, STATUS_AWAITING_SCHEDULE)
        raise


def execute_job_check(job_store: JobStore, job_id: str) -> dict[str, Any]:
    job = job_store.get_job(job_id)
    if job.status != STATUS_RUNNING:
        return {"skipped": True, "reason": f"status={job.status}"}

    config = job.config
    if config.get("adapter") == "bookmyshow_seat_layout":
        result = run_seat_monitor_check(config, send_notifications=True)
        summary = result.to_dict()
        last_error = result.fetch_error if result.fetch_failed else None
        job_store.update_check_result(
            job_id,
            last_error=last_error,
            result_dict={
                "phase": "monitor",
                "tracker_type": "seat_layout",
                "results": [summary],
            },
        )
        if result.fetch_failed:
            job_store.append_event(
                job_id,
                phase="check_failed",
                message=result.fetch_error or "Fetch failed",
                detail={"scope": result.scope},
            )
        else:
            detail: dict[str, Any] = {
                "scope": result.scope,
                "available_count": len(result.available_seats),
                "added_count": len(result.added),
                "baseline_established": result.baseline_established,
            }
            if result.added:
                detail["added_seat_keys"] = [s.seat_key for s in result.added]
            msg = (
                "Baseline established (no alert)"
                if result.baseline_established and not result.added
                else f"{len(result.added)} new seat(s)" if result.added else "Check OK"
            )
            job_store.append_event(
                job_id,
                phase="check_completed",
                message=msg,
                detail=detail,
            )
        _log_seat_notifications(job_store, job_id, config, result)
        return {"results": [summary], "last_error": last_error}

    results = run_monitor_check(config, send_notifications=True)
    summary = [r.to_dict() for r in results]

    last_error = None
    for r in results:
        if r.fetch_failed:
            last_error = r.fetch_error

    job_store.update_check_result(
        job_id,
        last_error=last_error,
        result_dict={"phase": "monitor", "results": summary},
    )

    for r in results:
        if r.fetch_failed:
            job_store.append_event(
                job_id,
                phase="check_failed",
                message=r.fetch_error or "Fetch failed",
                detail={"date_code": r.date_code},
            )
        else:
            detail: dict[str, Any] = {
                "date_code": r.date_code,
                "show_count": len(r.shows),
                "added_count": len(r.added),
                "baseline_established": r.baseline_established,
            }
            if r.added:
                detail["added_show_keys"] = [s.show_key for s in r.added]
            msg = (
                "Baseline established (no alert)"
                if r.baseline_established and not r.added
                else f"{len(r.added)} new showtime(s)" if r.added else "Check OK"
            )
            job_store.append_event(
                job_id,
                phase="check_completed",
                message=msg,
                detail=detail,
            )

    _log_notifications(job_store, job_id, config, results)

    return {"results": summary, "last_error": last_error}


def _log_notifications(job_store, job_id, config, results) -> None:
    monitor_name = str(config.get("name", job_id))
    venue_label = config.get("venue_label")
    store = open_store(config)

    for result in results:
        if result.fetch_failed or not result.added:
            continue
        if result.notified_show_keys:
            message = format_batch_message(
                [s for s in result.added if s.show_key in result.notified_show_keys],
                monitor_name=monitor_name,
                venue_label=venue_label,
            )
            job_store.log_notification(
                job_id,
                show_key=",".join(result.notified_show_keys),
                message=message,
                success=True,
            )
        if result.notification_errors:
            for err in result.notification_errors:
                job_store.log_notification(
                    job_id,
                    show_key=None,
                    message="(notification failed)",
                    success=False,
                    error=err,
                )


def _log_seat_notifications(job_store, job_id, config, result) -> None:
    monitor_name = str(config.get("name", job_id))
    if result.fetch_failed or not result.added:
        return
    if result.notified_seat_keys:
        pending = [s for s in result.added if s.seat_key in result.notified_seat_keys]
        message = format_seat_batch_message(
            pending,
            monitor_name=monitor_name,
            use_html=False,
        )
        job_store.log_notification(
            job_id,
            show_key=",".join(result.notified_seat_keys),
            message=message,
            success=True,
        )
    for err in result.notification_errors or []:
        job_store.log_notification(
            job_id,
            show_key=None,
            message="(seat notification failed)",
            success=False,
            error=err,
        )
