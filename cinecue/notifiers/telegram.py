from __future__ import annotations

import json
import os
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any


class TelegramConfigError(ValueError):
    pass


class TelegramSendError(RuntimeError):
    pass


@dataclass(frozen=True)
class TelegramSettings:
    bot_token: str
    chat_id: str


def load_telegram_settings(config: dict) -> TelegramSettings | None:
    notifications = config.get("notifications") or {}
    tg = notifications.get("telegram") or {}
    if not tg.get("enabled", False):
        return None

    token = os.environ.get("TELEGRAM_BOT_TOKEN") or tg.get("bot_token")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID") or tg.get("chat_id")
    if not token or not chat_id:
        raise TelegramConfigError(
            "Telegram enabled but TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID "
            "(or notifications.telegram.bot_token / chat_id) are missing"
        )
    return TelegramSettings(bot_token=str(token), chat_id=str(chat_id))


def _telegram_post(
    url: str,
    *,
    body: bytes,
    content_type: str,
    timeout: float = 90.0,
    attempts: int = 4,
) -> dict[str, Any]:
    last: Exception | None = None
    for attempt in range(attempts):
        request = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={
                "Content-Type": content_type,
                "Connection": "close",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if not payload.get("ok"):
                raise TelegramSendError(f"Telegram API error: {payload}")
            return payload
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise TelegramSendError(f"Telegram HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last = exc
            if attempt < attempts - 1:
                time.sleep(1.25 * (attempt + 1))
                continue
            raise TelegramSendError(f"Telegram request failed: {exc}") from exc
    raise TelegramSendError(f"Telegram request failed: {last}")


def send_telegram_message(
    settings: TelegramSettings, text: str, *, parse_mode: str | None = None
) -> None:
    url = f"https://api.telegram.org/bot{settings.bot_token}/sendMessage"
    fields: dict[str, str] = {
        "chat_id": settings.chat_id,
        "text": text,
        "disable_web_page_preview": "false",
    }
    if parse_mode:
        fields["parse_mode"] = parse_mode
    body = urllib.parse.urlencode(fields).encode("utf-8")
    _telegram_post(
        url,
        body=body,
        content_type="application/x-www-form-urlencoded",
        timeout=45.0,
    )


def send_telegram_photo(
    settings: TelegramSettings,
    photo: bytes,
    *,
    caption: str | None = None,
    parse_mode: str | None = None,
    filename: str = "seat-map.png",
) -> None:
    url = f"https://api.telegram.org/bot{settings.bot_token}/sendPhoto"
    boundary = uuid.uuid4().hex
    parts: list[bytes] = []

    def add_field(name: str, value: str) -> None:
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'.encode()
            + value.encode("utf-8")
            + b"\r\n"
        )

    add_field("chat_id", settings.chat_id)
    if caption:
        add_field("caption", caption[:1024])
    if parse_mode:
        add_field("parse_mode", parse_mode)

    parts.append(
        (
            f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; '
            f'filename="{filename}"\r\nContent-Type: image/png\r\n\r\n'
        ).encode()
        + photo
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    body = b"".join(parts)

    _telegram_post(
        url,
        body=body,
        content_type=f"multipart/form-data; boundary={boundary}",
        timeout=120.0,
        attempts=4,
    )
