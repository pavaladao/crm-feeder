"""DB operations for webhook and session listing."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlmodel import Session, col, select

from app.models import Conversation, ConversationStatus, Message, ProcessedWebhookUpdate

log = logging.getLogger(__name__)


def is_update_processed(session: Session, update_id: int) -> bool:
    row = session.get(ProcessedWebhookUpdate, update_id)
    return row is not None


def mark_update_processed(session: Session, update_id: int) -> None:
    session.merge(
        ProcessedWebhookUpdate(
            update_id=update_id,
            processed_at=datetime.now(timezone.utc),
        ),
    )


def get_or_create_open_conversation(session: Session, chat_id: int) -> Conversation:
    stmt = select(Conversation).where(
        col(Conversation.chat_id) == chat_id,
        col(Conversation.status) == ConversationStatus.OPEN.value,
    )
    existing = session.exec(stmt).first()
    if existing:
        return existing
    conv = Conversation(
        chat_id=chat_id,
        status=ConversationStatus.OPEN.value,
        opened_at=datetime.now(timezone.utc),
    )
    session.add(conv)
    session.flush()
    log.info("[SESSION] New conversation started — chat %s (id=%s)", chat_id, conv.id)
    return conv


def append_message(
    session: Session,
    conversation: Conversation,
    *,
    telegram_message_id: int | None,
    sender_user_id: int | None,
    sender_name: str | None,
    text: str | None,
    raw_json: dict | None,
) -> Message:
    msg = Message(
        conversation_id=conversation.id,
        telegram_message_id=telegram_message_id,
        sender_user_id=sender_user_id,
        sender_name=sender_name,
        text=text,
        created_at=datetime.now(timezone.utc),
        raw_json=raw_json,
    )
    session.add(msg)
    session.flush()
    return msg


def close_conversation(session: Session, chat_id: int) -> list[Message]:
    stmt = select(Conversation).where(
        col(Conversation.chat_id) == chat_id,
        col(Conversation.status) == ConversationStatus.OPEN.value,
    )
    conv = session.exec(stmt).first()
    if not conv:
        log.info("[SESSION] close requested — no open conversation for chat %s", chat_id)
        return []
    conv.status = ConversationStatus.CLOSED.value
    conv.closed_at = datetime.now(timezone.utc)
    session.add(conv)
    session.flush()
    mstmt = (
        select(Message)
        .where(col(Message.conversation_id) == conv.id)
        .order_by(col(Message.created_at), col(Message.id))
    )
    messages = list(session.exec(mstmt).all())
    log.info("[SESSION] Session closed — chat %s, %s message(s)", chat_id, len(messages))
    for m in messages:
        ts = m.created_at.strftime("%Y-%m-%d %H:%M:%S")
        name = m.sender_name or "?"
        log.info("  %s | %s: %s", ts, name, m.text)
    log.info("[SESSION] → post-close work queued for async processing (LLM in Phase C)")
    return messages


def count_open_conversations(session: Session) -> int:
    stmt = select(Conversation).where(
        col(Conversation.status) == ConversationStatus.OPEN.value,
    )
    return len(session.exec(stmt).all())


def open_conversations_with_history(session: Session) -> dict[str, dict]:
    stmt = (
        select(Conversation)
        .where(col(Conversation.status) == ConversationStatus.OPEN.value)
        .order_by(col(Conversation.chat_id))
    )
    convs = session.exec(stmt).all()
    out: dict[str, dict] = {}
    for conv in convs:
        mstmt = (
            select(Message)
            .where(col(Message.conversation_id) == conv.id)
            .order_by(col(Message.created_at), col(Message.id))
        )
        messages = list(session.exec(mstmt).all())
        history = [
            {
                "ts": m.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "user_id": m.sender_user_id,
                "name": m.sender_name or "?",
                "text": m.text,
            }
            for m in messages
        ]
        out[str(conv.chat_id)] = {
            "message_count": len(history),
            "history": history,
        }
    return out
