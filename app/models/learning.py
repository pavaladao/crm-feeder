"""Learning loop signals for review and glossary/RAG updates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


class SignalType(str, Enum):
    RAG_MISS = "rag_miss"
    LOW_INTENT_CONFIDENCE = "low_intent_confidence"
    PRICE_NOT_EXTRACTED = "price_not_extracted"
    UNKNOWN_VOCABULARY = "unknown_vocabulary"
    VALIDATION_ERROR = "validation_error"
    HUMAN_CORRECTION = "human_correction"


@dataclass
class LearningSignal:
    id: Optional[str]
    client_id: str
    conversation_id: str
    timestamp: datetime
    signal_type: SignalType
    raw_text: str
    context: str
    system_output: str
    confidence: float
    reviewed: bool = False
    human_correction: Optional[str] = None
    correct_interpretation: Optional[str] = None
    add_to_glossary: bool = False
    add_to_rag: bool = False
