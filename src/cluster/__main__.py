"""CLI: ingest → sanitize → cluster, then print themes / top 3 / quote candidates.

Usage:
  python -m src.cluster data/reviews/sample_groww_reviews.csv --as-of 2026-12-11
  python -m src.cluster data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

from src.cluster.themes import (
    EmptyReviewSetError,
    cluster_reviews,
    quote_public_dict,
    theme_public_dict,
)
from src.config import DEFAULT_CONFIG, PROJECT_ROOT
from src.ingest.importer import load_reviews
from src.sanitize.sanitize import sanitize_reviews


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Cluster sanitized reviews into ≤5 themes; rank top 3; quotes."
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=str(DEFAULT_CONFIG.reviews_dir / "sample_groww_reviews.csv"),
        help="Path to public export (.csv or .json)",
    )
    parser.add_argument(
        "--as-of",
        dest="as_of",
        default=None,
        help="Ingest window end date YYYY-MM-DD (default: today)",
    )
    parser.add_argument(
        "--lookback-weeks",
        type=int,
        default=None,
        help=f"Lookback weeks (default: {DEFAULT_CONFIG.lookback_weeks})",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON report",
    )
    parser.add_argument(
        "--quotes",
        type=int,
        default=None,
        metavar="N",
        help="Max quote candidates to print (default: all collected)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    export_path = Path(args.path)
    if not export_path.is_absolute():
        export_path = (PROJECT_ROOT / export_path).resolve()

    config = DEFAULT_CONFIG
    if args.lookback_weeks is not None:
        config = replace(config, lookback_weeks=args.lookback_weeks)

    as_of = date.fromisoformat(args.as_of) if args.as_of else None

    try:
        reviews, ingest_stats = load_reviews(export_path, config, as_of=as_of)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    sanitized, sanitize_stats = sanitize_reviews(reviews, config)

    try:
        result, cluster_stats = cluster_reviews(sanitized, config)
    except EmptyReviewSetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    quote_limit = args.quotes
    quotes = result.quote_candidates
    if quote_limit is not None:
        quotes = quotes[: max(quote_limit, 0)]

    report = {
        "path": str(export_path),
        "ingest": {"rows_read": ingest_stats.rows_read, "kept": ingest_stats.kept},
        "sanitize": {
            "kept": sanitize_stats.kept,
            "dropped_useless_body": sanitize_stats.dropped_useless_body,
        },
        "cluster": cluster_stats.as_dict(),
        "themes": [theme_public_dict(t) for t in result.themes],
        "top_themes": [theme_public_dict(t) for t in result.top_themes],
        "quote_candidates": [quote_public_dict(q) for q in quotes],
    }

    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    print(f"export:              {export_path}")
    print(f"ingested:            {ingest_stats.kept} (from {ingest_stats.rows_read} rows)")
    print(f"sanitized kept:      {sanitize_stats.kept}")
    print(f"themes (≤{config.max_themes}):   {len(result.themes)}")
    print(f"top themes:          {len(result.top_themes)}")
    print(f"quote candidates:    {len(result.quote_candidates)}")

    print("\nthemes (by prominence):")
    for theme in result.themes:
        avg = theme.avg_rating if theme.avg_rating is not None else "n/a"
        print(
            f"- {theme.name}: count={theme.count}, "
            f"prominence={theme.prominence:.1f}, avg_rating={avg}"
        )

    print("\ntop themes for pulse:")
    for i, theme in enumerate(result.top_themes, start=1):
        print(
            f"{i}. {theme.name} — {theme.description} "
            f"(count={theme.count}, prominence={theme.prominence:.1f})"
        )

    if quotes:
        print("\nquote candidates (verbatim, scrubbed):")
        for quote in quotes:
            rating = f"{quote.rating}★" if quote.rating is not None else "n/a"
            print(f"- [{quote.theme}] {rating} ({quote.review_id}): {quote.text!r}")
    else:
        print("\nquote candidates: (none — gap for compose)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
