"""TelegramAdapter: raw update JSON → NormalizedMessage (UPDATE §5)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.adapters.telegram import TelegramAdapter


def _text_update(
    *,
    update_id: int = 1,
    message_id: int = 10,
    chat_id: int = -100123,
    user_id: int = 42,
    text: str = "Olá",
    reply_to_message_id: int | None = None,
    forward_from: dict | None = None,
) -> dict:
    msg: dict = {
        "message_id": message_id,
        "from": {
            "id": user_id,
            "first_name": "Alice",
            "username": "alice_br",
            "is_bot": False,
        },
        "chat": {
            "id": chat_id,
            "type": "group",
            "title": "Comercial",
        },
        "date": 1710000000,
        "text": text,
    }
    if reply_to_message_id is not None:
        msg["reply_to_message"] = {"message_id": reply_to_message_id}
    if forward_from is not None:
        msg["forward_from"] = forward_from
    return {"update_id": update_id, "message": msg}


def test_normalize_text_message_ids_and_platform() -> None:
    adapter = TelegramAdapter()
    raw = _text_update(message_id=55, chat_id=-99, user_id=7, text="ping")
    out = adapter.normalize(raw)
    assert len(out) == 1
    nm = out[0]
    assert nm.message_id == "tg_55"
    assert nm.conversation_id == "tg_-99"
    assert nm.platform == "telegram"
    assert nm.sender_id == "7"
    assert nm.sender_name == "Alice"
    assert nm.text == "ping"
    assert nm.media_type is None
    assert nm.media_url is None
    assert nm.timestamp == datetime.fromtimestamp(1710000000, tz=timezone.utc)
    assert nm.reply_to_id is None
    assert nm.is_forwarded is False
    assert nm.raw_payload.get("chat", {}).get("id") == -99


def test_normalize_reply_to_prefix() -> None:
    adapter = TelegramAdapter()
    raw = _text_update(reply_to_message_id=100)
    nm = adapter.normalize(raw)[0]
    assert nm.reply_to_id == "tg_100"


def test_normalize_forwarded_flag() -> None:
    adapter = TelegramAdapter()
    raw = _text_update(forward_from={"id": 1, "first_name": "Bob", "is_bot": False})
    nm = adapter.normalize(raw)[0]
    assert nm.is_forwarded is True


def test_normalize_sticker_returns_empty() -> None:
    adapter = TelegramAdapter()
    raw = {
        "update_id": 1,
        "message": {
            "message_id": 1,
            "from": {"id": 1, "first_name": "U", "is_bot": False},
            "chat": {"id": -1, "type": "group"},
            "date": 1710000000,
            "sticker": {"file_id": "st", "width": 1, "height": 1},
        },
    }
    assert adapter.normalize(raw) == []


def test_normalize_photo_without_caption_dropped() -> None:
    adapter = TelegramAdapter()
    raw = {
        "update_id": 1,
        "message": {
            "message_id": 1,
            "from": {"id": 1, "first_name": "U", "is_bot": False},
            "chat": {"id": -1, "type": "group"},
            "date": 1710000000,
            "photo": [{"file_id": "a", "width": 1, "height": 1}],
        },
    }
    assert adapter.normalize(raw) == []


def test_normalize_photo_with_caption() -> None:
    adapter = TelegramAdapter()
    raw = {
        "update_id": 1,
        "message": {
            "message_id": 2,
            "from": {"id": 1, "first_name": "U", "is_bot": False},
            "chat": {"id": -5, "type": "group"},
            "date": 1710000000,
            "caption": "Preço do plano",
            "photo": [{"file_id": "x", "width": 2, "height": 2}],
        },
    }
    nm = adapter.normalize(raw)[0]
    assert nm.text == "Preço do plano"
    assert nm.media_type == "image"


def test_normalize_voice_has_audio_media_type() -> None:
    adapter = TelegramAdapter()
    raw = {
        "update_id": 1,
        "message": {
            "message_id": 3,
            "from": {"id": 1, "first_name": "U", "is_bot": False},
            "chat": {"id": -1, "type": "group"},
            "date": 1710000000,
            "voice": {"file_id": "voice1", "duration": 5},
        },
    }
    nm = adapter.normalize(raw)[0]
    assert nm.text is None
    assert nm.media_type == "audio"
    assert nm.media_url == "voice1"


def test_normalize_no_message_key_returns_empty() -> None:
    adapter = TelegramAdapter()
    assert adapter.normalize({"update_id": 1}) == []


def test_validate_webhook_signature_optional_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = TelegramAdapter()
    monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)
    assert adapter.validate_webhook_signature({}, b"{}") is True


def test_validate_webhook_signature_requires_header(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = TelegramAdapter()
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "s3cret")
    assert adapter.validate_webhook_signature({}, b"{}") is False
    good = {"X-Telegram-Bot-Api-Secret-Token": "s3cret"}
    assert adapter.validate_webhook_signature(good, b"{}") is True
