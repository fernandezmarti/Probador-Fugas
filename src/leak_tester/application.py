"""Coordinate the automatic trial and operator inspection with the Qt event loop."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from PyQt5.QtCore import QElapsedTimer, QObject, QTimer, pyqtSignal

from .domain import Outcome, Scenario, Trial
from .data_matrix import DataMatrix
from .bench import Bench
from .config import COMPARISON_PROBES
from .inspection import Check, CheckList, CheckRecord, Response
from .observations import ObservationWriter
from .simulator import Sample, Simulator


@dataclass
class Session:
    id: str
    product: str
    data_matrix: Optional[DataMatrix]
    checklist: Optional[CheckList]
    records: list[CheckRecord] = field(default_factory=list)
    automatic: Optional[Outcome] = None
    outcome: Optional[Outcome] = None
    sample: Optional[Sample] = None

    model: str = ""
    physical: bool = False
    comparison_s: float = 15.0
    comparison: Optional[tuple[float, float, float]] = None
    filename: str = ""
    error: str = ""
    leak_observed: Optional[bool] = None

    def release_scan(self) -> None:
        """Descartar la lectura tras confirmar NFC o al cerrar el ensayo."""
        self.data_matrix = None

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
    observation_finished = pyqtSignal(str)

    def __init__(self, simulator: Optional[Simulator] = None, *, bench: Optional[Bench] = None) -> None:
        super().__init__()
        self.session: Optional[Session] = None
        self._writer: Optional[ObservationWriter] = None
        self.completed: list[Session] = []
        self._trial = Trial()
        self._scenario = Scenario.PASS
        self._simulator = simulator if simulator is not None else Simulator()
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._advance)
        self.bench = bench
        if bench is not None:
            bench.sample.connect(self._bench_sample)
            bench.finished.connect(self._bench_finished)

    @property
    def active(self) -> bool:
        return self.session is not None and self.session.outcome is None

    def uses_bench(self, product: str, model: str) -> bool:
        return self.bench is not None and product == "probes" and model in COMPARISON_PROBES

    @property
    def saving_observation(self) -> bool:
        return self._writer is not None

    def label_leak(self, observed: bool) -> bool:
        session = self.session
        if (self.saving_observation or not self.bench or not session or not session.physical
                or session.outcome is not Outcome.MEASURED or session.comparison is None
                or session.leak_observed is not None):
            return False
        self._writer = ObservationWriter(self.bench.directory / session.filename, observed)
        self._writer.finished.connect(self._saved)
        self._writer.start()
        return True

    def _saved(self) -> None:
        writer = self._writer
        self._writer = None
        if not writer.error:
            self.session.leak_observed = writer.observed
        writer.deleteLater()
        self.observation_finished.emit(writer.error)

    def start(self, scenario: Scenario, product: str = "", data_matrix: Optional[DataMatrix] = None,
              checklist: Optional[CheckList] = None, *, model: str = "", comparison_s: float = 15) -> bool:
        if self.active or self.saving_observation:
            return False
        physical = self.uses_bench(product, model)
        if physical and not 1.05 <= comparison_s < float("inf"):
            return False
        self.session = Session(uuid4().hex, product, data_matrix, checklist, model=model,
                               comparison_s=comparison_s, physical=physical)
        self._trial = Trial()
        self._trial.start()
        if physical:
            session = self.session
            session.filename = f"{model}_{datetime.now():%Y%m%d_%H%M%S}_{session.id[:8]}.csv"
            self._bench_sample(Sample(0, "Iniciando", 0, 0, None))
            self.session_changed.emit()
            self.bench.start(COMPARISON_PROBES[model], comparison_s, session.filename)
            return True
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
        if session.physical and session.automatic is None:
            self.bench.cancel()
            return
        if self._trial.cancel():
            session.automatic = Outcome.CANCELLED
        self._publish_result(session, Outcome.CANCELLED)

    def _bench_sample(self, sample: Sample) -> None:
        if self.active and self.session.physical:
            self.session.sample = sample
            self.sample_changed.emit(sample)

    def _bench_finished(self, comparison: Optional[tuple[float, float, float]],
                        error: str, cancelled: bool) -> None:
        session = self.session
        if not self.active or not session.physical or session.automatic is not None:
            return
        if cancelled:
            session.automatic = Outcome.CANCELLED
        elif comparison is None:
            session.error = error
            session.automatic = Outcome.BENCH_ERROR
        else:
            session.comparison = comparison
            session.automatic = Outcome.MEASURED
            self._bench_sample(Sample(session.sample.elapsed_ms, "Medición completa",
                                      session.sample.reading, 100, None))
        self._trial.finish(session.automatic)
        self._finish_if_ready(session)

    def _advance(self) -> None:
        session = self.session
        if session is None or session.physical or session.outcome is not None or session.automatic is not None:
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
        if automatic in (Outcome.ERROR, Outcome.BENCH_ERROR, Outcome.CANCELLED):
            self._publish_result(session, automatic)
        elif automatic is not None and session.current_check is None:
            self._publish_result(session, Outcome.FAILED if session.anomalies and not session.physical else automatic)
        else:
            self.session_changed.emit()

    def _publish_result(self, session: Session, outcome: Outcome) -> None:
        self._timer.stop()
        session.outcome = outcome
        session.release_scan()
        self.completed.append(session)
        self.finished.emit(outcome)
