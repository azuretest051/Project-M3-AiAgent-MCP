"""Phase 5 — Deliver WeeklyPulse to Docs + Gmail via MCP (optional Groq orchestration)."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

from src.config import DEFAULT_CONFIG, PulseConfig
from src.deliver.docs_mcp import publish_pulse_doc
from src.deliver.gmail_mcp import create_pulse_draft
from src.deliver.groq_agent import GroqDeliveryError, deliver_with_groq
from src.deliver.mcp_client import (
    DryRunMcpClient,
    McpClient,
    McpError,
    build_mcp_client,
    dump_recorded_calls,
)
from src.harden.pii_gate import PiiGateError, assert_pulse_pii_free
from src.models import DeliveryResult, WeeklyPulse


@dataclass
class DeliverStats:
    status: str = "failed"
    doc_ok: bool = False
    draft_ok: bool = False
    dry_run: bool = False
    orchestrator: str = "deterministic"  # deterministic | groq
    groq_model: Optional[str] = None
    errors: list[str] = field(default_factory=list)
    local_pulse_path: Optional[str] = None
    mcp_log_path: Optional[str] = None
    tool_trace: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def deliver_pulse(
    pulse: WeeklyPulse,
    *,
    config: PulseConfig | None = None,
    client: McpClient | None = None,
    dry_run: bool = False,
    local_pulse_path: Path | str | None = None,
    use_groq: bool | None = None,
) -> tuple[DeliveryResult, DeliverStats]:
    """Publish Doc then create Gmail draft. Local pulse path is always retained.

    Orchestration:
      - use_groq=True (default when GROQ_API_KEY is set): Groq ``openai/gpt-oss-120b``
        chooses/order MCP tool calls; Doc body remains verbatim composed pulse.
      - use_groq=False: deterministic Docs-then-Gmail path (no LLM tokens).

    Status:
      - success / dry_run / partial / failed
    """
    cfg = config or DEFAULT_CONFIG
    mcp = client or build_mcp_client(dry_run=dry_run)
    stats = DeliverStats(dry_run=isinstance(mcp, DryRunMcpClient) or dry_run)

    pulse_path = Path(local_pulse_path) if local_pulse_path else None
    if pulse_path is not None:
        stats.local_pulse_path = str(pulse_path)

    # Phase 6 — refuse publish when residual PII-like patterns remain.
    try:
        assert_pulse_pii_free(pulse)
    except PiiGateError as exc:
        stats.errors = [f"pii_gate: {exc}"]
        stats.status = "failed"
        return (
            DeliveryResult(
                doc_id=None,
                doc_url=None,
                draft_id=None,
                recipient=cfg.gmail_to,
                status="failed",
                errors=list(stats.errors),
                local_pulse_path=stats.local_pulse_path,
            ),
            stats,
        )

    groq_enabled = _resolve_use_groq(use_groq)
    if groq_enabled:
        return _deliver_via_groq(pulse, mcp, cfg, stats)

    return _deliver_deterministic(pulse, mcp, cfg, stats)


def delivery_public_dict(result: DeliveryResult) -> dict[str, Any]:
    return {
        "doc_id": result.doc_id,
        "doc_url": result.doc_url,
        "draft_id": result.draft_id,
        "recipient": result.recipient,
        "status": result.status,
        "errors": list(result.errors),
        "local_pulse_path": result.local_pulse_path,
    }


def write_delivery_receipt(
    result: DeliveryResult,
    stats: DeliverStats,
    output_dir: Path,
    week_ending: str,
) -> Path:
    """Persist delivery receipt next to the local pulse for retry evidence."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"delivery-{week_ending}.json"
    payload = {
        "delivery": delivery_public_dict(result),
        "stats": stats.as_dict(),
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def _resolve_use_groq(use_groq: bool | None) -> bool:
    if use_groq is not None:
        return use_groq
    return bool(os.environ.get("GROQ_API_KEY", "").strip())


def _deliver_via_groq(
    pulse: WeeklyPulse,
    mcp: McpClient,
    cfg: PulseConfig,
    stats: DeliverStats,
) -> tuple[DeliveryResult, DeliverStats]:
    stats.orchestrator = "groq"
    stats.groq_model = cfg.groq_model
    try:
        state = deliver_with_groq(pulse, mcp, config=cfg)
    except GroqDeliveryError as exc:
        stats.errors = [f"groq: {exc}"]
        stats.status = "failed"
        _maybe_dump_mcp_log(mcp, cfg, pulse, stats)
        return (
            DeliveryResult(
                doc_id=None,
                doc_url=None,
                draft_id=None,
                recipient=cfg.gmail_to,
                status="failed",
                errors=list(stats.errors),
                local_pulse_path=stats.local_pulse_path,
            ),
            stats,
        )

    stats.doc_ok = state.doc_ok
    stats.draft_ok = state.draft_ok
    stats.errors = list(state.errors)
    stats.tool_trace = list(state.tool_trace)
    stats.status = _status(stats)
    _maybe_dump_mcp_log(mcp, cfg, pulse, stats)

    return (
        DeliveryResult(
            doc_id=state.doc_id,
            doc_url=state.doc_url,
            draft_id=state.draft_id,
            recipient=state.recipient,
            status=stats.status,
            errors=list(stats.errors),
            local_pulse_path=stats.local_pulse_path,
        ),
        stats,
    )


def _deliver_deterministic(
    pulse: WeeklyPulse,
    mcp: McpClient,
    cfg: PulseConfig,
    stats: DeliverStats,
) -> tuple[DeliveryResult, DeliverStats]:
    stats.orchestrator = "deterministic"
    errors: list[str] = []
    doc_id: Optional[str] = None
    doc_url: Optional[str] = None
    draft_id: Optional[str] = None
    recipient = cfg.gmail_to

    try:
        doc = publish_pulse_doc(pulse, mcp, cfg)
        doc_id, doc_url = doc.doc_id, doc.doc_url
        stats.doc_ok = True
    except McpError as exc:
        errors.append(f"docs: {exc}")
        stats.errors = list(errors)
        stats.status = "dry_run" if stats.dry_run else "failed"
        _maybe_dump_mcp_log(mcp, cfg, pulse, stats)
        return (
            DeliveryResult(
                doc_id=None,
                doc_url=None,
                draft_id=None,
                recipient=recipient,
                status=stats.status,
                errors=list(errors),
                local_pulse_path=stats.local_pulse_path,
            ),
            stats,
        )

    try:
        draft = create_pulse_draft(pulse, mcp, doc_url=doc_url, config=cfg)
        draft_id = draft.draft_id
        recipient = draft.recipient
        stats.draft_ok = True
    except McpError as exc:
        errors.append(f"gmail: {exc}")

    stats.errors = list(errors)
    stats.status = _status(stats)
    _maybe_dump_mcp_log(mcp, cfg, pulse, stats)

    return (
        DeliveryResult(
            doc_id=doc_id,
            doc_url=doc_url,
            draft_id=draft_id,
            recipient=recipient,
            status=stats.status,
            errors=list(errors),
            local_pulse_path=stats.local_pulse_path,
        ),
        stats,
    )


def _status(stats: DeliverStats) -> str:
    if stats.doc_ok and stats.draft_ok:
        return "dry_run" if stats.dry_run else "success"
    if stats.doc_ok and not stats.draft_ok:
        return "partial"
    return "failed"


def _maybe_dump_mcp_log(
    client: McpClient,
    config: PulseConfig,
    pulse: WeeklyPulse,
    stats: DeliverStats,
) -> None:
    if not isinstance(client, DryRunMcpClient):
        return
    log_path = config.output_dir / f"mcp-dry-run-{pulse.week_ending.isoformat()}.json"
    dump_recorded_calls(client, log_path)
    stats.mcp_log_path = str(log_path)
