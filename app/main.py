from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.db import get_session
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


# --- Telegram payload models -------------------------------------------------


class TgUser(BaseModel):
    id: int
    first_name: str
    username: str | None = None
    is_bot: bool = False


class TgChat(BaseModel):
    id: int
    type: str  # "group", "supergroup", "private"
    title: str | None = None


class TgMessage(BaseModel):
    message_id: int
    sender: TgUser | None = Field(None, alias="from")
    chat: TgChat
    date: int
    text: str | None = None

    model_config = {"populate_by_name": True}


class TgUpdate(BaseModel):
    update_id: int
    message: TgMessage | None = None


def process_message(
    session: Session,
    chat_id: int,
    sender: TgUser | None,
    text: str | None,
    ts: str,
    telegram_message_id: int,
    raw_json: dict | None,
) -> None:
    if text is None:
        return

    conv = get_or_create_open_conversation(session, chat_id)
    append_message(
        session,
        conv,
        telegram_message_id=telegram_message_id,
        sender_user_id=sender.id if sender else None,
        sender_name=sender.first_name if sender else None,
        text=text,
        raw_json=raw_json,
    )
    log.info("[SESSION] Chat %s → message recorded (conversation id=%s)", chat_id, conv.id)

    if text.strip().lower() in ("/close", "/end", "/stop"):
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

    body = await request.json()
    update = TgUpdate(**body)

    if is_update_processed(session, update.update_id):
        return {"ok": True}

    if not update.message:
        mark_update_processed(session, update.update_id)
        return {"ok": True}

    msg = update.message
    sender = msg.sender
    ts = datetime.fromtimestamp(msg.date, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    if sender and sender.is_bot:
        mark_update_processed(session, update.update_id)
        return {"ok": True}

    log.info("─" * 50)
    log.info("CHAT  : %s", msg.chat.title or msg.chat.id)
    log.info(
        "FROM  : %s (@%s)",
        sender.first_name if sender else "?",
        sender.username or "-",
    )
    log.info("TIME  : %s UTC", ts)
    log.info("TEXT  : %s", msg.text or "[no text]")

    raw_json = {
        "message_id": msg.message_id,
        "date": msg.date,
        "chat": msg.chat.model_dump(),
    }
    process_message(
        session,
        msg.chat.id,
        sender,
        msg.text,
        ts,
        msg.message_id,
        raw_json,
    )
    mark_update_processed(session, update.update_id)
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
