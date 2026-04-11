"""RQ job functions — run in the worker process (not the API)."""

from __future__ import annotations

import logging

from rq import get_current_job

log = logging.getLogger(__name__)

def process_closed_conversation(conversation_id: int) -> None:
    """Post-close hook: summarization / LLM will run here (Phase C)."""
    job = get_current_job()
    job_id = job.id if job else "?"
    log.info(
        "[JOB %s] process_closed_conversation conversation_id=%s",
        job_id,
        conversation_id,
    )
