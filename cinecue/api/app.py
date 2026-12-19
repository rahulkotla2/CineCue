from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator

from cinecue.config_builder import (
    build_monitor_config,
    build_seat_layout_monitor_config,
    slug_to_label,
)
from cinecue.bms_url import parse_bookmyshow_seat_layout_url
from cinecue.jobs.runner import (
    STATUS_AWAITING_SCHEDULE,
    STATUS_RUNNING,
    can_schedule_job,
    discover_job,
    execute_job_check,
    schedule_job,
)
from cinecue.bms_browser_session import start_shared_session, stop_shared_session
from cinecue.runtime_env import resolve_bms_headless
from cinecue.jobs.scheduler_service import JobSchedulerService
from cinecue.jobs.store import JobStore
from cinecue.state_store import open_store

logger = logging.getLogger(__name__)

DATA_DIR = Path(os.environ.get("MONITOR_DATA_DIR", "data"))


class CreateJobRequest(BaseModel):
    url: str = Field(description="BookMyShow venue or seat-layout URL")
    interval_seconds: int = Field(default=300, ge=60, le=86400)
    telegram_enabled: bool = True

    @model_validator(mode="after")
    def url_required(self) -> CreateJobRequest:
        if not self.url.strip():
            raise ValueError("Provide a BookMyShow URL")
        return self


class ScheduleJobRequest(BaseModel):
    movie_title_contains: str = Field(
        default="",
        max_length=200,
        description="Venue trackers: only this movie's new showtimes trigger alerts",
    )
    section_monitor_keys: list[str] = Field(
        default_factory=list,
        description="Seat layout trackers: price section monitor_key values to watch",
    )


class ParseUrlRequest(BaseModel):
    url: str


def create_app(
    *,
    data_dir: Path | None = None,
    enable_bms_browser: bool = True,
    enable_dotenv: bool = True,
) -> FastAPI:
    if enable_dotenv:
        from cinecue.env_loader import load_project_dotenv

        load_project_dotenv()

    data = data_dir or DATA_DIR
    data.mkdir(parents=True, exist_ok=True)
    jobs_path = data / "jobs.db"
    scheduler = JobSchedulerService(jobs_path, data)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        from cinecue.logging_config import setup_logging

        setup_logging(os.environ.get("LOG_LEVEL", "INFO"))
        headless = resolve_bms_headless()
        if enable_bms_browser:
            start_shared_session(data, headless=headless)
        scheduler.start()
        yield
        scheduler.shutdown()
        if enable_bms_browser:
            stop_shared_session()

    app = FastAPI(title="CineCue API", lifespan=lifespan)
    app.state.data_dir = data
    app.state.job_store = JobStore(jobs_path)
    app.state.scheduler = scheduler

    cors_origins = os.environ.get("CORS_ORIGINS", "*").split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in cors_origins if o.strip()],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/")
    def api_root() -> dict[str, str]:
        return {
            "service": "cinecue",
            "ui": "http://127.0.0.1:5173",
            "health": "/api/health",
        }

    @app.get("/api/jobs")
    def list_jobs() -> list[dict[str, Any]]:
        store: JobStore = app.state.job_store
        return [_job_response(store, j) for j in store.list_jobs()]

    @app.post("/api/jobs")
    def create_and_discover(body: CreateJobRequest) -> dict[str, Any]:
        """Stage 1: parse URL and scrape BookMyShow (no scheduled polling yet)."""
        store: JobStore = app.state.job_store
        try:
            source_url = body.url.strip()
            if "/seat-layout/" in source_url:
                config = build_seat_layout_monitor_config(
                    source_url,
                    interval_seconds=body.interval_seconds,
                    telegram_enabled=body.telegram_enabled,
                    data_dir=app.state.data_dir,
                )
                parsed = parse_bookmyshow_seat_layout_url(source_url)
                label = (
                    f"Seats · {parsed.venue_code} · "
                    f"session {parsed.session_id} · {parsed.date_code}"
                )
            else:
                config = build_monitor_config(
                    source_url,
                    interval_seconds=body.interval_seconds,
                    telegram_enabled=body.telegram_enabled,
                    data_dir=app.state.data_dir,
                )
                parsed_label = slug_to_label(config["venue_slug"])
                label = f"{parsed_label} · {config['dates'][0]}"
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        job = store.create_job(
            source_url=config["source_url"],
            label=label,
            config=config,
            interval_seconds=body.interval_seconds,
            movie_title_contains="",
            status="discovering",
        )
        try:
            discovery = discover_job(store, job.id)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        job = store.get_job(job.id)
        out = _job_response(store, job)
        out["discovery"] = discovery
        return out

    @app.post("/api/jobs/{job_id}/schedule")
    def start_scheduled_monitoring(
        job_id: str,
        body: ScheduleJobRequest = ScheduleJobRequest(),
    ) -> dict[str, Any]:
        """Stage 2: warm start, baseline, begin interval checks."""
        store: JobStore = app.state.job_store
        try:
            job = store.get_job(job_id)
            if not can_schedule_job(job):
                raise ValueError(
                    f"Job must be in '{STATUS_AWAITING_SCHEDULE}' before scheduling "
                    f"(got {job.status})"
                )
            if job.config.get("adapter") == "bookmyshow_seat_layout":
                keys = [k.strip() for k in body.section_monitor_keys if k.strip()]
                if not keys:
                    raise ValueError("Select at least one price section to monitor")
                store.update_section_monitor_keys(job_id, keys)
            else:
                store.update_movie_filter(job_id, body.movie_title_contains)
            schedule_job(store, job_id)
            _enrich_label_from_discovery(store, job_id)
            job = store.get_job(job_id)
            return _job_response(store, job)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Job not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, Any]:
        store: JobStore = app.state.job_store
        try:
            job = store.get_job(job_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Job not found") from exc
        return _job_response(store, job)

    @app.get("/api/jobs/{job_id}/events")
    def list_job_events(job_id: str) -> list[dict[str, Any]]:
        store: JobStore = app.state.job_store
        try:
            store.get_job(job_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Job not found") from exc
        return [e.to_dict() for e in store.list_events(job_id)]

    @app.post("/api/jobs/{job_id}/stop")
    def stop_job(job_id: str) -> dict[str, Any]:
        store: JobStore = app.state.job_store
        try:
            store.set_status(job_id, "stopped")
            return _job_response(store, store.get_job(job_id))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Job not found") from exc

    @app.post("/api/jobs/{job_id}/check-now")
    def check_now(job_id: str) -> dict[str, Any]:
        store: JobStore = app.state.job_store
        try:
            job = store.get_job(job_id)
            if job.status != STATUS_RUNNING:
                raise HTTPException(
                    status_code=400,
                    detail="Job must be running; schedule it first.",
                )
            execute_job_check(store, job_id)
            _enrich_label_from_discovery(store, job_id)
            return _job_response(store, store.get_job(job_id))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Job not found") from exc

    @app.delete("/api/jobs/{job_id}")
    def delete_job(job_id: str) -> dict[str, str]:
        store: JobStore = app.state.job_store
        scheduler: JobSchedulerService = app.state.scheduler
        try:
            job = store.get_job(job_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Job not found") from exc
        monitor_store = open_store(job.config)
        monitor_store.reset_monitor(job.config.get("name", job_id))
        store.delete_job(job_id)
        scheduler.on_job_deleted(job_id)
        return {"status": "deleted", "id": job_id}

    @app.post("/api/parse-url")
    def parse_url(body: ParseUrlRequest) -> dict[str, Any]:
        source_url = body.url.strip()
        try:
            if "/seat-layout/" in source_url:
                config = build_seat_layout_monitor_config(
                    source_url,
                    data_dir=app.state.data_dir,
                )
                parsed = parse_bookmyshow_seat_layout_url(source_url)
                return {
                    "tracker_type": "seat_layout",
                    "source_url": config["source_url"],
                    "venue_code": config["venue_code"],
                    "region_code": config["region_code"],
                    "date_code": config["dates"][0],
                    "session_id": parsed.session_id,
                    "event_code": parsed.event_code,
                }
            config = build_monitor_config(
                source_url,
                data_dir=app.state.data_dir,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "tracker_type": "venue",
            "source_url": config["source_url"],
            "venue_code": config["venue_code"],
            "region_code": config["region_code"],
            "date_code": config["dates"][0],
            "venue_label": config["venue_label"],
        }

    return app


def _job_response(store: JobStore, job) -> dict[str, Any]:
    data = job.to_dict()
    data["notifications"] = [
        n.to_dict() for n in store.list_notifications(job.id, limit=30)
    ]
    data["discovered_movies"] = _discovered_movies_from_job(job)
    data["discovered_sections"] = _discovered_sections_from_job(job)
    data["tracker_type"] = job.config.get("tracker_type", "venue")
    data["can_schedule"] = can_schedule_job(job)
    data["status_label"] = _status_label(job.status)
    return data


def _status_label(status: str) -> str:
    return {
        "discovering": "Analyzing page…",
        "awaiting_schedule": "Ready — confirm schedule",
        "warming": "Warm start (browser)…",
        "running": "Monitoring",
        "stopped": "Stopped",
        "error": "Error",
    }.get(status, status)


def _discovered_movies_from_job(job) -> list[str]:
    if not job.last_result_json:
        return []
    import json

    data = json.loads(job.last_result_json)
    if data.get("movies"):
        return list(data["movies"])
    titles: set[str] = set()
    for block in data.get("results") or []:
        for show in block.get("shows") or []:
            title = show.get("movie_title")
            if title:
                titles.add(title)
    for show in data.get("shows") or []:
        title = show.get("movie_title")
        if title:
            titles.add(title)
    return sorted(titles)


def _discovered_sections_from_job(job) -> list[dict[str, Any]]:
    if not job.last_result_json:
        catalog = job.config.get("section_catalog")
        return list(catalog) if isinstance(catalog, list) else []
    import json

    data = json.loads(job.last_result_json)
    if data.get("sections"):
        return list(data["sections"])
    catalog = job.config.get("section_catalog")
    return list(catalog) if isinstance(catalog, list) else []


def _enrich_label_from_discovery(store: JobStore, job_id: str) -> None:
    job = store.get_job(job_id)
    if job.config.get("adapter") == "bookmyshow_seat_layout":
        import json

        data = json.loads(job.last_result_json or "{}")
        ctx = data.get("show_context") or job.config.get("show_context") or {}
        title = str(ctx.get("event_title") or job.config.get("event_code") or "Show")
        show_time = str(ctx.get("show_time") or "").strip()
        keys = job.config.get("section_monitor_keys") or []
        parts = [title]
        if show_time:
            parts.append(show_time)
        parts.append(f"{len(keys)} section(s)")
        store.update_label(job_id, " · ".join(parts))
        return
    movies = _discovered_movies_from_job(job)
    if not movies:
        return
    base = job.label.split(" · ")[0]
    needle = job.movie_title_contains.strip()
    if needle:
        matched = [m for m in movies if needle.lower() in m.lower()]
        suffix = matched[0] if len(matched) == 1 else needle
    elif len(movies) == 1:
        suffix = movies[0]
    else:
        suffix = f"{len(movies)} movies"
    store.update_label(job_id, f"{base} · {job.config['dates'][0]} · {suffix}")


def main() -> None:
    import uvicorn

    host = os.environ.get("API_HOST", "127.0.0.1")
    port = int(os.environ.get("API_PORT", "8000"))
    uvicorn.run(
        "cinecue.api.app:create_app",
        factory=True,
        host=host,
        port=port,
        reload=False,
    )
