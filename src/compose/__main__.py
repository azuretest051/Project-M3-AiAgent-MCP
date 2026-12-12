"""CLI: ingest → sanitize → cluster → compose, write local pulse markdown.

Usage:
  python -m src.compose data/reviews/sample_groww_reviews.csv --as-of 2026-12-11
  python -m src.compose data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

from src.cluster.themes import EmptyReviewSetError, cluster_reviews
from src.compose.pulse import (
    ComposeError,
    QuoteShortageError,
    ThemeShortageError,
    compose_pulse,
    pulse_public_dict,
)
from src.config import DEFAULT_CONFIG, PROJECT_ROOT
from src.ingest.importer import load_reviews
from src.sanitize.sanitize import sanitize_reviews


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Compose WeeklyPulse (themes, quotes, actions) and write output/."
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
        help="Window end / week_ending date YYYY-MM-DD (default: today)",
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
        "--no-write",
        action="store_true",
        help="Compose in memory only (do not write output/pulse-*.md)",
    )
    parser.add_argument(
        "--print",
        dest="print_pulse",
        action="store_true",
        help="Print rendered pulse text to stdout",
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
    week_ending = as_of or date.today()

    try:
        reviews, ingest_stats = load_reviews(export_path, config, as_of=as_of)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    sanitized, sanitize_stats = sanitize_reviews(reviews, config)

    try:
        cluster, cluster_stats = cluster_reviews(sanitized, config)
        pulse, compose_stats = compose_pulse(
            cluster,
            week_ending=week_ending,
            config=config,
            write=not args.no_write,
        )
    except EmptyReviewSetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except QuoteShortageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ThemeShortageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ComposeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    report = {
        "path": str(export_path),
        "week_ending": week_ending.isoformat(),
        "ingest": {"rows_read": ingest_stats.rows_read, "kept": ingest_stats.kept},
        "sanitize": {"kept": sanitize_stats.kept},
        "cluster": {
            "themes": len(cluster.themes),
            "top_themes": [t.name for t in cluster.top_themes],
            "quote_candidates": cluster_stats.quote_candidates,
        },
        "compose": compose_stats.as_dict(),
        "pulse": pulse_public_dict(pulse),
    }

    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    print(f"export:         {export_path}")
    print(f"week_ending:    {week_ending.isoformat()}")
    print(f"sanitized:      {sanitize_stats.kept}")
    print(f"top themes:     {', '.join(t.name for t in pulse.themes)}")
    print(f"quotes:         {len(pulse.quotes)}")
    print(f"actions:        {len(pulse.actions)}")
    print(f"word_count:     {pulse.word_count} (max {config.max_words})")
    if compose_stats.output_path:
        print(f"wrote:          {compose_stats.output_path}")
    else:
        print("wrote:          (skipped --no-write)")

    if args.print_pulse:
        print("\n--- pulse ---\n")
        print(pulse.rendered_text.rstrip())

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
