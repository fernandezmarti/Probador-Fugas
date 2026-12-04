"""Shared touch interface for all demonstration products."""

from typing import Callable

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QMainWindow, QProgressBar,
    QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from ..application import Controller
from ..config import PRODUCTS, PROTOCOL_NAME, UNIT
from ..domain import Outcome, Scenario
from ..simulator import Sample


def label(text: str, style: str = "") -> QLabel:
    widget = QLabel(text)
    widget.setProperty("role", style)
    widget.setWordWrap(True)
    return widget


def button(text: str, action: Callable[[], None], style: str = "") -> QPushButton:
    widget = QPushButton(text)
    widget.setProperty("role", style)
    widget.clicked.connect(action)
    return widget


def row(*widgets: QWidget) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setSpacing(12)
    for widget in widgets:
        layout.addWidget(widget, 1)
    return layout


class Window(QMainWindow):
    def __init__(self, controller: Controller) -> None:
        super().__init__()
        self.setWindowTitle("Probador de fugas")
        self.controller = controller
        self._identifier = 0

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(12)
        header = QHBoxLayout()
        header.addWidget(label("Probador de fugas", "brand"))
        header.addStretch()
        header.addWidget(label("SIMULACIÓN", "badge"))
        layout.addLayout(header)
        self.system_status = label("Sistema listo", "muted")
        layout.addWidget(self.system_status)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self._build_home()
        self._build_preparation()
        self._build_running()
        self._build_result()
        self.controller.sample_changed.connect(self._show_sample)
        self.controller.finished.connect(self._show_result)

    def _page(self, title: str) -> tuple[QWidget, QVBoxLayout]:
        page = QFrame()
        page.setProperty("role", "panel")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        layout.addWidget(label(title, "title"))
        self.stack.addWidget(page)
        return page, layout

    def _build_home(self) -> None:
        self.home, layout = self._page("Seleccioná una familia")
        layout.addStretch()
        products = QHBoxLayout()
        products.setSpacing(12)
        for name in PRODUCTS:
            card = button(name, lambda checked=False, product=name: self._prepare(product), "product")
            products.addWidget(card, 1)
        layout.addLayout(products)
        layout.addStretch()
        history = button("Historial · pendiente", lambda: None)
        settings = button("Configuración · pendiente", lambda: None)
        history.setDisabled(True)
        settings.setDisabled(True)
        layout.addLayout(row(history, settings))

    def _build_preparation(self) -> None:
        self.preparation, layout = self._page("Preparación")
        self.product = QComboBox()
        self.product.addItems(PRODUCTS)
        self.scenario = QComboBox()
        for scenario in Scenario:
            self.scenario.addItem(scenario.value, scenario)
        layout.addWidget(label("Producto  /  Escenario demo", "muted"))
        layout.addLayout(row(self.product, self.scenario))
        layout.addWidget(label(f"{PROTOCOL_NAME} · Elegí un escenario e iniciá el ensayo."))
        self.identifier = label("ID opcional · sin asignar", "muted")
        layout.addLayout(row(self.identifier, button("Generar ID demo", self._generate_id)))
        layout.addStretch()
        layout.addLayout(row(button("Volver al inicio", self._go_home),
                             button("Iniciar ensayo", self._start, "primary")))

    def _build_running(self) -> None:
        self.running, layout = self._page("Ensayo en curso")
        self.stage = label("", "stage")
        self.clock = label("", "muted")
        self.reading = label("", "reading")
        layout.addLayout(row(self.stage, self.clock))
        layout.addStretch()
        layout.addWidget(label("Medición simulada", "muted"))
        layout.addWidget(self.reading)
        self.progress = QProgressBar()
        self.progress.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.progress)
        layout.addStretch()
        layout.addWidget(button("Cancelar ensayo demo", self.controller.cancel, "danger"))

    def _build_result(self) -> None:
        self.result, layout = self._page("Resultado del ensayo")
        layout.addStretch()
        self.outcome = label("", "reading")
        self.details = label("", "muted")
        layout.addWidget(self.outcome)
        layout.addWidget(self.details)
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
        self.stack.setCurrentWidget(self.preparation)

    def _go_home(self) -> None:
        self.system_status.setText("Sistema listo")
        self.stack.setCurrentWidget(self.home)

    def _generate_id(self) -> None:
        self._identifier += 1
        self.identifier.setText(f"ID demo · {self._identifier:04d}")

    def _start(self) -> None:
        if self.stack.currentWidget() is not self.preparation:
            return
        if self.controller.start(self.scenario.currentData()):
            self.system_status.setText("Ensayo activo")
            self.stack.setCurrentWidget(self.running)

    def _show_sample(self, sample: Sample) -> None:
        self.stage.setText(sample.stage)
        self.clock.setText(f"Tiempo · {sample.elapsed_ms / 1000:.1f} s")
        self.reading.setText(f"{sample.reading:.1f} {UNIT}")
        self.progress.setValue(sample.progress)

    def _show_result(self, outcome: Outcome) -> None:
        self.system_status.setText("Ensayo finalizado")
        self.outcome.setText(outcome.value)
        self.details.setText(f"{self.product.currentText()} · {self.identifier.text()}")
        self.stack.setCurrentWidget(self.result)
