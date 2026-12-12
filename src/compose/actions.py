"""Theme-grounded action ideas (rule-based; no LLM).

Each action is a concrete next step tied to a Groww product theme.
Theme names match `src.cluster.catalog.THEME_CATALOG` (adapted to clean reviews).
"""

from __future__ import annotations

from src.models import Theme

# Specific actions per catalog theme — not generic advice.
_ACTION_BY_THEME: dict[str, tuple[str, ...]] = {
    "KYC": (
        "Product: show explicit KYC rejection reasons and a live status/ETA after Aadhaar/PAN upload.",
        "Support: publish a short KYC troubleshooting playbook for the top rejection codes.",
        "Eng: harden the document-camera step and add crash breadcrumbs for Android KYC failures.",
    ),
    "Payments": (
        "Product: add a clear post-UPI state (success / pending / reversed) with amount and timestamp.",
        "Payments: investigate bank-linking and SIP autopay failure rates; surface a recoverable retry path.",
        "Support: give agents a deposit-trace checklist so UPI reversals are explainable in one reply.",
    ),
    "Withdrawals": (
        "Product: show withdrawal/payout ETA and failure reason in-app instead of silent pending states.",
        "Ops: audit MF redeem and bank-payout SLAs against promised timelines this week.",
        "Support: add a withdrawal-status macro with expected windows and escalation triggers.",
    ),
    "Portfolio & statements": (
        "Product: align portfolio day-change vs overall returns labels with statement totals.",
        "Design: simplify statement PDF layout for scanability (totals first, then holdings).",
        "Education: add inline NAV/units help for first-time mutual fund investors.",
    ),
    "Onboarding & app experience": (
        "Product: cut redundant signup fields after OTP and shorten steps to first portfolio view.",
        "Growth: surface mutual fund / IPO discovery earlier with clearer allotment confirmation copy.",
        "Eng: fix orders-page freezes during peak market hours and track force-close rate.",
    ),
    # Legacy aliases if older cluster artifacts appear
    "Statements / portfolio": (
        "Product: align portfolio day-change vs overall returns labels with statement totals.",
        "Design: simplify statement PDF layout for scanability (totals first, then holdings).",
        "Education: add inline NAV/units help for first-time mutual fund investors.",
    ),
    "Onboarding": (
        "Product: cut redundant signup fields after OTP and shorten steps to first portfolio view.",
        "Growth: surface mutual fund discovery earlier in the first-run path.",
        "Eng: track drop-off by onboarding step and fix the highest-abandon screen this sprint.",
    ),
}

_FALLBACK_ACTIONS: tuple[str, ...] = (
    "Product: triage the top theme this week with a single owner and a measurable fix target.",
    "Support: tag new tickets against the top themes so volume trends are visible next pulse.",
    "Leadership: review theme prominence with Product and Support in the weekly ops sync.",
)


def actions_for_themes(themes: list[Theme], count: int = 3) -> list[str]:
    """Return exactly `count` concrete actions grounded in the given themes."""
    if count <= 0:
        return []

    actions: list[str] = []
    used: set[str] = set()

    # One primary action per theme (coverage across top themes).
    for theme in themes:
        pool = _ACTION_BY_THEME.get(theme.name, ())
        for candidate in pool:
            if candidate not in used:
                actions.append(candidate)
                used.add(candidate)
                break
        if len(actions) >= count:
            return actions[:count]

    # Fill remaining from theme pools, then fallbacks.
    for theme in themes:
        for candidate in _ACTION_BY_THEME.get(theme.name, ()):
            if candidate not in used:
                actions.append(candidate)
                used.add(candidate)
            if len(actions) >= count:
                return actions[:count]

    for candidate in _FALLBACK_ACTIONS:
        if candidate not in used:
            actions.append(candidate)
            used.add(candidate)
        if len(actions) >= count:
            break

    return actions[:count]
