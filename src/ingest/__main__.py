"""CLI: load a public review export and print count / date range.

Usage:
  python -m src.ingest data/reviews/sample_groww_reviews.csv
  python -m src.ingest data/reviews/sample_groww_reviews.csv --as-of 2026-12-11
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from src.config import DEFAULT_CONFIG, PROJECT_ROOT
from src.ingest.importer import load_reviews, summarize_reviews


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ingest public Groww Play Store review exports (CSV/JSON)."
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
        help="Window end date YYYY-MM-DD (default: today)",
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
        help="Print machine-readable JSON summary",
    )
    parser.add_argument(
        "--sample",
        type=int,
        default=0,
        metavar="N",
        help="Print N sample normalized reviews",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    export_path = Path(args.path)
    if not export_path.is_absolute():
        export_path = (PROJECT_ROOT / export_path).resolve()

    config = DEFAULT_CONFIG
    if args.lookback_weeks is not None:
        from dataclasses import replace

        config = replace(config, lookback_weeks=args.lookback_weeks)

    as_of = date.fromisoformat(args.as_of) if args.as_of else None

    try:
        reviews, stats = load_reviews(export_path, config, as_of=as_of)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    summary = summarize_reviews(reviews)
    window_end = as_of or date.today()
    payload = {
        "path": str(export_path),
        "app_package": config.app_package,
        "lookback_weeks": config.lookback_weeks,
        "as_of": window_end.isoformat(),
        "summary": summary,
        "stats": {
            "rows_read": stats.rows_read,
            "kept": stats.kept,
            "dropped_empty_text": stats.dropped_empty_text,
            "dropped_bad_date": stats.dropped_bad_date,
            "dropped_out_of_window": stats.dropped_out_of_window,
            "dropped_wrong_package": stats.dropped_wrong_package,
        },
    }

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"export:     {export_path}")
        print(f"app:        {config.app_package}")
        print(f"as_of:      {window_end.isoformat()}")
        print(f"lookback:   {config.lookback_weeks} weeks")
        print(f"rows_read:  {stats.rows_read}")
        print(f"kept:       {stats.kept}")
        print(f"date_range: {summary['min_date']} → {summary['max_date']}")
        print(
            "dropped:    "
            f"empty_text={stats.dropped_empty_text}, "
            f"bad_date={stats.dropped_bad_date}, "
            f"out_of_window={stats.dropped_out_of_window}, "
            f"wrong_package={stats.dropped_wrong_package}"
        )

    if args.sample > 0:
        for review in reviews[: args.sample]:
            print(
                f"- {review.id} | {review.date} | "
                f"{review.rating}★ | {(review.title or '')[:40]!r} | "
                f"{review.text[:80]!r}"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
