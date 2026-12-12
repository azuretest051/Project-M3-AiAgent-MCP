"""PII pattern redaction for review title/text."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

REDACTED = "[redacted]"

# Identity / reviewer columns that must never be forwarded (ingest already omits these).
IDENTITY_COLUMNS = frozenset(
    {
        "user",
        "username",
        "user_name",
        "userName",
        "author",
        "author_name",
        "reviewer",
        "reviewer_name",
        "display_name",
        "displayName",
        "email",
        "email_address",
        "phone",
        "phone_number",
        "mobile",
        "device_id",
        "deviceId",
        "android_id",
        "advertising_id",
        "gaid",
        "idfa",
        "account_id",
        "accountId",
        "user_id",
        "userId",
        "uid",
    }
)

_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "email",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    ),
    (
        "handle",
        re.compile(r"(?<!\w)@[A-Za-z0-9_]{2,30}\b"),
    ),
    (
        "uuid",
        re.compile(
            r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
            r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
        ),
    ),
    (
        "device_or_hex_id",
        re.compile(r"\b(?:device|android|gaid|idfa)[:\s\-]*[0-9a-fA-F\-]{8,}\b", re.I),
    ),
    (
        "long_hex",
        re.compile(r"\b[0-9a-fA-F]{16,}\b"),
    ),
    (
        "account_or_order_id",
        # Long digit runs that look like account/order refs (8+ digits).
        # Runs before phone so bare IDs are not mislabeled as phones.
        re.compile(r"\b\d{8,}\b"),
    ),
    (
        "phone",
        # Prefer explicit phone shapes: +country and/or separators/parentheses.
        re.compile(
            r"(?<!\w)\+\d{1,3}(?:[\s\-]*\d){8,12}(?!\w)"
            r"|(?<!\w)\(?\d{2,4}\)[\s\-]*\d{3,5}[\s\-]?\d{4,6}(?!\w)"
            r"|(?<!\w)\d{2,4}[\s\-]+\d{3,5}[\s\-]+\d{4,6}(?!\w)"
        ),
    ),
)


@dataclass
class ScrubResult:
    text: str
    redactions: dict[str, int] = field(default_factory=dict)

    def total_redactions(self) -> int:
        return sum(self.redactions.values())


def scrub_text(value: str | None) -> ScrubResult:
    """Redact in-text PII; returns scrubbed text and per-pattern counts."""
    if value is None:
        return ScrubResult(text="")

    text = value
    counts: dict[str, int] = {}

    for name, pattern in _PATTERNS:
        text, n = pattern.subn(REDACTED, text)
        if n:
            counts[name] = counts.get(name, 0) + n

    # Collapse repeated redaction tokens / excess whitespace
    text = re.sub(rf"(?:{re.escape(REDACTED)}\s*){{2,}}", f"{REDACTED} ", text)
    text = re.sub(rf"\+\s*{re.escape(REDACTED)}", REDACTED, text)
    text = re.sub(r"[ \t]{2,}", " ", text).strip()

    return ScrubResult(text=text, redactions=counts)


def is_useless_body(text: str) -> bool:
    """True when body has no usable content after scrubbing."""
    if not text or not text.strip():
        return True
    residual = text.replace(REDACTED, " ")
    residual = re.sub(r"[^\w]+", " ", residual, flags=re.UNICODE).strip()
    return len(residual) < 3


def merge_redaction_counts(*count_maps: dict[str, int]) -> dict[str, int]:
    merged: dict[str, int] = {}
    for counts in count_maps:
        for key, value in counts.items():
            merged[key] = merged.get(key, 0) + value
    return merged
