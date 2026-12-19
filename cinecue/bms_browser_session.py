from __future__ import annotations

import logging
import queue
import threading
from pathlib import Path
from typing import Callable, TypeVar

from playwright.sync_api import BrowserContext, Page, sync_playwright

from cinecue.browser import (
    _apply_stealth,
    launch_persistent_chromium,
    save_storage_state,
)

logger = logging.getLogger(__name__)

T = TypeVar("T")

_session: BmsBrowserSession | None = None
_session_lock = threading.Lock()


class BmsBrowserSession:
    """
    One headed Chrome profile for all BookMyShow fetches while the API runs.

    Playwright sync API must run on a dedicated thread (not FastAPI's asyncio thread).
    """

    def __init__(self, data_dir: Path, *, headless: bool = False) -> None:
        self.data_dir = data_dir
        self.headless = headless
        self.profile_dir = data_dir / "bms_chrome_profile"
        self._cmd_queue: queue.Queue[object | None] = queue.Queue()
        self._worker: threading.Thread | None = None
        self._ready = threading.Event()
        self._start_error: BaseException | None = None
        self._running = False
        self._page: Page | None = None
        self._context: BrowserContext | None = None

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self) -> None:
        if self._worker is not None and self._worker.is_alive():
            return
        logger.info(
            "Starting shared BookMyShow browser (profile=%s, headless=%s)",
            self.profile_dir,
            self.headless,
        )
        self._ready.clear()
        self._start_error = None
        self._worker = threading.Thread(
            target=self._worker_main,
            name="bms-browser",
            daemon=True,
        )
        self._worker.start()
        if not self._ready.wait(timeout=180):
            raise TimeoutError("BookMyShow browser worker did not start in time")
        if self._start_error is not None:
            raise self._start_error

    def stop(self) -> None:
        if self._worker is None or not self._worker.is_alive():
            self._running = False
            return
        logger.info("Stopping shared BookMyShow browser")
        self._cmd_queue.put(None)
        self._worker.join(timeout=60)
        self._worker = None
        self._running = False

    def run(self, callback: Callable[[Page, BrowserContext], T]) -> T:
        if not self._running or self._worker is None:
            raise RuntimeError("BookMyShow browser session is not running")

        result_box: list[object] = []
        error_box: list[BaseException] = []
        done = threading.Event()

        def task(page: Page, context: BrowserContext) -> None:
            try:
                result_box.append(callback(page, context))
            except BaseException as exc:
                error_box.append(exc)

        self._cmd_queue.put((task, done))
        if not done.wait(timeout=300):
            raise TimeoutError("BookMyShow browser operation timed out")
        if error_box:
            raise error_box[0]
        return result_box[0]  # type: ignore[return-value]

    def _worker_main(self) -> None:
        playwright = None
        context: BrowserContext | None = None
        page: Page | None = None
        try:
            playwright = sync_playwright().start()
            context = launch_persistent_chromium(
                playwright, self.profile_dir, headless=self.headless
            )
            _apply_stealth(context)
            page = context.pages[0] if context.pages else context.new_page()
            self._page = page
            self._context = context
            self._running = True
            self._ready.set()

            while True:
                item = self._cmd_queue.get()
                if item is None:
                    break
                task, done = item
                try:
                    assert page is not None and context is not None
                    task(page, context)
                finally:
                    done.set()
        except BaseException as exc:
            self._start_error = exc
            self._ready.set()
            logger.exception("BookMyShow browser worker failed")
            return
        finally:
            self._running = False
            storage = self.data_dir / "browser_state.json"
            if context is not None:
                try:
                    save_storage_state(context, storage)
                except Exception:
                    logger.exception("Could not export browser storage state")
                try:
                    context.close()
                except Exception:
                    logger.exception("Error closing browser context")
            if playwright is not None:
                try:
                    playwright.stop()
                except Exception:
                    logger.exception("Error stopping Playwright")
            self._page = None
            self._context = None


def start_shared_session(data_dir: Path, *, headless: bool = False) -> BmsBrowserSession:
    global _session
    with _session_lock:
        if _session is None:
            _session = BmsBrowserSession(data_dir, headless=headless)
        _session.start()
        return _session


def stop_shared_session() -> None:
    global _session
    with _session_lock:
        if _session is not None:
            _session.stop()
        _session = None


def shared_session() -> BmsBrowserSession | None:
    return _session
