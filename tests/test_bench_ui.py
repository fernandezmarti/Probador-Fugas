"""Exercise the Qt process bridge without accessing SPI or GPIO."""

from importlib.resources import files

import pytest

pytest.importorskip("PyQt5")
pytest.importorskip("pytestqt")
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

from leak_tester.application import Controller
from leak_tester.bench import Bench
from leak_tester.domain import Outcome
from leak_tester.inspection import Response
from leak_tester.ui.widgets import ProductCard
from leak_tester.ui.window import Window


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


@pytest.mark.parametrize("model,probe", [("BA-A-SEMI", "fr8"), ("BA-006-SEMI", "fr6")])
def test_measurement(qtbot, physical, model, probe):
    window, bench = physical
    bench.script.write_text(
        "import json,sys\n"
        "request=json.loads(sys.stdin.readline())\n"
        f"assert request['probe']=='{probe}' and request['seconds']==14.0\n"
        "print('BENCH [\"sample\",\"registro\",3,15.3,1.8]')\n"
        "print('BENCH [\"result\",16.5,15.25,1.25]')\n", encoding="utf-8")
    cards = window.home.findChildren(ProductCard)
    assert len(cards) == 2
    qtbot.mouseClick(next(c for c in cards if c.accessibleName() == model), Qt.LeftButton)
    QApplication.processEvents()
    assert window.seconds.value() == 15
    window.seconds.stepDown()
    assert (window.width(), window.height()) == (1024, 600)
    qtbot.mouseClick(window.start_button, Qt.LeftButton)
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


@pytest.mark.parametrize("cancel", [True, False])
def test_bench_interruption(qtbot, physical, cancel):
    window, bench = physical
    bench.script.write_text("import sys\nsys.stdin.readline()\n" + (
        "print('BENCH [\"sample\",\"llenado\",0.2,10,0]', flush=True)\nsys.stdin.read()\n"
        if cancel else "sys.exit('Error P1')\n"), encoding="utf-8")
    qtbot.mouseClick(window.home.findChildren(ProductCard)[0], Qt.LeftButton)
    qtbot.mouseClick(window.start_button, Qt.LeftButton)
    if cancel:
        qtbot.waitUntil(lambda: "Inflado" in window.metrics.text(), timeout=5000)
        window.controller.cancel()
    qtbot.waitUntil(lambda: not window.controller.active, timeout=5000)
    assert window.controller.session.outcome == (Outcome.CANCELLED if cancel else Outcome.BENCH_ERROR)
    assert window.controller.session.comparison is None
    if not cancel:
        assert "Error P1" in window.result_summary.text()
