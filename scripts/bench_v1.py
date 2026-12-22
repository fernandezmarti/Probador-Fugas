"""Simulación de banco con una bomba, V1 y P1. Sin acceso a GPIO ni SPI."""

import argparse
from collections import deque
import csv
from math import isfinite
from pathlib import Path
from statistics import median
from typing import Iterator


TARGET_CMH2O = 35.0
PEAK_CMH2O = 60.0
RECORD_MS = 20_000
STEP_MS = 10
OPENING_MS = 20
CONTROL_DELAY_MS = 100


class SimulatedFill:
    """Decidir el corte de un llenado virtual con muestras de P1 en cmH₂O."""

    def __init__(self) -> None:
        self.window: deque[float] = deque(maxlen=3)

    def update(self, elapsed_ms: float, pressure: float) -> str:
        """Tiempo relativo al encendido virtual de la bomba."""
        if elapsed_ms >= 5000:
            return "tiempo"
        if not isfinite(pressure):
            return "error"
        if pressure >= PEAK_CMH2O:
            return "sobrepresión"
        if elapsed_ms < CONTROL_DELAY_MS:
            return "llenado"
        self.window.append(pressure)
        if len(self.window) == 3 and median(self.window) >= TARGET_CMH2O:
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
        if pump_ms == CONTROL_DELAY_MS:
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
