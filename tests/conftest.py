"""Pytest: test DB (SQLite) and FastAPI dependency overrides."""

from __future__ import annotations

import os

# Required before app.db loads — real engine is never used (session overridden).
os.environ["BOT_TOKEN"] = "test-token-for-pytest"
os.environ["POSTGRES_USER"] = "pytest"
os.environ["POSTGRES_PASSWORD"] = "pytest"
os.environ["POSTGRES_DB"] = "pytest"
os.environ["POSTGRES_HOST"] = "127.0.0.1"
os.environ["POSTGRES_PORT"] = "5432"
# Webhook tests do not send X-Telegram-Bot-Api-Secret-Token; adapter allows when unset.
os.environ.pop("TELEGRAM_WEBHOOK_SECRET", None)

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.db import get_session
from app.main import app

TEST_TOKEN = os.environ["BOT_TOKEN"]


@pytest.fixture(autouse=True)
def _test_db_and_overrides() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    def _get_session():
        session = Session(engine)
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_session] = _get_session
    yield
    app.dependency_overrides.pop(get_session, None)
    SQLModel.metadata.drop_all(engine)
