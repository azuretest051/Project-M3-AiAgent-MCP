"""Shared data contracts for the pulse pipeline (Architecture §8)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass
class Review:
    """Normalized / sanitized review. Identity fields are never carried forward."""

    id: str  # synthetic local id (not store identity)
    text: str  # scrubbed body after sanitize stage
    date: date
    rating: Optional[int] = None  # 1–5
    title: Optional[str] = None
    source_app: str = "com.nextbillion.groww"


@dataclass
class Theme:
    name: str
    description: str
    review_ids: list[str] = field(default_factory=list)
    count: int = 0
    prominence: float = 0.0
    avg_rating: Optional[float] = None


@dataclass
class ThemeSummary:
    """Compact theme line for the written pulse."""

    name: str
    summary: str
    count: int = 0


@dataclass
class Quote:
    text: str  # verbatim, scrubbed
    theme: str
    rating: Optional[int] = None
    review_id: str = ""  # internal only; never published as identity


@dataclass
class WeeklyPulse:
    week_ending: date
    product: str
    themes: list[ThemeSummary]  # top 3
    quotes: list[Quote]  # length 3 when successful
    actions: list[str]  # length 3
    word_count: int
    rendered_text: str


@dataclass
class ThemeClusterResult:
    themes: list[Theme]  # length ≤ 5
    top_themes: list[Theme]  # length ≤ 3
    quote_candidates: list[Quote]


@dataclass
class DeliveryResult:
    doc_id: Optional[str]
    doc_url: Optional[str]
    draft_id: Optional[str]
    recipient: str
    status: str = "failed"  # success | partial | failed | dry_run
    errors: list[str] = field(default_factory=list)
    local_pulse_path: Optional[str] = None
