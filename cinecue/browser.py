from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable

from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright

from cinecue.bms_page import (
    BMS_BLOCKED_MESSAGE,
    is_bookmyshow_blocked,
    looks_like_venue_showtimes_page,
)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

BMS_CONTEXT_KWARGS: dict[str, Any] = {
    "locale": "en-IN",
    "user_agent": USER_AGENT,
    "viewport": {"width": 1365, "height": 900},
}

CHROMIUM_STEALTH_ARGS = ["--disable-blink-features=AutomationControlled"]
CHROMIUM_IGNORE_DEFAULT_ARGS = ["--enable-automation"]

STEALTH_INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
"""


def _apply_stealth(context: BrowserContext) -> None:
    context.add_init_script(STEALTH_INIT_SCRIPT)


def resolve_browser_profile_path(config: dict[str, Any] | None) -> Path | None:
    if not config:
        return None
    raw = config.get("browser_profile_path")
    if raw:
        return Path(str(raw))
    storage = config.get("storage_state_path")
    if storage:
        return Path(str(storage)).parent / "bms_chrome_profile"
    return Path("data/bms_chrome_profile")


def profile_is_initialized(profile_dir: Path) -> bool:
    marker = profile_dir / ".bms_warmup_ok"
    return marker.is_file()


def _mark_profile_ready(profile_dir: Path) -> None:
    profile_dir.mkdir(parents=True, exist_ok=True)
    (profile_dir / ".bms_warmup_ok").write_text("ok\n", encoding="utf-8")


def launch_persistent_chromium(playwright, profile_dir: Path, *, headless: bool) -> BrowserContext:
    profile_dir.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for channel in ("chrome", "msedge", None):
        kwargs: dict[str, Any] = {
            "user_data_dir": str(profile_dir.resolve()),
            "headless": headless,
            "args": CHROMIUM_STEALTH_ARGS,
            "ignore_default_args": CHROMIUM_IGNORE_DEFAULT_ARGS,
            "chromium_sandbox": True,
            **BMS_CONTEXT_KWARGS,
        }
        if channel:
            kwargs["channel"] = channel
        try:
            return playwright.chromium.launch_persistent_context(**kwargs)
        except Exception as exc:
            last_error = exc
            continue
    if last_error:
        raise last_error
    raise RuntimeError("Could not launch Chromium for BookMyShow")


def launch_chromium(playwright, *, headless: bool) -> Browser:
    for channel in ("chrome", "msedge", None):
        try:
            if channel:
                return playwright.chromium.launch(
                    headless=headless,
                    channel=channel,
                    args=CHROMIUM_STEALTH_ARGS,
                    ignore_default_args=CHROMIUM_IGNORE_DEFAULT_ARGS,
                    chromium_sandbox=True,
                )
            return playwright.chromium.launch(
                headless=headless,
                args=CHROMIUM_STEALTH_ARGS,
                ignore_default_args=CHROMIUM_IGNORE_DEFAULT_ARGS,
                chromium_sandbox=True,
            )
        except Exception:
            continue
    return playwright.chromium.launch(
        headless=headless,
        args=CHROMIUM_STEALTH_ARGS,
        ignore_default_args=CHROMIUM_IGNORE_DEFAULT_ARGS,
        chromium_sandbox=True,
    )


def create_context(
    browser: Browser,
    *,
    storage_state_path: Path | None,
    headless: bool,
) -> BrowserContext:
    kwargs: dict[str, Any] = dict(BMS_CONTEXT_KWARGS)
    if storage_state_path and storage_state_path.exists():
        kwargs["storage_state"] = str(storage_state_path)
    context = browser.new_context(**kwargs)
    _apply_stealth(context)
    return context


def save_storage_state(context: BrowserContext, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    context.storage_state(path=str(path))


def wait_until_bookmyshow_ready(
    page: Page,
    url: str,
    *,
    venue_code: str,
    date_code: str,
    max_wait_seconds: float = 120.0,
    poll_seconds: float = 4.0,
) -> None:
    """Navigate until venue showtimes SSR data is present or timeout."""
    deadline = time.monotonic() + max_wait_seconds
    last_title = ""
    while time.monotonic() < deadline:
        page.goto(url, wait_until="domcontentloaded", timeout=120_000)
        page.wait_for_timeout(int(poll_seconds * 1000))
        last_title = page.title()
        content = page.content()
        if is_bookmyshow_blocked(title=last_title, html=content):
            page.wait_for_timeout(int(poll_seconds * 1000))
            continue
        if looks_like_venue_showtimes_page(
            content, venue_code=venue_code, date_code=date_code
        ):
            return
        page.wait_for_timeout(int(poll_seconds * 1000))
    raise RuntimeError(
        f"BookMyShow venue showtimes did not load (last title={last_title!r}). "
        f"Wait until you see showtimes in the browser window, then retry warmup. "
        f"Waited {max_wait_seconds:.0f}s."
    )


def _validate_showtimes_page(
    page: Page,
    *,
    venue_code: str,
    date_code: str,
) -> None:
    html = page.content()
    if is_bookmyshow_blocked(title=page.title(), html=html):
        raise RuntimeError(BMS_BLOCKED_MESSAGE)
    if not looks_like_venue_showtimes_page(
        html, venue_code=venue_code, date_code=date_code
    ):
        raise RuntimeError(
            "BookMyShow venue showtimes page did not load (no showtime data in page). "
            "Run warmup with --headed and wait until you see movie showtimes."
        )


def with_bms_page(
    *,
    profile_dir: Path | None,
    storage_state_path: Path | None,
    headless: bool,
    callback: Callable[[Page, BrowserContext], Any],
    export_storage_path: Path | None = None,
    prefer_profile: bool = True,
):
    """
    Run a callback in a browser session.

    Uses a persistent Chrome profile when available so Cloudflare trust carries
    from warmup to scheduled checks (cookie JSON alone is not enough).
    """
    use_profile = (
        prefer_profile
        and profile_dir is not None
        and (profile_is_initialized(profile_dir) or export_storage_path is not None)
    )

    with sync_playwright() as pw:
        if use_profile and profile_dir is not None:
            context = launch_persistent_chromium(
                pw, profile_dir, headless=headless
            )
            _apply_stealth(context)
            page = context.pages[0] if context.pages else context.new_page()
            try:
                result = callback(page, context)
                if export_storage_path is not None:
                    save_storage_state(context, export_storage_path)
                return result
            finally:
                context.close()
        browser = launch_chromium(pw, headless=headless)
        context = create_context(
            browser, storage_state_path=storage_state_path, headless=headless
        )
        page = context.new_page()
        try:
            result = callback(page, context)
            if export_storage_path is not None:
                save_storage_state(context, export_storage_path)
            return result
        finally:
            context.close()
            browser.close()


def warmup_storage_state(
    url: str,
    storage_state_path: Path,
    *,
    venue_code: str,
    date_code: str,
    region_code: str,
    profile_dir: Path,
    headless: bool = False,
    wait_seconds: float = 30.0,
) -> None:
    """Open URL in a real Chrome profile; export cookies for Docker backup."""

    def run(page: Page, _context: BrowserContext) -> None:
        if headless:
            page.goto(url, wait_until="domcontentloaded", timeout=120_000)
            page.wait_for_timeout(int(wait_seconds * 1000))
        else:
            wait_until_bookmyshow_ready(
                page,
                url,
                venue_code=venue_code,
                date_code=date_code,
                max_wait_seconds=max(wait_seconds + 90.0, 120.0),
                poll_seconds=4.0,
            )
            page.wait_for_timeout(int(min(wait_seconds, 15.0) * 1000))
        _validate_showtimes_page(
            page, venue_code=venue_code, date_code=date_code
        )
        from cinecue.adapters.bookmyshow import parse_showtimes_from_html

        html = page.content()
        parsed = parse_showtimes_from_html(
            html,
            venue_code=venue_code,
            date_code=date_code,
            region_code=region_code,
            movie_title_contains="",
            venue_slug="x",
        )
        if not parsed:
            raise RuntimeError(
                "Warmup loaded BookMyShow but parsed 0 showtimes. "
                "Wait until you see movie times on the page, then run warmup again."
            )

    with_bms_page(
        profile_dir=profile_dir,
        storage_state_path=None,
        headless=headless,
        callback=run,
        export_storage_path=storage_state_path,
        prefer_profile=True,
    )
    _mark_profile_ready(profile_dir)


def with_page(
    *,
    storage_state_path: Path | None,
    headless: bool,
    callback: Callable[[Page, BrowserContext], Any],
    persist_storage_path: Path | None = None,
    profile_dir: Path | None = None,
):
    return with_bms_page(
        profile_dir=profile_dir,
        storage_state_path=storage_state_path,
        headless=headless,
        callback=callback,
        export_storage_path=persist_storage_path,
        prefer_profile=True,
    )


def refresh_session_from_storage(
    url: str,
    storage_state_path: Path,
    *,
    venue_code: str,
    date_code: str,
    profile_dir: Path | None,
    headless: bool = False,
    wait_seconds: float = 8.0,
) -> None:
    """Verify the venue page still loads in the same Chrome profile."""

    def run(page: Page, _context: BrowserContext) -> None:
        page.goto(url, wait_until="domcontentloaded", timeout=120_000)
        page.wait_for_timeout(int(wait_seconds * 1000))
        _validate_showtimes_page(
            page, venue_code=venue_code, date_code=date_code
        )

    with_bms_page(
        profile_dir=profile_dir,
        storage_state_path=storage_state_path,
        headless=headless,
        callback=run,
        export_storage_path=storage_state_path,
        prefer_profile=profile_dir is not None and profile_is_initialized(profile_dir),
    )
