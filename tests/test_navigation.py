from dataclasses import replace
from importlib.resources import files

import pytest

pytest.importorskip("PyQt5")
pytest.importorskip("pytestqt")

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QApplication, QComboBox, QPushButton

from leak_tester.app import DEFAULT_WINDOW_SIZE
from leak_tester.application import Controller
from leak_tester.config import EQUIPMENT_MODELS, PROBE_MODELS, PRODUCTS, PROFILES, TOTAL_MS
from leak_tester.domain import Outcome, Scenario
from leak_tester.inspection import Response
from leak_tester.ui.widgets import AssetImage, ProductCard
from leak_tester.ui.window import Window


class DemoClock:
    elapsed_ms = 0

    def start(self):
        self.elapsed_ms = 0

    def elapsed(self):
        return self.elapsed_ms


def click(qtbot, page, text):
    control = next(button for button in page.findChildren(QPushButton) if button.text() == text and button.isVisible())
    qtbot.mouseClick(control, Qt.LeftButton)


@pytest.fixture
def window(qtbot):
    window = Window(Controller())
    window.controller._clock = DemoClock()
    qtbot.addWidget(window)
    window.resize(*DEFAULT_WINDOW_SIZE)
    window.show()
    return window


def start(qtbot, window, product, scenario=Scenario.PASS, model=None, barcode="(10)Demo"):
    card = next(card for card in window.home.findChildren(ProductCard) if card.accessibleName() == product)
    qtbot.mouseClick(card, Qt.LeftButton)
    menu = window.stack.currentWidget()
    if menu in window.model_menus.values():
        cards = menu.findChildren(ProductCard)
        model = model or cards[0].accessibleName()
        card = next(card for card in cards
                    if card.accessibleName() == model)
        qtbot.mouseClick(card, Qt.LeftButton)
        assert model in window.model_label.text()
    assert window.stack.currentWidget() is window.preparation
    assert window.product_label.text() == product
    assert window.preparation.findChildren(QComboBox) == [window.scenario]
    window.scenario.setCurrentIndex(window.scenario.findData(scenario))
    if barcode:
        assert window.identifier.hasFocus()
        assert window.start_button.isEnabled()
        qtbot.keyClicks(window.identifier, barcode)
        assert window.identifier.displayText() == ""
        qtbot.keyClick(window.identifier, Qt.Key_Return)
        assert window.controller.session is None
    click(qtbot, window.preparation, "Iniciar ensayo")
    assert window.stack.currentWidget() is window.running
    assert not window.controller.start(Scenario.ERROR)


def test_scan_replacement(qtbot, window):
    window._prepare(PROFILES[0], PROBE_MODELS[0])
    for code in ("(10)001(21)ABC", "(21)ABC", "(10)", "(10)1(10)2", "001", "(10)001"):
        qtbot.keyClicks(window.identifier, code)
        assert not window.start_button.isEnabled()
        qtbot.keyClick(window.identifier, Qt.Key_Return)
        assert window.start_button.isEnabled() == code.startswith("(10)001")
        if window.start_button.isEnabled():
            assert window.identifier.placeholderText() == "Lote: 001"
    click(qtbot, window.preparation, "Borrar lote")
    assert window.start_button.isEnabled()


def test_optional_scan_and_release(qtbot, window):
    start(qtbot, window, "Equipos", barcode="01077309080212981026-0931126121817291218")
    session = window.controller.session
    assert session.data_matrix.lot == "26-093"
    assert session.data_matrix.fields == (
        ("01", "07730908021298"), ("10", "26-093"), ("11", "261218"), ("17", "291218")
    )
    session.release_scan()
    assert session.data_matrix is None
    assert window.controller.active
    advance(window, TOTAL_MS)
    assert "26-093" in window.details.text()
    assert "07730908021298" not in window.details.text()
    click(qtbot, window.result, "Nuevo ensayo")
    click(qtbot, window.preparation, "Iniciar ensayo")
    assert window.controller.session.data_matrix is None
    advance(window, TOTAL_MS)
    assert "sin asignar" in window.details.text()
    assert all(item.data_matrix is None for item in window.controller.completed)


def advance(window, elapsed):
    window.controller._clock.elapsed_ms = elapsed
    window.controller._advance()


@pytest.mark.parametrize("product", PRODUCTS)
def test_cancel_and_navigation(qtbot, window, product):
    start(qtbot, window, product, barcode="(01)001(10)0001-A(21)ABC(21)DEF")
    matrix = window.controller.session.data_matrix
    assert window._scan is None
    with qtbot.waitSignal(window.controller.finished, timeout=500) as result:
        click(qtbot, window.running, "Cancelar ensayo")
    assert result.args == [Outcome.CANCELLED]
    assert window.stack.currentWidget() is window.result
    assert window.controller.completed[-1].data_matrix is None
    assert matrix.lot == "0001-A"
    assert matrix.fields == (("01", "001"), ("10", "0001-A"), ("21", "ABC"), ("21", "DEF"))
    assert "ABC" not in window.details.text()
    assert "0001-A" in window.details.text()
    click(qtbot, window.result, "Nuevo ensayo")
    assert window.stack.currentWidget() is window.preparation
    assert window.product_label.text() == product
    assert window.identifier.text() == ""
    assert window.start_button.isEnabled()
    menu = window.model_menus.get(window.controller.session.product)
    if menu is not None:
        click(qtbot, window.preparation, "Volver a modelos")
        assert window.stack.currentWidget() is menu
        click(qtbot, menu, "Volver al inicio")
    else:
        click(qtbot, window.preparation, "Volver al inicio")
    assert window.stack.currentWidget() is window.home


@pytest.mark.parametrize("product, model", [
    *(("Sondas", model) for model in PROBE_MODELS),
    *(("Equipos", model) for model in EQUIPMENT_MODELS),
])
def test_model_is_recorded_and_retained(qtbot, window, product, model):
    start(qtbot, window, product, model=model)
    assert window.controller.session.model == model
    assert model in window.run_title.text()
    click(qtbot, window.running, "Cancelar ensayo")
    assert model in window.details.text()
    click(qtbot, window.result, "Nuevo ensayo")
    assert model in window.model_label.text()


@pytest.mark.parametrize("model, bolitas", [
    ("BA-A-SEMI", 7),
    ("BA-012-SEMI", 5),
    ("BA-006-SEMI", None),
])
def test_probe_tip_control_by_model(qtbot, window, model, bolitas):
    start(qtbot, window, "Sondas", model=model)
    slide = window.inspection_slide
    outcome = window.controller.session
    advance(window, TOTAL_MS)
    if bolitas is not None:
        assert slide.title.text().startswith("Control 1 de 3")
        assert f"{bolitas} bolitas" in slide.instruction.text()
        qtbot.mouseClick(slide.confirm, Qt.LeftButton)
    else:
        assert slide.title.text().startswith("Control 1 de 2")
    for title in ("Ubicación del globo", "Estado de los tails"):
        assert title in slide.title.text()
        qtbot.waitUntil(slide.confirm.isEnabled)
        qtbot.mouseClick(slide.confirm, Qt.LeftButton)
    assert outcome.outcome is Outcome.PASSED


@pytest.mark.parametrize("scenario, expected", [
    (Scenario.PASS, Outcome.PASSED),
    (Scenario.FAIL, Outcome.FAILED),
    (Scenario.ERROR, Outcome.ERROR),
])
def test_automatic_only(qtbot, window, scenario, expected):
    start(qtbot, window, "Equipos", scenario)
    assert not window.inspection_slide.isVisible()
    assert not window.polar.timer.isActive()
    advance(window, TOTAL_MS)
    assert window.stack.currentWidget() is window.result
    assert window.controller.session.outcome is expected
    assert "No aplicable" in window.result_summary.text()


@pytest.mark.parametrize("automatic_first, anomaly, scenario, expected", [
    (True, False, Scenario.PASS, Outcome.PASSED),
    (False, True, Scenario.PASS, Outcome.FAILED),
    (True, False, Scenario.FAIL, Outcome.FAILED),
])
def test_inspection_order_and_anomaly(qtbot, window, automatic_first, anomaly, scenario, expected):
    start(qtbot, window, PRODUCTS[0], scenario)
    session = window.controller.session
    slide = window.inspection_slide
    assert slide.title.text().startswith("Control 1 de 3")
    assert slide.image.text() == "Imagen del control 1"
    if automatic_first:
        advance(window, TOTAL_MS)
        assert "Inspección pendiente" in window.run_title.text()
        assert not window.controller._timer.isActive()
        assert window.controller.active
        assert session.outcome is None
    qtbot.mouseClick(slide.anomaly if anomaly else slide.confirm, Qt.LeftButton)
    qtbot.mouseClick(slide.confirm, Qt.LeftButton)
    assert len(session.records) == 1
    assert session.records[0].timestamp.tzinfo is not None
    assert session.records[0].response is (Response.ANOMALY if anomaly else Response.CONFIRMED)
    assert not window.controller.respond(session.records[0].check_id, Response.CONFIRMED)
    assert slide.title.text().startswith("Control 2 de 3")
    assert slide.acceptance.isVisible()
    assert "orificios" in slide.acceptance.text()
    for _ in session.checklist.checks[1:]:
        qtbot.waitUntil(slide.confirm.isEnabled)
        qtbot.mouseClick(slide.confirm, Qt.LeftButton)
    if not automatic_first:
        assert window.run_summary.text() == "Inspección visual completada"
        assert window.polar.isVisible() and window.polar.timer.isActive()
        assert window.cancel_automatic.isVisible() and window.progress.isVisible()
        assert window.controller._timer.isActive()
        assert session.outcome is None
        advance(window, TOTAL_MS)
    assert not window.polar.timer.isActive()
    assert window.stack.currentWidget() is window.result
    assert session.outcome is expected
    assert session.anomalies == int(anomaly)
    assert ("No conforme" in window.result_summary.text()) is anomaly


@pytest.mark.parametrize("after_automatic, error", [(False, True), (False, False), (True, False)])
@pytest.mark.parametrize("product", PRODUCTS[:2])
def test_interrupted_inspection_keeps_records(qtbot, window, product, after_automatic, error):
    start(qtbot, window, product, Scenario.ERROR if error else Scenario.PASS)
    qtbot.mouseClick(window.inspection_slide.confirm, Qt.LeftButton)
    if after_automatic or error:
        advance(window, TOTAL_MS)
    if not error:
        click(qtbot, window.running, "Cancelar ensayo")
    session = window.controller.completed[-1]
    assert session.outcome is (Outcome.ERROR if error else Outcome.CANCELLED)
    assert session.automatic is (Outcome.PASSED if after_automatic else session.outcome)
    assert len(session.records) == 1
    assert "Interrumpida" in window.result_summary.text()


def test_cancel_during_polar_scene(qtbot, window):
    start(qtbot, window, PRODUCTS[0], Scenario.PASS)
    slide = window.inspection_slide
    for _ in window.controller.session.checklist.checks:
        qtbot.waitUntil(slide.confirm.isEnabled)
        qtbot.mouseClick(slide.confirm, Qt.LeftButton)
    assert window.polar.timer.isActive()
    assert not window.polar.grab().isNull()
    qtbot.mouseClick(window.cancel_automatic, Qt.LeftButton)
    assert not window.polar.timer.isActive()
    assert window.stack.currentWidget() is window.result


def test_invalid_configuration_blocks_only_its_product(qtbot, monkeypatch):
    from leak_tester.inspection import load_check_list

    def invalid(product, model=""):
        if product == "probes":
            raise ValueError("ID repetido")
        return load_check_list(product, model)

    monkeypatch.setattr("leak_tester.ui.window.load_check_list", invalid)
    window = Window(Controller())
    qtbot.addWidget(window)
    window.show()
    probe_card = next(card for card in window.home.findChildren(ProductCard)
                      if card.accessibleName() == PRODUCTS[0])
    qtbot.mouseClick(probe_card, Qt.LeftButton)
    menu = window.stack.currentWidget()
    model_card = next(card for card in menu.findChildren(ProductCard)
                      if card.accessibleName() == PROBE_MODELS[0])
    qtbot.mouseClick(model_card, Qt.LeftButton)
    assert not window.start_button.isEnabled()
    assert "ID repetido" in window.preparation_status.text()
    window._start()
    assert window.controller.session is None
    click(qtbot, window.preparation, "Volver a modelos")
    click(qtbot, menu, "Volver al inicio")
    sensor_card = next(card for card in window.home.findChildren(ProductCard)
                       if card.accessibleName() == PRODUCTS[1])
    qtbot.mouseClick(sensor_card, Qt.LeftButton)
    qtbot.keyClicks(window.identifier, "(10)Demo")
    qtbot.keyClick(window.identifier, Qt.Key_Return)
    assert window.start_button.isEnabled()


def test_photos_keep_placeholder_geometry(qtbot, window, tmp_path, monkeypatch):
    root = tmp_path / "assets" / "products"
    root.mkdir(parents=True)
    monkeypatch.setattr("leak_tester.ui.widgets.files", lambda _: tmp_path)
    image = window.home.findChildren(AssetImage)[0]
    geometry = image.geometry()
    for width, height in [(300, 100), (100, 300)]:
        photo = QPixmap(width, height)
        photo.fill(Qt.cyan)
        assert photo.save(str(root / "photo.png"))
        image.load(("products", "photo.png"), "Imagen de sondas")
        assert image.geometry() == geometry
        qtbot.waitUntil(lambda: image.pixmap() is not None and not image.pixmap().isNull())
        pixmap = image.pixmap()
        assert abs(pixmap.width() / pixmap.height() - width / height) < 0.05
    (root / "photo.png").write_bytes(b"invalid")
    image.load(("products", "photo.png"), "Imagen de sondas")
    assert image.text() == "Imagen de sondas"
    assert image.geometry() == geometry


def test_layout_at_1024x600_with_long_copy(qtbot, window):
    app = QApplication.instance()
    previous = app.styleSheet()
    app.setStyleSheet(files("leak_tester").joinpath("theme.qss").read_text(encoding="utf-8"))
    try:
        key = ("probes", PROBE_MODELS[0])
        checklist = window._checklists[key]
        check = replace(checklist.checks[0], title="W" * 60, instruction="W" * 100, acceptance="W" * 100)
        window._checklists[key] = replace(checklist, checks=(check,))
        start(qtbot, window, PRODUCTS[0])
        advance(window, TOTAL_MS)
        app.processEvents()
        assert (window.width(), window.height()) == (1024, 600)
        for label in (window.inspection_slide.title, window.inspection_slide.instruction,
                      window.inspection_slide.acceptance):
            assert label.height() >= label.heightForWidth(label.width())
        for control in window.running.findChildren(QPushButton):
            if control.isVisible():
                assert control.height() >= 62
                origin = control.mapTo(window.running, control.rect().topLeft())
                assert window.running.rect().contains(control.rect().translated(origin))
    finally:
        app.setStyleSheet(previous)


def test_sensor_inspection_without_separate_acceptance(qtbot, window):
    start(qtbot, window, "Sensores")
    slide = window.inspection_slide
    assert "Integridad del transductor" in slide.title.text()
    assert not slide.acceptance.isVisible()
    advance(window, TOTAL_MS)
    assert window.controller.session.outcome is None
    qtbot.mouseClick(slide.confirm, Qt.LeftButton)
    assert "Polaridad de las mangueras" in slide.title.text()
    assert "manguera transparente" in slide.instruction.text()
    assert not slide.acceptance.isVisible()
    qtbot.waitUntil(slide.anomaly.isEnabled)
    qtbot.mouseClick(slide.anomaly, Qt.LeftButton)
    assert window.controller.session.outcome is None
    assert slide.title.text().startswith("Control 3 de 3")
    assert "Polaridad de las terminales luer" in slide.title.text()
    assert "luer macho" in slide.instruction.text()
    assert not slide.acceptance.isVisible()
    qtbot.waitUntil(slide.confirm.isEnabled)
    qtbot.mouseClick(slide.confirm, Qt.LeftButton)
    assert window.controller.session.outcome is Outcome.FAILED
    assert "2/3 confirmados" in window.result_summary.text()
