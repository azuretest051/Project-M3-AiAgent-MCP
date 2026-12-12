"""Phase 5 — Groq LLM orchestrates Docs/Gmail MCP tool calls.

Uses model ``openai/gpt-oss-120b`` (Groq). Themes stay keyword-based (no LLM).
Google Docs/Gmail still go through MCP tools only — no custom Google OAuth/REST.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Optional

from src.config import DEFAULT_CONFIG, PulseConfig
from src.deliver.docs_mcp import docs_title, publish_pulse_doc
from src.deliver.gmail_mcp import create_pulse_draft, draft_body, draft_subject
from src.deliver.mcp_client import McpClient, McpError
from src.models import WeeklyPulse

GROQ_MODEL_DEFAULT = "openai/gpt-oss-120b"

DELIVERY_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "create_google_doc",
            "description": (
                "Create or update a Google Doc via Docs MCP with the FULL weekly "
                "pulse text (verbatim). Call this before the Gmail draft."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "Document title, e.g. Groww Weekly Pulse — YYYY-MM-DD",
                    },
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_gmail_draft",
            "description": (
                "Create a Gmail DRAFT only (never send) via Gmail MCP. Prefer a short "
                "summary plus the Google Doc URL when available."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "to": {
                        "type": "string",
                        "description": "Recipient email or 'me'",
                    },
                    "subject": {"type": "string"},
                    "body": {
                        "type": "string",
                        "description": "Draft body: summary + Doc link, or full pulse",
                    },
                },
                "required": ["to", "subject", "body"],
            },
        },
    },
]


@dataclass
class GroqDeliveryState:
    doc_id: Optional[str] = None
    doc_url: Optional[str] = None
    draft_id: Optional[str] = None
    recipient: str = "me"
    doc_ok: bool = False
    draft_ok: bool = False
    errors: list[str] = field(default_factory=list)
    tool_trace: list[dict[str, Any]] = field(default_factory=list)
    model: str = GROQ_MODEL_DEFAULT


class GroqDeliveryError(RuntimeError):
    """Groq client / API failure during delivery orchestration."""


def deliver_with_groq(
    pulse: WeeklyPulse,
    client: McpClient,
    *,
    config: PulseConfig | None = None,
    api_key: str | None = None,
    max_rounds: int = 6,
) -> GroqDeliveryState:
    """Run a short Groq tool-calling loop that invokes Docs/Gmail MCP tools."""
    cfg = config or DEFAULT_CONFIG
    key = (api_key or os.environ.get("GROQ_API_KEY") or "").strip()
    if not key:
        raise GroqDeliveryError(
            "GROQ_API_KEY is not set. Export it or pass --deterministic to skip Groq."
        )

    try:
        from groq import Groq
    except ImportError as exc:
        raise GroqDeliveryError(
            "groq package missing. Run: pip install -r requirements.txt"
        ) from exc

    state = GroqDeliveryState(recipient=cfg.gmail_to, model=cfg.groq_model)
    groq = Groq(api_key=key)

    system = (
        "You are the Groww Weekly Pulse delivery agent.\n"
        "Rules:\n"
        "1. Call create_google_doc FIRST with the correct title.\n"
        "2. Then call create_gmail_draft with send=false semantics (draft only).\n"
        "3. Do NOT invent user quotes or change the pulse body — the Doc content "
        "is injected by the tool runtime from the composed pulse.\n"
        "4. Gmail body may be a short stakeholder summary + Doc URL once the Doc exists.\n"
        "5. Stop after both tools succeed. Never ask to send the email."
    )
    user = (
        f"Deliver this weekly pulse.\n"
        f"week_ending: {pulse.week_ending.isoformat()}\n"
        f"suggested_title: {docs_title(pulse, cfg)}\n"
        f"gmail_to: {cfg.gmail_to}\n"
        f"themes: {', '.join(t.name for t in pulse.themes)}\n"
        f"word_count: {pulse.word_count}\n\n"
        f"Pulse preview (truncated):\n{pulse.rendered_text[:1200]}\n"
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]

    for _ in range(max_rounds):
        try:
            completion = groq.chat.completions.create(
                model=cfg.groq_model,
                messages=messages,
                tools=DELIVERY_TOOLS,
                tool_choice="auto",
                temperature=0.2,
                max_completion_tokens=1024,
                reasoning_effort=cfg.groq_reasoning_effort,
            )
        except Exception as exc:  # noqa: BLE001 — surface Groq SDK/API errors clearly
            raise GroqDeliveryError(f"Groq API call failed: {exc}") from exc

        choice = completion.choices[0].message
        tool_calls = list(choice.tool_calls or [])

        assistant_msg: dict[str, Any] = {
            "role": "assistant",
            "content": choice.content or "",
        }
        if tool_calls:
            assistant_msg["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments or "{}",
                    },
                }
                for tc in tool_calls
            ]
        messages.append(assistant_msg)

        if not tool_calls:
            break

        for tc in tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            result = _run_tool(name, args, pulse=pulse, client=client, config=cfg, state=state)
            state.tool_trace.append({"tool": name, "arguments": args, "result": result})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result),
                }
            )

        if state.doc_ok and state.draft_ok:
            break

    if not state.doc_ok and not state.errors:
        state.errors.append("Groq finished without successfully creating a Google Doc")
    if state.doc_ok and not state.draft_ok and not any("gmail" in e for e in state.errors):
        state.errors.append("Groq finished without successfully creating a Gmail draft")

    return state


def _run_tool(
    name: str,
    args: dict[str, Any],
    *,
    pulse: WeeklyPulse,
    client: McpClient,
    config: PulseConfig,
    state: GroqDeliveryState,
) -> dict[str, Any]:
    if name == "create_google_doc":
        # Integrity: always publish verbatim composed pulse (ignore any LLM body).
        title = str(args.get("title") or docs_title(pulse, config))
        try:
            # Temporarily override title via a thin wrapper: publish uses docs_title().
            # Call MCP through publish_pulse_doc; title comes from config pattern.
            # If the model supplied a title, prefer it only if non-empty and contains date.
            forced = pulse
            if title and pulse.week_ending.isoformat() in title:
                # publish_pulse_doc uses docs_title() — patch by creating a one-off config
                pattern = title.replace(pulse.week_ending.isoformat(), "{date}")
                from dataclasses import replace

                cfg = replace(config, docs_title_pattern=pattern)
            else:
                cfg = config
            doc = publish_pulse_doc(forced, client, cfg)
            state.doc_id = doc.doc_id
            state.doc_url = doc.doc_url
            state.doc_ok = True
            return {
                "ok": True,
                "doc_id": doc.doc_id,
                "doc_url": doc.doc_url,
                "title": doc.title,
                "note": "content=verbatim rendered_text",
            }
        except McpError as exc:
            state.errors.append(f"docs: {exc}")
            return {"ok": False, "error": str(exc)}

    if name == "create_gmail_draft":
        to = str(args.get("to") or config.gmail_to)
        subject = str(args.get("subject") or draft_subject(pulse, config))
        body = str(args.get("body") or "").strip()
        if not body:
            body = draft_body(pulse, doc_url=state.doc_url, include_full_pulse=False)
        # Ensure draft-only and Doc pointer when we have a URL.
        if state.doc_url and state.doc_url not in body:
            body = body.rstrip() + f"\n\nFull pulse (Google Doc): {state.doc_url}\n"
        body = body.rstrip() + "\n\n(This is a DRAFT only — do not send automatically.)\n"

        from dataclasses import replace

        cfg = replace(config, gmail_to=to)
        # create_pulse_draft builds its own body — call MCP draft tool via a local path
        try:
            raw = _create_draft_raw(
                client,
                to=to,
                subject=subject,
                body=body,
            )
            draft_id = (
                raw.get("id")
                or raw.get("draft_id")
                or raw.get("draftId")
                or raw.get("message_id")
            )
            if raw.get("sent") is True:
                raise McpError("tool reported sent=true; draft-only rule violated")
            state.draft_id = str(draft_id) if draft_id is not None else None
            state.recipient = to
            state.draft_ok = True
            return {
                "ok": True,
                "draft_id": state.draft_id,
                "recipient": to,
                "subject": subject,
                "sent": False,
            }
        except McpError as exc:
            # Fallback: try the standard helper (full pulse body)
            try:
                draft = create_pulse_draft(
                    pulse, client, doc_url=state.doc_url, config=cfg
                )
                state.draft_id = draft.draft_id
                state.recipient = draft.recipient
                state.draft_ok = True
                return {
                    "ok": True,
                    "draft_id": draft.draft_id,
                    "recipient": draft.recipient,
                    "fallback": "create_pulse_draft",
                    "sent": False,
                }
            except McpError as exc2:
                state.errors.append(f"gmail: {exc2}")
                return {"ok": False, "error": str(exc2), "prior": str(exc)}

    return {"ok": False, "error": f"unknown tool: {name}"}


def _create_draft_raw(
    client: McpClient,
    *,
    to: str,
    subject: str,
    body: str,
) -> dict[str, Any]:
    from src.deliver.gmail_mcp import GMAIL_SERVER_CANDIDATES, GMAIL_TOOL_CANDIDATES

    arguments = {
        "to": to,
        "recipient": to,
        "subject": subject,
        "body": body,
        "text": body,
        "send": False,
    }
    last_error: Exception | None = None
    for server in GMAIL_SERVER_CANDIDATES:
        for tool in GMAIL_TOOL_CANDIDATES:
            try:
                return client.call_tool(server, tool, arguments)
            except McpError as exc:
                last_error = exc
                continue
    raise McpError(f"Gmail MCP draft failed: {last_error}")
