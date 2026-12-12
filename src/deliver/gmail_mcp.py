"""Gmail drafter — MCP tools only; draft never auto-sent."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from src.config import DEFAULT_CONFIG, PulseConfig
from src.deliver.mcp_client import McpClient, McpError
from src.models import WeeklyPulse

GMAIL_SERVER_CANDIDATES = ("gmail", "google-gmail")
GMAIL_TOOL_CANDIDATES = ("create_draft", "gmail_create_draft", "drafts_create")


@dataclass
class DraftResult:
    draft_id: Optional[str]
    recipient: str
    subject: str
    tool_used: str = ""


def draft_subject(pulse: WeeklyPulse, config: PulseConfig | None = None) -> str:
    cfg = config or DEFAULT_CONFIG
    return cfg.docs_title_pattern.format(date=pulse.week_ending.isoformat())


def draft_body(
    pulse: WeeklyPulse,
    *,
    doc_url: Optional[str] = None,
    include_full_pulse: bool = True,
) -> str:
    """Full pulse, or short summary + Doc pointer when URL is available."""
    if include_full_pulse and not doc_url:
        return pulse.rendered_text

    themes = ", ".join(t.name for t in pulse.themes) or "(none)"
    lines = [
        f"Groww Weekly Review Pulse — {pulse.week_ending.isoformat()}",
        "",
        f"Top themes: {themes}",
        f"Word count: {pulse.word_count}",
    ]
    if doc_url:
        lines.extend(["", f"Full pulse (Google Doc): {doc_url}", ""])
        lines.append("This is a DRAFT only — do not treat as sent.")
        if include_full_pulse:
            lines.extend(["", "---", "", pulse.rendered_text])
    else:
        lines.extend(["", pulse.rendered_text])
    return "\n".join(lines).strip() + "\n"


def create_pulse_draft(
    pulse: WeeklyPulse,
    client: McpClient,
    *,
    doc_url: Optional[str] = None,
    config: PulseConfig | None = None,
) -> DraftResult:
    """Create a Gmail draft (never send) via Gmail MCP."""
    cfg = config or DEFAULT_CONFIG
    recipient = cfg.gmail_to
    subject = draft_subject(pulse, cfg)
    body = draft_body(pulse, doc_url=doc_url, include_full_pulse=True)
    arguments = {
        "to": recipient,
        "recipient": recipient,
        "subject": subject,
        "body": body,
        "text": body,
        "send": False,  # hard rule: draft only
    }

    last_error: Exception | None = None
    for server in GMAIL_SERVER_CANDIDATES:
        for tool in GMAIL_TOOL_CANDIDATES:
            try:
                raw = client.call_tool(server, tool, arguments)
                if raw.get("sent") is True:
                    raise McpError(
                        f"{server}.{tool} reported sent=true; refusing success "
                        "(draft-only rule)"
                    )
                draft_id = (
                    raw.get("id")
                    or raw.get("draft_id")
                    or raw.get("draftId")
                    or raw.get("message_id")
                )
                return DraftResult(
                    draft_id=str(draft_id) if draft_id is not None else None,
                    recipient=recipient,
                    subject=subject,
                    tool_used=f"{server}.{tool}",
                )
            except McpError as exc:
                last_error = exc
                continue

    raise McpError(
        "Gmail MCP draft failed for all known tool names "
        f"{GMAIL_SERVER_CANDIDATES}/{GMAIL_TOOL_CANDIDATES}. "
        f"Last error: {last_error}"
    )
