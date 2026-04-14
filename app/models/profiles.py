"""Enriched customer / account context for the pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class CustomerProfile:
    # CRM data
    crm_id: Optional[str] = None
    company_name: Optional[str] = None
    segment: Optional[str] = None  # "SMB" | "Mid-Market" | "Enterprise"
    industry: Optional[str] = None
    current_plan: Optional[str] = None
    mrr: Optional[float] = None

    # History
    total_interactions: int = 0
    last_purchase_date: Optional[str] = None
    open_opportunities: list[dict[str, Any]] = field(default_factory=list)
    previous_objections: list[str] = field(default_factory=list)

    # Metadata
    enrichment_sources: list[str] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)
