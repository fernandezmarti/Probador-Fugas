"""Desktop and device entry point."""

import argparse
from pathlib import Path
import sys
from importlib.resources import files
from typing import Optional, Sequence

from PyQt5.QtWidgets import QApplication

from .application import Controller
from .bench import Bench
from .ui.window import Window

DEFAULT_WINDOW_SIZE = (1024, 600)


def is_raspberry_pi(model: Path = Path("/proc/device-tree/model")) -> bool:
    try:
        return model.read_bytes().startswith(b"Raspberry Pi ")
    except OSError:
        return False


def parse_size(value: str) -> tuple[int, int]:
    try:
        width, height = map(int, value.lower().split("x"))
    except ValueError as error:
        raise argparse.ArgumentTypeError("Usá el formato ANCHOxALTO.") from error
    if width <= 0 or height <= 0:
        raise argparse.ArgumentTypeError("Las dimensiones deben ser positivas.")
    return width, height


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Probador de fugas")
    hardware = parser.add_mutually_exclusive_group()
    hardware.add_argument("--bench", action="store_true", help="Habilitar banco físico Fr6/Fr8/Fr12 en Raspberry Pi")
    hardware.add_argument("--simulate", action="store_true", help="Simular todos los modelos")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--window", action="store_true", help="Abrir en ventana (predeterminado).")
    mode.add_argument("--fullscreen", action="store_true", help="Abrir en pantalla completa.")
    parser.add_argument("--size", type=parse_size, default=DEFAULT_WINDOW_SIZE,
                        help="Tamaño de ventana (predeterminado: 1024x600).")
    args = parser.parse_args(argv)

    bench = None
    use_bench = args.bench or (not args.simulate and is_raspberry_pi())
    if use_bench:
        script = Path(__file__).resolve().parents[2] / "scripts" / "gui_probe.py"
        if not sys.platform.startswith("linux") or not script.is_file():
            parser.error("El banco requiere Raspberry Pi OS y una instalación editable del repositorio.")
    app = QApplication(["leak_tester"])
    if use_bench:
        bench = Bench(script, Path.home() / "pruebas fugas")
    app.setStyle("Fusion")
    app.setStyleSheet(files("leak_tester").joinpath("theme.qss").read_text(encoding="utf-8"))
    window = Window(Controller(bench=bench))
    window.resize(*args.size)
    if args.fullscreen:
        window.showFullScreen()
    else:
        window.show()
    return app.exec_()
