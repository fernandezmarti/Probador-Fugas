"""Ensayo experimental supervisado con P1. Acciona el banco físico."""

import argparse
from contextlib import ExitStack
import csv
from pathlib import Path
import signal
import sys
from threading import Timer
import time
from typing import Callable, Protocol, Sequence, TextIO

if __package__:
    from .record_pressure import RAW_MAX, RAW_MIN, SAMPLE_INTERVAL_S, decode_pressure, reserve_spi
else:
    from record_pressure import RAW_MAX, RAW_MIN, SAMPLE_INTERVAL_S, decode_pressure, reserve_spi


class Output(Protocol):
    def on(self) -> None: ...
    def off(self) -> None: ...


def run_cycle(
    pump: Output, valves: Sequence[Output], read: Callable[[], Sequence[int]], file: TextIO
) -> None:
    """Ejecutar una vez. El propietario de las salidas debe mantener su estado final."""
    writer = csv.writer(file)
    writer.writerow(("phase", "elapsed_s", "since_close_s", "pressure_cmh2o", "raw_pressure", "status", "error"))
    file.flush()
    start = time.monotonic()
    closed = None
    rows = []
    writing = False
    watchdog = Timer(5.0, pump.off)

    def sample(phase: str) -> float:
        status, raw, pressure = decode_pressure(read())
        now = time.monotonic()
        rows.append((phase, now - start, None if closed is None else now - closed, pressure, raw, status, ""))
        if pressure is None or not RAW_MIN <= raw <= RAW_MAX:
            raise RuntimeError("Lectura P1 inválida")
        if pressure >= 45.0:
            raise RuntimeError("Sobrepresión en P1")
        return pressure

    try:
        pump.off()
        for valve in valves:
            valve.off()
        if sample("inicial") >= 35:
            raise RuntimeError("P1 ya alcanzó el objetivo")
        valves[0].on()
        if sample("apertura") >= 35:
            raise RuntimeError("Presión residual al abrir V1")
        deadline = time.monotonic() + 5.0
        watchdog.start()
        if time.monotonic() >= deadline:
            raise TimeoutError("Tiempo agotado antes del arranque")
        pump.on()
        while True:
            if time.monotonic() >= deadline:
                raise TimeoutError("Llenado agotado")
            pressure = sample("llenado")
            if time.monotonic() >= deadline:
                raise TimeoutError("Llenado agotado")
            if pressure >= 35.0:
                break
            time.sleep(min(SAMPLE_INTERVAL_S, max(0.0, deadline - time.monotonic())))
        pump.off()
        watchdog.cancel()
        valves[0].off()
        closed = time.monotonic()
        while True:
            sample("registro")
            if rows[-1][2] >= 20.0:
                break
            time.sleep(SAMPLE_INTERVAL_S)
        writing = True
        writer.writerows(rows)
        file.flush()
    except BaseException as error:
        # Intentar todas las salidas incluso si una de ellas falla.
        failures = []
        for action in [pump.off, *(valve.on for valve in valves)]:
            try:
                action()
            except Exception as exc:
                failures.append(str(exc))
        if not writing:
            writer.writerows(rows)
        writer.writerow(("interrumpido", time.monotonic() - start, "", "", "", "",
                         f"{type(error).__name__}: {error}"))
        file.flush()
        if failures:
            raise RuntimeError(f"Fallo de salidas: {failures}") from error
        raise
    finally:
        watchdog.cancel()
        if watchdog.ident is not None:
            watchdog.join()


def interrupt(signum: int, frame: object) -> None:
    raise KeyboardInterrupt


def supervised_cycle(output: Path) -> int:
    import spidev
    from gpiozero import DigitalOutputDevice

    if not sys.stdin.isatty():
        raise RuntimeError("Se requiere una terminal presencial")
    print("BANCO REAL. Sin P0 ni venteo. Una falla puede comunicar V1–V4.")
    if input("Con alimentación de actuadores cortada, escribí PREPARAR: ") != "PREPARAR":
        return 2
    with ExitStack() as stack:
        stack.enter_context(reserve_spi())
        spi = spidev.SpiDev()
        spi.open(0, 0)
        stack.callback(spi.close)
        spi.max_speed_hz = 500_000
        spi.mode = 0
        spi.bits_per_word = 8

        def read() -> Sequence[int]:
            return spi.xfer2([0, 0])

        def device(pin: int) -> Output:
            return stack.enter_context(DigitalOutputDevice(pin, active_high=True, initial_value=False))

        pump = device(27)
        valves = [device(pin) for pin in (2, 3, 4, 17)]
        _, raw, pressure = decode_pressure(read())
        if pressure is None or not RAW_MIN <= raw <= RAW_MAX or pressure >= 35:
            raise RuntimeError("Verificar P1. Arranque inhibido")
        file = stack.enter_context(output.open("x", newline="", encoding="utf-8"))
        previous = signal.signal(signal.SIGTERM, interrupt)
        stack.callback(signal.signal, signal.SIGTERM, previous)
        stack.callback(signal.signal, signal.SIGINT, signal.getsignal(signal.SIGINT))
        try:
            print(f"P1 inicial: {pressure:.2f} cmH₂O. Verificá descarga y corte independiente.")
            if input("Con el banco verificado y alimentado, escribí INICIAR: ") != "INICIAR":
                return 2
            print("Ciclo en curso. Ctrl+C solicita cancelación.", flush=True)
            run_cycle(pump, valves, read, file)
            print(f"Registro completo: {output}. La carga puede seguir presurizada.")
        except BaseException as error:
            print(f"Ciclo interrumpido: {type(error).__name__} {error}", file=sys.stderr)
            raise
        finally:
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            try:
                pump.off()
            finally:
                print("Cortá la alimentación de actuadores. Puede quedar presión residual.", flush=True)
                while input("Confirmá el corte con CORTADA para liberar GPIO: ") != "CORTADA":
                    pass
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, metavar="ARCHIVO.csv")
    parser.add_argument("--experimental", action="store_true", required=True,
                        help="Ejecutar un ciclo físico supervisado en la Raspberry Pi")
    args = parser.parse_args()
    try:
        return supervised_cycle(args.output)
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        parser.exit(1, f"Banco: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
