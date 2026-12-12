"""Lightweight stage logging for E2E / hardening (stderr only)."""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class StageLog:
    name: str
    started_at: float
    ended_at: float | None = None
    ok: bool = True
    detail: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    @property
    def duration_ms(self) -> int | None:
        if self.ended_at is None:
            return None
        return int((self.ended_at - self.started_at) * 1000)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "ok": self.ok,
            "duration_ms": self.duration_ms,
            "detail": dict(self.detail),
            "error": self.error,
        }


@dataclass
class PipelineLogger:
    """Collects per-stage timing + details for acceptance evidence."""

    stages: list[StageLog] = field(default_factory=list)
    verbose: bool = True

    def start(self, name: str) -> StageLog:
        stage = StageLog(name=name, started_at=time.perf_counter())
        self.stages.append(stage)
        if self.verbose:
            print(f"[stage] {name} …", file=sys.stderr)
        return stage

    def finish(
        self,
        stage: StageLog,
        *,
        ok: bool = True,
        detail: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        stage.ended_at = time.perf_counter()
        stage.ok = ok
        if detail:
            stage.detail.update(detail)
        stage.error = error
        if self.verbose:
            status = "ok" if ok else "FAIL"
            ms = stage.duration_ms
            extra = ""
            if detail:
                # Keep stderr compact — one-line JSON for machine grepping.
                extra = " " + json.dumps(detail, ensure_ascii=False)
            if error:
                extra += f" error={error}"
            print(f"[stage] {stage.name} {status} ({ms}ms){extra}", file=sys.stderr)

    def as_list(self) -> list[dict[str, Any]]:
        return [s.as_dict() for s in self.stages]
