"""Pipeline dataclasses (UPDATE §4) and SQLModel persistence tables."""

from app.models.insights import InsightResult, ValidationResult
from app.models.learning import LearningSignal, SignalType
from app.models.messages import CleanMessage, NormalizedMessage
from app.models.participants import Participant, Role
from app.models.profiles import CustomerProfile
from app.models.tables import (
    Conversation,
    ConversationStatus,
    Message,
    ProcessedWebhookUpdate,
)

__all__ = [
    "CleanMessage",
    "Conversation",
    "ConversationStatus",
    "CustomerProfile",
    "InsightResult",
    "LearningSignal",
    "Message",
    "NormalizedMessage",
    "Participant",
    "ProcessedWebhookUpdate",
    "Role",
    "SignalType",
    "ValidationResult",
]
