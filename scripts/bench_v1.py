"""Simulación de banco con una bomba, V1 y P1. Sin acceso a GPIO ni SPI."""

import argparse
import csv
from math import isfinite
from pathlib import Path
from typing import Iterator


if __package__:
    from .pressure_profiles import PROBE, ConsecutiveTarget
else:
    from pressure_profiles import PROBE, ConsecutiveTarget

RECORD_MS = 20_000
STEP_MS = 10
OPENING_MS = 20


class SimulatedFill:
    """Decidir el corte de un llenado virtual con muestras de P1 en cmH₂O."""

    def __init__(self) -> None:
        self.target = ConsecutiveTarget(PROBE)

    def update(self, elapsed_ms: float, pressure: float) -> str:
        """Tiempo relativo al encendido virtual de la bomba."""
        if elapsed_ms >= 8000:
            return "tiempo"
        if not isfinite(pressure):
            return "error"
        if pressure >= PROBE.peak_cmh2o:
            return "sobrepresión"
        if self.target.update(pressure):
            return "objetivo"
        return "llenado"


def simulate() -> Iterator[tuple[str, int, str, float, bool, bool]]:
    """Reloj virtual y curva ficticia para comprobar el orden de eventos."""
    elapsed_ms = 0
    pressure = 0.0
    yield "SIMULACION", elapsed_ms, "abrir_v1", pressure, False, True
    elapsed_ms += OPENING_MS
    yield "SIMULACION", elapsed_ms, "encender_bomba", pressure, True, True
    controller = SimulatedFill()
    while True:
        pump_ms = elapsed_ms - OPENING_MS
        pressure = pump_ms * 0.0125
        if pump_ms == 0:
            yield "SIMULACION", elapsed_ms, "activar_control", pressure, True, True
        yield "SIMULACION", elapsed_ms, "llenado", pressure, True, True
        decision = controller.update(pump_ms, pressure)
        if decision != "llenado":
            break
        elapsed_ms += STEP_MS
    yield "SIMULACION", elapsed_ms, "apagar_bomba", pressure, False, True
    if decision != "objetivo":
        yield "SIMULACION", elapsed_ms, decision, pressure, False, True
        return
    yield "SIMULACION", elapsed_ms, "cerrar_v1", pressure, False, False
    for offset_ms in range(0, RECORD_MS + 1, STEP_MS):
        sample = pressure - offset_ms / 10_000
        yield "SIMULACION", elapsed_ms + offset_ms, "registro", sample, False, False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, metavar="ARCHIVO.csv")
    args = parser.parse_args()
    print("SIMULACIÓN con reloj virtual. Sin control físico ni lecturas reales.")
    try:
        with args.output.open("x", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow(("mode", "elapsed_ms", "event", "pressure_cmh2o", "pump_on", "v1_open"))
            writer.writerows(simulate())
    except OSError as error:
        parser.exit(1, f"No se pudo guardar la simulación: {error}\n")
    print(f"Simulación guardada en {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
