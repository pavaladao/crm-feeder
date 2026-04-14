"""Platform adapter contract (UPDATE §5)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.messages import NormalizedMessage


class PlatformAdapter(ABC):
    @abstractmethod
    def normalize(self, raw_payload: dict) -> list[NormalizedMessage]:
        """Convert raw webhook payload to zero or more normalized rows."""

    @abstractmethod
    def validate_webhook_signature(self, headers: dict[str, str], body: bytes) -> bool:
        """Return True if the request is genuinely from the platform."""

    def requires_audio_transcription(self, msg: NormalizedMessage) -> bool:
        return msg.media_type == "audio" and msg.text is None
