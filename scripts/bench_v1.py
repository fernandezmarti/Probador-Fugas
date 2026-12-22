"""Simulación de banco con una bomba, V1 y P1. Sin acceso a GPIO ni SPI."""

import argparse
import csv
from pathlib import Path
from typing import Iterator


TARGET_CMH2O = 35.0
RECORD_MS = 20_000
STEP_MS = 20


def simulate() -> Iterator[tuple[str, int, str, float, bool, bool]]:
    """Reloj virtual y curva ficticia para comprobar el orden de eventos."""
    elapsed_ms = 0
    pressure = 0.0
    yield "SIMULACION", elapsed_ms, "abrir_v1", pressure, False, True
    yield "SIMULACION", elapsed_ms, "encender_bomba", pressure, True, True
    while pressure < TARGET_CMH2O:
        elapsed_ms += STEP_MS
        pressure += 0.25
        yield "SIMULACION", elapsed_ms, "llenado", pressure, True, True
    yield "SIMULACION", elapsed_ms, "apagar_bomba", pressure, False, True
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
