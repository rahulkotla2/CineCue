from __future__ import annotations

import base64
import json
import re
from typing import Any
from urllib.parse import urlparse

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

# Same constant shipped in BMS web app (module 6161 / Sd).
BMS_SEAT_LAYOUT_ENCRYPTION_KEY = "kYp3s6v9y$B&E)H+MbQeThWmZq4t7w!z"
BMS_DOTRANS_URL = "https://services-in.bookmyshow.com/doTrans.aspx"



def parse_seat_layout_url(url: str) -> dict[str, str]:
    """Parse /movies/{region}/seat-layout/{event}/{venue}/{session}/{date}."""
    path = urlparse(url).path.strip("/").split("/")
    # movies, HYD, seat-layout, ET..., ALUC, 6709, 20261106
    out: dict[str, str] = {}
    if len(path) >= 7 and path[0] == "movies" and path[2] == "seat-layout":
        out = {
            "region_code": path[1].upper(),
            "event_code": path[3],
            "venue_code": path[4],
            "session_id": path[5],
            "date_code": path[6],
        }
    return out


    return out


# BMS seat status: "0" / 0 often available in Vista-style payloads; Konva uses 1 for available.
AVAILABLE_STATUS_VALUES = frozenset({"0", "1", "4", 0, 1, 4})


FETCH_GETSEATLAYOUT_JS = """async (args) => {
  const KEY = """ + json.dumps(BMS_SEAT_LAYOUT_ENCRYPTION_KEY) + """;
  const TRANS_URL = """ + json.dumps(BMS_DOTRANS_URL) + """;
  const AVAILABLE = new Set([1, 4]);

  async function decrypt(strData) {
    const enc = new TextEncoder();
    const dec = new TextDecoder();
    const keyBytes = enc.encode(KEY);
    const cryptoKey = await crypto.subtle.importKey(
      "raw", keyBytes, { name: "AES-CBC" }, false, ["decrypt"]
    );
    const iv = new Uint8Array(16);
    const raw = Uint8Array.from(atob(strData), (c) => c.charCodeAt(0));
    const plainBuf = await crypto.subtle.decrypt({ name: "AES-CBC", iv }, cryptoKey, raw);
    return dec.decode(plainBuf);
  }

  function parseDecryptedLayout(plain) {
    const seats = [];
    if (!plain || typeof plain !== "string") return { seats, areas: [] };
    const chunks = plain.split("||");
    if (chunks.length < 2) return { seats, areas: [] };
    const areas = chunks[0].split("|").filter(Boolean).map((line) => {
      const p = line.split(":");
      return {
        areaDescription: p[0] || "",
        areaId: p[1] || "",
        areaCode: p[2] || "",
      };
    });
    const areaById = Object.fromEntries(areas.map((a) => [a.areaId, a]));
    chunks[1].split("|").filter(Boolean).forEach((line) => {
      const p = line.split(":");
      const rowNumber = p[1] || p[0] || "";
      for (const token of p.slice(2)) {
        if (!token || !token.includes("+")) continue;
        const [code, cinemaSeat] = token.split("+");
        if (!code || code.length < 3) continue;
        const status = parseInt(code.charAt(1), 10);
        const areaId = code.charAt(0);
        const seatNumber = code.substring(2);
        const area = areaById[areaId] || {};
        const display =
          cinemaSeat && cinemaSeat !== "0" && cinemaSeat !== "00"
            ? String(parseInt(cinemaSeat, 10))
            : String(parseInt(seatNumber, 10) || seatNumber);
        seats.push({
          row: rowNumber,
          seat: display,
          status,
          area_id: areaId,
          area: area.areaDescription || area.areaCode || areaId,
          area_code: area.areaCode || "",
          available: AVAILABLE.has(status),
          source: "getseatlayout_decrypted",
        });
      }
    });
    return { seats, areas };
  }

  const form = new FormData();
  const fields = {
    strAppCode: args.appCode || "WEB",
    lngTransactionIdentifier: "0",
    strCommand: "GETSEATLAYOUT",
    strVenueCode: args.venueCode,
    strParam1: args.sessionId,
    strParam2: "WEB",
    strParam3: "",
    strParam4: "",
    strParam5: args.showSeatNumber || "Y",
    strParam6: args.bestSeatsAvailable || "",
    strParam7: args.coupleSeats || "N",
    strParam8: "",
    strParam9: "",
    strParam10: "",
    strFormat: "json",
  };
  for (const [k, v] of Object.entries(fields)) {
    form.append(k, v == null ? "" : String(v));
  }
  const resp = await fetch(TRANS_URL, {
    method: "POST",
    body: form,
    credentials: "include",
  });
  const text = await resp.text();
  let json = null;
  try { json = JSON.parse(text); } catch (e) {}
  const meta = { httpStatus: resp.status, transUrl: TRANS_URL };
  const bms = json && json.BookMyShow;
  if (!bms) {
    return { meta, json: null, seats: [], areas: [], error: "no BookMyShow in response", textPreview: text.slice(0, 500) };
  }
  meta.blnSuccess = bms.blnSuccess;
  meta.strException = bms.strException;
  if (String(bms.blnSuccess).toLowerCase() !== "true") {
    return { meta, seats: [], areas: [], error: bms.strException || "GETSEATLAYOUT failed" };
  }
  const strData = bms.strData;
  if (!strData || typeof strData !== "string") {
    return { meta, seats: [], areas: [], error: "empty strData" };
  }
  meta.strData_chars = strData.length;
  let plain = strData;
  try {
    plain = await decrypt(strData);
    meta.decrypted = true;
  } catch (e) {
    meta.decrypt_error = String(e);
    if (!strData.includes("||")) {
      return { meta, seats: [], areas: [], error: "decrypt failed and not plaintext" };
    }
  }
  const parsed = parseDecryptedLayout(plain);
  meta.seat_count = parsed.seats.length;
  meta.available_count = parsed.seats.filter((s) => s.available).length;
  return { meta, seats: parsed.seats, areas: parsed.areas };
}"""

# Backwards-compatible alias (browser-side; may fail CORS — prefer fetch_getseatlayout_playwright).
GETSEATLAYOUT_JS = FETCH_GETSEATLAYOUT_JS


def decrypt_bms_seat_layout_str_data(encrypted_b64: str) -> str:
    key = BMS_SEAT_LAYOUT_ENCRYPTION_KEY.encode("utf-8")
    iv = b"\x00" * 16
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    decryptor = cipher.decryptor()
    data = base64.b64decode(encrypted_b64)
    plain = decryptor.update(data) + decryptor.finalize()
    return plain.decode("utf-8", errors="replace").strip("\x00").strip()


def parse_decrypted_bms_layout(plain: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Parse BMS seat layout plaintext (area chunk || row chunk)."""
    seats: list[dict[str, Any]] = []
    areas: list[dict[str, Any]] = []
    if not plain or "||" not in plain:
        return seats, areas
    area_chunk, row_chunk = plain.split("||", 1)
    for line in area_chunk.split("|"):
        if not line.strip():
            continue
        parts = line.split(":")
        areas.append(
            {
                "area_description": parts[0] if len(parts) > 0 else "",
                "area_id": parts[1] if len(parts) > 1 else "",
                "area_code": parts[2] if len(parts) > 2 else "",
            }
        )
    area_by_id = {a["area_id"]: a for a in areas if a.get("area_id")}
    for line in row_chunk.split("|"):
        if not line.strip():
            continue
        parts = line.split(":")
        row_number = parts[1] if len(parts) > 1 else parts[0]
        for token in parts[2:]:
            if not token or "+" not in token:
                continue
            code, cinema_seat, *_ = token.split("+")
            if len(code) < 3:
                continue
            status = int(code[1])
            area_id = code[0]
            seat_number = code[2:]
            area = area_by_id.get(area_id, {})
            if cinema_seat and cinema_seat not in ("0", "00"):
                try:
                    display = str(int(cinema_seat))
                except ValueError:
                    display = cinema_seat
            else:
                try:
                    display = str(int(seat_number))
                except ValueError:
                    display = seat_number.lstrip("0") or seat_number
            seats.append(
                {
                    "row": row_number,
                    "seat": display,
                    "status": status,
                    "area_id": area_id,
                    "area": area.get("area_description") or area.get("area_code") or area_id,
                    "area_code": area.get("area_code") or "",
                    "available": status in (1, 4),
                    "source": "getseatlayout_decrypted",
                }
            )
    return seats, areas


def getseatlayout_form_fields(
    *,
    venue_code: str,
    session_id: str,
    show_seat_number: str = "Y",
    couple_seats: str = "N",
) -> dict[str, str]:
    return {
        "strAppCode": "WEB",
        "lngTransactionIdentifier": "0",
        "strCommand": "GETSEATLAYOUT",
        "strVenueCode": venue_code,
        "strParam1": session_id,
        "strParam2": "WEB",
        "strParam3": "",
        "strParam4": "",
        "strParam5": show_seat_number,
        "strParam6": "",
        "strParam7": couple_seats,
        "strParam8": "",
        "strParam9": "",
        "strParam10": "",
        "strFormat": "json",
    }


def fetch_getseatlayout_playwright(
    page,
    *,
    venue_code: str,
    session_id: str,
    referer: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """POST GETSEATLAYOUT via Playwright request API (uses browser cookies, no CORS)."""
    meta: dict[str, Any] = {"trans_url": BMS_DOTRANS_URL}
    fields = getseatlayout_form_fields(
        venue_code=venue_code, session_id=session_id
    )
    headers = {}
    if referer:
        headers["Referer"] = referer
    resp = page.request.post(
        BMS_DOTRANS_URL,
        multipart=fields,
        headers=headers,
    )
    meta["http_status"] = resp.status
    try:
        payload = resp.json()
    except Exception as exc:
        meta["error"] = f"json parse: {exc}"
        meta["body_preview"] = resp.text()[:500]
        return [], meta
    seats, parse_meta = seats_from_getseatlayout_payload(payload)
    meta.update(parse_meta)
    if seats:
        meta["seat_count"] = len(seats)
        meta["available_count"] = len(available_seats(seats))
        return seats, meta
    bms = payload.get("BookMyShow") if isinstance(payload.get("BookMyShow"), dict) else {}
    str_data = bms.get("strData") if isinstance(bms, dict) else None
    if not isinstance(str_data, str) or not str_data.strip():
        meta.setdefault("error", "empty strData")
        return [], meta
    meta["strData_chars"] = len(str_data)
    try:
        plain = decrypt_bms_seat_layout_str_data(str_data)
        meta["decrypted"] = True
    except Exception as exc:
        meta["decrypt_error"] = str(exc)
        if "||" in str_data:
            plain = str_data
        else:
            return [], meta
    seats, areas = parse_decrypted_bms_layout(plain)
    meta["areas"] = areas
    meta["area_count"] = len(areas)
    meta["seat_count"] = len(seats)
    meta["available_count"] = len(available_seats(seats))
    return seats, meta



def seats_from_col_areas(obj: object, *, source: str = "col_areas") -> list[dict[str, Any]]:
    seats: list[dict[str, Any]] = []
    stack: list[tuple[str, object]] = [("", obj)]
    while stack:
        path, cur = stack.pop()
        if isinstance(cur, dict):
            if "objSeat" in cur and isinstance(cur.get("objSeat"), list):
                area_desc = cur.get("AreaDesc") or cur.get("areaDesc") or ""
                row_id = cur.get("PhyRowId") or cur.get("GridRowId") or cur.get("rowNumber")
                for seat in cur["objSeat"]:
                    if not isinstance(seat, dict):
                        continue
                    seat_num = seat.get("displaySeatNumber") or seat.get("seatNumber")
                    status = seat.get("SeatStatus") or seat.get("seatStatus")
                    if seat_num is None:
                        continue
                    seats.append(
                        {
                            "row": str(row_id or seat.get("PhyRowId") or ""),
                            "seat": str(seat_num),
                            "status": status,
                            "area": str(area_desc),
                            "available": is_seat_status_available(status),
                            "source": source,
                            "path": path,
                        }
                    )
            for k, v in cur.items():
                if isinstance(v, (dict, list)):
                    stack.append((f"{path}.{k}" if path else k, v))
        elif isinstance(cur, list):
            for idx, item in enumerate(cur[:400]):
                stack.append((f"{path}[{idx}]", item))
    return _dedupe_seats(seats)


def is_seat_status_available(status: object) -> bool | None:
    if status is None:
        return None
    if status in AVAILABLE_STATUS_VALUES:
        return True
    st = str(status)
    if st in ("2", "3", "5", "6"):
        return False
    return None


def _dedupe_seats(seats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, str]] = set()
    out: list[dict[str, Any]] = []
    for s in seats:
        key = (s.get("area") or "", s.get("row") or "", s.get("seat") or "")
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out


def parse_legacy_pipe_layout(str_data: str, *, area_prefix: str = "") -> list[dict[str, Any]]:
    """
    Parse GETSEATLAYOUT pipe layout (legacy): rows like 1:A:A201:A202:...
    A201 -> status digit + seat number; A000 = no seat.
    """
    if not str_data or not str_data.strip():
        return []
    chunks = str_data.split("|") if "|" in str_data else [str_data]
    seats: list[dict[str, Any]] = []
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk or ":" not in chunk:
            continue
        parts = chunk.split(":")
        row_label = parts[0]
        row_letter = parts[1] if len(parts) > 1 else row_label
        for token in parts[2:]:
            if not token or len(token) < 4 or not token.startswith("A"):
                continue
            if token == "A000":
                continue
            # A201 -> status 2, seat 01; A117 -> status 1, seat 17
            status_char = token[1]
            seat_num = token[2:]
            try:
                seat_display = str(int(seat_num))
            except ValueError:
                seat_display = seat_num.lstrip("0") or seat_num
            avail = status_char == "1"
            seats.append(
                {
                    "row": str(row_letter),
                    "seat": seat_display,
                    "status": status_char,
                    "area": area_prefix,
                    "available": avail,
                    "source": "legacy_pipe",
                    "raw_token": token,
                }
            )
    return seats


def seats_from_getseatlayout_payload(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Extract seats from doTrans GETSEATLAYOUT JSON response."""
    meta: dict[str, Any] = {"parser_notes": []}
    bms = payload.get("BookMyShow") if isinstance(payload.get("BookMyShow"), dict) else payload
    if not isinstance(bms, dict):
        meta["parser_notes"].append("no BookMyShow object")
        return [], meta

    meta["blnSuccess"] = bms.get("blnSuccess")
    meta["strException"] = bms.get("strException")
    str_data = bms.get("strData")
    if isinstance(str_data, str) and str_data.strip():
        meta["strData_chars"] = len(str_data)
        if str_data.strip().startswith("{") or str_data.strip().startswith("["):
            try:
                inner = json.loads(str_data)
                seats = seats_from_col_areas(inner, source="strData_json")
                if seats:
                    return seats, meta
            except json.JSONDecodeError:
                pass
        pipe = parse_legacy_pipe_layout(str_data)
        if pipe:
            return pipe, meta
        if "||" in str_data:
            seats, _ = parse_decrypted_bms_layout(str_data)
            if seats:
                return seats, meta

    seats = seats_from_col_areas(bms, source="bookmyshow_tree")
    if seats:
        return seats, meta

    # Walk entire payload
    seats = seats_from_col_areas(payload, source="payload_tree")
    return seats, meta


def available_seats(seats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [s for s in seats if s.get("available") is True]
