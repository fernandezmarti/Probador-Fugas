"""Identificación de P1. Solo --experimental acciona el banco físico."""

import argparse
import csv
from math import exp, isfinite
from pathlib import Path
import time
from typing import Callable, Iterator, Optional, Sequence, TextIO

if __package__:
    from .pressure_profiles import PLANT_PROBE as PROBE, FillProfile
    from .record_pressure import RAW_MAX, RAW_MIN, decode_pressure, reserve_spi
    from .run_bench_v1 import STEP_DURATION_S, STEP_LIMIT_CMH2O, supervised_cycle
else:
    from pressure_profiles import PLANT_PROBE as PROBE, FillProfile
    from record_pressure import RAW_MAX, RAW_MIN, decode_pressure, reserve_spi
    from run_bench_v1 import STEP_DURATION_S, STEP_LIMIT_CMH2O, supervised_cycle


STEP_MS = 10
PULSE_MS = int(STEP_DURATION_S * 1000)
POST_MS = 20000


def simulate(scenario: str) -> Iterator[tuple]:
    """Reloj virtual. Curvas ficticias para verificar el corte y el registro."""
    yield ("SIMULACION", 0, "abrir_v1", 0.0, False, True, None, "")
    yield ("SIMULACION", 20, "encender_bomba", 0.0, True, True, None, "")
    asymptote = STEP_LIMIT_CMH2O + 3 if scenario == "sobrepresion" else 48.0
    for t in range(0, PULSE_MS + 1, STEP_MS):
        p = asymptote * (1 - exp(-t / 900))
        reason = ""
        if not isfinite(p):
            raise ValueError("Presión simulada inválida")
        if p >= STEP_LIMIT_CMH2O:
            reason = "sobrepresion"
        elif t == PULSE_MS:
            reason = "tiempo"
        if reason:
            break
        yield ("SIMULACION", 20 + t, "llenado", p, True, True, None, "")
    stop = 20 + t
    yield ("SIMULACION", stop, "apagar_bomba", p, False, True, None, reason)
    yield ("SIMULACION", stop, "cerrar_v1", p, False, False, 0, "")
    for dt in range(0, POST_MS + 1, STEP_MS):
        yield ("SIMULACION", stop + dt, "registro", p * exp(-dt / 90000),
               False, False, dt / 1000, "")


def record(stream: TextIO, read: Callable[[], Sequence[int]]) -> None:
    """Registrar P1 sin inferir cuándo se activa o detiene una bomba externa."""
    writer = csv.writer(stream)
    writer.writerow(("mode", "elapsed_s", "pressure_cmh2o", "raw_pressure", "status"))
    start = time.monotonic()
    while True:
        tick = time.monotonic()
        status, raw, pressure = decode_pressure(read())
        elapsed = time.monotonic() - start
        if not RAW_MIN <= raw <= RAW_MAX:
            pressure = None
        writer.writerow(("PASIVO", f"{elapsed:.6f}", pressure, raw, status))
        stream.flush()
        delay = tick + STEP_MS / 1000 - time.monotonic()
        if delay > 0:
            time.sleep(delay)


def prompt_profile() -> FillProfile:
    """Leer parámetros antes de reservar las salidas."""
    print("Planta con control de sondas. Máximo 3 s. Enter acepta el valor entre corchetes.")

    def ask(label: str, default: float) -> str:
        return input(f"{label} [{default}]: ").strip().replace(",", ".") or str(default)

    return FillProfile(
        float(ask("Objetivo en cmH₂O (máximo 35)", PROBE.target_cmh2o)),
        float(ask("Corte instantáneo en cmH₂O (máximo 60)", PROBE.peak_cmh2o)),
        int(ask("Cantidad de muestras consecutivas", PROBE.required_samples)),
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, metavar="ARCHIVO.csv")
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--simulate", choices=("normal", "sobrepresion"))
    modes.add_argument("--experimental", action="store_true",
                       help=f"Escalón físico de hasta {STEP_DURATION_S:g} s con PWM y corte configurables")
    modes.add_argument("--passive", action="store_true", help="Leer SPI0/CE0 hasta Ctrl+C, sin corte físico")
    parser.add_argument("--controlled", action="store_true",
                        help="Con --experimental, pedir objetivo, límite y muestras para sondas")
    args = parser.parse_args(argv)
    if args.controlled and not args.experimental:
        parser.error("--controlled requiere --experimental")
    try:
        if args.experimental:
            custom = prompt_profile() if args.controlled else None
            return supervised_cycle(args.output, opening_ms=20, retry_stale=False,
                                    identification=not args.controlled, custom=custom)
        if args.simulate:
            print("SIMULACIÓN. Sin conexión al banco.")
            with args.output.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(("mode", "elapsed_ms", "event", "pressure_cmh2o", "pump_on",
                                 "v1_open", "since_close_s", "stop_reason"))
                for row in simulate(args.simulate):
                    writer.writerow(row)
                    if row[-1]:
                        print(f"Corte virtual por {row[-1]} a los {row[1]-20} ms de bombeo.")
        else:
            import spidev

            print("SOLO LECTURA. No controla ni detiene la bomba. Ctrl+C termina el registro.", flush=True)
            with reserve_spi():
                spi = spidev.SpiDev()
                spi.open(0, 0)
                try:
                    spi.max_speed_hz = 500_000
                    spi.mode = 0
                    spi.bits_per_word = 8
                    with args.output.open("x", encoding="utf-8", newline="") as stream:
                        record(stream, lambda: spi.xfer2([0, 0]))
                finally:
                    spi.close()
    except KeyboardInterrupt:
        print("Registro interrumpido.")
        return 130
    except (ImportError, OSError, ValueError, RuntimeError, EOFError) as error:
        parser.exit(1, f"No se pudo completar el registro: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
