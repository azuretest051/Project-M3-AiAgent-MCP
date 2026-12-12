"""Phase 1 — Load public review exports into normalized Review records."""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

from src.config import DEFAULT_CONFIG, PulseConfig
from src.models import Review

# Flexible header aliases → canonical field
_FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "text": ("text", "body", "content", "review", "review_text", "comment"),
    "date": ("date", "review_date", "created_at", "created", "timestamp", "time"),
    "rating": ("rating", "score", "stars", "star_rating"),
    "title": ("title", "review_title", "headline", "subject"),
    "app_package": (
        "app_package",
        "package",
        "package_name",
        "app_id",
        "package_id",
        "source_app",
    ),
}

_DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M:%SZ",
    "%Y-%m-%d %H:%M:%S",
)


@dataclass
class IngestStats:
    """Counters for CLI / debugging."""

    rows_read: int = 0
    kept: int = 0
    dropped_empty_text: int = 0
    dropped_bad_date: int = 0
    dropped_out_of_window: int = 0
    dropped_wrong_package: int = 0


def load_reviews(
    path: str | Path,
    config: PulseConfig | None = None,
    *,
    as_of: date | None = None,
) -> tuple[list[Review], IngestStats]:
    """Parse a public CSV/JSON export and return normalized reviews + stats."""
    cfg = config or DEFAULT_CONFIG
    export_path = Path(path)
    if not export_path.is_file():
        raise FileNotFoundError(f"Review export not found: {export_path}")

    raw_rows = _read_export(export_path)
    window_end = as_of or date.today()
    window_start = window_end - timedelta(weeks=cfg.lookback_weeks)

    reviews: list[Review] = []
    stats = IngestStats(rows_read=len(raw_rows))
    seq = 0

    for row in raw_rows:
        mapped = _map_row(row)

        package = mapped.get("app_package")
        if package is not None and package.strip() and package.strip() != cfg.app_package:
            stats.dropped_wrong_package += 1
            continue

        text = (mapped.get("text") or "").strip()
        if not text:
            stats.dropped_empty_text += 1
            continue

        parsed_date = _parse_date(mapped.get("date"))
        if parsed_date is None:
            stats.dropped_bad_date += 1
            continue

        if parsed_date < window_start or parsed_date > window_end:
            stats.dropped_out_of_window += 1
            continue

        seq += 1
        reviews.append(
            Review(
                id=f"rev-{seq:04d}",
                text=text,
                date=parsed_date,
                rating=_parse_rating(mapped.get("rating")),
                title=_optional_str(mapped.get("title")),
                source_app=cfg.app_package,
            )
        )

    stats.kept = len(reviews)
    return reviews, stats


def summarize_reviews(reviews: list[Review]) -> dict[str, Any]:
    """Count and date-range summary for CLI output."""
    if not reviews:
        return {"count": 0, "min_date": None, "max_date": None}
    dates = [r.date for r in reviews]
    return {
        "count": len(reviews),
        "min_date": min(dates).isoformat(),
        "max_date": max(dates).isoformat(),
    }


def _read_export(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return _read_csv(path)
    if suffix == ".json":
        return _read_json(path)
    raise ValueError(f"Unsupported export format '{suffix}' (use .csv or .json)")


def _read_csv(path: Path) -> list[dict[str, Any]]:
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError(f"CSV has no header row: {path}")
        return [dict(row) for row in reader]


def _read_json(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        payload = json.load(fh)
    if isinstance(payload, list):
        if payload and not isinstance(payload[0], dict):
            raise ValueError("JSON array must contain objects")
        return payload
    if isinstance(payload, dict):
        for key in ("reviews", "data", "items", "results"):
            if key in payload and isinstance(payload[key], list):
                return payload[key]
        raise ValueError("JSON object must contain a reviews/data/items/results array")
    raise ValueError("JSON root must be an array or object with a review list")


def _map_row(row: dict[str, Any]) -> dict[str, Optional[str]]:
    lowered = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
    out: dict[str, Optional[str]] = {}
    for canonical, aliases in _FIELD_ALIASES.items():
        out[canonical] = _first_present(lowered, aliases)
    return out


def _first_present(row: dict[str, Any], aliases: Iterable[str]) -> Optional[str]:
    for alias in aliases:
        if alias not in row:
            continue
        value = row[alias]
        if value is None:
            return None
        text = str(value).strip()
        return text if text else None
    return None


def _parse_date(value: Optional[str]) -> Optional[date]:
    if value is None:
        return None
    raw = value.strip()
    if not raw:
        return None

    # Unix timestamp (seconds or ms)
    if re.fullmatch(r"\d{10,13}", raw):
        ts = int(raw)
        if len(raw) == 13:
            ts //= 1000
        try:
            return datetime.fromtimestamp(ts, tz=timezone.utc).date()
        except (OverflowError, OSError, ValueError):
            return None

    if "T" in raw:
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).date()
        except ValueError:
            pass

    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue

    # ISO date prefix YYYY-MM-DD
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def _parse_rating(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None
    try:
        rating = int(float(str(value).strip()))
    except (TypeError, ValueError):
        return None
    if 1 <= rating <= 5:
        return rating
    return None


def _optional_str(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    text = value.strip()
    return text or None
