"""Registro de la observación manual en el CSV de una medición completa."""

import csv
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from PyQt5.QtCore import QThread


def save_observation(path: Path, observed: bool) -> None:
    """Reemplazar el archivo solo tras validar y escribir el resumen completo."""
    temporary = None
    try:
        with path.open(encoding="utf-8", newline="") as source, NamedTemporaryFile(
            mode="w", dir=path.parent, encoding="utf-8", newline="", delete=False
        ) as target:
            temporary = Path(target.name)
            reader = csv.DictReader(source, strict=True)
            fields = reader.fieldnames or []
            required = {"phase", "mode", "drop_cmh2o", "leak_observed"}
            if not required.issubset(fields):
                raise ValueError("Formato de CSV incompatible")
            writer = csv.DictWriter(target, fieldnames=fields)
            writer.writeheader()
            found = False
            for row in reader:
                if found or row["leak_observed"] != "" or row["phase"] == "interrumpido":
                    raise ValueError("CSV interrumpido, modificado o ya etiquetado")
                if row["drop_cmh2o"]:
                    if row["phase"] != "registro" or row["mode"] != "RELATIVO_P1":
                        raise ValueError("Resumen de presión incompatible")
                    row["leak_observed"] = "1" if observed else "0"
                    found = True
                writer.writerow(row)
            if not found:
                raise ValueError("Falta el resumen de presión")
            target.flush()
            os.fsync(target.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class ObservationWriter(QThread):
    def __init__(self, path: Path, observed: bool) -> None:
        super().__init__()
        self.path = path
        self.observed = observed
        self.error = ""

    def run(self) -> None:
        try:
            save_observation(self.path, self.observed)
        except (OSError, ValueError, csv.Error) as error:
            self.error = str(error)
