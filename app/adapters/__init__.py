"""Platform adapters (UPDATE §5)."""

from app.adapters.base import PlatformAdapter
from app.adapters.telegram import TelegramAdapter

__all__ = ["PlatformAdapter", "TelegramAdapter"]
