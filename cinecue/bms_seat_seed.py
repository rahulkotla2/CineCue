from __future__ import annotations

import re
from typing import Any

STATUS_WORDS = frozenset(
    {"SOLD OUT", "AVAILABLE", "SOLD", "FAST FILLING", "ALMOST FULL", "FILLING FAST"}
)


def section_monitor_key(name: str) -> str:
    raw = name.strip().upper()
    suffix = ""
    if raw.endswith("."):
        suffix = "-DOT"
        raw = raw[:-1].strip()
    s = re.sub(r"\s+", " ", raw)
    s = re.sub(r"[^A-Z0-9]+", "-", s).strip("-")
    return (s + suffix) if s else "UNKNOWN"


def sections_from_body(text: str) -> list[dict[str, Any]]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    sections: list[dict[str, Any]] = []
    i = 0
    while i < len(lines):
        name = lines[i]
        if (
            not name
            or name.startswith("₹")
            or len(name) > 80
            or name.lower().startswith("skip to")
        ):
            i += 1
            continue
        if i + 1 < len(lines) and lines[i + 1].startswith("₹"):
            price = lines[i + 1]
            status = None
            if i + 2 < len(lines) and lines[i + 2].upper() in STATUS_WORDS:
                status = lines[i + 2].upper()
            sections.append(
                {
                    "name": name,
                    "monitor_key": section_monitor_key(name),
                    "price_label": price,
                    "status_label": status,
                    "available": status == "AVAILABLE" if status else None,
                }
            )
            i += 3
            continue
        i += 1
    return sections


def sections_from_redux(state: dict[str, Any]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    stack: list[object] = [state]
    while stack:
        obj = stack.pop()
        if isinstance(obj, dict):
            desc = obj.get("AreaDesc") or obj.get("CategoryName")
            code = obj.get("AreaCode") or obj.get("AreaCatCode")
            price = obj.get("AreaPrice") or obj.get("Price")
            if desc and (code or price is not None):
                found.append(
                    {
                        "name": str(desc),
                        "monitor_key": section_monitor_key(str(desc)),
                        "area_code": str(code or ""),
                        "price": price,
                        "avail_hint": obj.get("AvailStatus") or obj.get("Available"),
                        "source": "redux_tree",
                    }
                )
            for v in obj.values():
                if isinstance(v, (dict, list)):
                    stack.append(v)
        elif isinstance(obj, list):
            stack.extend(obj[:120])
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for row in found:
        k = row["monitor_key"]
        if k in seen:
            continue
        seen.add(k)
        out.append(row)
    return out


def _category_available(avail_status: object, category_range: str) -> bool | None:
    cr = (category_range or "").strip()
    if cr:
        return True
    st = str(avail_status) if avail_status is not None else ""
    if st in ("0",):
        return False
    if st in ("1", "2", "3"):
        return True
    return None


def sections_from_showtimes_payload(
    payload: dict[str, Any], session_id: str
) -> list[dict[str, Any]]:
    """Parse BMS movies-data showtimes API (categories = price sections)."""
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    shows = data.get("showTimes") or []
    for show in shows:
        if str(show.get("sessionId")) != str(session_id):
            continue
        rows: list[dict[str, Any]] = []
        for cat in show.get("categories") or []:
            if not isinstance(cat, dict):
                continue
            name = str(cat.get("priceDesc") or "")
            cr = str(cat.get("categoryRange") or "")
            rows.append(
                {
                    "name": name,
                    "monitor_key": section_monitor_key(name),
                    "price": cat.get("curPrice"),
                    "area_cat_code": cat.get("areaCatCode"),
                    "price_code": cat.get("priceCode"),
                    "avail_status": cat.get("availStatus"),
                    "available": _category_available(cat.get("availStatus"), cr),
                    "category_range": cr,
                    "seat_slot_ids": [p for p in cr.split("|") if p],
                    "source": "showtimes_api",
                }
            )
        return rows
    return []


def sections_from_network_hits(
    hits: list[dict[str, Any]], session_id: str
) -> list[dict[str, Any]]:
    for hit in hits:
        blob = hit.get("json")
        if not isinstance(blob, dict):
            continue
        rows = sections_from_showtimes_payload(blob, session_id)
        if rows:
            return rows
    return []
