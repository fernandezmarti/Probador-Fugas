"""Reusable image, product selection and visual inspection widgets."""

import re
from importlib.resources import as_file, files
from pathlib import Path
from typing import Callable

from PyQt5.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, QTimer, pyqtSignal
from PyQt5.QtGui import QImage, QImageReader, QPixmap, QResizeEvent
from PyQt5.QtWidgets import (
    QApplication, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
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
        try:
            self.signals.loaded.emit(self.request, image)
        except RuntimeError:
            # Qt can destroy the signal object during application shutdown.
            pass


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
        self._fill_width = False

    def load(self, parts: tuple[str, ...], placeholder: str, *, fill_width: bool = False) -> None:
        self._fill_width = fill_width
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
        size = self.contentsRect().size()
        if self._source.isNull() or size.isEmpty():
            return
        if self._fill_width:
            width = max(1, round(size.width() * 0.9))
            pixmap = self._source.scaledToWidth(width, Qt.SmoothTransformation)
            if pixmap.height() > size.height():
                top = (pixmap.height() - size.height()) // 2
                pixmap = pixmap.copy(0, top, width, size.height())
        else:
            pixmap = self._source.scaled(size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.setPixmap(pixmap)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._fit()


class ProductCard(QPushButton):
    def __init__(self, product: Product, model: str = "") -> None:
        super().__init__()
        self.setProperty("role", "product")
        name = model or product.name
        self.setAccessibleName(name)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        image = AssetImage()
        # Model labels may contain slashes that are unsuitable for asset filenames.
        filename = f"{model.replace('/', '-').replace(' ', '-')}.png" if model else product.image
        image.load(("products", filename), f"Imagen de {model or product.name.lower()}")
        title = label(name, "cardTitle")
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

    def __init__(self, cancel: Callable[[], None]) -> None:
        super().__init__()
        self._check_id = ""
        self._unlock = QTimer(self)
        self._unlock.setSingleShot(True)
        self._unlock.setTimerType(Qt.PreciseTimer)
        self._unlock.timeout.connect(self._enable_answers)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(12)
        self._grid.setVerticalSpacing(6)
        self.title = label("", "stage")
        self.image = AssetImage()
        self.instruction = label("", "checkCopy")
        self.acceptance = label("", "checkCopy")
        self._copy = QWidget()
        self._copy.setProperty("role", "inspectionCopy")
        copy = QVBoxLayout(self._copy)
        copy.setContentsMargins(0, 0, 0, 0)
        copy.setSpacing(4)
        for paragraph in (self.instruction, self.acceptance):
            paragraph.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            copy.addWidget(paragraph, 1)

        self.confirm = button("Conforme", lambda: self._respond(Response.CONFIRMED), "conforming")
        self.anomaly = button("No conforme", lambda: self._respond(Response.ANOMALY), "nonconforming")
        self._actions = QWidget()
        self._cancel = button("Cancelar ensayo", cancel, "danger")
        self._buttons = QGridLayout(self._actions)
        self._buttons.setContentsMargins(0, 0, 0, 0)
        self._buttons.setSpacing(6)
        self._buttons.setColumnStretch(0, 1)
        self._buttons.setColumnStretch(1, 1)
        self._buttons.setSpacing(6)
        self._actions.setLayout(self._buttons)
        self._arrange(expanded=True)

    def _arrange(self, expanded: bool) -> None:
        grid = self._grid
        for widget in (self.title, self.image, self._copy, self._actions):
            grid.removeWidget(widget)
        self._buttons.addWidget(self.confirm, 0, 0)
        self._buttons.addWidget(self.anomaly, 0, 1)
        if expanded:
            grid.addWidget(self.image, 0, 0, 3, 1)
            grid.addWidget(self.title, 0, 1)
            grid.addWidget(self._copy, 1, 1)
            grid.addWidget(self._actions, 2, 1)
            self._buttons.addWidget(self._cancel, 1, 0, 1, 2)
            self._buttons.setColumnStretch(2, 0)
            grid.setColumnStretch(0, 2)
            grid.setColumnStretch(1, 1)
        else:
            grid.addWidget(self.title, 0, 0, 1, 2)
            grid.addWidget(self.image, 1, 0)
            grid.addWidget(self._copy, 1, 1)
            grid.addWidget(self._actions, 2, 0, 1, 2)
            self._buttons.addWidget(self._cancel, 0, 2)
            self._buttons.setColumnStretch(2, 1)
            grid.setColumnStretch(0, 6)
            grid.setColumnStretch(1, 5)
        grid.setRowStretch(1, 1)

    def show_check(self, product: str, check: Check, position: int, total: int) -> None:
        self._check_id = check.id
        self.title.setText(f"Control {position} de {total} · {allow_long_word_wrap(check.title)}")
        self.image.load(("checks", product, check.image), f"Imagen del control {position}",
                        fill_width=product == "probes")
        self.instruction.setText(f"Instrucción · {allow_long_word_wrap(check.instruction)}")
        self.acceptance.setVisible(check.acceptance is not None)
        self.acceptance.setText(
            f"Criterio visual · {allow_long_word_wrap(check.acceptance)}" if check.acceptance else ""
        )
        # Reserve two rows of 48 px actions in the sidebar at 800 × 480.
        paragraphs = (self.title, self.instruction, self.acceptance) if check.acceptance else (
            self.title, self.instruction
        )
        self._arrange(expanded=sum(paragraph.heightForWidth(230) for paragraph in paragraphs) <= 190)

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
