"""Phase 4 — Distill ThemeClusterResult into a scannable WeeklyPulse (≤250 words)."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Optional

from src.compose.actions import actions_for_themes
from src.config import DEFAULT_CONFIG, PulseConfig
from src.models import Quote, Theme, ThemeClusterResult, ThemeSummary, WeeklyPulse

_PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")


class ComposeError(ValueError):
    """Base error for pulse composition failures."""


class QuoteShortageError(ComposeError):
    """Fewer than required verbatim quotes; do not invent wording."""


class ThemeShortageError(ComposeError):
    """No top themes available to compose a pulse."""


@dataclass
class ComposeStats:
    theme_count: int = 0
    quote_count: int = 0
    action_count: int = 0
    word_count: int = 0
    max_words: int = 250
    output_path: Optional[str] = None
    quote_gap: bool = False
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "theme_count": self.theme_count,
            "quote_count": self.quote_count,
            "action_count": self.action_count,
            "word_count": self.word_count,
            "max_words": self.max_words,
            "output_path": self.output_path,
            "quote_gap": self.quote_gap,
            "notes": list(self.notes),
        }


def compose_pulse(
    cluster: ThemeClusterResult,
    *,
    week_ending: date | None = None,
    config: PulseConfig | None = None,
    write: bool = True,
) -> tuple[WeeklyPulse, ComposeStats]:
    """Build WeeklyPulse from cluster output; optionally persist under output/.

    Raises:
        ThemeShortageError: no top themes
        QuoteShortageError: fewer than `quote_count` usable verbatim candidates
        ComposeError: template/render issues that cannot be recovered
    """
    cfg = config or DEFAULT_CONFIG
    stats = ComposeStats(max_words=cfg.max_words)

    if not cluster.top_themes:
        raise ThemeShortageError(
            "Cannot compose: no top themes (empty cluster — nothing invented)"
        )

    top = list(cluster.top_themes[: cfg.top_themes])
    ending = week_ending or date.today()

    selected_quotes = select_quotes(
        cluster.quote_candidates, top, count=cfg.quote_count
    )
    if len(selected_quotes) < cfg.quote_count:
        stats.quote_gap = True
        raise QuoteShortageError(
            f"Quote gap: need {cfg.quote_count} verbatim quotes, "
            f"only {len(selected_quotes)} usable candidate(s); "
            "refusing to invent user wording"
        )

    actions = actions_for_themes(top, count=cfg.action_count)
    if len(actions) < cfg.action_count:
        raise ComposeError(
            f"Need {cfg.action_count} actions, only drafted {len(actions)}"
        )

    # Summaries start full; shorten if over word budget.
    summaries = [summarize_theme(t, concise=False) for t in top]
    pulse = _build_pulse(
        cfg=cfg,
        week_ending=ending,
        themes=top,
        summaries=summaries,
        quotes=selected_quotes,
        actions=actions,
    )

    if pulse.word_count > cfg.max_words:
        summaries = [summarize_theme(t, concise=True) for t in top]
        actions = [_shorten_action(a) for a in actions]
        pulse = _build_pulse(
            cfg=cfg,
            week_ending=ending,
            themes=top,
            summaries=summaries,
            quotes=selected_quotes,
            actions=actions,
        )
        stats.notes.append("trimmed summaries/actions to fit word budget")

    if pulse.word_count > cfg.max_words:
        raise ComposeError(
            f"Pulse still exceeds max_words={cfg.max_words} "
            f"(word_count={pulse.word_count}) after trim"
        )

    stats.theme_count = len(pulse.themes)
    stats.quote_count = len(pulse.quotes)
    stats.action_count = len(pulse.actions)
    stats.word_count = pulse.word_count

    if write:
        path = persist_pulse(pulse, cfg.output_dir)
        stats.output_path = str(path)

    return pulse, stats


def select_quotes(
    candidates: list[Quote],
    top_themes: list[Theme],
    *,
    count: int = 3,
) -> list[Quote]:
    """Pick verbatim quotes preferring coverage across top themes."""
    if count <= 0:
        return []

    by_theme: dict[str, list[Quote]] = defaultdict(list)
    for quote in candidates:
        by_theme[quote.theme].append(quote)

    selected: list[Quote] = []
    seen_text: set[str] = set()

    def _take(quote: Quote) -> bool:
        key = quote.text.casefold().strip()
        if not key or key in seen_text:
            return False
        seen_text.add(key)
        selected.append(quote)
        return True

    # Pass 1: one quote per top theme (coverage).
    for theme in top_themes:
        if len(selected) >= count:
            break
        for quote in by_theme.get(theme.name, []):
            if _take(quote):
                break

    # Pass 2: fill from remaining candidates in theme order, then leftovers.
    if len(selected) < count:
        for theme in top_themes:
            for quote in by_theme.get(theme.name, []):
                if len(selected) >= count:
                    break
                _take(quote)
            if len(selected) >= count:
                break

    if len(selected) < count:
        for quote in candidates:
            if len(selected) >= count:
                break
            _take(quote)

    return selected[:count]


def summarize_theme(theme: Theme, *, concise: bool = False) -> str:
    """1–2 sentence theme summary from counts/ratings (rule-based; no LLM)."""
    avg = theme.avg_rating
    avg_bit = f"avg {avg:.1f}★" if avg is not None else "ratings mixed"
    if concise:
        return (
            f"{theme.count} reviews ({avg_bit}, prominence {theme.prominence:.1f}). "
            f"{theme.description}."
        )
    urgency = ""
    if avg is not None and avg <= 2.5:
        urgency = " Low ratings point to urgency for Product and Support."
    return (
        f"{theme.count} reviews this window ({avg_bit}; "
        f"prominence {theme.prominence:.1f}). {theme.description}.{urgency}"
    )


def render_pulse(
    *,
    week_ending: date,
    themes: list[ThemeSummary],
    quotes: list[Quote],
    actions: list[str],
    template_path: Path | None = None,
    config: PulseConfig | None = None,
) -> str:
    """Fill `templates/weekly_pulse.md` placeholders."""
    cfg = config or DEFAULT_CONFIG
    path = template_path or cfg.template_path
    template = path.read_text(encoding="utf-8")

    values: dict[str, str] = {
        "week_ending": week_ending.isoformat(),
    }
    for i in range(3):
        n = i + 1
        if i < len(themes):
            values[f"theme_{n}_name"] = themes[i].name
            values[f"theme_{n}_summary"] = themes[i].summary
        else:
            values[f"theme_{n}_name"] = "[gap: theme unavailable]"
            values[f"theme_{n}_summary"] = "Not enough distinct themes in this window."
        if i < len(quotes):
            values[f"quote_{n}"] = quotes[i].text
        else:
            values[f"quote_{n}"] = "[gap: no verbatim quote]"
        if i < len(actions):
            values[f"action_{n}"] = actions[i]
        else:
            values[f"action_{n}"] = "[gap: action unavailable]"

    def repl(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in values:
            raise ComposeError(f"Unknown template placeholder: {key}")
        return values[key]

    return _PLACEHOLDER_RE.sub(repl, template).strip() + "\n"


def count_words(text: str) -> int:
    """Word count for the pulse body (whitespace-separated tokens)."""
    return len(re.findall(r"\S+", text))


def persist_pulse(pulse: WeeklyPulse, output_dir: Path | None = None) -> Path:
    """Write `output/pulse-YYYY-MM-DD.md` for delivery and retry without MCP."""
    cfg_dir = output_dir or DEFAULT_CONFIG.output_dir
    cfg_dir.mkdir(parents=True, exist_ok=True)
    path = cfg_dir / f"pulse-{pulse.week_ending.isoformat()}.md"
    path.write_text(pulse.rendered_text, encoding="utf-8")
    return path


def pulse_public_dict(pulse: WeeklyPulse) -> dict[str, Any]:
    return {
        "week_ending": pulse.week_ending.isoformat(),
        "product": pulse.product,
        "themes": [
            {"name": t.name, "summary": t.summary, "count": t.count}
            for t in pulse.themes
        ],
        "quotes": [
            {
                "text": q.text,
                "theme": q.theme,
                "rating": q.rating,
                "review_id": q.review_id,
            }
            for q in pulse.quotes
        ],
        "actions": list(pulse.actions),
        "word_count": pulse.word_count,
        "rendered_text": pulse.rendered_text,
    }


def _build_pulse(
    *,
    cfg: PulseConfig,
    week_ending: date,
    themes: list[Theme],
    summaries: list[str],
    quotes: list[Quote],
    actions: list[str],
) -> WeeklyPulse:
    theme_summaries = [
        ThemeSummary(name=t.name, summary=summaries[i], count=t.count)
        for i, t in enumerate(themes)
    ]
    # Pad to expected pulse slots only in render gaps; structured list stays actual top.
    rendered = render_pulse(
        week_ending=week_ending,
        themes=theme_summaries,
        quotes=quotes,
        actions=actions,
        config=cfg,
    )
    return WeeklyPulse(
        week_ending=week_ending,
        product=cfg.product_name,
        themes=theme_summaries,
        quotes=list(quotes),
        actions=list(actions),
        word_count=count_words(rendered),
        rendered_text=rendered,
    )


def _shorten_action(action: str) -> str:
    """Trim action to first sentence/clause if long (actions are ours, not quotes)."""
    if len(action) <= 120:
        return action
    for sep in (". ", "; "):
        idx = action.find(sep)
        if 40 <= idx <= 120:
            end = idx + (1 if sep.startswith(".") else 0)
            return action[:end].strip()
    cut = action[:120].rsplit(" ", 1)[0].strip()
    return cut if cut.endswith(".") else cut + "."
