"""Stage 3: relevance classification — hard rules + sentence embeddings (UPDATE §7)."""

from __future__ import annotations

import logging
import os
import re
from typing import Any, Sequence

import numpy as np
from sentence_transformers import SentenceTransformer

from app.models.messages import CleanMessage

logger = logging.getLogger(__name__)

MODEL_NAME = os.environ.get("EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2")
_CACHE = os.environ.get("EMBEDDING_CACHE_DIR", "").strip() or None

HIGH_SIGNAL_PATTERNS = [
    r"\bpreço\b|\bvalor\b|\bcusto\b|\borçamento\b",
    r"\bcomprar?\b|\badquirir\b|\bfechar\b|\bcontratar\b",
    r"\bproposta\b|\bcontrato\b|\blicença\b|\bassinar\b",
    r"R\$\s*[\d.,]+",
    r"\b\d+\s*(licença|usuário|assento|seat|unidade)",
    r"\bdesconto\b|\bpromoção\b|\boferta\b",
    r"\bpagamento\b|\bfatura\b|\bnota fiscal\b|\bnf\b",
    r"\bdemonstração\b|\bdemo\b|\bteste gratuito\b|\bpoc\b",
]

SALES_ANCHORS = [
    "quero comprar",
    "quanto custa",
    "qual o preço",
    "proposta comercial",
    "fechar negócio",
    "desconto",
    "prazo de entrega",
    "forma de pagamento",
    "nota fiscal",
    "contrato",
    "licença",
    "plano",
    "upgrade",
    "renovação",
    "orçamento",
    "demonstração",
    "teste gratuito",
    "quero contratar",
    "preciso de uma solução",
    "estamos avaliando",
    "qual a diferença",
]

_COMPILED_HIGH = [re.compile(p, re.IGNORECASE) for p in HIGH_SIGNAL_PATTERNS]

_model: SentenceTransformer | None = None
_default_anchor_emb: np.ndarray | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        kwargs: dict[str, Any] = {}
        if _CACHE is not None:
            kwargs["cache_folder"] = _CACHE
        _model = SentenceTransformer(MODEL_NAME, **kwargs)
    return _model


def _default_anchors_matrix() -> np.ndarray:
    global _default_anchor_emb
    if _default_anchor_emb is None:
        m = _get_model()
        emb = m.encode(
            SALES_ANCHORS,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        _default_anchor_emb = np.asarray(emb, dtype=np.float32)
    return _default_anchor_emb


def _hard_rule_score(text: str) -> float | None:
    for rx in _COMPILED_HIGH:
        if rx.search(text):
            return 1.0
    return None


def _anchor_matrix(glossary_anchors: Sequence[str] | None) -> np.ndarray:
    base = _default_anchors_matrix()
    if not glossary_anchors:
        return base
    extra = [t.strip() for t in glossary_anchors if t and t.strip()]
    if not extra:
        return base
    m = _get_model()
    g = m.encode(extra, normalize_embeddings=True, show_progress_bar=False)
    g_arr = np.asarray(g, dtype=np.float32)
    return np.vstack([base, g_arr])


def _semantic_score(text: str, anchors: np.ndarray) -> float:
    m = _get_model()
    msg = m.encode(text, normalize_embeddings=True, show_progress_bar=False)
    v = np.asarray(msg, dtype=np.float32).ravel()
    sims = anchors @ v
    return float(np.max(sims))


def score(
    cleaned: list[CleanMessage],
    client_id: str,
    *,
    glossary_anchors: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Score commercial relevance for a cleaned transcript.

    Returns keys per UPDATE §7: ``is_relevant``, ``relevance_score`` (mean),
    ``peak_score``, ``high_signal_count``, ``per_message_scores``.
    """
    if not cleaned:
        return {
            "is_relevant": False,
            "relevance_score": 0.0,
            "peak_score": 0.0,
            "high_signal_count": 0,
            "per_message_scores": [],
        }

    anchors = _anchor_matrix(glossary_anchors)
    per_message_scores: list[float] = []

    for cm in cleaned:
        hard = _hard_rule_score(cm.text)
        if hard is not None:
            per_message_scores.append(hard)
        else:
            per_message_scores.append(_semantic_score(cm.text, anchors))

    relevance_score = float(np.mean(per_message_scores))
    peak_score = float(np.max(per_message_scores))
    high_signal_count = sum(1 for s in per_message_scores if s > 0.7)
    is_relevant = relevance_score > 0.45 or high_signal_count >= 2

    if not is_relevant:
        logger.info(
            "relevance_drop client_id=%s conversation_id=%s relevance_score=%.4f peak=%.4f high_signal_count=%d",
            client_id,
            cleaned[0].conversation_id,
            relevance_score,
            peak_score,
            high_signal_count,
        )

    return {
        "is_relevant": is_relevant,
        "relevance_score": relevance_score,
        "peak_score": peak_score,
        "high_signal_count": high_signal_count,
        "per_message_scores": per_message_scores,
    }
