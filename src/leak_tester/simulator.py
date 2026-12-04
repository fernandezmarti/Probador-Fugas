"""Deterministic source of fictional stages, readings and outcomes."""

from dataclasses import dataclass
from typing import Optional

from .config import STAGES, TOTAL_MS
from .domain import Outcome, Scenario


@dataclass(frozen=True)
class Sample:
    elapsed_ms: int
    stage: str
    reading: float
    progress: int
    outcome: Optional[Outcome]


class Simulator:
    def sample(self, scenario: Scenario, elapsed_ms: int) -> Sample:
        elapsed_ms = min(max(0, elapsed_ms), TOTAL_MS)
        remaining = elapsed_ms
        for stage in STAGES:
            if remaining < stage.duration_ms:
                break
            remaining -= stage.duration_ms
        fraction = elapsed_ms / TOTAL_MS
        outcome = None
        if scenario is Scenario.ERROR and elapsed_ms >= TOTAL_MS // 2:
            outcome = Outcome.ERROR
        elif elapsed_ms == TOTAL_MS:
            outcome = Outcome.FAILED if scenario is Scenario.FAIL else Outcome.PASSED
        slope = 20 if scenario is Scenario.FAIL else 3
        return Sample(elapsed_ms, stage.label, 50 - slope * fraction, int(100 * fraction), outcome)
