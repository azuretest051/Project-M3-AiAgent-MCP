"""Groww-oriented theme keyword catalog for rule-based clustering.

Seeded from Architecture §6.3, then adapted to language in the clean public
review export (Phase 3: prefer labels that match actual review wording).

Matching uses case-insensitive substring / word-boundary checks in
`themes.py`. Prefer multi-word phrases from real reviews over bare tokens.
"""

from __future__ import annotations

from dataclasses import dataclass


OTHER_THEME = "Other"


@dataclass(frozen=True)
class ThemeDefinition:
    name: str
    description: str
    # Multi-word / distinctive phrases (stronger weight).
    phrases: tuple[str, ...] = ()
    # Single tokens matched on word boundaries (weaker unless listed strong).
    keywords: tuple[str, ...] = ()
    # Tokens that alone are enough to assign this theme.
    strong_keywords: tuple[str, ...] = ()


# Order is the tie-break priority when scores are equal (product urgency first).
# Hard cap remains ≤5 themes (config.max_themes).
THEME_CATALOG: tuple[ThemeDefinition, ...] = (
    ThemeDefinition(
        name="KYC",
        description="Identity verification, Aadhaar/PAN uploads, and KYC delays",
        phrases=(
            "identity verification",
            "document upload",
            "document camera",
            "aadhaar upload",
            "aadhaar photo",
            "finish kyc",
            "complete kyc",
            "kyc speed",
            "kyc stuck",
            "kyc failed",
            "kyc pending",
        ),
        keywords=("verification", "upload"),
        strong_keywords=("kyc", "aadhaar", "aadhar", "pan"),
    ),
    ThemeDefinition(
        name="Payments",
        description="UPI deposits, bank linking, autopay, charges, and fund adds",
        phrases=(
            "add money",
            "adding funds",
            "add funds",
            "bank linking",
            "payment timed out",
            "upi payment",
            "upi money",
            "money was added",
            "balance updated",
            "bank sms",
        ),
        keywords=("deposit", "deposits", "charges", "fees", "debited", "reversed", "autopay"),
        strong_keywords=("upi", "payment", "payments"),
    ),
    ThemeDefinition(
        name="Withdrawals",
        description="Withdrawals, bank payouts, MF redeem, and cash-out tracking",
        phrases=(
            "bank payout",
            "cash-out",
            "cash out",
            "selling shares",
            "bank credited",
            "withdrawal failed",
            "withdrawal pending",
            "redeeming mutual",
        ),
        keywords=("payout", "payouts", "redeem", "redeeming", "t+2"),
        strong_keywords=("withdrawal", "withdrawals", "withdraw"),
    ),
    ThemeDefinition(
        name="Portfolio & statements",
        description="Holdings, P&L/returns clarity, NAV, and statement accuracy",
        phrases=(
            "portfolio screen",
            "portfolio charts",
            "day change",
            "overall returns",
            "monthly statement",
            "statement totals",
            "nav history",
            "total invested",
            "mutual fund units",
            "holdings view",
        ),
        keywords=("holdings", "holding", "statement", "statements", "returns", "charts", "units"),
        strong_keywords=("portfolio", "nav", "p&l"),
    ),
    ThemeDefinition(
        name="Onboarding & app experience",
        description="Signup/OTP, first-run UX, IPO apply, and trading/app stability",
        phrases=(
            "account creation",
            "first-time onboarding",
            "first time onboarding",
            "started investing",
            "mutual fund discovery",
            "ipo apply",
            "orders page",
            "placing a trade",
            "force close",
            "sign up",
            "new users",
            "new user",
        ),
        keywords=(
            "onboarding",
            "signup",
            "otp",
            "allotment",
            "ipo",
            "freezes",
            "freeze",
        ),
        strong_keywords=("onboarding", "signup", "otp"),
    ),
)


CATALOG_BY_NAME: dict[str, ThemeDefinition] = {t.name: t for t in THEME_CATALOG}
