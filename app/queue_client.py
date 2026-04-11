"""Enqueue background jobs (RQ + Redis). Optional when REDIS_URL is unset."""

from __future__ import annotations

import logging
import os

from redis import Redis
from rq import Queue, Retry

log = logging.getLogger(__name__)

QUEUE_NAME = "conversations"


def enqueue_conversation_closed(conversation_id: int) -> None:
    """Queue post-close processing. No-op if REDIS_URL is empty (e.g. tests, no Redis)."""
    url = os.getenv("REDIS_URL", "").strip()
    if not url:
        log.debug(
            "REDIS_URL unset; skip enqueue for conversation_id=%s",
            conversation_id,
        )
        return
    try:
        conn = Redis.from_url(url)
        q = Queue(QUEUE_NAME, connection=conn)
        job = q.enqueue(
            "app.worker_tasks.process_closed_conversation",
            conversation_id,
            job_timeout=600,
            retry=Retry(max=3, interval=[10, 30, 60]),
        )
        log.info(
            "[QUEUE] enqueued job_id=%s conversation_id=%s",
            job.id,
            conversation_id,
        )
    except Exception:
        log.exception(
            "[QUEUE] failed to enqueue conversation_id=%s (webhook still ok)",
            conversation_id,
        )
