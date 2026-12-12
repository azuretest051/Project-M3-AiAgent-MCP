"""Phase 6 E2E entrypoint: ingest → sanitize → cluster → compose → deliver.

Usage:
  python -m src data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --dry-run --deterministic
  python -m src data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --deterministic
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
)
from src.config import DEFAULT_CONFIG, PROJECT_ROOT, ConfigError, with_lookback
from src.deliver.deliver import (
    deliver_pulse,
    delivery_public_dict,
    write_delivery_receipt,
)
from src.deliver.mcp_client import McpError
from src.envload import load_dotenv
from src.harden.acceptance import (
    build_acceptance_report,
    write_acceptance_markdown,
    write_acceptance_report,
)
from src.harden.pii_gate import PiiGateError, assert_pulse_pii_free
from src.ingest.importer import load_reviews
from src.logging_util import PipelineLogger
from src.sanitize.sanitize import sanitize_reviews


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Phase 6 E2E: public export → sanitize → cluster → compose → "
            "Docs + Gmail draft via MCP."
        )
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=str(DEFAULT_CONFIG.reviews_dir / "sample_groww_reviews.csv"),
        help="Public Groww review export (.csv or .json)",
    )
    parser.add_argument(
        "--as-of",
        dest="as_of",
        default=None,
        help="Window end / week_ending YYYY-MM-DD (default: today)",
    )
    parser.add_argument(
        "--lookback-weeks",
        type=int,
        default=None,
        help=f"Lookback weeks 8–12 (default: {DEFAULT_CONFIG.lookback_weeks})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Record MCP calls locally; do not require live MCP servers",
    )
    orch = parser.add_mutually_exclusive_group()
    orch.add_argument(
        "--groq",
        action="store_true",
        help="Force Groq orchestration (requires GROQ_API_KEY)",
    )
    orch.add_argument(
        "--deterministic",
        action="store_true",
        help="Fixed Docs → Gmail order; no LLM tokens",
    )
    parser.add_argument(
        "--gmail-to",
        default=None,
        help=f"Draft recipient (default: {DEFAULT_CONFIG.gmail_to})",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON summary",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress stage logs on stderr",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    args = _build_parser().parse_args(argv)
    log = PipelineLogger(verbose=not args.quiet)

    export_path = Path(args.path)
    if not export_path.is_absolute():
        export_path = (PROJECT_ROOT / export_path).resolve()

    try:
        config = with_lookback(DEFAULT_CONFIG, args.lookback_weeks)
    except ConfigError as exc:
        print(f"error: config: {exc}", file=sys.stderr)
        return 1

    if args.gmail_to:
        config = replace(config, gmail_to=args.gmail_to)

    as_of = date.fromisoformat(args.as_of) if args.as_of else None
    week_ending = as_of or date.today()

    # --- validate ---
    stage = log.start("validate")
    log.finish(
        stage,
        detail={
            "lookback_weeks": config.lookback_weeks,
            "max_themes": config.max_themes,
            "max_words": config.max_words,
            "gmail_to": config.gmail_to,
        },
    )

    # --- ingest ---
    stage = log.start("ingest")
    try:
        reviews, ingest_stats = load_reviews(export_path, config, as_of=as_of)
        if not reviews:
            raise EmptyReviewSetError(
                "Empty review set after ingest filters — aborting E2E "
                "(no invented themes/quotes)"
            )
        dates = [r.date for r in reviews]
        log.finish(
            stage,
            detail={
                "rows_read": ingest_stats.rows_read,
                "kept": ingest_stats.kept,
                "date_min": min(dates).isoformat() if dates else None,
                "date_max": max(dates).isoformat() if dates else None,
            },
        )
    except (FileNotFoundError, ValueError, EmptyReviewSetError) as exc:
        log.finish(stage, ok=False, error=str(exc))
        print(f"error: ingest: {exc}", file=sys.stderr)
        return 1

    # --- sanitize ---
    stage = log.start("sanitize")
    try:
        sanitized, sanitize_stats = sanitize_reviews(reviews, config)
        if not sanitized:
            raise EmptyReviewSetError(
                "Empty review set after sanitize — aborting E2E"
            )
        log.finish(
            stage,
            detail={
                "input": sanitize_stats.input_count,
                "kept": sanitize_stats.kept,
                "redactions": dict(sanitize_stats.redactions),
            },
        )
    except (ValueError, EmptyReviewSetError) as exc:
        log.finish(stage, ok=False, error=str(exc))
        print(f"error: sanitize: {exc}", file=sys.stderr)
        return 1

    # --- cluster ---
    stage = log.start("cluster")
    try:
        cluster, cluster_stats = cluster_reviews(sanitized, config)
        log.finish(
            stage,
            detail={
                "themes": len(cluster.themes),
                "top_themes": [t.name for t in cluster.top_themes],
                "quote_candidates": cluster_stats.quote_candidates,
            },
        )
    except EmptyReviewSetError as exc:
        log.finish(stage, ok=False, error=str(exc))
        print(f"error: cluster: {exc}", file=sys.stderr)
        return 1

    # --- compose ---
    stage = log.start("compose")
    try:
        pulse, compose_stats = compose_pulse(
            cluster,
            week_ending=week_ending,
            config=config,
            write=True,
        )
        pulse_path = (
            Path(compose_stats.output_path)
            if compose_stats.output_path
            else config.output_dir / f"pulse-{week_ending.isoformat()}.md"
        )
        log.finish(
            stage,
            detail={
                "word_count": pulse.word_count,
                "quotes": len(pulse.quotes),
                "actions": len(pulse.actions),
                "output": str(pulse_path),
            },
        )
    except (QuoteShortageError, ThemeShortageError, ComposeError) as exc:
        log.finish(stage, ok=False, error=str(exc))
        print(f"error: compose: {exc}", file=sys.stderr)
        return 1

    # --- PII gate ---
    stage = log.start("pii_gate")
    try:
        pii = assert_pulse_pii_free(pulse)
        pii_payload = pii.as_dict()
        log.finish(stage, detail=pii_payload)
    except PiiGateError as exc:
        log.finish(stage, ok=False, error=str(exc))
        print(f"error: pii_gate: {exc}", file=sys.stderr)
        print(f"local pulse retained: {pulse_path}", file=sys.stderr)
        return 1

    # --- deliver ---
    stage = log.start("deliver")
    if args.groq:
        use_groq: bool | None = True
    elif args.deterministic:
        use_groq = False
    else:
        use_groq = None

    try:
        result, stats = deliver_pulse(
            pulse,
            config=config,
            dry_run=args.dry_run,
            local_pulse_path=pulse_path,
            use_groq=use_groq,
        )
        log.finish(
            stage,
            ok=result.status in {"success", "dry_run", "partial"},
            detail={
                "status": result.status,
                "doc_id": result.doc_id,
                "draft_id": result.draft_id,
                "orchestrator": stats.orchestrator,
                "errors": list(result.errors),
            },
            error="; ".join(result.errors) if result.errors else None,
        )
    except McpError as exc:
        log.finish(stage, ok=False, error=str(exc))
        print(f"error: deliver: {exc}", file=sys.stderr)
        print(f"local pulse retained: {pulse_path}", file=sys.stderr)
        return 1

    receipt = write_delivery_receipt(
        result, stats, config.output_dir, pulse.week_ending.isoformat()
    )

    report = build_acceptance_report(
        pulse=pulse,
        delivery=result,
        config=config,
        export_path=str(export_path),
        dry_run=args.dry_run or result.status == "dry_run",
        stages=log.as_list(),
        pii_gate=pii_payload,
        ingest_kept=ingest_stats.kept,
        theme_count=len(cluster.themes),
        lookback_weeks=config.lookback_weeks,
    )
    acceptance_json = write_acceptance_report(report, config.output_dir)
    acceptance_md = write_acceptance_markdown(report, config.output_dir)

    summary = {
        "week_ending": pulse.week_ending.isoformat(),
        "export": str(export_path),
        "local_pulse": str(pulse_path),
        "delivery": delivery_public_dict(result),
        "stats": stats.as_dict(),
        "receipt": str(receipt),
        "acceptance_json": str(acceptance_json),
        "acceptance_md": str(acceptance_md),
        "acceptance_checked": f"{report.checked_count}/{len(report.items)}",
        "stages": log.as_list(),
    }

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"week_ending:     {pulse.week_ending.isoformat()}")
        print(f"export:          {export_path}")
        print(f"local_pulse:     {pulse_path}")
        print(f"themes:          {', '.join(t.name for t in pulse.themes)}")
        print(f"word_count:      {pulse.word_count}")
        print(f"delivery:        {result.status}")
        print(f"doc_url:         {result.doc_url}")
        print(f"draft_id:        {result.draft_id}")
        print(f"recipient:       {result.recipient}")
        print(f"receipt:         {receipt}")
        print(f"acceptance:      {acceptance_md}")
        print(f"checked:         {report.checked_count}/{len(report.items)}")
        if result.errors:
            print("errors:")
            for err in result.errors:
                print(f"  - {err}")

    if result.status in {"success", "dry_run"} and report.all_checked:
        return 0
    if result.status in {"success", "dry_run"}:
        return 0  # pipeline ok; checklist may note dry-run limitations
    if result.status == "partial":
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
