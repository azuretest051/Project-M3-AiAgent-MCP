"""Logical configuration defaults (Architecture §13 / Phase 0)."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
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


class ConfigError(ValueError):
    """Invalid PulseConfig values."""


def validate_config(config: PulseConfig | None = None) -> PulseConfig:
    """Validate Architecture §13 knobs; raise ConfigError on hard failures."""
    cfg = config or DEFAULT_CONFIG
    errors: list[str] = []

    if not (8 <= cfg.lookback_weeks <= 12):
        errors.append(f"lookback_weeks must be 8–12 (got {cfg.lookback_weeks})")
    if cfg.max_themes < 1 or cfg.max_themes > 5:
        errors.append(f"max_themes must be 1–5 (got {cfg.max_themes})")
    if cfg.top_themes < 1 or cfg.top_themes > cfg.max_themes:
        errors.append(
            f"top_themes must be 1..max_themes (got {cfg.top_themes}, max={cfg.max_themes})"
        )
    if cfg.quote_count < 1:
        errors.append("quote_count must be >= 1")
    if cfg.action_count < 1:
        errors.append("action_count must be >= 1")
    if cfg.max_words < 50:
        errors.append(f"max_words too small (got {cfg.max_words})")
    if cfg.min_review_words < 1:
        errors.append("min_review_words must be >= 1")
    if "{date}" not in cfg.docs_title_pattern:
        errors.append("docs_title_pattern must include {date}")
    if not cfg.gmail_to.strip():
        errors.append("gmail_to must be non-empty")
    if not cfg.app_package.strip():
        errors.append("app_package must be non-empty")

    if errors:
        raise ConfigError("; ".join(errors))
    return cfg


def with_lookback(config: PulseConfig, lookback_weeks: int | None) -> PulseConfig:
    """Return config with optional lookback override, then validate."""
    cfg = config
    if lookback_weeks is not None:
        cfg = replace(cfg, lookback_weeks=lookback_weeks)
    return validate_config(cfg)
