"""Unit tests for pipeline dataclasses (UPDATE §4): construction and basic serialization."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone

from app.models import (
    CleanMessage,
    CustomerProfile,
    InsightResult,
    LearningSignal,
    NormalizedMessage,
    Participant,
    Role,
    SignalType,
    ValidationResult,
)


def _sample_insight() -> InsightResult:
    return InsightResult(
        deal_summary="Wants pricing for 10 seats",
        intent_primary="evaluate",
        intent_confidence=0.82,
        intent_signals=["orçamento", "prazo"],
        urgency="medium",
        urgency_reason="Mentioned Q2 budget",
        key_objections=[{"objection": "price", "category": "commercial"}],
        recommended_actions=[{"action": "send_quote", "priority": 1, "owner": "seller"}],
        sentiment_score=0.3,
        sentiment_by_dimension={"price": "concerned"},
        deal_stage="qualification",
        deal_value_estimate=5000.0,
        next_step="Schedule demo",
        follow_up_date="2026-04-20",
        tags=["b2b"],
        risk_flags=[],
        client_id="client_1",
        conversation_id="tg_group_1",
        generated_at="2026-04-14T12:00:00+00:00",
        model_used="claude-3-5-sonnet-20241022",
        prompt_tokens=100,
        completion_tokens=200,
    )


def test_normalized_message_default_factories_are_independent() -> None:
    ts = datetime(2026, 4, 14, 10, 0, 0, tzinfo=timezone.utc)
    a = NormalizedMessage(
        message_id="tg_1",
        conversation_id="tg_group_1",
        platform="telegram",
        sender_id="u1",
        sender_name="Alice",
        text="hello",
        media_type=None,
        media_url=None,
        timestamp=ts,
        reply_to_id=None,
    )
    b = NormalizedMessage(
        message_id="tg_2",
        conversation_id="tg_group_1",
        platform="telegram",
        sender_id="u2",
        sender_name="Bob",
        text="hi",
        media_type=None,
        media_url=None,
        timestamp=ts,
        reply_to_id=None,
    )
    a.raw_payload["x"] = 1
    assert "x" not in b.raw_payload


def test_role_and_signal_type_enum_values() -> None:
    assert Role.SELLER.value == "seller"
    assert Role.CLIENT.value == "client"
    assert SignalType.RAG_MISS.value == "rag_miss"
    assert SignalType.VALIDATION_ERROR.value == "validation_error"


def test_construct_all_dataclasses() -> None:
    ts = datetime(2026, 4, 14, 10, 0, 0, tzinfo=timezone.utc)
    nm = NormalizedMessage(
        message_id="tg_1",
        conversation_id="tg_group_1",
        platform="telegram",
        sender_id="u1",
        sender_name="Alice",
        text="Oi",
        media_type=None,
        media_url=None,
        timestamp=ts,
        reply_to_id=None,
    )
    assert nm.crm_context is None

    cm = CleanMessage(
        message_id="tg_1",
        conversation_id="tg_group_1",
        platform="telegram",
        sender_id="u1",
        text="Oi",
        timestamp=ts,
        reply_to_id=None,
        is_forwarded=False,
        cleaning_flags=["pii_masked"],
    )
    assert cm.cleaning_flags == ["pii_masked"]

    p = Participant(
        user_id="u1",
        username="alice",
        role=Role.CLIENT,
        message_count=3,
        confidence=0.9,
        identification_method="linguistic_signals",
    )
    assert p.role is Role.CLIENT

    profile = CustomerProfile(
        crm_id="hs_123",
        company_name="Acme",
        segment="SMB",
    )
    assert profile.open_opportunities == []

    insight = _sample_insight()
    vr = ValidationResult(
        is_valid=True,
        requires_human_review=False,
        validation_errors=[],
        warnings=[],
        sanitized_insight=insight,
    )
    assert vr.sanitized_insight.deal_summary.startswith("Wants")

    ls = LearningSignal(
        id=None,
        client_id="client_1",
        conversation_id="tg_group_1",
        timestamp=ts,
        signal_type=SignalType.UNKNOWN_VOCABULARY,
        raw_text="foo",
        context="bar",
        system_output="{}",
        confidence=0.4,
    )
    assert ls.reviewed is False
    assert ls.signal_type is SignalType.UNKNOWN_VOCABULARY


def test_validation_result_asdict_nested() -> None:
    insight = _sample_insight()
    vr = ValidationResult(
        is_valid=True,
        requires_human_review=False,
        validation_errors=[],
        warnings=["minor"],
        sanitized_insight=insight,
    )
    d = asdict(vr)
    assert d["is_valid"] is True
    assert d["sanitized_insight"]["client_id"] == "client_1"
    assert d["sanitized_insight"]["urgency"] == "medium"
    # Nested dataclass is plain dicts; enums become values in asdict for standard library
    assert isinstance(d["sanitized_insight"], dict)
