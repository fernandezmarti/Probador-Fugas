"""Shared touch interface for all demonstration products."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QMainWindow, QProgressBar,
    QStackedWidget, QVBoxLayout, QWidget,
)

from ..application import Controller
from ..config import PROFILES, PROTOCOL_NAME, UNIT
from ..domain import Outcome, Scenario
from ..inspection import CheckList, load_check_list
from ..simulator import Sample
from .widgets import InspectionSlide, ProductCard, button, label, row


class Window(QMainWindow):
    def __init__(self, controller: Controller) -> None:
        super().__init__()
        self.setWindowTitle("Probador de fugas")
        self.controller = controller
        self._identifier = 0
        self._displayed_check = None
        self._checklists: dict[str, CheckList] = {}
        self._configuration_errors: dict[str, str] = {}
        for profile in PROFILES:
            if profile.visual_checks:
                try:
                    self._checklists[profile.key] = load_check_list(profile.key)
                except ValueError as error:
                    self._configuration_errors[profile.key] = str(error)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)
        header = QHBoxLayout()
        header.addWidget(label("Leak Tester", "brand"))
        header.addStretch()
        self.system_status = label("Sistema listo", "muted")
        header.addWidget(self.system_status)
        header.addWidget(label("SIMULACIÓN", "badge"))
        layout.addLayout(header)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self._build_home()
        self._build_preparation()
        self._build_running()
        self._build_result()
        self.controller.sample_changed.connect(self._show_sample)
        self.controller.session_changed.connect(self._show_session)
        self.controller.finished.connect(self._show_result)

    def _page(self, title: str) -> tuple[QWidget, QVBoxLayout]:
        page = QFrame()
        page.setProperty("role", "panel")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        if title:
            layout.addWidget(label(title, "title"))
        self.stack.addWidget(page)
        return page, layout

    def _build_home(self) -> None:
        self.home, layout = self._page("Seleccioná una familia")
        products = QHBoxLayout()
        products.setSpacing(12)
        for profile in PROFILES:
            card = ProductCard(profile)
            card.clicked.connect(lambda checked=False, name=profile.name: self._prepare(name))
            products.addWidget(card, 1)
        layout.addLayout(products, 1)
        history = button("Historial · pendiente", lambda: None)
        settings = button("Configuración · pendiente", lambda: None)
        history.setDisabled(True)
        settings.setDisabled(True)
        layout.addLayout(row(history, settings))

    def _build_preparation(self) -> None:
        self.preparation, layout = self._page("Preparación")
        self.product = QComboBox()
        for profile in PROFILES:
            self.product.addItem(profile.name, profile.key)
        self.scenario = QComboBox()
        for scenario in Scenario:
            self.scenario.addItem(scenario.value, scenario)
        layout.addWidget(label("Producto  /  Escenario demo", "muted"))
        layout.addLayout(row(self.product, self.scenario))
        layout.addWidget(label(f"{PROTOCOL_NAME} · Simulá la conexión del producto y elegí un escenario."))
        self.preparation_status = label("", "muted")
        layout.addWidget(self.preparation_status)
        self.identifier = label("ID opcional · sin asignar", "muted")
        layout.addLayout(row(self.identifier, button("Generar ID demo", self._generate_id)))
        layout.addStretch()
        self.start_button = button("Iniciar ensayo", self._start, "primary")
        layout.addLayout(row(button("Volver al inicio", self._go_home), self.start_button))
        self.product.currentIndexChanged.connect(self._update_preparation)
        self._update_preparation()

    def _build_running(self) -> None:
        self.running, layout = self._page("")
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(6)
        self.run_title = label("", "stage")
        self.metrics = label("", "muted")
        self.progress = QProgressBar()
        self.progress.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.run_title)
        automatic = QHBoxLayout()
        automatic.setSpacing(10)
        automatic.addWidget(self.metrics, 3)
        automatic.addWidget(self.progress, 1)
        layout.addLayout(automatic)
        self.inspection_slide = InspectionSlide()
        self.inspection_slide.responded.connect(self.controller.respond)
        layout.addWidget(self.inspection_slide, 1)
        self.run_summary = label("", "stage")
        self.run_summary.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.run_summary, 1)
        cancel = button("Cancelar ensayo", self.controller.cancel, "danger")
        layout.addLayout(row(self.inspection_slide.confirm, self.inspection_slide.anomaly, cancel))

    def _build_result(self) -> None:
        self.result, layout = self._page("Resultado del ensayo")
        layout.addStretch()
        self.outcome = label("", "reading")
        self.details = label("", "muted")
        self.result_summary = label("")
        layout.addWidget(self.outcome)
        layout.addWidget(self.details)
        layout.addWidget(self.result_summary)
        layout.addStretch()
        layout.addLayout(row(button("Volver al inicio", self._go_home),
                             button("Nuevo ensayo", self._repeat, "primary")))

    def _prepare(self, product: str) -> None:
        self.product.setCurrentText(product)
        self.scenario.setCurrentIndex(0)
        self._repeat()

    def _repeat(self) -> None:
        self.identifier.setText("ID opcional · sin asignar")
        self.system_status.setText("Sistema listo")
        self._update_preparation()
        self.stack.setCurrentWidget(self.preparation)

    def _go_home(self) -> None:
        self.system_status.setText("Sistema listo")
        self.stack.setCurrentWidget(self.home)

    def _generate_id(self) -> None:
        self._identifier += 1
        self.identifier.setText(f"ID demo · {self._identifier:04d}")

    def _update_preparation(self) -> None:
        product = self.product.currentData()
        error = self._configuration_errors.get(product)
        checklist = self._checklists.get(product)
        self.start_button.setEnabled(error is None)
        if error:
            self.preparation_status.setText(f"Inspección visual · {error}")
        elif checklist:
            self.preparation_status.setText(f"Inspección visual demo · {len(checklist.checks)} controles")
        else:
            self.preparation_status.clear()

    def _start(self) -> None:
        product = self.product.currentData()
        if self.stack.currentWidget() is not self.preparation or product in self._configuration_errors:
            return
        self.inspection_slide.reset()
        self._displayed_check = None
        self.controller.start(self.scenario.currentData(), product, self.identifier.text(),
                              self._checklists.get(product))

    def _show_sample(self, sample: Sample) -> None:
        self.metrics.setText(f"{sample.stage}  ·  {sample.elapsed_ms / 1000:.1f} s  ·  "
                             f"Medición simulada {sample.reading:.1f} {UNIT}")
        self.progress.setValue(sample.progress)

    def _show_session(self) -> None:
        session = self.controller.session
        if session is None or session.outcome is not None:
            return
        name = next((profile.name for profile in PROFILES if profile.key == session.product), session.product)
        self.system_status.setText("Ensayo activo" if session.automatic is None else "Inspección pendiente")
        status = "Ensayo en curso" if session.automatic is None else (
            "Ensayo automático finalizado · Inspección pendiente"
        )
        self.run_title.setText(f"{name} | {status}")
        check = session.current_check
        self.inspection_slide.setVisible(check is not None)
        self.inspection_slide.confirm.setVisible(check is not None)
        self.inspection_slide.anomaly.setVisible(check is not None)
        self.run_summary.setVisible(check is None)
        if check is not None and check.id != self._displayed_check:
            self._displayed_check = check.id
            self.inspection_slide.show_check(session.product, check, len(session.records) + 1,
                                             len(session.checklist.checks))
        if check is None:
            summary = "Inspección visual completada" if session.checklist else "Ensayo automático en curso"
            self.run_summary.setText(summary)
        self.stack.setCurrentWidget(self.running)

    def _show_result(self, outcome: Outcome) -> None:
        session = self.controller.session
        self.system_status.setText("Ensayo finalizado")
        self.outcome.setText(f"{outcome.value} · demo")
        name = next((profile.name for profile in PROFILES if profile.key == session.product), session.product)
        self.details.setText(f"{name} · {session.identifier}")
        visual = "No aplicable"
        if session.checklist:
            if session.current_check is not None:
                visual = "Interrumpida"
            else:
                visual = "Completa"
            if session.anomalies:
                visual += " · No conforme"
            confirmed = len(session.records) - session.anomalies
            anomaly_label = "anomalía" if session.anomalies == 1 else "anomalías"
            visual += (f" · {confirmed}/{len(session.checklist.checks)} confirmados"
                       f" · {session.anomalies} {anomaly_label}")
        sample = session.sample
        self.result_summary.setText(
            f"Ensayo automático · {session.automatic.value}\n"
            f"Inspección visual · {visual}\n"
            f"Última medición simulada · {sample.reading:.1f} {UNIT} en {sample.elapsed_ms / 1000:.1f} s"
        )
        self.stack.setCurrentWidget(self.result)
