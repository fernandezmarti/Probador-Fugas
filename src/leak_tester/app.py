"""Desktop and device entry point."""

import argparse
from importlib.resources import files
from typing import Optional, Sequence

from PyQt5.QtWidgets import QApplication

from .application import Controller
from .ui.window import Window

DEFAULT_WINDOW_SIZE = (1024, 600)


def parse_size(value: str) -> tuple[int, int]:
    try:
        width, height = map(int, value.lower().split("x"))
    except ValueError as error:
        raise argparse.ArgumentTypeError("Usá el formato ANCHOxALTO.") from error
    if width <= 0 or height <= 0:
        raise argparse.ArgumentTypeError("Las dimensiones deben ser positivas.")
    return width, height


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Probador de fugas en simulación.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--window", action="store_true", help="Abrir en ventana (predeterminado).")
    mode.add_argument("--fullscreen", action="store_true", help="Abrir en pantalla completa.")
    parser.add_argument("--size", type=parse_size, default=DEFAULT_WINDOW_SIZE,
                        help="Tamaño de ventana (predeterminado: 1024x600).")
    args = parser.parse_args(argv)

    app = QApplication(["leak_tester"])
    app.setStyle("Fusion")
    app.setStyleSheet(files("leak_tester").joinpath("theme.qss").read_text(encoding="utf-8"))
    window = Window(Controller())
    window.resize(*args.size)
    if args.fullscreen:
        window.showFullScreen()
    else:
        window.show()
    return app.exec_()
