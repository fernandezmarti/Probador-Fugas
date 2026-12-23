"""Test lifecycle independent of Qt."""

from enum import Enum, auto
from typing import Optional


class Outcome(Enum):
    MEASURED = "Medición completa"
    BENCH_ERROR = "Error del banco"
    PASSED = "Aprobado"
    FAILED = "Rechazado"
    CANCELLED = "Cancelado"
    ERROR = "Error de simulación"


class Scenario(Enum):
    PASS = "Aprobado"
    FAIL = "Rechazado"
    ERROR = "Error"


class State(Enum):
    READY = auto()
    RUNNING = auto()
    FINISHED = auto()


class Trial:
    def __init__(self) -> None:
        self.state = State.READY
        self.outcome: Optional[Outcome] = None

    def start(self) -> bool:
        if self.state is not State.READY:
            return False
        self.state = State.RUNNING
        return True

    def finish(self, outcome: Outcome) -> bool:
        if self.state is not State.RUNNING:
            return False
        self.state = State.FINISHED
        self.outcome = outcome
        return True

    def cancel(self) -> bool:
        return self.finish(Outcome.CANCELLED)
