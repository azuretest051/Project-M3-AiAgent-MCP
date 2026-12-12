"""Pre-publish PII scan for composed pulse artifacts (Phase 6)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.models import WeeklyPulse
from src.sanitize.pii import REDACTED, scrub_text


class PiiGateError(RuntimeError):
    """Pulse still contains patterns that look like PII."""


@dataclass
class PiiFinding:
    field: str
    kind: str
    count: int

    def as_dict(self) -> dict[str, Any]:
        return {"field": self.field, "kind": self.kind, "count": self.count}


@dataclass
class PiiScanResult:
    clean: bool
    findings: list[PiiFinding] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "clean": self.clean,
            "findings": [f.as_dict() for f in self.findings],
        }


def scan_text_for_pii(label: str, text: str) -> list[PiiFinding]:
    """Re-run scrubber; any new redactions mean residual PII-like spans."""
    if not text:
        return []
    # Already-redacted placeholders are fine; ignore them for detection.
    probe = text.replace(REDACTED, " ")
    result = scrub_text(probe)
    findings: list[PiiFinding] = []
    for kind, count in result.redactions.items():
        if count:
            findings.append(PiiFinding(field=label, kind=kind, count=count))
    return findings


def scan_pulse_for_pii(pulse: WeeklyPulse) -> PiiScanResult:
    findings: list[PiiFinding] = []
    findings.extend(scan_text_for_pii("rendered_text", pulse.rendered_text))
    for i, quote in enumerate(pulse.quotes):
        findings.extend(scan_text_for_pii(f"quote[{i}]", quote.text))
    for i, action in enumerate(pulse.actions):
        findings.extend(scan_text_for_pii(f"action[{i}]", action))
    for i, theme in enumerate(pulse.themes):
        findings.extend(scan_text_for_pii(f"theme[{i}].summary", theme.summary))
    return PiiScanResult(clean=not findings, findings=findings)


def assert_pulse_pii_free(pulse: WeeklyPulse) -> PiiScanResult:
    """Block Docs/Gmail publish when residual PII-like patterns remain."""
    result = scan_pulse_for_pii(pulse)
    if not result.clean:
        parts = [f"{f.field}:{f.kind}x{f.count}" for f in result.findings]
        raise PiiGateError(
            "PII gate failed — refuse publish. Findings: " + ", ".join(parts)
        )
    return result
