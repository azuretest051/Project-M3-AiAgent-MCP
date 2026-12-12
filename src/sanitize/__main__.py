"""CLI: ingest → sanitize, then print field/scrub report.

Usage:
  python -m src.sanitize data/reviews/sample_groww_reviews.csv --as-of 2026-12-11
  python -m src.sanitize data/reviews/sample_pii_fixture.csv --as-of 2026-12-11 --sample 5
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

from src.config import DEFAULT_CONFIG, PROJECT_ROOT
from src.ingest.importer import load_reviews
from src.sanitize.pii import scrub_text
from src.sanitize.sanitize import review_public_dict, sanitize_reviews


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Sanitize ingested reviews (strip/redact PII)."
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
        "--sample",
        type=int,
        default=3,
        metavar="N",
        help="Show N scrubbed review snippets (default: 3)",
    )
    parser.add_argument(
        "--demo-scrub",
        action="store_true",
        help="Also print scrubbing demos for built-in PII strings",
    )
    return parser


def _demo_cases() -> list[tuple[str, str]]:
    return [
        ("email", "Please email me@example.com about my account."),
        ("phone", "Call me on +91 98765 43210 after market close."),
        ("device", "Crash on device a1b2c3d4e5f67890 after login."),
        ("handle", "Reply to @some_user in support chat."),
        ("account", "My account id 123456789012 never verified."),
        ("clean", "KYC keeps failing after I upload documents."),
        ("emoji", "Love this app so much \U0001f60d for SIPs every month! \U0001f680"),
    ]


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
    report = {
        "path": str(export_path),
        "ingest": {
            "rows_read": ingest_stats.rows_read,
            "kept": ingest_stats.kept,
        },
        "sanitize": sanitize_stats.as_dict(),
        "sample": [review_public_dict(r) for r in sanitized[: max(args.sample, 0)]],
    }

    if args.demo_scrub:
        demos = []
        for name, before in _demo_cases():
            result = scrub_text(before)
            demos.append(
                {
                    "case": name,
                    "before": before,
                    "after": result.text,
                    "redactions": result.redactions,
                }
            )
        report["demo_scrub"] = demos

    if args.json:
        # dates → iso
        for item in report["sample"]:
            item["date"] = item["date"].isoformat()
        print(json.dumps(report, indent=2))
        return 0

    print(f"export:              {export_path}")
    print(f"ingested:            {ingest_stats.kept} (from {ingest_stats.rows_read} rows)")
    print(f"sanitized kept:      {sanitize_stats.kept}")
    print(f"dropped useless:     {sanitize_stats.dropped_useless_body}")
    print(f"dropped short (<{config.min_review_words}w): {sanitize_stats.dropped_short}")
    print(f"dropped non-English: {sanitize_stats.dropped_non_english}")
    print(f"emoji stripped:      {sanitize_stats.emoji_stripped}")
    print(f"reviews redacted:    {sanitize_stats.reviews_with_redactions}")
    print(f"redaction counts:    {sanitize_stats.redactions or '{}'}")
    print(f"fields present:      {', '.join(sanitize_stats.as_dict()['fields_present'])}")
    print(
        "identity blocked:    "
        f"{len(sanitize_stats.as_dict()['identity_columns_blocked'])} column names"
    )

    if args.sample > 0 and sanitized:
        print("\nsample scrubbed snippets:")
        for review in sanitized[: args.sample]:
            title = review.title or ""
            print(
                f"- {review.id} | {review.date} | "
                f"title={title[:60]!r} | text={review.text[:100]!r}"
            )

    if args.demo_scrub:
        print("\ndemo scrub:")
        for name, before in _demo_cases():
            after = scrub_text(before)
            print(f"- {name}: {before!r} → {after.text!r} ({after.redactions})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
