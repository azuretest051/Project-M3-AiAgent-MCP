"""Phase 5 — Docs / Gmail MCP delivery (optional Groq orchestration)."""

from src.deliver.deliver import (
    DeliverStats,
    deliver_pulse,
    delivery_public_dict,
    write_delivery_receipt,
)
from src.deliver.docs_mcp import DOCS_SERVER_CANDIDATES, DOCS_TOOL_CANDIDATES, publish_pulse_doc
from src.deliver.gmail_mcp import (
    GMAIL_SERVER_CANDIDATES,
    GMAIL_TOOL_CANDIDATES,
    create_pulse_draft,
)
from src.deliver.groq_agent import GROQ_MODEL_DEFAULT, GroqDeliveryError, deliver_with_groq
from src.deliver.mcp_client import McpError, build_mcp_client

__all__ = [
    "DOCS_SERVER_CANDIDATES",
    "DOCS_TOOL_CANDIDATES",
    "DeliverStats",
    "GMAIL_SERVER_CANDIDATES",
    "GMAIL_TOOL_CANDIDATES",
    "GROQ_MODEL_DEFAULT",
    "GroqDeliveryError",
    "McpError",
    "build_mcp_client",
    "create_pulse_draft",
    "deliver_pulse",
    "deliver_with_groq",
    "delivery_public_dict",
    "publish_pulse_doc",
    "write_delivery_receipt",
]
