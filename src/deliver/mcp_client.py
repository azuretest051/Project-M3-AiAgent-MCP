"""MCP tool client abstractions (no custom Google OAuth/REST).

Delivery talks to environment Docs/Gmail MCP servers only. When those servers
are not wired, callers get a clear error (or use dry-run).
"""

from __future__ import annotations

import json
import os
import subprocess
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


class McpError(RuntimeError):
    """MCP unavailable or tool call failed."""


class McpClient(Protocol):
    def call_tool(
        self, server: str, tool: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        """Invoke an MCP tool; return a JSON-object result."""


@dataclass
class RecordedCall:
    server: str
    tool: str
    arguments: dict[str, Any]
    result: dict[str, Any]


@dataclass
class DryRunMcpClient:
    """Records intended MCP calls and returns synthetic ids (local-only)."""

    calls: list[RecordedCall] = field(default_factory=list)

    def call_tool(
        self, server: str, tool: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        token = uuid.uuid4().hex[:12]
        if server in {"google-docs", "docs"} and tool in {
            "create_document",
            "docs_create",
            "create_doc",
        }:
            result = {
                "id": f"dry-doc-{token}",
                "url": f"https://docs.google.com/document/d/dry-doc-{token}/edit",
                "dry_run": True,
            }
        elif server in {"gmail", "google-gmail"} and tool in {
            "create_draft",
            "gmail_create_draft",
            "drafts_create",
        }:
            result = {"id": f"dry-draft-{token}", "dry_run": True, "sent": False}
        else:
            result = {"id": f"dry-{token}", "dry_run": True}
        self.calls.append(
            RecordedCall(server=server, tool=tool, arguments=arguments, result=result)
        )
        return result


@dataclass
class UnavailableMcpClient:
    """Loud failure when Docs/Gmail MCP servers are not configured."""

    reason: str = (
        "Docs/Gmail MCP servers are not available in this environment. "
        "Configure GROWW_MCP_INVOKE or use --dry-run. Local pulse is retained."
    )

    def call_tool(
        self, server: str, tool: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        raise McpError(
            f"MCP unavailable for {server}.{tool}: {self.reason}"
        )


@dataclass
class CommandMcpClient:
    """Invoke MCP tools via an external bridge command (MCP-first, no Google SDK).

    Env: GROWW_MCP_INVOKE — command that reads one JSON object on stdin:
      {"server": "...", "tool": "...", "arguments": {...}}
    and prints one JSON object on stdout (tool result).
    """

    command: str

    def call_tool(
        self, server: str, tool: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        # ensure_ascii=True keeps payload ASCII-safe for Windows cp1252 consoles;
        # UTF-8 bytes are still sent explicitly below for ★ and other pulse chars.
        payload = json.dumps(
            {"server": server, "tool": tool, "arguments": arguments},
            ensure_ascii=False,
        )
        env = os.environ.copy()
        env.setdefault("PYTHONIOENCODING", "utf-8")
        # Node / many CLIs honor these for stdin UTF-8 on Windows.
        env.setdefault("LANG", "en_US.UTF-8")
        try:
            completed = subprocess.run(
                self.command,
                input=payload.encode("utf-8"),
                capture_output=True,
                shell=True,
                check=False,
                timeout=120,
                env=env,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise McpError(f"MCP bridge failed to start: {exc}") from exc

        stdout = (completed.stdout or b"").decode("utf-8", errors="replace")
        stderr = (completed.stderr or b"").decode("utf-8", errors="replace")
        if completed.returncode != 0:
            err = (stderr or stdout).strip()
            raise McpError(
                f"MCP bridge exited {completed.returncode} for {server}.{tool}: {err}"
            )
        raw = stdout.strip()
        if not raw:
            raise McpError(f"MCP bridge returned empty stdout for {server}.{tool}")
        try:
            result = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise McpError(
                f"MCP bridge returned non-JSON for {server}.{tool}: {raw[:200]}"
            ) from exc
        if not isinstance(result, dict):
            raise McpError(f"MCP bridge result must be a JSON object for {server}.{tool}")
        if result.get("error"):
            raise McpError(f"MCP tool error {server}.{tool}: {result['error']}")
        return result


def build_mcp_client(*, dry_run: bool = False) -> McpClient:
    """Select client: dry-run, env bridge, or unavailable."""
    if dry_run:
        return DryRunMcpClient()
    invoke = os.environ.get("GROWW_MCP_INVOKE", "").strip()
    if invoke:
        return CommandMcpClient(command=invoke)
    return UnavailableMcpClient()


def dump_recorded_calls(client: McpClient, path: Path) -> None:
    """Persist dry-run call log for inspection / retry evidence."""
    if not isinstance(client, DryRunMcpClient):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [
        {
            "server": c.server,
            "tool": c.tool,
            "arguments": c.arguments,
            "result": c.result,
        }
        for c in client.calls
    ]
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
