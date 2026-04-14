"""Pipeline message types: normalized platform rows and cleaned text."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class NormalizedMessage:
    message_id: str  # prefixed: "tg_123", "wa_456", "hs_789"
    conversation_id: str  # prefixed: "tg_group_999", "wa_5511999991234"
    platform: str  # "telegram" | "whatsapp" | "hubspot" | "email"
    sender_id: str
    sender_name: Optional[str]
    text: Optional[str]  # None if media with no transcription yet
    media_type: Optional[str]  # "audio" | "image" | "document" | "sticker" | None
    media_url: Optional[str]
    timestamp: datetime
    reply_to_id: Optional[str]
    is_forwarded: bool = False
    raw_payload: dict[str, Any] = field(default_factory=dict)
    # CRM context pre-attached by HubSpot adapter (skip enrichment if present)
    crm_context: Optional[dict[str, Any]] = None


@dataclass
class CleanMessage:
    message_id: str
    conversation_id: str
    platform: str
    sender_id: str
    text: str  # always has text after cleaning (or message was dropped)
    timestamp: datetime
    reply_to_id: Optional[str]
    is_forwarded: bool
    cleaning_flags: list[str]  # audit: ["pii_masked", "filler", "url_replaced"]
