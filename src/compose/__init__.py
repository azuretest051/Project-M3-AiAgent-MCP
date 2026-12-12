"""Phase 4 — Pulse composer."""

from src.compose.actions import actions_for_themes
from src.compose.pulse import (
    ComposeError,
    ComposeStats,
    QuoteShortageError,
    ThemeShortageError,
    compose_pulse,
    count_words,
    persist_pulse,
    pulse_public_dict,
    render_pulse,
    select_quotes,
    summarize_theme,
)

__all__ = [
    "ComposeError",
    "ComposeStats",
    "QuoteShortageError",
    "ThemeShortageError",
    "actions_for_themes",
    "compose_pulse",
    "count_words",
    "persist_pulse",
    "pulse_public_dict",
    "render_pulse",
    "select_quotes",
    "summarize_theme",
]
