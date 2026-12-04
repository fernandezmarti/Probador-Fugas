import pytest

pytest.importorskip("PyQt5")
pytest.importorskip("pytestqt")

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QPushButton

from leak_tester.application import Controller
from leak_tester.config import PRODUCTS
from leak_tester.domain import Outcome, Scenario
from leak_tester.ui.window import Window


def click(qtbot, page, text):
    control = next(button for button in page.findChildren(QPushButton) if button.text() == text)
    qtbot.mouseClick(control, Qt.LeftButton)


@pytest.mark.parametrize("product", PRODUCTS)
def test_product_flow(qtbot, product):
    window = Window(Controller())
    qtbot.addWidget(window)
    window.show()
    click(qtbot, window.home, product)
    assert window.stack.currentWidget() is window.preparation
    assert window.product.currentText() == product
    click(qtbot, window.preparation, "Generar ID demo")
    click(qtbot, window.preparation, "Iniciar ensayo")
    assert window.stack.currentWidget() is window.running
    assert not window.controller.start(Scenario.ERROR)

    with qtbot.waitSignal(window.controller.finished, timeout=500) as result:
        click(qtbot, window.running, "Cancelar ensayo demo")

    assert result.args == [Outcome.CANCELLED]
    assert window.stack.currentWidget() is window.result
    assert "0001" in window.details.text()
    click(qtbot, window.result, "Nuevo ensayo")
    assert window.stack.currentWidget() is window.preparation
    assert window.product.currentText() == product
    assert "sin asignar" in window.identifier.text()
    click(qtbot, window.preparation, "Volver al inicio")
    assert window.stack.currentWidget() is window.home


@pytest.mark.parametrize("scenario, expected", [
    (Scenario.PASS, Outcome.PASSED),
    (Scenario.FAIL, Outcome.FAILED),
    (Scenario.ERROR, Outcome.ERROR),
])
def test_timed_result(qtbot, scenario, expected):
    window = Window(Controller())
    qtbot.addWidget(window)
    window.show()
    click(qtbot, window.home, PRODUCTS[0])
    window.scenario.setCurrentIndex(window.scenario.findData(scenario))
    with qtbot.waitSignal(window.controller.finished, timeout=10000) as result:
        click(qtbot, window.preparation, "Iniciar ensayo")
    assert result.args == [expected]
    assert window.stack.currentWidget() is window.result
    assert window.outcome.text() == expected.value
