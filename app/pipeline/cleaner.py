"""Stage 2: rules-only cleaning and PII masking (UPDATE §6)."""

from __future__ import annotations

import re
from typing import Optional

from app.models.messages import CleanMessage, NormalizedMessage

# PT-BR Telegram system messages — discard entire row
SYSTEM_PATTERNS: list[str] = [
    r"^.+ entrou no grupo$",
    r"^.+ saiu do grupo$",
    r"^.+ foi adicionado(a)? por .+$",
    r"^.+ foi removido(a)? por .+$",
    r"^Mensagem fixada$",
    r"^.+ mudou o nome do grupo",
    r"^.+ mudou a foto do grupo",
    r"^.+ mudou o ícone do grupo",
    r"^Você criou o grupo",
    r"^\+\d+ entrou usando o link",
]

# Standalone fillers / greetings — discard
FILLER_PATTERNS: list[str] = [
    r"^(ok|oks|okay|certo|entendido|combinado|perfeito)\.?$",
    r"^(oi|olá|ola|ei|hey|e aí|eai|oie)!?$",
    r"^(bom dia|boa tarde|boa noite)!?$",
    r"^(obrigad[oa]|obg|vlw|valeu|tmj)!?$",
    r"^[👍✅👌🙏😊]+$",
    r"^\.$",
]

_CPF_RE = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")
_CNPJ_RE = re.compile(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}")
_EMAIL_RE = re.compile(
    r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+"
)
_URL_RE = re.compile(r"https?://\S+")
# Brazilian phones: optional +55, area, mobile/landline with separators (10–11 digits local)
_PHONE_RE = re.compile(
    r"(?:\+55\s*)?"
    r"(?:\(?0?(?:[1-9]\d)\)?\s*)?"
    r"(?:9\d{4}[-.\s]?\d{4}|[1-9]\d{3}[-.\s]?\d{4})"
    r"(?!\d)"
)

_SYSTEM_COMPILED = [re.compile(p) for p in SYSTEM_PATTERNS]
_FILLER_COMPILED = [re.compile(p, re.IGNORECASE) for p in FILLER_PATTERNS]
_URL_ONLY_RE = re.compile(r"^(\[LINK\](\s+\[LINK\])*)$")

_ZWSP = "\u200b"
_QUOTE_MAP = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u00b4": "'",
        "`": "'",
    }
)


def _is_system_message(text: str) -> bool:
    for rx in _SYSTEM_COMPILED:
        if rx.match(text):
            return True
    return False


def _is_filler(text: str) -> bool:
    for rx in _FILLER_COMPILED:
        if rx.match(text):
            return True
    return False


def _mask_pii(text: str) -> tuple[str, bool]:
    """Apply PII substitutions; returns (new_text, any_replacement)."""
    out = text
    changed = False

    def sub(pat: re.Pattern[str], repl: str, s: str) -> tuple[str, bool]:
        nonlocal changed
        n, k = pat.subn(repl, s)
        if k:
            changed = True
        return n

    out = sub(_CPF_RE, "[CPF]", out)
    out = sub(_CNPJ_RE, "[CNPJ]", out)
    out = sub(_EMAIL_RE, "[EMAIL]", out)
    out = sub(_URL_RE, "[LINK]", out)
    out = sub(_PHONE_RE, "[FONE]", out)
    return out, changed


def _normalize_unicode_and_whitespace(text: str) -> str:
    s = text.translate(_QUOTE_MAP)
    s = s.replace(_ZWSP, "")
    s = s.strip()
    s = re.sub(r"[\r\n\t]+", " ", s)
    s = re.sub(r" +", " ", s)
    return s.strip()


def _add_flag(flags: list[str], name: str) -> None:
    if name not in flags:
        flags.append(name)


def _clean_one(nm: NormalizedMessage) -> Optional[CleanMessage]:
    # Discard: no text and visual-only media
    if nm.text is None:
        if nm.media_type in ("sticker", "photo", "video"):
            return None
        return None

    raw = nm.text
    stripped = raw.strip()
    if not stripped:
        return None

    if _is_system_message(stripped):
        return None
    if _is_filler(stripped):
        return None

    flags: list[str] = []
    if nm.is_forwarded:
        _add_flag(flags, "forwarded")

    text, pii = _mask_pii(stripped)
    if pii:
        _add_flag(flags, "pii_masked")

    text = _normalize_unicode_and_whitespace(text)
    if len(text) < 3:
        return None

    if _URL_ONLY_RE.fullmatch(text):
        _add_flag(flags, "url_only")

    return CleanMessage(
        message_id=nm.message_id,
        conversation_id=nm.conversation_id,
        platform=nm.platform,
        sender_id=nm.sender_id,
        text=text,
        timestamp=nm.timestamp,
        reply_to_id=nm.reply_to_id,
        is_forwarded=nm.is_forwarded,
        cleaning_flags=flags,
    )


def clean(messages: list[NormalizedMessage]) -> list[CleanMessage]:
    """Rules-only clean: drop noise/system/filler, mask PII, normalize text."""
    out: list[CleanMessage] = []
    for nm in messages:
        cm = _clean_one(nm)
        if cm is not None:
            out.append(cm)
    return out
