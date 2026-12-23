"""Interfaz táctil de simulación y banco experimental."""

from PyQt5.QtCore import QLocale, Qt, QTimer
from PyQt5.QtGui import QCloseEvent
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QProgressBar,
    QStackedWidget, QVBoxLayout, QWidget,
)

from ..application import Controller
from ..data_matrix import DataMatrix
from ..config import COMPARISON_PROBES, MODELS_BY_PRODUCT, PROFILES, Product, PROTOCOL_NAME, UNIT
from ..domain import Outcome, Scenario
from ..inspection import CheckList, load_check_list
from .polar import PolarScene
from ..simulator import Sample
from .widgets import InspectionSlide, ProductCard, button, label, row


class Window(QMainWindow):
    def __init__(self, controller: Controller) -> None:
        super().__init__()
        self.setWindowTitle("Probador de fugas")
        self.controller = controller
        self.physical = False
        self._closing = False
        self._product = PROFILES[0]
        self._model = ""
        self._displayed_check = None
        self._checklists: dict[tuple[str, str], CheckList] = {}
        self._configuration_errors: dict[tuple[str, str], str] = {}
        for profile in PROFILES:
            if profile.visual_checks:
                for model in MODELS_BY_PRODUCT.get(profile.key, ("",)):
                    key = (profile.key, model)
                    try:
                        self._checklists[key] = load_check_list(*key)
                    except ValueError as error:
                        self._configuration_errors[key] = str(error)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)
        header = QHBoxLayout()
        header.addWidget(label("Leak Tester", "brand"))
        header.addStretch()
        self.system_status = label("Sistema listo", "muted")
        header.addWidget(self.system_status)
        self.mode_badge = label("SIMULACIÓN", "badge")
        self.mode_badge.setVisible(controller.bench is None)
        header.addWidget(self.mode_badge)
        layout.addLayout(header)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self._build_home()
        self.model_menus = {
            profile.key: self._build_model_menu(profile, MODELS_BY_PRODUCT[profile.key])
            for profile in PROFILES if profile.key in MODELS_BY_PRODUCT
        }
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
            card.clicked.connect(lambda checked=False, product=profile: self._select_family(product))
            products.addWidget(card, 1)
        layout.addLayout(products, 1)
        history = button("Historial · pendiente", lambda: None)
        settings = button("Configuración · pendiente", lambda: None)
        history.setDisabled(True)
        settings.setDisabled(True)
        layout.addLayout(row(history, settings))

    def _select_family(self, profile: Product) -> None:
        menu = self.model_menus.get(profile.key)
        if menu is not None:
            self.stack.setCurrentWidget(menu)
        else:
            self._prepare(profile)

    def _build_model_menu(self, profile: Product, models: tuple[str, ...]) -> QWidget:
        page, layout = self._page(f"{profile.name} | Seleccioná un modelo")
        cards = QHBoxLayout()
        cards.setSpacing(12)
        for model in models:
            card = ProductCard(profile, model)
            card.clicked.connect(
                lambda checked=False, selected=model: self._prepare(profile, selected)
            )
            cards.addWidget(card, 1)
        layout.addLayout(cards, 1)
        layout.addLayout(row(button("Volver al inicio", self._go_home)))
        return page

    def _build_preparation(self) -> None:
        self.preparation, layout = self._page("Preparación")
        self.product_label = label("", "stage")
        layout.addWidget(self.product_label)
        self.scenario = QComboBox()
        for scenario in Scenario:
            self.scenario.addItem(scenario.value, scenario)
        self.demo_title = label("Escenario demo", "muted")
        self.demo_help = label(f"{PROTOCOL_NAME} · Simulá la conexión del producto y elegí un escenario.")
        for widget in (self.demo_title, self.scenario, self.demo_help):
            layout.addWidget(widget)
        if self.controller.bench is not None:
            self.bench_options = QWidget()
            options = QVBoxLayout(self.bench_options)
            options.setContentsMargins(0, 0, 0, 0)
            layout.addWidget(self.bench_options)
            self.seconds = QDoubleSpinBox()
            self.seconds.setLocale(QLocale(QLocale.Spanish, QLocale.Argentina))
            self.seconds.setRange(1.05, 9999.99)
            self.seconds.setValue(15)
            self.seconds.setSuffix(" s")
            self.seconds.setButtonSymbols(QDoubleSpinBox.NoButtons)
            self.seconds.setAlignment(Qt.AlignCenter)
            self.seconds.setAccessibleName("Inicio de la segunda media en segundos")
            options.addWidget(label("Segunda media desde el cierre de V1 · Primera media a los 50 ms"))
            controls = QHBoxLayout()
            for step in (-1, -.05, 0, .05, 1):
                if not step:
                    controls.addWidget(self.seconds, 2)
                else:
                    control = button(f"{step:+g} s".replace(".", ","),
                                     lambda checked=False, s=step: self.seconds.setValue(self.seconds.value() + s))
                    control.setAutoRepeat(True)
                    controls.addWidget(control, 1)
            options.addLayout(controls)
            options.addWidget(label("Medias de 1 s · Registro mínimo de 20 s · Sin corte fijo por sobrepresión"))
        self.model_label = label("", "muted")
        layout.addWidget(self.model_label)
        self.preparation_status = label("", "muted")
        layout.addWidget(self.preparation_status)
        self.identifier = QLineEdit()
        self.identifier.setAccessibleName("Data Matrix opcional")
        self.identifier.setEchoMode(QLineEdit.NoEcho)
        self.identifier.textEdited.connect(self._invalidate_scan)
        self.identifier.returnPressed.connect(self._read_scan)
        layout.addLayout(row(self.identifier, button("Borrar lote", self._clear_id)))
        layout.addStretch()
        self.start_button = button("Iniciar ensayo", self._start, "primary")
        self.preparation_back = button("Volver al inicio", self._back_from_preparation)
        layout.addLayout(row(self.preparation_back, self.start_button))
        self.scenario.activated.connect(lambda _: self.identifier.setFocus())
        self._clear_id()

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
        self.inspection_slide = InspectionSlide(self.controller.cancel)
        self.inspection_slide.responded.connect(self.controller.respond)
        layout.addWidget(self.inspection_slide, 1)
        self.run_summary = label("", "stage")
        self.run_summary.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.run_summary, 1)
        self.polar = PolarScene()
        layout.addWidget(self.polar, 8)
        self.cancel_automatic = button("Cancelar ensayo", self.controller.cancel, "danger")
        layout.addWidget(self.cancel_automatic)

    def _build_result(self) -> None:
        self.result, layout = self._page("Resultado del ensayo")
        layout.addStretch()
        self.outcome = label("", "reading")
        self.details = label("", "muted")
        self.details.setTextFormat(Qt.PlainText)
        self.result_summary = label("")
        layout.addWidget(self.outcome)
        layout.addWidget(self.details)
        if self.controller.bench is not None:
            self.pressures = QWidget()
            self.pressures.hide()
            values = QHBoxLayout(self.pressures)
            values.setContentsMargins(0, 6, 0, 6)
            self.pressure_titles = []
            self.pressure_values = []
            for _ in range(3):
                panel = QFrame()
                panel.setProperty("role", "measurement")
                column = QVBoxLayout(panel)
                title = label("", "muted")
                value = label("", "pressure")
                self.pressure_titles.append(title)
                self.pressure_values.append(value)
                column.addWidget(title)
                column.addWidget(value)
                values.addWidget(panel, 1)
            layout.addWidget(self.pressures)
        layout.addWidget(self.result_summary)
        layout.addStretch()
        self.home_button = button("Volver al inicio", self._go_home)
        self.repeat_button = button("Nuevo ensayo", self._repeat, "primary")
        if self.controller.bench is not None:
            self.leak_question = QWidget()
            answers = QHBoxLayout(self.leak_question)
            answers.setContentsMargins(0, 0, 0, 0)
            answers.addWidget(label("¿Fugó?", "stage"))
            self.leak_yes = button("Sí", lambda: self._label_leak(True))
            self.leak_no = button("No", lambda: self._label_leak(False))
            self.leak_skip = button("Sin etiqueta", lambda: self._ask_leak(False))
            for answer in (self.leak_yes, self.leak_no, self.leak_skip):
                answers.addWidget(answer, 1)
            self.leak_question.hide()
            layout.addWidget(self.leak_question)
            self.controller.observation_finished.connect(self._label_saved)
        layout.addLayout(row(self.home_button, self.repeat_button))

    def _ask_leak(self, enabled: bool) -> None:
        self.leak_question.setVisible(enabled)
        self.home_button.setEnabled(not enabled)
        self.repeat_button.setEnabled(not enabled)
        if enabled:
            self.leak_question.setEnabled(False)
            QTimer.singleShot(QApplication.doubleClickInterval(), self._enable_answers)

    def _enable_answers(self) -> None:
        if not self.controller.saving_observation:
            self.leak_question.setEnabled(True)

    def _label_leak(self, observed: bool) -> None:
        if self.controller.label_leak(observed):
            self.leak_question.setEnabled(False)

    def _label_saved(self, error: str) -> None:
        if error:
            self._closing = False
            self.system_status.setText("No se guardó. Reintentá.")
            self._enable_answers()
            return
        self._ask_leak(False)
        self.system_status.setText("Fuga registrada" if self.controller.session.leak_observed else "Sin fuga")
        if self._closing:
            QTimer.singleShot(0, self.close)

    def _prepare(self, product: Product, model: str = "") -> None:
        self._product = product
        self._model = model
        self.physical = self.controller.uses_bench(product.key, model)
        self.mode_badge.setText("BANCO REAL" if self.physical else "SIMULACIÓN")
        self.mode_badge.show()
        if self.physical:
            self.seconds.setValue(15)
        self.scenario.setCurrentIndex(0)
        self._repeat()

    def _repeat(self) -> None:
        self.details.clear()
        self._clear_id()
        self.system_status.setText("Sistema listo")
        self.stack.setCurrentWidget(self.preparation)
        self.identifier.setFocus()

    def _back_from_preparation(self) -> None:
        self._clear_id()
        self.mode_badge.setVisible(self.controller.bench is None)
        if self._model:
            self.stack.setCurrentWidget(self.model_menus[self._product.key])
        else:
            self._go_home()

    def _go_home(self) -> None:
        self.details.clear()
        self.mode_badge.setVisible(self.controller.bench is None)
        self.system_status.setText("Sistema listo")
        self.stack.setCurrentWidget(self.home)

    def _clear_id(self) -> None:
        self.identifier.clear()
        self._invalidate_scan()
        self.identifier.setFocus()

    def _invalidate_scan(self) -> None:
        self._scan = None
        self.start_button.setEnabled(False)
        self.identifier.setPlaceholderText("Data Matrix opcional · Escaneá para cargar el lote")
        if not self.identifier.text():
            self._update_preparation()

    def _read_scan(self) -> None:
        text = self.identifier.text()
        if not text:
            return
        self.identifier.clear()
        try:
            self._scan = DataMatrix.parse(text)
        except ValueError as error:
            self._scan = None
            self.identifier.setPlaceholderText(str(error))
            self.start_button.setEnabled(False)
            return
        else:
            self.identifier.setPlaceholderText(f"Lote: {self._scan.lot}")
        self._update_preparation()

    def _update_preparation(self) -> None:
        product = self._product.key
        if self.controller.bench is not None:
            self.bench_options.setVisible(self.physical)
            for widget in (self.demo_title, self.scenario, self.demo_help):
                widget.setVisible(not self.physical)
            self.start_button.setText("Iniciar ensayo físico" if self.physical else "Iniciar ensayo")
        key = (product, self._model)
        error = self._configuration_errors.get(key)
        checklist = self._checklists.get(key)
        self.product_label.setText(self._product.name)
        probe = COMPARISON_PROBES.get(self._model, "")
        self.model_label.setText(f"Modelo · {self._model}" + (f" · {probe.upper()}" if self.physical else ""))
        self.model_label.setVisible(bool(self._model))
        self.preparation_back.setText("Volver a modelos" if self._model else "Volver al inicio")
        self.start_button.setEnabled(error is None
                                     and (product not in self.model_menus or bool(self._model)))
        if error:
            self.preparation_status.setText(f"Inspección visual · {error}")
        elif checklist:
            self.preparation_status.setText(f"Inspección visual demo · {len(checklist.checks)} controles")
        else:
            self.preparation_status.clear()

    def _start(self) -> None:
        product = self._product.key
        if self.stack.currentWidget() is not self.preparation or not self.start_button.isEnabled():
            return
        self.inspection_slide.reset()
        self._displayed_check = None
        lot = self._scan.lot if self._scan else "sin asignar"
        if self.controller.start(self.scenario.currentData(), product, self._scan,
                                 self._checklists.get((product, self._model)), model=self._model,
                                 comparison_s=self.seconds.value() if self.physical else 15):
            self.details.setText(f"{self._model or self._product.name} · Lote: {lot}")
            self._clear_id()

    def _show_sample(self, sample: Sample) -> None:
        source = "P1" if self.physical else "Medición simulada"
        unit = "cmH2O" if self.physical else UNIT
        self.metrics.setText(f"{sample.stage}  ·  {sample.elapsed_ms / 1000:.1f} s  ·  "
                             f"{source} {sample.reading:.1f} {unit}")
        if self.physical and sample.stage == "Iniciando":
            self.metrics.setText("Iniciando el banco · Esperando P1")
        self.progress.setValue(sample.progress)

    def _show_session(self) -> None:
        session = self.controller.session
        if session is None or session.outcome is not None:
            return
        name = next((profile.name for profile in PROFILES if profile.key == session.product), session.product)
        self.system_status.setText("Ensayo activo" if session.automatic is None else "Inspección pendiente")
        status = "Ensayo en curso" if session.automatic is None else (
            "Prueba de fugas finalizada · Inspección pendiente"
        )
        self.run_title.setText(f"{session.model or name} | {status}")
        check = session.current_check
        self.inspection_slide.setVisible(check is not None)
        self.cancel_automatic.setVisible(check is None)
        self.run_summary.setVisible(check is None)
        self.polar.setVisible(bool(session.checklist and check is None and session.automatic is None))
        if check is not None and check.id != self._displayed_check:
            self._displayed_check = check.id
            self.inspection_slide.show_check(session.product, check, len(session.records) + 1,
                                             len(session.checklist.checks))
        if check is None:
            summary = "Inspección visual completada" if session.checklist else "Prueba de fugas en curso"
            self.run_summary.setText(summary)
        self.stack.setCurrentWidget(self.running)

    def _show_result(self, outcome: Outcome) -> None:
        session = self.controller.session
        self.system_status.setText("Ensayo finalizado")
        self.outcome.setText(f"{outcome.value} · demo")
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
        if self.controller.bench is not None:
            self.pressures.setVisible(session.physical and session.comparison is not None)
            self._ask_leak(session.physical and outcome is Outcome.MEASURED and session.comparison is not None)
        if self.physical:
            self.outcome.setText(outcome.value)
            lines = [f"Inspección visual demo · {visual}"]
            if session.comparison is not None:
                first, last, drop = session.comparison
                titles = ("Media inicial · 50 ms", f"Media final · {session.comparison_s:g} s", "Caída")
                for index, value in enumerate((f"{first:.2f}", f"{last:.2f}", f"{drop:+.2f}")):
                    self.pressure_titles[index].setText(titles[index].replace(".", ","))
                    self.pressure_values[index].setText(value.replace(".", ",") + " cmH2O")
                lines.extend(["Sin criterio de aceptación de fugas", f"CSV · {session.filename}"])
            if session.error:
                lines.append(session.error[:240])
            lines.append("Cortá la alimentación de actuadores. Puede quedar presión residual.")
            self.result_summary.setText("\n".join(lines))
            self.stack.setCurrentWidget(self.result)
            if self._closing:
                QTimer.singleShot(0, self.close)
            return
        self.result_summary.setText(
            f"Prueba de fugas · {session.automatic.value}\n"
            f"Inspección visual · {visual}\n"
            f"Última medición simulada · {sample.reading:.1f} {UNIT} en {sample.elapsed_ms / 1000:.1f} s"
        )
        self.stack.setCurrentWidget(self.result)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.controller.saving_observation:
            event.ignore()
            self._closing = True
            return
        if self.physical and self.controller.active:
            event.ignore()
            self._closing = True
            self.controller.cancel()
            return
        super().closeEvent(event)
