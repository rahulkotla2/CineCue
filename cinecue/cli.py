from __future__ import annotations

import json
from pathlib import Path

import typer

from cinecue.browser import resolve_browser_profile_path
from cinecue.catalog_cli import catalog_app
from cinecue.engine import (
    load_config,
    reset_monitor_state,
    run_check_once,
    warmup_from_config,
)
from cinecue.logging_config import setup_logging
from cinecue.scheduler import run_scheduled_monitor

app = typer.Typer(
    no_args_is_help=True,
    help="CineCue — cinema + cue. Telegram when a BookMyShow showtime or seat opens.",
)
app.add_typer(catalog_app, name="catalog")

DEFAULT_CONFIG = Path("config/monitor.example.yaml")


@app.callback()
def _load_env() -> None:
    from cinecue.env_loader import load_project_dotenv

    load_project_dotenv()


@app.command("check-once")
def check_once(
    config: Path = typer.Option(
        DEFAULT_CONFIG,
        "--config",
        "-c",
        help="Monitor YAML/JSON config path",
    ),
    date: str | None = typer.Option(
        None,
        "--date",
        "-d",
        help="Override date code YYYYMMDD (single date run)",
    ),
    notify: bool = typer.Option(
        True,
        "--notify/--no-notify",
        help="Send configured notifications when new shows are detected",
    ),
) -> None:
    """Fetch showtimes, diff against saved state, optionally notify, print JSON."""
    results = run_check_once(config, date_code=date, send_notifications=notify)
    typer.echo(json.dumps([r.to_dict() for r in results], indent=2))


@app.command("warmup")
def warmup(
    config: Path = typer.Option(
        DEFAULT_CONFIG,
        "--config",
        "-c",
    ),
    headless: bool = typer.Option(
        False,
        "--headless/--headed",
        help="Headed browser recommended for Cloudflare",
    ),
    wait_seconds: float = typer.Option(
        45.0,
        "--wait",
        help="Seconds to wait on the page before saving cookies",
    ),
) -> None:
    """
    Open the venue page in Chromium and save browser storage state.

    Complete any Cloudflare challenge in the window, then wait for the timer.
    """
    path = warmup_from_config(config, headless=headless, wait_seconds=wait_seconds)
    typer.echo(
        f"Saved Chrome profile to {resolve_browser_profile_path(load_config(config))} "
        f"and storage state to {path}"
    )


@app.command("run")
def run_daemon(
    config: Path = typer.Option(
        Path("data/monitor.yaml"),
        "--config",
        "-c",
        help="Monitor config (use data/monitor.yaml in Docker)",
    ),
    notify: bool = typer.Option(
        True,
        "--notify/--no-notify",
        help="Send Telegram when new shows are detected",
    ),
    log_level: str = typer.Option(
        "INFO",
        "--log-level",
        help="Logging level (DEBUG, INFO, WARNING)",
    ),
) -> None:
    """Run checks on a schedule until stopped (for Docker / background use)."""
    setup_logging(log_level)
    run_scheduled_monitor(config, send_notifications=notify)


@app.command("preview-notify")
def preview_notify(
    config: Path = typer.Option(
        DEFAULT_CONFIG,
        "--config",
        "-c",
    ),
) -> None:
    """Print a sample Telegram message format using fixture data (no send)."""
    import json
    from pathlib import Path as P

    from cinecue.adapters.bookmyshow import parse_showtimes_from_payload
    from cinecue.notifiers.formatting import format_batch_message

    cfg = load_config(config)
    fixture = P(__file__).resolve().parent.parent / "tests/fixtures/bms_byvenue_new_show.json"
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    shows = parse_showtimes_from_payload(
        payload,
        venue_code=cfg.get("venue_code", "ALUC"),
        date_code=str((cfg.get("dates") or ["20261106"])[0]),
        region_code=cfg.get("region_code", "HYD"),
        movie_title_contains=cfg.get("movie_title_contains", "Ramayana"),
    )
    added = [s for s in shows if s.session_id == "sess-rama-3"]
    typer.echo(
        format_batch_message(
            added or shows[:1],
            monitor_name=str(cfg.get("name", "monitor")),
            venue_label=cfg.get("venue_label"),
        )
    )


@app.command("reset-state")
def reset_state(
    config: Path = typer.Option(
        DEFAULT_CONFIG,
        "--config",
        "-c",
    ),
) -> None:
    """Delete persisted monitor state (next check establishes a new baseline)."""
    removed = reset_monitor_state(config)
    for item in removed:
        typer.echo(f"Removed {item}")


@app.command("clear-trackers")
def clear_trackers(
    data_dir: Path = typer.Option(
        Path("data"),
        "--data-dir",
        help="Directory containing jobs.db",
    ),
) -> None:
    """Remove all UI trackers (jobs) from the local database."""
    from cinecue.jobs.store import JobStore

    db = data_dir / "jobs.db"
    if not db.is_file():
        typer.echo("No jobs.db found; nothing to clear.")
        raise typer.Exit(0)
    store = JobStore(db)
    count = store.clear_all_jobs()
    typer.echo(f"Removed {count} tracker(s) from {db}")


@app.command("dev")
def dev_local(
    host: str = typer.Option("127.0.0.1", "--host"),
    api_port: int = typer.Option(8000, "--port"),
    data_dir: Path = typer.Option(Path("data"), "--data-dir"),
) -> None:
    """Start API (scheduler + one Chrome) and Vite UI. Ctrl+C stops everything."""
    import os
    import signal
    import subprocess
    import sys
    import time

    root = Path(__file__).resolve().parent.parent
    frontend = root / "frontend"
    if not frontend.is_dir():
        typer.echo(f"Missing frontend at {frontend}", err=True)
        raise typer.Exit(1)

    env = os.environ.copy()
    env["MONITOR_DATA_DIR"] = str(data_dir.resolve())
    env.setdefault("CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173")

    def wait_for_api(timeout_seconds: float = 180.0) -> bool:
        import urllib.error
        import urllib.request

        url = f"http://{host}:{api_port}/api/health"
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            if api_proc.poll() is not None:
                return False
            try:
                with urllib.request.urlopen(url, timeout=2.0) as resp:
                    if resp.status == 200:
                        return True
            except (urllib.error.URLError, TimeoutError, OSError):
                pass
            time.sleep(0.25)
        return False

    api_cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "cinecue.api.app:create_app",
        "--factory",
        "--host",
        host,
        "--port",
        str(api_port),
    ]
    api_proc = subprocess.Popen(api_cmd, cwd=str(root), env=env)

    typer.echo("Starting API (Chrome warmup may take a few seconds)...")
    if not wait_for_api():
        typer.echo("API failed to start.", err=True)
        api_proc.terminate()
        raise typer.Exit(1)

    ui_proc = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=str(frontend),
        shell=True,
        env=env,
    )

    typer.echo("")
    typer.echo(f"  API   http://{host}:{api_port}/api/health")
    typer.echo("  UI    http://127.0.0.1:5173")
    typer.echo("  Stop  Ctrl+C (closes Chrome + scheduler)")
    typer.echo("")

    def shutdown(*_args: object) -> None:
        for proc, name in ((ui_proc, "UI"), (api_proc, "API")):
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    typer.echo(f"Force-stopped {name}")

    signal.signal(signal.SIGINT, shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, shutdown)

    try:
        while True:
            if api_proc.poll() is not None:
                typer.echo("API exited.", err=True)
                break
            if ui_proc.poll() is not None:
                typer.echo("UI exited.", err=True)
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        shutdown()
        raise typer.Exit(0)


@app.command("api")
def api_server(
    host: str = typer.Option("127.0.0.1", "--host"),
    port: int = typer.Option(8000, "--port"),
) -> None:
    """Start the REST API and job scheduler (use separate frontend UI)."""
    import uvicorn

    uvicorn.run(
        "cinecue.api.app:create_app",
        factory=True,
        host=host,
        port=port,
        reload=False,
    )


if __name__ == "__main__":
    app()
