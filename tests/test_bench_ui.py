"""Exercise the Qt process bridge without accessing SPI or GPIO."""

import csv
from importlib.resources import files

import pytest

pytest.importorskip("PyQt5")
pytest.importorskip("pytestqt")
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

from leak_tester.application import Controller
from leak_tester.app import is_raspberry_pi
from leak_tester.bench import Bench
from leak_tester.domain import Outcome
from leak_tester.inspection import Response
from leak_tester.observations import save_observation
from leak_tester.ui.widgets import ProductCard
from leak_tester.ui.window import Window


def test_detect_board(tmp_path):
    path = tmp_path / "model"
    assert not is_raspberry_pi(path)
    path.write_bytes(b"Generic Linux board")
    assert not is_raspberry_pi(path)
    path.write_bytes(b"Raspberry Pi 3 Model B Rev 1.2\0")
    assert is_raspberry_pi(path)


def choose(qtbot, page, name):
    card = next(c for c in page.findChildren(ProductCard) if c.accessibleName() == name)
    qtbot.mouseClick(card, Qt.LeftButton)


@pytest.fixture
def physical(qtbot, tmp_path):
    app = QApplication.instance()
    previous = app.styleSheet()
    app.setStyleSheet(files("leak_tester").joinpath("theme.qss").read_text(encoding="utf-8"))
    bench = Bench(tmp_path / "fake.py", tmp_path)
    window = Window(Controller(bench=bench))
    qtbot.addWidget(window)
    window.resize(1024, 600)
    window.show()
    yield window, bench
    app.setStyleSheet(previous)


@pytest.mark.parametrize("model,probe", [
    ("BA-A-SEMI", "fr8"), ("BA-006-SEMI", "fr6"), ("BA-012-SEMI", "fr12"),
])
def test_measurement(qtbot, physical, model, probe):
    window, bench = physical
    bench.script.write_text(
        "import json,sys\n"
        "request=json.loads(sys.stdin.readline())\n"
        f"assert request['probe']=='{probe}' and request['seconds']==14.0\n"
        "print('BENCH [\"sample\",\"registro\",3,15.3,1.8]')\n"
        "print('BENCH [\"result\",16.5,15.25,1.25]')\n", encoding="utf-8")
    assert len(window.home.findChildren(ProductCard)) == 3
    choose(qtbot, window.home, "Sondas")
    choose(qtbot, window.model_menus["probes"], model)
    QApplication.processEvents()
    assert window.mode_badge.text() == "BANCO REAL"
    assert not window.scenario.isVisible()
    assert window.seconds.isVisible()
    assert window.seconds.value() == 15
    window.seconds.stepDown()
    assert (window.width(), window.height()) == (1024, 600)
    scan_and_start(qtbot, window)
    session = window.controller.session
    qtbot.waitUntil(lambda: session.automatic is not None, timeout=5000)
    assert session.automatic == Outcome.MEASURED, session.error
    assert session.comparison == (16.5, 15.25, 1.25)
    assert window.stack.currentWidget() is window.running
    while session.current_check:
        window.controller.respond(session.current_check.id, Response.CONFIRMED)
    QApplication.processEvents()
    assert window.stack.currentWidget() is window.result
    assert "+1,25 cmH2O" == window.pressure_values[2].text()
    assert session.filename in window.result_summary.text()
    assert window.result_summary.height() >= window.result_summary.heightForWidth(window.result_summary.width())
    assert (window.width(), window.height()) == (1024, 600)
    assert window.leak_question.isVisible()
    assert not window.repeat_button.isEnabled()
    qtbot.waitUntil(window.leak_yes.isEnabled)
    choice = window.leak_yes if probe == "fr6" else window.leak_no
    output = bench.directory / session.filename
    if probe == "fr6":
        with qtbot.waitSignal(window.controller.observation_finished) as failed:
            qtbot.mouseClick(choice, Qt.LeftButton)
        assert failed.args[0] and session.leak_observed is None
        assert window.leak_question.isEnabled()
    output.write_text("phase,mode,pressure_cmh2o,drop_cmh2o,leak_observed\n"
                      "llenado,RELATIVO_P1,37.25,,\n"
                      "registro,RELATIVO_P1,15.3,1.25,\n", encoding="utf-8")
    with qtbot.waitSignal(window.controller.observation_finished) as saved:
        qtbot.mouseClick(choice, Qt.LeftButton)
    assert not saved.args[0]
    assert session.leak_observed is (probe == "fr6")
    assert not window.controller.label_leak(not session.leak_observed)
    assert window.repeat_button.isEnabled()
    with output.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 2 and rows[0]["leak_observed"] == ""
    assert rows[1]["leak_observed"] == ("1" if probe == "fr6" else "0")
    assert rows[1]["drop_cmh2o"] == "1.25"
    assert rows[0]["pressure_cmh2o"] == "37.25"
    window._go_home()
    assert not window.mode_badge.isVisible()


def test_fr12_without_bench_is_simulated(qtbot, physical):
    window, _ = physical
    window.controller.bench = None
    choose(qtbot, window.home, "Sondas")
    choose(qtbot, window.model_menus["probes"], "BA-012-SEMI")
    assert window.mode_badge.text() == "SIMULACIÓN"
    assert window.scenario.isVisible() and not window.seconds.isVisible()
    scan_and_start(qtbot, window)
    assert not window.controller.session.physical
    window.controller.cancel()
    assert not window.pressures.isVisible()
    assert "demo" in window.outcome.text()


@pytest.mark.parametrize("family", ["Sensores", "Equipos"])
def test_other_families_remain_simulated(qtbot, physical, family):
    window, bench = physical
    bench.start = lambda *args: pytest.fail("Unexpected hardware access")
    choose(qtbot, window.home, family)
    if family == "Equipos":
        choose(qtbot, window.model_menus["equipment"], "Gr/GrH")
    assert window.scenario.isVisible() and not window.seconds.isVisible()
    scan_and_start(qtbot, window)
    assert window.controller._timer.isActive()
    window.controller.cancel()
    assert window.controller.session.outcome is Outcome.CANCELLED


@pytest.mark.parametrize("cancel", [True, False])
def test_bench_interruption(qtbot, physical, cancel):
    window, bench = physical
    bench.script.write_text("import sys\nsys.stdin.readline()\n" + (
        "print('BENCH [\"sample\",\"llenado\",0.2,10,0]', flush=True)\nsys.stdin.read()\n"
        if cancel else "sys.exit('Error P1')\n"), encoding="utf-8")
    choose(qtbot, window.home, "Sondas")
    choose(qtbot, window.model_menus["probes"], "BA-A-SEMI")
    scan_and_start(qtbot, window)
    if cancel:
        qtbot.waitUntil(lambda: "Inflado" in window.metrics.text(), timeout=5000)
        window.controller.cancel()
    qtbot.waitUntil(lambda: not window.controller.active, timeout=5000)
    assert window.controller.session.outcome == (Outcome.CANCELLED if cancel else Outcome.BENCH_ERROR)
    assert window.controller.session.comparison is None
    assert not window.leak_question.isVisible()
    assert not window.controller.label_leak(True)
    if not cancel:
        assert "Error P1" in window.result_summary.text()


@pytest.mark.parametrize("last", ["interrumpido,RELATIVO_P1,,", "registro,RELATIVO_P1,1,0",
                                  "registro,RELATIVO_P1,,", "registro,CICLO_P1,1,"])
def test_reject_invalid_or_labeled_csv(tmp_path, last):
    path = tmp_path / "test.csv"
    path.write_text("phase,mode,drop_cmh2o,leak_observed\n" + last, encoding="utf-8")
    original = path.read_bytes()
    with pytest.raises(ValueError):
        save_observation(path, True)
    assert path.read_bytes() == original
    assert list(tmp_path.iterdir()) == [path]


def scan_and_start(qtbot, window):
    assert window.start_button.isEnabled()
    qtbot.keyClicks(window.identifier, "(10)001")
    qtbot.keyClick(window.identifier, Qt.Key_Return)
    qtbot.mouseClick(window.start_button, Qt.LeftButton)
