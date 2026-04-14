"""Telegram Bot API webhook → NormalizedMessage (UPDATE §5)."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from app.adapters.base import PlatformAdapter
from app.models.messages import NormalizedMessage

# Header Telegram sends when a secret token is set on setWebhook
_TELEGRAM_SECRET_HEADER = "X-Telegram-Bot-Api-Secret-Token"


class TgUser(BaseModel):
    id: int
    first_name: str = ""
    username: str | None = None
    is_bot: bool = False


class TgChat(BaseModel):
    id: int
    type: str
    title: str | None = None


class TgReplyTo(BaseModel):
    message_id: int


class TgMessage(BaseModel):
    message_id: int
    sender: TgUser | None = Field(None, alias="from")
    chat: TgChat
    date: int
    text: str | None = None
    caption: str | None = None
    voice: dict[str, Any] | None = None
    audio: dict[str, Any] | None = None
    video: dict[str, Any] | None = None
    document: dict[str, Any] | None = None
    sticker: dict[str, Any] | None = None
    photo: list[dict[str, Any]] | None = None
    reply_to_message: TgReplyTo | None = None
    forward_from: TgUser | None = None

    model_config = {"populate_by_name": True}


class TgUpdate(BaseModel):
    update_id: int
    message: TgMessage | None = None


def _tg_message_id(n: int) -> str:
    return f"tg_{n}"


def _tg_conversation_id(chat_id: int) -> str:
    return f"tg_{chat_id}"


def _body_text(m: TgMessage) -> str | None:
    if m.text is not None:
        return m.text
    if m.caption is not None:
        return m.caption
    return None


def _media_type_and_url(m: TgMessage) -> tuple[str | None, str | None]:
    """Return (media_type, media_url_or_file_id) for non-text-primary messages."""
    if m.sticker is not None:
        return "sticker", None
    if m.voice is not None:
        fid = m.voice.get("file_id")
        return "audio", str(fid) if fid is not None else None
    if m.audio is not None:
        fid = m.audio.get("file_id")
        return "audio", str(fid) if fid is not None else None
    if m.video is not None:
        fid = m.video.get("file_id")
        return "video", str(fid) if fid is not None else None
    if m.document is not None:
        fid = m.document.get("file_id")
        return "document", str(fid) if fid is not None else None
    if m.photo:
        # Largest last in Telegram API
        last = m.photo[-1]
        fid = last.get("file_id")
        return "image", str(fid) if fid is not None else None
    return None, None


def _should_emit_normalized(m: TgMessage) -> bool:
    if m.sticker is not None:
        return False
    if m.photo is not None and m.caption is None and m.text is None:
        return False
    if m.video is not None and m.caption is None and m.text is None:
        return False
    if _body_text(m) is None and not any(
        (m.voice, m.audio, m.video, m.document, m.photo),
    ):
        return False
    return True


def _reply_to_id(m: TgMessage) -> str | None:
    if m.reply_to_message is None:
        return None
    return _tg_message_id(m.reply_to_message.message_id)


def _is_forwarded(m: TgMessage) -> bool:
    return m.forward_from is not None


class TelegramAdapter(PlatformAdapter):
    """Maps Telegram `Update` JSON to `NormalizedMessage` rows (UPDATE §5)."""

    def normalize(self, raw_payload: dict) -> list[NormalizedMessage]:
        update = TgUpdate.model_validate(raw_payload)
        msg = update.message
        if msg is None:
            return []

        if not _should_emit_normalized(msg):
            return []

        body = _body_text(msg)
        media_type, media_url = _media_type_and_url(msg)
        # Plain text-only message: no media_type
        if body is not None and media_type is None and not any(
            (
                msg.voice,
                msg.audio,
                msg.video,
                msg.document,
                msg.photo,
            ),
        ):
            media_type = None
            media_url = None

        sender = msg.sender
        sender_id = str(sender.id) if sender is not None else "0"
        sender_name = sender.first_name if sender is not None else None

        ts = datetime.fromtimestamp(msg.date, tz=timezone.utc)
        raw_message = msg.model_dump(by_alias=True, mode="json")

        nm = NormalizedMessage(
            message_id=_tg_message_id(msg.message_id),
            conversation_id=_tg_conversation_id(msg.chat.id),
            platform="telegram",
            sender_id=sender_id,
            sender_name=sender_name,
            text=body,
            media_type=media_type,
            media_url=media_url,
            timestamp=ts,
            reply_to_id=_reply_to_id(msg),
            is_forwarded=_is_forwarded(msg),
            raw_payload=raw_message,
            crm_context=None,
        )
        return [nm]

    def validate_webhook_signature(self, headers: dict[str, str], body: bytes) -> bool:
        secret = os.getenv("TELEGRAM_WEBHOOK_SECRET", "").strip()
        if not secret:
            return True
        got = headers.get(_TELEGRAM_SECRET_HEADER) or headers.get(
            _TELEGRAM_SECRET_HEADER.lower(),
        )
        return got == secret
