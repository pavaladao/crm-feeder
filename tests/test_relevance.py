"""Unit tests for Stage 3 relevance (UPDATE §7)."""

from __future__ import annotations

from datetime import datetime, timezone

from app.models import CleanMessage
from app.pipeline.relevance import score


def _ts() -> datetime:
    return datetime(2026, 4, 14, 12, 0, 0, tzinfo=timezone.utc)


def _cm(text: str, mid: str = "tg_1") -> CleanMessage:
    return CleanMessage(
        message_id=mid,
        conversation_id="tg_group_1",
        platform="telegram",
        sender_id="u1",
        text=text,
        timestamp=_ts(),
        reply_to_id=None,
        is_forwarded=False,
        cleaning_flags=[],
    )


def test_relevance_empty_cleaned() -> None:
    result = score([], client_id="test")
    assert result["is_relevant"] is False
    assert result["relevance_score"] == 0.0
    assert result["peak_score"] == 0.0
    assert result["high_signal_count"] == 0
    assert result["per_message_scores"] == []


def test_relevance_hard_rule_peak_is_one() -> None:
    """Hard rules return 1.0 for that message (UPDATE §7)."""
    msgs = [_cm("Qual o preço do pacote empresarial?")]
    result = score(msgs, client_id="test")
    assert result["is_relevant"] is True
    assert result["peak_score"] == 1.0
    assert result["per_message_scores"] == [1.0]


def test_relevance_orcamento_hard_rule() -> None:
    msgs = [_cm("Preciso de orçamento para 10 licenças")]
    r = score(msgs, client_id="test")
    assert r["is_relevant"] is True
    assert r["peak_score"] == 1.0


def test_relevance_price_mention_update_example() -> None:
    """UPDATE §18: commercial phrasing should pass the gate."""
    msgs = [_cm("quanto custa o plano pro?")]
    result = score(msgs, client_id="test")
    assert result["is_relevant"] is True


def test_relevance_pure_support_not_relevant() -> None:
    """Technical-support-only chat should fail relevance (cf. irrelevant_support.json)."""
    msgs = [
        _cm("Não consigo fazer login no painel.", mid="1"),
        _cm("Aparece erro 500 quando clico em salvar.", mid="2"),
        _cm("Meu chamado no suporte é o número 88421.", mid="3"),
    ]
    result = score(msgs, client_id="test")
    assert result["is_relevant"] is False
    assert result["relevance_score"] <= 0.45
    assert result["high_signal_count"] < 2


def test_high_signal_count_two_or_more_flags_relevant() -> None:
    """UPDATE §7: high_signal_count >= 2 implies relevant."""
    msgs = [
        _cm("Qual o preço unitário?", mid="a"),
        _cm("Tem desconto para pagamento à vista?", mid="b"),
    ]
    r = score(msgs, client_id="test")
    assert r["high_signal_count"] >= 2
    assert r["is_relevant"] is True


def test_glossary_anchors_encoded_and_matched() -> None:
    """Per-client glossary terms extend anchor set (UPDATE §7)."""
    text = "termo_domain_xyz_unico apenas nesta frase"
    msgs = [_cm(text)]
    r = score(msgs, client_id="client_glossary", glossary_anchors=[text])
    assert r["peak_score"] > 0.9
