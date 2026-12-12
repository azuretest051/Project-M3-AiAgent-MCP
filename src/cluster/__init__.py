"""Phase 3 — Theme clusterer."""

from src.cluster.catalog import OTHER_THEME, THEME_CATALOG
from src.cluster.themes import (
    ClusterStats,
    EmptyReviewSetError,
    assign_primary_theme,
    cluster_reviews,
    collect_quote_candidates,
    quote_public_dict,
    score_prominence,
    theme_public_dict,
    theme_scores,
)

__all__ = [
    "OTHER_THEME",
    "THEME_CATALOG",
    "ClusterStats",
    "EmptyReviewSetError",
    "assign_primary_theme",
    "cluster_reviews",
    "collect_quote_candidates",
    "quote_public_dict",
    "score_prominence",
    "theme_public_dict",
    "theme_scores",
]
