"""Reusable image, product selection and visual inspection widgets."""

import re
from importlib.resources import as_file, files
from pathlib import Path
from typing import Callable

from PyQt5.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, QTimer, pyqtSignal
from PyQt5.QtGui import QImage, QImageReader, QPixmap, QResizeEvent
from PyQt5.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from ..config import Product
from ..inspection import Check, Response


def label(text: str, style: str = "") -> QLabel:
    widget = QLabel(text)
    widget.setProperty("role", style)
    widget.setTextFormat(Qt.PlainText)
    widget.setWordWrap(True)
    return widget


def button(text: str, action: Callable[[], None], style: str = "") -> QPushButton:
    widget = QPushButton(text)
    widget.setProperty("role", style)
    widget.clicked.connect(action)
    return widget


def row(*widgets: QWidget) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setSpacing(10)
    for widget in widgets:
        layout.addWidget(widget, 1)
    return layout


class AssetSignals(QObject):
    loaded = pyqtSignal(int, QImage)


class ReadAsset(QRunnable):
    def __init__(self, parts: tuple[str, ...], request: int) -> None:
        super().__init__()
        self.parts = parts
        self.request = request
        self.signals = AssetSignals()

    def run(self) -> None:
        image = QImage()
        base = files("leak_tester").joinpath("assets")
        resource = base
        for part in self.parts:
            resource = resource.joinpath(part)
        try:
            if isinstance(resource, Path) and not resource.resolve().is_relative_to(base.resolve()):
                return
            with as_file(resource) as path:
                reader = QImageReader(str(path))
                reader.setAutoTransform(True)
                dimensions = reader.size()
                if dimensions.isValid():
                    if max(dimensions.width(), dimensions.height()) > 800:
                        dimensions.scale(QSize(800, 800), Qt.KeepAspectRatio)
                        reader.setScaledSize(dimensions)
                    image = reader.read()
        except (OSError, RuntimeError):
            pass
        self.signals.loaded.emit(self.request, image)


class AssetImage(QLabel):
    def __init__(self) -> None:
        super().__init__()
        self.setProperty("role", "asset")
        self.setAlignment(Qt.AlignCenter)
        self.setTextFormat(Qt.PlainText)
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.setMinimumSize(100, 96)
        self._source = QPixmap()
        self._request = 0

    def load(self, parts: tuple[str, ...], placeholder: str) -> None:
        self._source = QPixmap()
        self._request += 1
        self.setAccessibleName(placeholder)
        self.setText(placeholder)
        task = ReadAsset(parts, self._request)
        task.signals.loaded.connect(self._show_image, Qt.QueuedConnection)
        QThreadPool.globalInstance().start(task)

    def _show_image(self, request: int, image: QImage) -> None:
        if request == self._request and not image.isNull():
            self._source = QPixmap.fromImage(image)
            self._fit()

    def _fit(self) -> None:
        if not self._source.isNull():
            self.setPixmap(self._source.scaled(self.contentsRect().size(), Qt.KeepAspectRatio,
                                               Qt.SmoothTransformation))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._fit()


class ProductCard(QPushButton):
    def __init__(self, product: Product) -> None:
        super().__init__()
        self.setProperty("role", "product")
        self.setAccessibleName(product.name)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        image = AssetImage()
        image.load(("products", product.image), f"Imagen de {product.name.lower()}")
        title = label(product.name, "cardTitle")
        title.setAlignment(Qt.AlignCenter)
        for child in (image, title):
            child.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout.addWidget(image, 1)
        layout.addWidget(title)


def allow_long_word_wrap(text: str) -> str:
    return re.sub(r"\S{17,}", lambda word: "\u200b".join(
        re.findall(r".{1,5}", word[0])
    ), text)


class InspectionSlide(QWidget):
    responded = pyqtSignal(str, object)

    def __init__(self) -> None:
        super().__init__()
        self._check_id = ""
        self._unlock = QTimer(self)
        self._unlock.setSingleShot(True)
        self._unlock.setTimerType(Qt.PreciseTimer)
        self._unlock.timeout.connect(self._enable_answers)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.title = label("", "stage")
        layout.addWidget(self.title)
        self.image = AssetImage()
        self.instruction = label("", "checkCopy")
        self.acceptance = label("", "checkCopy")
        copy = QVBoxLayout()
        copy.setSpacing(4)
        for paragraph in (self.instruction, self.acceptance):
            paragraph.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            copy.addWidget(paragraph, 1)
        content = QHBoxLayout()
        content.setSpacing(12)
        content.addWidget(self.image, 6)
        content.addLayout(copy, 5)
        layout.addLayout(content, 1)
        self.confirm = button("Confirmar control", lambda: self._respond(Response.CONFIRMED), "primary")
        self.anomaly = button("Detecté una anomalía", lambda: self._respond(Response.ANOMALY))

    def show_check(self, product: str, check: Check, position: int, total: int) -> None:
        self._check_id = check.id
        self.title.setText(f"Control {position} de {total} · {allow_long_word_wrap(check.title)}")
        self.image.load(("checks", product, check.image), f"Imagen del control {position}")
        self.instruction.setText(f"Instrucción · {allow_long_word_wrap(check.instruction)}")
        self.acceptance.setText(f"Criterio visual · {allow_long_word_wrap(check.acceptance)}")

    def reset(self) -> None:
        self._unlock.stop()
        self._enable_answers()

    def _enable_answers(self) -> None:
        self.confirm.setEnabled(True)
        self.anomaly.setEnabled(True)

    def _respond(self, response: Response) -> None:
        if self._unlock.isActive():
            return
        self.confirm.setEnabled(False)
        self.anomaly.setEnabled(False)
        self._unlock.start(QApplication.doubleClickInterval())
        self.responded.emit(self._check_id, response)
