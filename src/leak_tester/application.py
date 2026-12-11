"""Coordinate the automatic trial and operator inspection with the Qt event loop."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from PyQt5.QtCore import QElapsedTimer, QObject, QTimer, pyqtSignal

from .domain import Outcome, Scenario, Trial
from .inspection import Check, CheckList, CheckRecord, Response
from .simulator import Sample, Simulator


@dataclass
class Session:
    id: str
    product: str
    identifier: str
    checklist: Optional[CheckList]
    records: list[CheckRecord] = field(default_factory=list)
    automatic: Optional[Outcome] = None
    outcome: Optional[Outcome] = None
    sample: Optional[Sample] = None

    model: str = ""

    @property
    def current_check(self) -> Optional[Check]:
        if self.checklist and len(self.records) < len(self.checklist.checks):
            return self.checklist.checks[len(self.records)]
        return None

    @property
    def anomalies(self) -> int:
        return sum(record.response is Response.ANOMALY for record in self.records)


class Controller(QObject):
    sample_changed = pyqtSignal(object)
    session_changed = pyqtSignal()
    finished = pyqtSignal(object)

    def __init__(self, simulator: Optional[Simulator] = None) -> None:
        super().__init__()
        self.session: Optional[Session] = None
        self.completed: list[Session] = []
        self._trial = Trial()
        self._scenario = Scenario.PASS
        self._simulator = simulator if simulator is not None else Simulator()
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._advance)

    @property
    def active(self) -> bool:
        return self.session is not None and self.session.outcome is None

    def start(self, scenario: Scenario, product: str = "", identifier: str = "",
              checklist: Optional[CheckList] = None, *, model: str = "") -> bool:
        if self.active:
            return False
        self.session = Session(uuid4().hex, product, identifier, checklist, model=model)
        self._trial = Trial()
        self._trial.start()
        self._scenario = scenario
        self._clock.start()
        self._timer.start()
        self._advance()
        self.session_changed.emit()
        return True

    def respond(self, check_id: str, response: Response) -> bool:
        session = self.session
        if session is None or session.outcome is not None:
            return False
        check = session.current_check
        if check is None or check.id != check_id:
            return False
        session.records.append(CheckRecord(check_id, response, datetime.now(timezone.utc)))
        self._finish_if_ready(session)
        return True

    def cancel(self) -> None:
        session = self.session
        if session is None or session.outcome is not None:
            return
        if self._trial.cancel():
            session.automatic = Outcome.CANCELLED
        self._publish_result(session, Outcome.CANCELLED)

    def _advance(self) -> None:
        session = self.session
        if session is None or session.outcome is not None or session.automatic is not None:
            return
        sample = self._simulator.sample(self._scenario, self._clock.elapsed())
        session.sample = sample
        self.sample_changed.emit(sample)
        if sample.outcome is not None and self._trial.finish(sample.outcome):
            self._timer.stop()
            session.automatic = sample.outcome
            self._finish_if_ready(session)

    def _finish_if_ready(self, session: Session) -> None:
        automatic = session.automatic
        if automatic is Outcome.ERROR:
            self._publish_result(session, automatic)
        elif automatic is not None and session.current_check is None:
            self._publish_result(session, Outcome.FAILED if session.anomalies else automatic)
        else:
            self.session_changed.emit()

    def _publish_result(self, session: Session, outcome: Outcome) -> None:
        self._timer.stop()
        session.outcome = outcome
        self.completed.append(session)
        self.finished.emit(outcome)
