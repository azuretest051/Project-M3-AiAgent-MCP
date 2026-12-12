"""Logical configuration defaults (Architecture §13 / Phase 0)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class PulseConfig:
    """Runtime knobs for the weekly pulse pipeline."""

    app_package: str = "com.nextbillion.groww"
    product_name: str = "Groww"
    lookback_weeks: int = 10  # within allowed 8–12 range
    max_themes: int = 5
    top_themes: int = 3
    quote_count: int = 3
    action_count: int = 3
    max_words: int = 250
    min_review_words: int = 8  # drop bodies shorter than this after emoji strip
    english_only: bool = True  # drop non-English reviews
    docs_title_pattern: str = "Groww Weekly Pulse — {date}"
    gmail_to: str = "me"  # self / alias; override via env or local config later
    # Phase 5 — Groq orchestrates Docs/Gmail MCP tool calls (not used for theming).
    groq_model: str = "openai/gpt-oss-120b"
    groq_reasoning_effort: str = "low"  # keep delivery cheap; themes stay keyword-based
    reviews_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "reviews")
    output_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "output")
    template_path: Path = field(
        default_factory=lambda: PROJECT_ROOT / "templates" / "weekly_pulse.md"
    )


DEFAULT_CONFIG = PulseConfig()
