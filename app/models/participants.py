"""Participant roles and labeled users."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Role(str, Enum):
    SELLER = "seller"
    CLIENT = "client"
    UNKNOWN = "unknown"


@dataclass
class Participant:
    user_id: str
    username: Optional[str]
    role: Role
    message_count: int
    confidence: float  # 0.0 to 1.0
    identification_method: str  # "known_seller_db" | "linguistic_signals" | "fallback"
