"""CLI: compose (or load local pulse) → deliver via Docs/Gmail MCP.

Groq ``openai/gpt-oss-120b`` can orchestrate MCP tool calls when GROQ_API_KEY is set.
Themes remain keyword-based (no LLM). Google access stays MCP-only.

Usage:
  python -m src.deliver data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --dry-run
  python -m src.deliver --pulse output/pulse-2026-12-11.md --dry-run --groq
  python -m src.deliver data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --deterministic
"""

from __future__ import annotations

import argparse
import json
import re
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
from src.ingest.importer import load_reviews
from src.models import Quote, ThemeSummary, WeeklyPulse
from src.sanitize.sanitize import sanitize_reviews


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Deliver WeeklyPulse to Google Docs + Gmail draft via MCP."
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Public export path (compose+deliver). Omit when using --pulse.",
    )
    parser.add_argument(
        "--pulse",
        default=None,
        help="Existing local pulse markdown to deliver/retry (skips compose).",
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
        help=f"Lookback weeks (default: {DEFAULT_CONFIG.lookback_weeks})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Record intended MCP calls locally; do not require live MCP servers",
    )
    orch = parser.add_mutually_exclusive_group()
    orch.add_argument(
        "--groq",
        action="store_true",
        help="Force Groq openai/gpt-oss-120b orchestration (requires GROQ_API_KEY)",
    )
    orch.add_argument(
        "--deterministic",
        action="store_true",
        help="Skip Groq; call Docs then Gmail MCP in fixed order (no LLM tokens)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON report",
    )
    parser.add_argument(
        "--gmail-to",
        default=None,
        help=f"Draft recipient (default: {DEFAULT_CONFIG.gmail_to})",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    args = _build_parser().parse_args(argv)
    try:
        config = with_lookback(DEFAULT_CONFIG, args.lookback_weeks)
    except ConfigError as exc:
        print(f"error: config: {exc}", file=sys.stderr)
        return 1
    if args.gmail_to:
        config = replace(config, gmail_to=args.gmail_to)

    as_of = date.fromisoformat(args.as_of) if args.as_of else None
    week_ending = as_of or date.today()

    pulse: WeeklyPulse
    pulse_path: Path | None = None

    if args.pulse:
        pulse_path = Path(args.pulse)
        if not pulse_path.is_absolute():
            pulse_path = (PROJECT_ROOT / pulse_path).resolve()
        try:
            pulse = _load_pulse_markdown(pulse_path, week_ending, config.product_name)
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        week_ending = pulse.week_ending
    else:
        export = args.path or str(config.reviews_dir / "sample_groww_reviews.csv")
        export_path = Path(export)
        if not export_path.is_absolute():
            export_path = (PROJECT_ROOT / export_path).resolve()
        try:
            reviews, _ = load_reviews(export_path, config, as_of=as_of)
            sanitized, _ = sanitize_reviews(reviews, config)
            cluster, _ = cluster_reviews(sanitized, config)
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
        except (FileNotFoundError, ValueError, EmptyReviewSetError, ComposeError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        except (QuoteShortageError, ThemeShortageError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1

    use_groq: bool | None
    if args.groq:
        use_groq = True
    elif args.deterministic:
        use_groq = False
    else:
        use_groq = None  # auto: on when GROQ_API_KEY is set

    try:
        result, stats = deliver_pulse(
            pulse,
            config=config,
            dry_run=args.dry_run,
            local_pulse_path=pulse_path,
            use_groq=use_groq,
        )
    except McpError as exc:
        # Should be rare — deliver_pulse catches per-step failures.
        print(f"error: {exc}", file=sys.stderr)
        print(
            f"local pulse retained: {pulse_path}",
            file=sys.stderr,
        )
        return 1

    receipt = write_delivery_receipt(
        result, stats, config.output_dir, pulse.week_ending.isoformat()
    )

    report = {
        "week_ending": pulse.week_ending.isoformat(),
        "local_pulse": str(pulse_path) if pulse_path else None,
        "delivery": delivery_public_dict(result),
        "stats": stats.as_dict(),
        "receipt": str(receipt),
    }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"week_ending:   {pulse.week_ending.isoformat()}")
        print(f"local_pulse:   {pulse_path}")
        print(f"orchestrator:  {stats.orchestrator}" + (f" ({stats.groq_model})" if stats.groq_model else ""))
        print(f"status:        {result.status}")
        print(f"doc_id:        {result.doc_id}")
        print(f"doc_url:       {result.doc_url}")
        print(f"draft_id:      {result.draft_id}")
        print(f"recipient:     {result.recipient}")
        print(f"receipt:       {receipt}")
        if stats.mcp_log_path:
            print(f"mcp_log:       {stats.mcp_log_path}")
        if result.errors:
            print("errors:")
            for err in result.errors:
                print(f"  - {err}")

    if result.status in {"success", "dry_run"}:
        return 0
    if result.status == "partial":
        return 2
    return 1


def _load_pulse_markdown(
    path: Path, fallback_ending: date, product: str
) -> WeeklyPulse:
    if not path.is_file():
        raise FileNotFoundError(f"Pulse file not found: {path}")
    text = path.read_text(encoding="utf-8")
    ending = fallback_ending
    match = re.search(r"(\d{4}-\d{2}-\d{2})", path.name)
    if match:
        ending = date.fromisoformat(match.group(1))
    header = re.search(r"Pulse\s+[—-]\s+(\d{4}-\d{2}-\d{2})", text)
    if header:
        ending = date.fromisoformat(header.group(1))

    # Structured fields are best-effort for retry; rendered_text is authoritative.
    themes = [
        ThemeSummary(name=name, summary=summary, count=0)
        for name, summary in re.findall(
            r"\d+\.\s+\*\*(.+?)\*\*\s+[—-]\s+(.+)", text
        )
    ]
    quotes = [
        Quote(text=q, theme="", rating=None, review_id="")
        for q in re.findall(r'^-\s+"(.+)"\s*$', text, flags=re.MULTILINE)
    ]
    actions = re.findall(r"^\d+\.\s+(.+)$", text, flags=re.MULTILINE)
    # Drop theme-numbered lines already captured — keep Action ideas section only.
    # Heuristic: actions appear after "Action ideas"
    lower = text.lower()
    idx = lower.find("action ideas")
    action_block = text[idx:] if idx >= 0 else ""
    actions = re.findall(r"^\d+\.\s+(.+)$", action_block, flags=re.MULTILINE)

    return WeeklyPulse(
        week_ending=ending,
        product=product,
        themes=themes[:3],
        quotes=quotes[:3],
        actions=actions[:3],
        word_count=len(re.findall(r"\S+", text)),
        rendered_text=text if text.endswith("\n") else text + "\n",
    )


if __name__ == "__main__":
    raise SystemExit(main())
