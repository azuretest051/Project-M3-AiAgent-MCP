"""Phase 2 — Produce identity-free sanitized reviews for downstream stages."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from src.config import DEFAULT_CONFIG, PulseConfig
from src.models import Review
from src.sanitize.pii import (
    IDENTITY_COLUMNS,
    ScrubResult,
    is_useless_body,
    merge_redaction_counts,
    scrub_text,
)
from src.sanitize.text_filters import is_english, is_too_short, strip_emojis


ALLOWED_FIELDS = ("id", "text", "date", "rating", "title", "source_app")


@dataclass
class SanitizeStats:
    input_count: int = 0
    kept: int = 0
    dropped_useless_body: int = 0
    dropped_short: int = 0
    dropped_non_english: int = 0
    emoji_stripped: int = 0
    reviews_with_redactions: int = 0
    redactions: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "input_count": self.input_count,
            "kept": self.kept,
            "dropped_useless_body": self.dropped_useless_body,
            "dropped_short": self.dropped_short,
            "dropped_non_english": self.dropped_non_english,
            "emoji_stripped": self.emoji_stripped,
            "reviews_with_redactions": self.reviews_with_redactions,
            "redactions": dict(self.redactions),
            "fields_present": list(ALLOWED_FIELDS),
            "identity_columns_blocked": sorted(IDENTITY_COLUMNS),
        }


def sanitize_reviews(
    reviews: list[Review],
    config: PulseConfig | None = None,
) -> tuple[list[Review], SanitizeStats]:
    """Scrub PII, strip emojis, keep English bodies with enough words.

    Pipeline per review:
      1. Strip emojis from title/text
      2. Redact in-text PII
      3. Drop useless / empty bodies
      4. Drop non-English (when enabled)
      5. Drop bodies under `min_review_words`

    Output reviews keep the same `Review` shape and never include identity columns.
    """
    cfg = config or DEFAULT_CONFIG
    stats = SanitizeStats(input_count=len(reviews))
    cleaned: list[Review] = []

    for review in reviews:
        title_no_emoji, title_had_emoji = strip_emojis(review.title)
        text_no_emoji, text_had_emoji = strip_emojis(review.text)
        if title_had_emoji or text_had_emoji:
            stats.emoji_stripped += 1

        title_result = scrub_text(title_no_emoji)
        text_result = scrub_text(text_no_emoji)
        combined = merge_redaction_counts(title_result.redactions, text_result.redactions)

        if combined:
            stats.reviews_with_redactions += 1
            stats.redactions = merge_redaction_counts(stats.redactions, combined)

        if is_useless_body(text_result.text):
            stats.dropped_useless_body += 1
            continue

        if cfg.english_only and not is_english(text_result.text):
            stats.dropped_non_english += 1
            continue

        if is_too_short(text_result.text, min_words=cfg.min_review_words):
            stats.dropped_short += 1
            continue

        cleaned.append(
            Review(
                id=review.id,
                text=text_result.text,
                date=review.date,
                rating=review.rating,
                title=title_result.text or None,
                source_app=review.source_app,
            )
        )

    stats.kept = len(cleaned)
    return cleaned, stats


def review_public_dict(review: Review) -> dict[str, Any]:
    """Serialize only allowed non-identity fields (for reports / downstream)."""
    payload = asdict(review)
    return {key: payload[key] for key in ALLOWED_FIELDS}


def scrub_preview(before: str, after: ScrubResult) -> dict[str, Any]:
    return {
        "before": before,
        "after": after.text,
        "redactions": after.redactions,
    }
