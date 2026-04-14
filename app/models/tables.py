"""SQLModel tables: conversations, messages, idempotent webhook handling."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from sqlalchemy import JSON, BigInteger, Column
from sqlmodel import Field, SQLModel


class ConversationStatus(str, Enum):
    OPEN = "open"
    CLOSED = "closed"


class Conversation(SQLModel, table=True):
    __tablename__ = "conversation"

    id: int | None = Field(default=None, primary_key=True)
    chat_id: int = Field(sa_column=Column(BigInteger(), nullable=False, index=True))
    status: str = Field(default=ConversationStatus.OPEN.value, index=True)
    opened_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )
    closed_at: datetime | None = None


class Message(SQLModel, table=True):
    __tablename__ = "message"

    id: int | None = Field(default=None, primary_key=True)
    conversation_id: int = Field(foreign_key="conversation.id", index=True)
    telegram_message_id: int | None = None
    sender_user_id: int | None = Field(
        default=None,
        sa_column=Column(BigInteger(), nullable=True),
    )
    sender_name: str | None = None
    text: str | None = None
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )
    raw_json: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))


class ProcessedWebhookUpdate(SQLModel, table=True):
    """Telegram `update_id` is unique per bot; store to make webhook handling idempotent."""

    __tablename__ = "processed_webhook_update"

    update_id: int = Field(sa_column=Column(BigInteger(), primary_key=True))
    processed_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )
