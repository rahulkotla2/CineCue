from __future__ import annotations

from urllib.parse import urlencode

PRIMARY_API = (
    "https://in.bookmyshow.com/api/movies-data/seatlayout/v1/primary"
)

PRIMARY_WAIT_MS = 20_000
PRIMARY_POLL_MS = 400


def _is_primary_response(url: str) -> bool:
    return "seatlayout/v1/primary" in url.lower()


def _primary_request_params(config: dict[str, Any]) -> dict[str, str]:
    return {
        "eventCode": config["event_code"],
        "dateCode": str(config["dates"][0]),
        "regionCode": config["region_code"],
        "venueCode": config["venue_code"],
    }


def _browser_api_headers(referer: str) -> dict[str, str]:
    return {
        "Referer": referer,
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://in.bookmyshow.com",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
    }


def capture_primary_payload_from_page(
    page,
    *,
    timeout_ms: int = PRIMARY_WAIT_MS,
) -> dict[str, Any] | None:
    """Return the latest successful primary API JSON already fetched by the SPA."""
    captured: list[dict[str, Any]] = []

    def on_response(response) -> None:
        if response.status != 200 or not _is_primary_response(response.url):
            return
        try:
            body = response.json()
            if isinstance(body, dict):
                captured.append(body)
        except Exception:
            pass

    page.on("response", on_response)
    elapsed = 0
    while elapsed < timeout_ms and not captured:
        page.wait_for_timeout(PRIMARY_POLL_MS)
        elapsed += PRIMARY_POLL_MS
    if captured:
        return captured[-1]
    return None


def fetch_primary_payload_manual(
    page,
    config: dict[str, Any],
    *,
    referer: str,
) -> dict[str, Any]:
    params = _primary_request_params(config)
    query = urlencode(params)
    url = f"{PRIMARY_API}?{query}"
    resp = page.request.get(url, headers=_browser_api_headers(referer))
    if not resp.ok:
        body_preview = ""
        try:
            body_preview = resp.text()[:240]
        except Exception:
            pass
        hint = (
            " BookMyShow blocked the API call — ensure Chrome is logged in / warmed "
            "(run dev once and complete any Cloudflare check on the seat-layout page)."
        )
        if resp.status in (401, 403):
            raise RuntimeError(
                f"Seat layout primary API HTTP {resp.status}.{hint}"
                + (f" Body: {body_preview}" if body_preview else "")
            )
        raise RuntimeError(f"Seat layout primary API HTTP {resp.status}")
    body = resp.json()
    if not isinstance(body, dict):
        raise RuntimeError("Seat layout primary API returned non-JSON object")
    return body


def load_seat_layout_page_and_primary(
    page,
    config: dict[str, Any],
    *,
    ensure_not_blocked,
) -> dict[str, Any]:
    """
    Open the seat-layout URL, wait for the SPA's primary XHR (preferred), then
    fall back to a Referer-authenticated GET.
    """
    url = config["source_url"]
    captured: list[dict[str, Any]] = []

    def on_response(response) -> None:
        if response.status != 200 or not _is_primary_response(response.url):
            return
        try:
            body = response.json()
            if isinstance(body, dict):
                captured.append(body)
        except Exception:
            pass

    page.on("response", on_response)
    page.goto(url, wait_until="domcontentloaded", timeout=120_000)

    elapsed = 0
    while elapsed < PRIMARY_WAIT_MS and not captured:
        page.wait_for_timeout(PRIMARY_POLL_MS)
        elapsed += PRIMARY_POLL_MS

    html = page.content()
    ensure_not_blocked(title=page.title(), html=html[:80_000])

    if captured:
        return captured[-1]

    referer = page.url or url
    return fetch_primary_payload_manual(page, config, referer=referer)


def read_initial_state_json(page) -> dict[str, Any]:
    raw = page.evaluate(
        """() => window.__INITIAL_STATE__
          ? JSON.parse(JSON.stringify(window.__INITIAL_STATE__))
          : null"""
    )
    return raw if isinstance(raw, dict) else {}
