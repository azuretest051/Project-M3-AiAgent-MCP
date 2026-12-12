"""Phase 6 acceptance checklist builder + evidence writer."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config import PulseConfig
from src.models import DeliveryResult, WeeklyPulse


@dataclass
class ChecklistItem:
    id: str
    label: str
    checked: bool
    evidence: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AcceptanceReport:
    week_ending: str
    as_of: str
    export_path: str
    dry_run: bool
    items: list[ChecklistItem] = field(default_factory=list)
    stages: list[dict[str, Any]] = field(default_factory=list)
    delivery: dict[str, Any] = field(default_factory=dict)
    pii_gate: dict[str, Any] = field(default_factory=dict)
    spot_check: dict[str, Any] = field(default_factory=dict)
    limitations: list[str] = field(default_factory=list)
    generated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    @property
    def all_checked(self) -> bool:
        return all(i.checked for i in self.items)

    @property
    def checked_count(self) -> int:
        return sum(1 for i in self.items if i.checked)

    def as_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "week_ending": self.week_ending,
            "as_of": self.as_of,
            "export_path": self.export_path,
            "dry_run": self.dry_run,
            "acceptance": {
                "checked": self.checked_count,
                "total": len(self.items),
                "all_checked": self.all_checked,
                "items": [i.as_dict() for i in self.items],
            },
            "stages": self.stages,
            "delivery": self.delivery,
            "pii_gate": self.pii_gate,
            "spot_check": self.spot_check,
            "limitations": list(self.limitations),
        }


def build_acceptance_report(
    *,
    pulse: WeeklyPulse,
    delivery: DeliveryResult,
    config: PulseConfig,
    export_path: str,
    dry_run: bool,
    stages: list[dict[str, Any]],
    pii_gate: dict[str, Any],
    ingest_kept: int,
    theme_count: int,
    lookback_weeks: int,
) -> AcceptanceReport:
    """Map problem-statement acceptance items to evidence from this run."""
    draft_ok = bool(delivery.draft_id) and delivery.status in {
        "success",
        "dry_run",
        "partial",
    }

    pii_clean = bool(pii_gate.get("clean"))
    word_ok = pulse.word_count <= config.max_words
    themes_ok = 1 <= theme_count <= config.max_themes
    top_ok = len(pulse.themes) == config.top_themes
    quotes_ok = len(pulse.quotes) == config.quote_count
    actions_ok = len(pulse.actions) == config.action_count
    window_ok = 8 <= lookback_weeks <= 12 and ingest_kept > 0

    items = [
        ChecklistItem(
            id="A1",
            label=(
                "Public Groww reviews imported for ~8–12 weeks "
                "(rating, title, text, date as available)"
            ),
            checked=window_ok,
            evidence=f"lookback={lookback_weeks}w kept={ingest_kept} export={export_path}",
        ),
        ChecklistItem(
            id="A2",
            label="Reviews sanitized (no PII in downstream artifacts)",
            checked=pii_clean,
            evidence=json.dumps(pii_gate, ensure_ascii=False),
        ),
        ChecklistItem(
            id="A3",
            label="Reviews grouped into ≤5 themes",
            checked=themes_ok,
            evidence=f"theme_count={theme_count} max={config.max_themes}",
        ),
        ChecklistItem(
            id="A4",
            label="Weekly note with top 3 themes, 3 quotes, 3 action ideas",
            checked=top_ok and quotes_ok and actions_ok,
            evidence=(
                f"themes={len(pulse.themes)} quotes={len(pulse.quotes)} "
                f"actions={len(pulse.actions)}"
            ),
        ),
        ChecklistItem(
            id="A5",
            label="Note is scannable and within ≤250 words where applicable",
            checked=word_ok,
            evidence=f"word_count={pulse.word_count} max={config.max_words}",
        ),
        ChecklistItem(
            id="A6",
            label="No PII in the note, the Doc, or the email",
            checked=pii_clean,
            evidence="pre-publish PII gate on rendered pulse (Doc/draft body source)",
        ),
        ChecklistItem(
            id="A7",
            label="Pulse written to Google Docs via MCP",
            checked=bool(delivery.doc_id)
            and delivery.status in {"success", "dry_run", "partial"},
            evidence=(
                f"status={delivery.status} doc_id={delivery.doc_id} "
                f"doc_url={delivery.doc_url} dry_run={dry_run}"
            ),
        ),
        ChecklistItem(
            id="A8",
            label="Gmail draft created via MCP (note or Doc pointer)",
            checked=draft_ok,
            evidence=(
                f"status={delivery.status} draft_id={delivery.draft_id} "
                f"recipient={delivery.recipient} dry_run={dry_run}"
            ),
        ),
    ]
    spot = {
        "top_themes": [t.name for t in pulse.themes],
        "quotes": [q.text for q in pulse.quotes],
        "actions": list(pulse.actions),
        "word_count": pulse.word_count,
        "notes": (
            "Spot-check: keyword themes; quotes are verbatim from scrubbed reviews; "
            "actions are theme-grounded templates."
        ),
    }

    limitations = [
        "Sample CSV is synthetic public-style Groww data; replace with a real public export for production.",
        "Theme clustering is keyword/catalog-based (no LLM); labels adapt to catalog + Other merge.",
        "MCP tools: create_document / create_draft (aliases docs_create, create_doc, gmail_create_draft, drafts_create).",
        "Delivery uses GROWW_MCP_INVOKE → MCP HTTP /invoke (Vercel); no custom Google OAuth/REST in this app.",
        "Gmail step is draft-only; human must send.",
        "Dry-run acceptance proves pipeline + MCP call shape without writing to Google.",
    ]

    return AcceptanceReport(
        week_ending=pulse.week_ending.isoformat(),
        as_of=pulse.week_ending.isoformat(),
        export_path=export_path,
        dry_run=dry_run,
        items=items,
        stages=stages,
        delivery={
            "status": delivery.status,
            "doc_id": delivery.doc_id,
            "doc_url": delivery.doc_url,
            "draft_id": delivery.draft_id,
            "recipient": delivery.recipient,
            "errors": list(delivery.errors),
            "local_pulse_path": delivery.local_pulse_path,
        },
        pii_gate=pii_gate,
        spot_check=spot,
        limitations=limitations,
    )


def write_acceptance_report(report: AcceptanceReport, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"acceptance-{report.week_ending}.json"
    path.write_text(json.dumps(report.as_dict(), indent=2), encoding="utf-8")
    return path


def write_acceptance_markdown(report: AcceptanceReport, output_dir: Path) -> Path:
    """Human-readable checklist next to the JSON evidence."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"acceptance-{report.week_ending}.md"
    lines = [
        f"# Phase 6 acceptance — {report.week_ending}",
        "",
        f"Generated: `{report.generated_at}`",
        f"Export: `{report.export_path}`",
        f"Mode: `{'dry-run' if report.dry_run else 'live MCP'}`",
        f"Checked: **{report.checked_count}/{len(report.items)}**",
        "",
        "## Problem-statement checklist",
        "",
    ]
    for item in report.items:
        mark = "x" if item.checked else " "
        lines.append(f"- [{mark}] **{item.id}** {item.label}")
        if item.evidence:
            lines.append(f"  - Evidence: `{item.evidence}`")
    lines.extend(
        [
            "",
            "## Spot-check",
            "",
            f"- Themes: {', '.join(report.spot_check.get('top_themes') or [])}",
            f"- Word count: {report.spot_check.get('word_count')}",
            "",
            "## Delivery",
            "",
            f"- Status: `{report.delivery.get('status')}`",
            f"- Doc: `{report.delivery.get('doc_url') or report.delivery.get('doc_id')}`",
            f"- Draft: `{report.delivery.get('draft_id')}` → `{report.delivery.get('recipient')}`",
            "",
            "## Known limitations",
            "",
        ]
    )
    for lim in report.limitations:
        lines.append(f"- {lim}")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
