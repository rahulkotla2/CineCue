from __future__ import annotations

import logging
import signal
import sys
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger

from cinecue.engine import load_config, run_check_once

logger = logging.getLogger(__name__)

DEFAULT_INTERVAL_SECONDS = 300
MIN_INTERVAL_SECONDS = 60


def interval_seconds_from_config(config: dict) -> int:
    schedule = config.get("schedule") or {}
    raw = schedule.get("interval_seconds", DEFAULT_INTERVAL_SECONDS)
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("schedule.interval_seconds must be an integer") from exc
    if value < MIN_INTERVAL_SECONDS:
        raise ValueError(
            f"schedule.interval_seconds must be >= {MIN_INTERVAL_SECONDS} "
            f"(got {value})"
        )
    return value


def log_check_results(results) -> None:
    for result in results:
        if result.fetch_failed:
            logger.warning(
                "Check failed monitor=%s date=%s failures=%s error=%s",
                result.monitor_name,
                result.date_code,
                result.consecutive_failures,
                result.fetch_error,
            )
            continue
        logger.info(
            "Check ok monitor=%s date=%s shows=%s added=%s baseline=%s notified=%s",
            result.monitor_name,
            result.date_code,
            len(result.shows),
            len(result.added),
            result.baseline_established,
            len(result.notified_show_keys),
        )
        if result.notification_errors:
            logger.error(
                "Notification errors monitor=%s date=%s: %s",
                result.monitor_name,
                result.date_code,
                "; ".join(result.notification_errors),
            )


def run_scheduled_monitor(
    config_path: Path,
    *,
    send_notifications: bool = True,
) -> None:
    config = load_config(config_path)
    interval = interval_seconds_from_config(config)
    monitor_name = config.get("name", config_path.stem)
    logger.info(
        "Starting scheduled monitor name=%s interval=%ss config=%s",
        monitor_name,
        interval,
        config_path,
    )

    def job() -> None:
        logger.debug("Running scheduled check")
        results = run_check_once(
            config_path, send_notifications=send_notifications
        )
        log_check_results(results)

    job()

    scheduler = BlockingScheduler()
    scheduler.add_job(
        job,
        trigger=IntervalTrigger(seconds=interval),
        id="cinecue-check",
        max_instances=1,
        coalesce=True,
    )

    def shutdown(signum, _frame) -> None:
        logger.info("Shutting down (signal %s)", signum)
        scheduler.shutdown(wait=False)
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped")
