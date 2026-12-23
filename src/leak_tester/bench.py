"""Enlace asíncrono al proceso de adquisición de la Raspberry Pi."""

import json
from pathlib import Path
import sys
from typing import Optional

from PyQt5.QtCore import QObject, QProcess, pyqtSignal

from .simulator import Sample


class Bench(QObject):
    sample = pyqtSignal(object)
    finished = pyqtSignal(object, str, bool)

    def __init__(self, script: Path, directory: Path) -> None:
        super().__init__()
        self.script = script
        self.directory = directory
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self._read)
        self.process.finished.connect(self._finish)
        self.process.errorOccurred.connect(self._error)
        self.cancelled = False
        self.seconds = 15.0
        self.result: Optional[tuple[float, float, float]] = None

    def start(self, probe: str, seconds: float, filename: str) -> None:
        self.seconds = seconds
        self.cancelled = False
        self.result = None
        request = {"probe": probe, "seconds": seconds, "output": str(self.directory / filename)}
        self.process.start(sys.executable, ["-u", str(self.script)])
        self.process.write((json.dumps(request) + "\n").encode())

    def cancel(self) -> None:
        if not self.cancelled:
            self.cancelled = True
            self.process.closeWriteChannel()
            self.process.terminate()

    def _read(self) -> None:
        while self.process.canReadLine():
            line = bytes(self.process.readLine())
            if not line.startswith(b"BENCH "):
                continue
            event, *data = json.loads(line[6:])
            if event == "result":
                self.result = tuple(data)
            elif event == "sample":
                phase, elapsed, pressure, since_close = data
                stage, progress = "Preparación", 0
                if phase == "llenado":
                    stage, progress = "Inflado", min(19, int(elapsed * 20 / 8))
                elif phase == "registro":
                    stage = "Registro"
                    if since_close < .05:
                        stage = "Estabilización"
                    elif since_close < 1.05:
                        stage = "Media inicial"
                    elif since_close < self.seconds:
                        stage = "Espera"
                    elif since_close < self.seconds + 1:
                        stage = "Media final"
                    progress = min(99, 20 + int(80 * since_close / max(20, self.seconds + 1)))
                self.sample.emit(Sample(round(elapsed * 1000), stage, pressure, progress, None))

    def _error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.FailedToStart:
            self.finished.emit(None, self.process.errorString(), self.cancelled)

    def _finish(self, code: int, status: QProcess.ExitStatus) -> None:
        self._read()
        errors = bytes(self.process.readAllStandardError()).decode("utf-8", "replace").strip()
        ok = code == 0 and status == QProcess.NormalExit and self.result is not None
        message = "" if ok else (errors.splitlines() or ["El proceso terminó sin medición"])[-1]
        self.finished.emit(self.result if ok else None, message, self.cancelled)
