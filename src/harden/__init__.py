"""Phase 6 — hardening helpers (PII gate, acceptance evidence)."""

from src.harden.acceptance import (
    AcceptanceReport,
    build_acceptance_report,
    write_acceptance_markdown,
    write_acceptance_report,
)
from src.harden.pii_gate import PiiGateError, assert_pulse_pii_free, scan_pulse_for_pii

__all__ = [
    "AcceptanceReport",
    "PiiGateError",
    "assert_pulse_pii_free",
    "build_acceptance_report",
    "scan_pulse_for_pii",
    "write_acceptance_markdown",
    "write_acceptance_report",
]
