from __future__ import annotations

import json
import logging
import os

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from sqlmodel import Session

from app.adapters.telegram import TelegramAdapter
from app.db import get_session
from app.models.messages import NormalizedMessage
from app.persistence import (
    append_message,
    close_conversation,
    count_open_conversations,
    get_or_create_open_conversation,
    is_update_processed,
    mark_update_processed,
    open_conversations_with_history,
)
from app.queue_client import enqueue_conversation_closed

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s")
log = logging.getLogger(__name__)

app = FastAPI(title="CRM Bot - Telegram Webhook")

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "")


def _chat_id_from_normalized(nm: NormalizedMessage) -> int:
    prefix = "tg_"
    if not nm.conversation_id.startswith(prefix):
        raise ValueError("expected Telegram conversation_id prefix tg_")
    return int(nm.conversation_id[len(prefix) :])


def _telegram_message_id_from_normalized(nm: NormalizedMessage) -> int:
    prefix = "tg_"
    if not nm.message_id.startswith(prefix):
        raise ValueError("expected Telegram message_id prefix tg_")
    return int(nm.message_id[len(prefix) :])


def process_message(
    session: Session,
    nm: NormalizedMessage,
) -> None:
    if nm.text is None:
        return

    chat_id = _chat_id_from_normalized(nm)
    sender_raw = nm.raw_payload.get("from") if isinstance(nm.raw_payload, dict) else None
    is_bot = bool(sender_raw and sender_raw.get("is_bot"))
    if is_bot:
        return

    conv = get_or_create_open_conversation(session, chat_id)
    sender_user_id = int(nm.sender_id) if nm.sender_id.isdigit() else None
    telegram_message_id = _telegram_message_id_from_normalized(nm)
    raw_json = {
        "message_id": telegram_message_id,
        "date": int(nm.timestamp.timestamp()),
        "chat": nm.raw_payload.get("chat", {}),
    }
    append_message(
        session,
        conv,
        telegram_message_id=telegram_message_id,
        sender_user_id=sender_user_id,
        sender_name=nm.sender_name,
        text=nm.text,
        raw_json=raw_json,
    )
    log.info("[SESSION] Chat %s → message recorded (conversation id=%s)", chat_id, conv.id)

    if nm.text.strip().lower() in ("/close", "/end", "/stop"):
        messages = close_conversation(session, chat_id)
        if messages:
            enqueue_conversation_closed(messages[0].conversation_id)


# --- Webhook -----------------------------------------------------------------


@app.post("/webhook/{token}")
async def webhook(
    token: str,
    request: Request,
    session: Session = Depends(get_session),
):
    if token != BOT_TOKEN:
        raise HTTPException(status_code=403, detail="Invalid token")

    raw_body = await request.body()
    try:
        body = json.loads(raw_body)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail="Invalid JSON") from e
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="JSON object required")

    update_id = body.get("update_id")
    if update_id is None:
        raise HTTPException(status_code=400, detail="missing update_id")

    adapter = TelegramAdapter()
    headers = {k: v for k, v in request.headers.items()}
    if not adapter.validate_webhook_signature(headers, raw_body):
        raise HTTPException(status_code=403, detail="Invalid webhook signature")

    if is_update_processed(session, update_id):
        return {"ok": True}

    messages = adapter.normalize(body)
    if not messages:
        mark_update_processed(session, update_id)
        return {"ok": True}

    nm = messages[0]
    ts = nm.timestamp.strftime("%Y-%m-%d %H:%M:%S")
    chat_title = None
    ch = nm.raw_payload.get("chat") if isinstance(nm.raw_payload, dict) else None
    if isinstance(ch, dict):
        chat_title = ch.get("title") or ch.get("id")

    log.info("─" * 50)
    log.info("CHAT  : %s", chat_title)
    sender_d = nm.raw_payload.get("from") if isinstance(nm.raw_payload, dict) else None
    username = "-"
    if isinstance(sender_d, dict) and sender_d.get("username"):
        username = str(sender_d["username"])
    log.info(
        "FROM  : %s (@%s)",
        nm.sender_name or "?",
        username,
    )
    log.info("TIME  : %s UTC", ts)
    log.info("TEXT  : %s", nm.text or "[no text]")

    process_message(session, nm)
    mark_update_processed(session, update_id)
    return {"ok": True}


# --- Utilities ---------------------------------------------------------------


@app.get("/health")
def health(session: Session = Depends(get_session)):
    return {
        "status": "ok",
        "active_sessions": count_open_conversations(session),
    }


@app.get("/sessions")
def list_sessions(session: Session = Depends(get_session)):
    return open_conversations_with_history(session)
