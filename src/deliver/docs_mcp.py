"""Google Docs publisher — MCP tools only (no custom OAuth/REST)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from src.config import DEFAULT_CONFIG, PulseConfig
from src.deliver.mcp_client import McpClient, McpError
from src.models import WeeklyPulse

# Environment Docs MCP tool aliases (course servers may use any of these names).
DOCS_SERVER_CANDIDATES = ("google-docs", "docs")
DOCS_TOOL_CANDIDATES = ("create_document", "docs_create", "create_doc")


@dataclass
class DocPublishResult:
    doc_id: Optional[str]
    doc_url: Optional[str]
    title: str
    tool_used: str = ""


def docs_title(pulse: WeeklyPulse, config: PulseConfig | None = None) -> str:
    cfg = config or DEFAULT_CONFIG
    return cfg.docs_title_pattern.format(date=pulse.week_ending.isoformat())


def publish_pulse_doc(
    pulse: WeeklyPulse,
    client: McpClient,
    config: PulseConfig | None = None,
) -> DocPublishResult:
    """Create a Google Doc with the full pulse via Docs MCP."""
    cfg = config or DEFAULT_CONFIG
    title = docs_title(pulse, cfg)
    arguments = {
        "title": title,
        "content": pulse.rendered_text,
        "body": pulse.rendered_text,
        "text": pulse.rendered_text,
    }

    last_error: Exception | None = None
    for server in DOCS_SERVER_CANDIDATES:
        for tool in DOCS_TOOL_CANDIDATES:
            try:
                raw = client.call_tool(server, tool, arguments)
                doc_id, doc_url = _extract_doc_refs(raw)
                return DocPublishResult(
                    doc_id=doc_id,
                    doc_url=doc_url,
                    title=title,
                    tool_used=f"{server}.{tool}",
                )
            except McpError as exc:
                last_error = exc
                continue

    raise McpError(
        "Docs MCP publish failed for all known tool names "
        f"{DOCS_SERVER_CANDIDATES}/{DOCS_TOOL_CANDIDATES}. "
        f"Last error: {last_error}"
    )


def _extract_doc_refs(raw: dict[str, Any]) -> tuple[Optional[str], Optional[str]]:
    doc_id = (
        raw.get("id")
        or raw.get("doc_id")
        or raw.get("documentId")
        or raw.get("document_id")
    )
    doc_url = raw.get("url") or raw.get("doc_url") or raw.get("documentUrl")
    if doc_id and not doc_url:
        doc_url = f"https://docs.google.com/document/d/{doc_id}/edit"
    return (
        str(doc_id) if doc_id is not None else None,
        str(doc_url) if doc_url is not None else None,
    )
