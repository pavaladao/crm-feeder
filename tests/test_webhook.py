"""Webhook and persistence API tests."""

from __future__ import annotations

from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import TEST_TOKEN

client = TestClient(app)


def _sample_update(
    update_id: int = 1,
    *,
    text: str = "hello",
    chat_id: int = -100123,
    user_id: int = 42,
) -> dict:
    return {
        "update_id": update_id,
        "message": {
            "message_id": 1,
            "from": {
                "id": user_id,
                "first_name": "Alice",
                "is_bot": False,
            },
            "chat": {
                "id": chat_id,
                "type": "group",
                "title": "Test",
            },
            "date": 1710000000,
            "text": text,
        },
    }


def test_webhook_rejects_invalid_token():
    r = client.post(
        "/webhook/wrong",
        json=_sample_update(),
    )
    assert r.status_code == 403


def test_webhook_persists_message_and_lists_session():
    chat_id = -9001
    r = client.post(
        f"/webhook/{TEST_TOKEN}",
        json=_sample_update(update_id=101, chat_id=chat_id, text="hello db"),
    )
    assert r.status_code == 200
    assert r.json() == {"ok": True}

    s = client.get("/sessions")
    assert s.status_code == 200
    data = s.json()
    assert str(chat_id) in data
    assert data[str(chat_id)]["message_count"] == 1
    assert data[str(chat_id)]["history"][0]["text"] == "hello db"


def test_webhook_idempotent_same_update_id():
    chat_id = -9002
    body = _sample_update(update_id=202, chat_id=chat_id, text="once")
    assert client.post(f"/webhook/{TEST_TOKEN}", json=body).status_code == 200
    assert client.post(f"/webhook/{TEST_TOKEN}", json=body).status_code == 200

    s = client.get("/sessions")
    data = s.json()
    assert data[str(chat_id)]["message_count"] == 1


@patch("app.main.enqueue_conversation_closed")
def test_close_marks_conversation_closed_and_clears_active_sessions(mock_enqueue):
    chat_id = -9003
    client.post(
        f"/webhook/{TEST_TOKEN}",
        json=_sample_update(update_id=301, chat_id=chat_id, text="line"),
    )
    h = client.get("/health").json()
    assert h["active_sessions"] >= 1

    client.post(
        f"/webhook/{TEST_TOKEN}",
        json=_sample_update(update_id=302, chat_id=chat_id, text="/close"),
    )

    h2 = client.get("/health").json()
    assert h2["active_sessions"] == 0

    sessions = client.get("/sessions").json()
    assert str(chat_id) not in sessions

    mock_enqueue.assert_called_once()
    cid = mock_enqueue.call_args[0][0]
    assert isinstance(cid, int) and cid > 0


def test_close_enqueues_job_when_redis_configured():
    """With REDIS_URL set, enqueue runs (integration-style: real Redis optional)."""
    from app import queue_client

    with patch.object(queue_client, "Redis") as mock_redis_cls, patch.object(
        queue_client,
        "Queue",
    ) as mock_queue_cls:
        mock_queue = mock_queue_cls.return_value
        mock_job = mock_queue.enqueue.return_value
        mock_job.id = "job-test-1"

        import os

        prev = os.environ.get("REDIS_URL")
        os.environ["REDIS_URL"] = "redis://localhost:6379/0"
        try:
            queue_client.enqueue_conversation_closed(42)
        finally:
            if prev is None:
                os.environ.pop("REDIS_URL", None)
            else:
                os.environ["REDIS_URL"] = prev

        mock_queue.enqueue.assert_called_once()
        args, kwargs = mock_queue.enqueue.call_args
        assert args[0] == "app.worker_tasks.process_closed_conversation"
        assert args[1] == 42
        assert kwargs.get("retry") is not None


def test_enqueue_does_not_raise_when_redis_unavailable():
    """Closing a conversation must not fail the webhook if Redis is down."""
    from app import queue_client

    with patch.object(queue_client, "Redis", side_effect=ConnectionError("refused")):
        import os

        prev = os.environ.get("REDIS_URL")
        os.environ["REDIS_URL"] = "redis://localhost:6379/0"
        try:
            queue_client.enqueue_conversation_closed(99)
        finally:
            if prev is None:
                os.environ.pop("REDIS_URL", None)
            else:
                os.environ["REDIS_URL"] = prev
