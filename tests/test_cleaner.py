"""Unit tests for Stage 2 cleaner (UPDATE §6)."""

from __future__ import annotations

from datetime import datetime, timezone

from app.models import NormalizedMessage
from app.pipeline.cleaner import clean


def _ts() -> datetime:
    return datetime(2026, 4, 14, 12, 0, 0, tzinfo=timezone.utc)


def _nm(
    *,
    text: str | None,
    message_id: str = "tg_1",
    media_type: str | None = None,
    is_forwarded: bool = False,
) -> NormalizedMessage:
    return NormalizedMessage(
        message_id=message_id,
        conversation_id="tg_group_1",
        platform="telegram",
        sender_id="u1",
        sender_name=None,
        text=text,
        media_type=media_type,
        media_url=None,
        timestamp=_ts(),
        reply_to_id=None,
        is_forwarded=is_forwarded,
    )


def test_clean_empty_input() -> None:
    assert clean([]) == []


def test_cleaner_masks_phone_number() -> None:
    msg = _nm(text="meu fone é 11 99999-1234")
    result = clean([msg])
    assert len(result) == 1
    assert result[0].text == "meu fone é [FONE]"
    assert "pii_masked" in result[0].cleaning_flags


def test_cleaner_masks_phone_plus55() -> None:
    msg = _nm(text="ligue +55 11 99999-1234")
    result = clean([msg])
    assert result[0].text == "ligue [FONE]"
    assert "pii_masked" in result[0].cleaning_flags


def test_cleaner_masks_url_email_cpf_cnpj() -> None:
    m1 = _nm(text="veja https://exemplo.com.br/path", message_id="tg_a")
    r1 = clean([m1])
    assert r1[0].text == "veja [LINK]"
    assert "pii_masked" in r1[0].cleaning_flags
    assert "url_only" not in r1[0].cleaning_flags

    m2 = _nm(text="mail: contato@empresa.com.br ok", message_id="tg_b")
    r2 = clean([m2])
    assert "[EMAIL]" in r2[0].text
    assert "pii_masked" in r2[0].cleaning_flags

    m3 = _nm(text="CPF 123.456.789-00", message_id="tg_c")
    r3 = clean([m3])
    assert "[CPF]" in r3[0].text

    m4 = _nm(text="CNPJ 12.345.678/0001-90", message_id="tg_d")
    r4 = clean([m4])
    assert "[CNPJ]" in r4[0].text


def test_discard_system_message_mensagem_fixada() -> None:
    msg = _nm(text="Mensagem fixada")
    assert clean([msg]) == []


def test_discard_filler_ok_oi() -> None:
    assert clean([_nm(text="ok")]) == []
    assert clean([_nm(text="Oi")]) == []


def test_discard_short_after_normalize() -> None:
    msg = _nm(text="ab")
    assert clean([msg]) == []


def test_discard_media_none_sticker() -> None:
    msg = _nm(text=None, media_type="sticker")
    assert clean([msg]) == []


def test_forwarded_flag() -> None:
    msg = _nm(text="Preciso de orçamento", is_forwarded=True)
    result = clean([msg])
    assert len(result) == 1
    assert result[0].is_forwarded is True
    assert "forwarded" in result[0].cleaning_flags


def test_url_only_single_link() -> None:
    msg = _nm(text="https://foo.bar/baz")
    result = clean([msg])
    assert len(result) == 1
    assert result[0].text == "[LINK]"
    assert "url_only" in result[0].cleaning_flags
    assert "pii_masked" in result[0].cleaning_flags


def test_url_only_multiple_links() -> None:
    msg = _nm(text="https://a.com https://b.com")
    result = clean([msg])
    assert result[0].text == "[LINK] [LINK]"
    assert "url_only" in result[0].cleaning_flags


def test_all_fillers_dropped() -> None:
    msgs = [
        _nm(text="ok", message_id="tg_1"),
        _nm(text="obrigado!", message_id="tg_2"),
        _nm(text="👍", message_id="tg_3"),
    ]
    assert clean(msgs) == []


def test_single_retained_message_order() -> None:
    m1 = _nm(text="oi", message_id="tg_drop")
    m2 = _nm(text="Quanto custa o plano?", message_id="tg_keep")
    out = clean([m1, m2])
    assert len(out) == 1
    assert out[0].message_id == "tg_keep"
    assert "plano" in out[0].text.lower()
