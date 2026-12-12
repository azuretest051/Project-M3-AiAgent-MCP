"""Phase 3 — Group sanitized reviews into ≤5 themes; rank top 3; quote candidates."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Optional

from src.cluster.catalog import (
    CATALOG_BY_NAME,
    OTHER_THEME,
    THEME_CATALOG,
    ThemeDefinition,
)
from src.config import DEFAULT_CONFIG, PulseConfig
from src.models import Quote, Review, Theme, ThemeClusterResult
from src.sanitize.pii import REDACTED

# Minimum score to leave Other (single weak token alone is not enough).
_MIN_ASSIGN_SCORE = 2

# Low-star reviews get extra prominence weight (Architecture §6.3).
_LOW_STAR_BONUS = 0.5
_MIN_QUOTE_CHARS = 24
_MAX_QUOTE_CHARS = 220
_MAX_CANDIDATES_PER_THEME = 5


@dataclass
class ClusterStats:
    """Counters for CLI / debugging."""

    input_count: int = 0
    assigned: int = 0
    theme_counts: dict[str, int] = field(default_factory=dict)
    dropped_other: int = 0
    merged_into_other: int = 0
    quote_candidates: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "input_count": self.input_count,
            "assigned": self.assigned,
            "theme_counts": dict(self.theme_counts),
            "dropped_other": self.dropped_other,
            "merged_into_other": self.merged_into_other,
            "quote_candidates": self.quote_candidates,
        }


class EmptyReviewSetError(ValueError):
    """Raised when clustering is asked to invent themes from no reviews."""


def cluster_reviews(
    reviews: list[Review],
    config: PulseConfig | None = None,
) -> tuple[ThemeClusterResult, ClusterStats]:
    """Assign primary themes, cap at max_themes, rank top N, collect quotes.

    Raises:
        EmptyReviewSetError: when `reviews` is empty (no invented themes).
    """
    cfg = config or DEFAULT_CONFIG
    if not reviews:
        raise EmptyReviewSetError(
            "Cannot cluster: empty review set (no themes or quotes invented)"
        )

    stats = ClusterStats(input_count=len(reviews))
    assignments: dict[str, list[Review]] = defaultdict(list)
    primary_by_id: dict[str, str] = {}

    for review in reviews:
        theme_name = assign_primary_theme(review)
        assignments[theme_name].append(review)
        primary_by_id[review.id] = theme_name

    stats.assigned = len(reviews)
    themes = _build_and_cap_themes(assignments, cfg.max_themes, stats)
    themes.sort(key=lambda t: (-t.prominence, -t.count, t.name))

    top_n = min(cfg.top_themes, len(themes))
    top_themes = themes[:top_n]
    quotes = collect_quote_candidates(
        top_themes, reviews, cfg, primary_by_id=primary_by_id
    )
    stats.quote_candidates = len(quotes)
    stats.theme_counts = {t.name: t.count for t in themes}

    return (
        ThemeClusterResult(themes=themes, top_themes=top_themes, quote_candidates=quotes),
        stats,
    )


def assign_primary_theme(review: Review) -> str:
    """Pick the highest-scoring catalog theme, or Other if signal is too weak."""
    blob = _search_blob(review)
    best_name = OTHER_THEME
    best_score = 0

    for definition in THEME_CATALOG:
        score = _keyword_score(blob, definition)
        if score > best_score:
            best_score = score
            best_name = definition.name

    if best_score < _MIN_ASSIGN_SCORE:
        return OTHER_THEME
    return best_name


def theme_scores(review: Review) -> list[tuple[str, int]]:
    """Return catalog theme scores descending (for Other reassignment)."""
    blob = _search_blob(review)
    scored = [(d.name, _keyword_score(blob, d)) for d in THEME_CATALOG]
    scored.sort(key=lambda item: (-item[1], item[0]))
    return scored


def score_prominence(reviews: list[Review]) -> float:
    """Count plus optional urgency weight for 1–2★ reviews."""
    count = len(reviews)
    low_stars = sum(1 for r in reviews if r.rating is not None and r.rating <= 2)
    return float(count) + (_LOW_STAR_BONUS * low_stars)


def collect_quote_candidates(
    top_themes: list[Theme],
    all_reviews: list[Review],
    config: PulseConfig | None = None,
    *,
    primary_by_id: dict[str, str] | None = None,
) -> list[Quote]:
    """Verbatim scrubbed snippets from top themes (never invented).

    When Other was merged into a catalog theme for the ≤5 cap, those reviews still
    count toward prominence but are skipped as quote candidates for that theme.
    """
    cfg = config or DEFAULT_CONFIG
    by_id = {r.id: r for r in all_reviews}
    candidates: list[Quote] = []
    seen_texts: set[str] = set()

    for theme in top_themes:
        theme_quotes: list[tuple[float, Quote]] = []
        for review_id in theme.review_ids:
            review = by_id.get(review_id)
            if review is None:
                continue
            if primary_by_id is not None:
                primary = primary_by_id.get(review_id)
                if primary is not None and primary != theme.name:
                    continue
            snippet = _quote_snippet(review)
            if snippet is None:
                continue
            key = snippet.casefold()
            if key in seen_texts:
                continue
            quote = Quote(
                text=snippet,
                theme=theme.name,
                rating=review.rating,
                review_id=review.id,
            )
            theme_quotes.append((_quote_rank_key(review), quote))

        per_theme = max(_MAX_CANDIDATES_PER_THEME, cfg.quote_count)
        theme_quotes.sort(key=lambda item: item[0])
        for _, quote in theme_quotes[:per_theme]:
            seen_texts.add(quote.text.casefold())
            candidates.append(quote)

    # Per-theme cap already limits volume; keep all so compose can cover each top theme.
    return candidates


def theme_public_dict(theme: Theme) -> dict[str, Any]:
    return {
        "name": theme.name,
        "description": theme.description,
        "count": theme.count,
        "prominence": theme.prominence,
        "avg_rating": theme.avg_rating,
        "review_ids": list(theme.review_ids),
    }


def quote_public_dict(quote: Quote) -> dict[str, Any]:
    return {
        "text": quote.text,
        "theme": quote.theme,
        "rating": quote.rating,
        "review_id": quote.review_id,
    }


def _build_and_cap_themes(
    assignments: dict[str, list[Review]],
    max_themes: int,
    stats: ClusterStats,
) -> list[Theme]:
    """Build Theme objects and enforce ≤ max_themes (merge/drop Other as needed)."""
    buckets = {name: list(revs) for name, revs in assignments.items() if revs}

    while len(buckets) > max_themes:
        # Prefer redistributing Other into best-fitting catalog themes.
        if OTHER_THEME in buckets and len(buckets) > 1:
            other_revs = buckets.pop(OTHER_THEME)
            catalog_names = [n for n in buckets if n != OTHER_THEME]
            for review in other_revs:
                target = _best_fallback_theme(review, catalog_names)
                if target is None:
                    target = max(catalog_names, key=lambda n: (len(buckets[n]), n))
                buckets[target].append(review)
                stats.merged_into_other += 1
            continue

        # Otherwise merge the two smallest themes.
        ranked = sorted(buckets.items(), key=lambda item: (len(item[1]), item[0]))
        small_name, small_revs = ranked[0]
        absorb_name, _ = ranked[1]
        buckets.pop(small_name)
        buckets[absorb_name].extend(small_revs)
        stats.merged_into_other += len(small_revs)

    themes: list[Theme] = []
    for name, revs in buckets.items():
        themes.append(_make_theme(name, revs))
    return themes


def _best_fallback_theme(review: Review, candidates: list[str]) -> Optional[str]:
    """Pick the highest-scoring candidate theme for an Other review (may be weak)."""
    if not candidates:
        return None
    allowed = set(candidates)
    for name, score in theme_scores(review):
        if name in allowed and score > 0:
            return name
    return None


def _make_theme(name: str, reviews: list[Review]) -> Theme:
    definition: Optional[ThemeDefinition] = CATALOG_BY_NAME.get(name)
    description = (
        definition.description
        if definition
        else "Reviews that did not match a primary product theme"
    )
    ratings = [r.rating for r in reviews if r.rating is not None]
    avg = round(sum(ratings) / len(ratings), 2) if ratings else None
    return Theme(
        name=name,
        description=description,
        review_ids=[r.id for r in reviews],
        count=len(reviews),
        prominence=score_prominence(reviews),
        avg_rating=avg,
    )


def _search_blob(review: Review) -> str:
    parts = [review.title or "", review.text or ""]
    return " ".join(parts).casefold()


def _keyword_score(blob: str, definition: ThemeDefinition) -> int:
    """Score adapted to clean-review language: phrases > strong tokens > weak tokens."""
    score = 0
    for phrase in definition.phrases:
        needle = phrase.casefold()
        if needle and needle in blob:
            score += 3
    for token in definition.strong_keywords:
        if _word_in_blob(blob, token):
            score += 2
    for token in definition.keywords:
        if token in definition.strong_keywords:
            continue
        if _word_in_blob(blob, token):
            score += 1
    return score


def _word_in_blob(blob: str, token: str) -> bool:
    """Word-boundary match so short tokens like pan/nav/otp do not false-hit."""
    needle = token.casefold().strip()
    if not needle:
        return False
    if re.search(r"[^\w]", needle, flags=re.UNICODE):
        # Tokens with & or + : fall back to substring.
        return needle in blob
    return re.search(rf"\b{re.escape(needle)}\b", blob, flags=re.UNICODE) is not None


def _quote_snippet(review: Review) -> Optional[str]:
    """Return verbatim scrubbed body if usable as a quote candidate."""
    text = (review.text or "").strip()
    if not text:
        return None
    if REDACTED in text and _mostly_redacted(text):
        return None
    if len(text) < _MIN_QUOTE_CHARS:
        return None
    if len(text) > _MAX_QUOTE_CHARS:
        # Prefer a sentence boundary cut; must remain a verbatim substring.
        cut = text[:_MAX_QUOTE_CHARS]
        for sep in (". ", "! ", "? "):
            idx = cut.rfind(sep)
            if idx >= _MIN_QUOTE_CHARS:
                return text[: idx + 1].strip()
        last_space = cut.rfind(" ")
        if last_space >= _MIN_QUOTE_CHARS:
            return text[:last_space].strip()
        return cut.strip()
    return text


def _mostly_redacted(text: str) -> bool:
    plain = text.replace(REDACTED, "").strip()
    return len(plain) < _MIN_QUOTE_CHARS


def _quote_rank_key(review: Review) -> tuple[int, int, str]:
    """Prefer low-star, longer substantive reviews for candidate ordering."""
    rating = review.rating if review.rating is not None else 3
    length = len((review.text or "").strip())
    return (rating, -length, review.id)
