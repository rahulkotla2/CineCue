from __future__ import annotations

import logging
import threading
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from cinecue.jobs.runner import execute_job_check
from cinecue.jobs.store import JobStore

logger = logging.getLogger(__name__)

TICK_SECONDS = 15


class JobSchedulerService:
    def __init__(self, jobs_db_path: Path, data_dir: Path) -> None:
        self.job_store = JobStore(jobs_db_path)
        self.data_dir = data_dir
        self._scheduler = BackgroundScheduler()
        self._lock = threading.Lock()
        self._job_last_run: dict[str, float] = {}

    def start(self) -> None:
        if not self._scheduler.running:
            self._scheduler.add_job(
                self._tick,
                trigger=IntervalTrigger(seconds=TICK_SECONDS),
                id="job-tick",
                max_instances=1,
                coalesce=True,
            )
            self._scheduler.start()
            logger.info("Job scheduler started (tick=%ss)", TICK_SECONDS)

    def shutdown(self) -> None:
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)

    def _tick(self) -> None:
        import time

        now = time.time()
        for job in self.job_store.list_running_jobs():
            last = self._job_last_run.get(job.id, 0)
            if now - last < job.interval_seconds:
                continue
            with self._lock:
                if now - self._job_last_run.get(job.id, 0) < job.interval_seconds:
                    continue
                self._job_last_run[job.id] = now
            try:
                execute_job_check(self.job_store, job.id)
            except Exception:
                logger.exception("Job check failed job_id=%s", job.id)

    def run_now(self, job_id: str) -> None:
        execute_job_check(self.job_store, job_id)

    def on_job_deleted(self, job_id: str) -> None:
        self._job_last_run.pop(job_id, None)
