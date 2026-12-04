"""Coordinate the simulation with the Qt event loop."""

from PyQt5.QtCore import QElapsedTimer, QObject, QTimer, pyqtSignal

from .domain import Outcome, Scenario, State, Trial
from .simulator import Simulator


class Controller(QObject):
    sample_changed = pyqtSignal(object)
    finished = pyqtSignal(object)

    def __init__(self) -> None:
        super().__init__()
        self._trial = Trial()
        self._scenario = Scenario.PASS
        self._simulator = Simulator()
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._advance)

    def start(self, scenario: Scenario) -> bool:
        if self._trial.state is State.RUNNING:
            return False
        self._trial = Trial()
        self._trial.start()
        self._scenario = scenario
        self._clock.start()
        self._timer.start()
        self._advance()
        return True

    def cancel(self) -> None:
        if self._trial.cancel():
            self._publish_result(Outcome.CANCELLED)

    def _advance(self) -> None:
        if self._trial.state is not State.RUNNING:
            return
        sample = self._simulator.sample(self._scenario, self._clock.elapsed())
        self.sample_changed.emit(sample)
        if sample.outcome is not None and self._trial.finish(sample.outcome):
            self._publish_result(sample.outcome)

    def _publish_result(self, outcome: Outcome) -> None:
        self._timer.stop()
        self.finished.emit(outcome)
