"""Ensayo experimental supervisado con P1. Acciona el banco físico."""

import argparse
from collections import deque
from contextlib import ExitStack
import csv
from math import isfinite
from pathlib import Path
import signal
from statistics import median
import sys
from threading import Timer
import time
from typing import Callable, Optional, Protocol, Sequence, TextIO

if __package__:
    from .pressure_profiles import PROFILES, ConsecutiveTarget, FillProfile, get_profile
    from .record_pressure import RAW_MAX, RAW_MIN, decode_pressure, reserve_spi
else:
    from pressure_profiles import PROFILES, ConsecutiveTarget, FillProfile, get_profile
    from record_pressure import RAW_MAX, RAW_MIN, decode_pressure, reserve_spi


SAMPLE_INTERVAL_S = 0.010
OPENING_MIN_S = 0.020
STEP_LIMIT_CMH2O = 110.0
STEP_DURATION_S = 3.0
RETRY_INTERVAL_S = 0.020


def wait_next(previous: float, deadline: Optional[float] = None) -> None:
    """Compensar el tiempo de lectura sin acumular muestras atrasadas."""
    target = previous + SAMPLE_INTERVAL_S
    if deadline is not None:
        target = min(target, deadline)
    delay = target - time.monotonic()
    if delay > 0:
        time.sleep(delay)


class Output(Protocol):
    def on(self) -> None: ...
    def off(self) -> None: ...


def cycle_profile(product: str, identification: bool, custom: Optional[FillProfile]) -> FillProfile:
    base = get_profile(product)
    if custom is None:
        return base
    if identification or custom.target_cmh2o > base.target_cmh2o or custom.peak_cmh2o > base.peak_cmh2o:
        raise ValueError("Configuración incompatible con los límites del perfil de banco")
    return custom


def run_cycle(
    pump: Output, valves: Sequence[Output], read: Callable[[], Sequence[int]], file: TextIO,
    *, opening_ms: float = 0, retry_stale: bool = False, product: str = "sondas", identification: bool = False,
    custom: Optional[FillProfile] = None,
) -> None:
    """Ejecutar una vez. El propietario de las salidas debe mantener su estado final."""
    profile = cycle_profile(product, identification, custom)
    target = ConsecutiveTarget(profile)
    writer = csv.writer(file)
    if not isfinite(opening_ms) or opening_ms < 0:
        raise ValueError("Tiempo de apertura inválido")
    duration = STEP_DURATION_S if identification or custom is not None else 5.0
    limit = STEP_LIMIT_CMH2O if identification else profile.peak_cmh2o
    mode = "ESCALON_P1" if identification else "CICLO_P1"
    if custom is not None:
        mode = "PLANTA_CONTROLADA_P1"
    settings = ("", limit, "") if identification else (profile.target_cmh2o, limit, profile.required_samples)
    stop_reason = ""
    writer.writerow(("phase", "elapsed_s", "since_close_s", "pressure_cmh2o", "raw_pressure",
                     "status", "error", "median5_cmh2o", "command", "command_end_s",
                     "median3_cmh2o", "since_pump_on_s", "mode", "stop_reason",
                     "product", "consecutive_samples", "target_cmh2o", "peak_cmh2o", "required_samples"))
    file.flush()
    start = time.monotonic()
    closed = None
    rows = []
    writing = False
    pump_started = None
    diagnostic = deque(maxlen=3)

    def save_rows() -> None:
        """Conservar la mediana de cinco para comparar con ensayos anteriores."""
        window = deque(maxlen=5)
        previous = None
        for row in rows:
            phase, elapsed, _, value, raw, status, _, command, end, median3, count = row
            if phase != previous:
                window.clear()
            previous = phase
            filtered = None
            if status == 0 and RAW_MIN <= raw <= RAW_MAX:
                window.append(value)
                if len(window) == 5:
                    filtered = median(window)
            else:
                window.clear()
            since_pump = elapsed - (pump_started - start) if phase == "llenado" else None
            reason = ""
            if (command.startswith("apagar_bomba") and pump_started is not None
                    and elapsed >= pump_started - start):
                reason = stop_reason
            writer.writerow((*row[:7], filtered, command, end, median3, since_pump, mode, reason,
                             "" if identification else product, count, *settings))

    def order(name: str, action: Callable[[], None]) -> float:
        before = time.monotonic()
        try:
            action()
        finally:
            after = time.monotonic()
            rows.append(("orden", before - start, None, None, None, None, "", name, after - start, None, None))
        return after

    watchdog = Timer(duration, order, args=("apagar_bomba_timer", pump.off))

    def sample(phase: str) -> float:
        nonlocal stop_reason
        # Nunca esperar una nueva conversión con la bomba encendida.
        retries = 2 if retry_stale and phase in ("inicial", "apertura") else 0
        for attempt in range(retries + 1):
            status, raw, pressure = decode_pressure(read())
            now = time.monotonic()
            median3 = None
            count = None
            if (not identification and phase == "llenado"
                    and pressure is not None and RAW_MIN <= raw <= RAW_MAX):
                diagnostic.append(pressure)
                if len(diagnostic) == 3:
                    median3 = median(diagnostic)
                if pressure < limit:
                    target.update(pressure)
                    count = target.count
            rows.append((phase, now - start, None if closed is None else now - closed,
                         pressure, raw, status, "", "", None, median3, count))
            if status != 2 or attempt == retries:
                break
            time.sleep(RETRY_INTERVAL_S)
        if pressure is None or not RAW_MIN <= raw <= RAW_MAX:
            raise RuntimeError("Lectura P1 inválida")
        if pressure >= limit:
            if closed is None:
                stop_reason = "sobrepresion"
            raise RuntimeError("Sobrepresión en P1")
        return pressure

    try:
        order("apagar_bomba", pump.off)
        for i, valve in enumerate(valves, 1):
            order(f"cerrar_v{i}", valve.off)
        if sample("inicial") >= profile.target_cmh2o:
            raise RuntimeError("P1 ya alcanzó el objetivo")
        opened = order("abrir_v1", valves[0].on)
        # Separar conversiones aunque no se conozca el tiempo mecánico.
        ready = opened + max(OPENING_MIN_S, opening_ms / 1000)
        next_check = opened
        while True:
            wait_next(next_check)
            next_check = time.monotonic()
            if sample("apertura") >= profile.target_cmh2o:
                raise RuntimeError("Presión residual al abrir V1")
            if time.monotonic() >= ready:
                break
        deadline = time.monotonic() + duration
        watchdog.start()
        if time.monotonic() >= deadline:
            raise TimeoutError("Tiempo agotado antes del arranque")
        pump_started = order("encender_bomba", pump.on)
        while True:
            tick = time.monotonic()
            if tick < deadline:
                sample("llenado")
            if time.monotonic() >= deadline:
                if identification:
                    stop_reason = "tiempo"
                    break
                raise TimeoutError("Llenado agotado")
            if not identification and target.count >= profile.required_samples:
                stop_reason = "objetivo"
                break
            wait_next(tick, deadline)
        order("apagar_bomba", pump.off)
        watchdog.cancel()
        closed = order("cerrar_v1", valves[0].off)
        while True:
            tick = time.monotonic()
            sample("registro")
            if rows[-1][2] >= 20.0:
                break
            wait_next(tick)
        watchdog.join()
        writing = True
        save_rows()
        file.flush()
    except BaseException as error:
        if not stop_reason:
            stop_reason = "cancelado" if isinstance(error, KeyboardInterrupt) else "fallo"
        # Intentar todas las salidas incluso si una de ellas falla.
        failures = []
        actions = [("apagar_bomba", pump.off)]
        actions.extend((f"abrir_v{i}", valve.on) for i, valve in enumerate(valves, 1))
        for name, action in actions:
            try:
                order(name, action)
            except Exception as exc:
                failures.append(str(exc))
        watchdog.cancel()
        if watchdog.ident is not None:
            watchdog.join()
        if not writing:
            save_rows()
        writer.writerow(("interrumpido", time.monotonic() - start, "", "", "", "",
                         f"{type(error).__name__}: {error}", "", "", "", "", "", mode, stop_reason,
                         "" if identification else product, None, *settings))
        file.flush()
        if failures:
            raise RuntimeError(f"Fallo de salidas: {failures}") from error
        raise


def interrupt(signum: int, frame: object) -> None:
    raise KeyboardInterrupt


def supervised_cycle(output: Path, opening_ms: float, retry_stale: bool, *,
                     product: str = "sondas", identification: bool = False,
                     custom: Optional[FillProfile] = None) -> int:
    profile = cycle_profile(product, identification, custom)
    import spidev
    from gpiozero import DigitalOutputDevice

    if not sys.stdin.isatty():
        raise RuntimeError("Se requiere una terminal presencial")
    print("BANCO REAL. Sin P0 ni venteo. Una falla puede comunicar V1–V4.")
    if identification:
        print("IDENTIFICACIÓN EN BANCO. Sin paciente. Pulso de hasta 3 s sin objetivo de presión. "
              "Fallo por P1 ≥ 110 cmH₂O. P1 no supervisa la bomba si V1 queda cerrada.")
    else:
        print(f"{product}: {profile.required_samples} lecturas consecutivas ≥ "
              f"{profile.target_cmh2o} cmH₂O desde el arranque. Fallo ≥ {profile.peak_cmh2o} cmH₂O.")
    interactive = identification or custom is not None
    if interactive:
        print("P confirma alimentación de actuadores cortada, protección independiente "
              "y respuesta ante fallos verificadas.")
        if input("P + Enter para confirmar y preparar. Enter para cancelar: ").strip().upper() != "P":
            print("Preparación cancelada antes de reservar GPIO.")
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
        valves = [device(pin) for pin in (22, 23, 4, 17)]
        _, raw, pressure = decode_pressure(read())
        if pressure is None or not RAW_MIN <= raw <= RAW_MAX or pressure >= profile.target_cmh2o:
            raise RuntimeError("Verificar P1. Arranque inhibido")
        file = stack.enter_context(output.open("x", newline="", encoding="utf-8"))
        previous = signal.signal(signal.SIGTERM, interrupt)
        stack.callback(signal.signal, signal.SIGTERM, previous)
        stack.callback(signal.signal, signal.SIGINT, signal.getsignal(signal.SIGINT))
        try:
            print(f"P1 inicial: {pressure:.2f} cmH₂O.")
            if interactive:
                print("Verificá descarga y corte independiente.")
                if input("Con el banco verificado y alimentado, iniciá con I + Enter: ").strip().upper() != "I":
                    return 2
            print("Ciclo en curso. Ctrl+C solicita cancelación.", flush=True)
            run_cycle(pump, valves, read, file, opening_ms=opening_ms, retry_stale=retry_stale,
                      product=product, identification=identification, custom=custom)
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
                if interactive:
                    while input("Confirmá el corte con C + Enter para liberar GPIO: ").strip().upper() != "C":
                        pass
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, metavar="ARCHIVO.csv")
    parser.add_argument("--experimental", action="store_true", required=True,
                        help="Iniciar un ciclo físico sin confirmaciones tras los controles previos")
    parser.add_argument("--opening-ms", type=float, default=0,
                        help="Espera tras ordenar la apertura de V1 (mínimo 20 ms)")
    parser.add_argument("--retry-stale", action="store_true",
                        help="Solo para P1 con estado 2 confirmado como dato repetido")
    parser.add_argument("--product", choices=PROFILES, default="sondas",
                        help="Perfil de llenado (solo sondas habilitado)")
    args = parser.parse_args()
    if not isfinite(args.opening_ms) or args.opening_ms < 0:
        parser.error("Tiempo de apertura inválido")
    try:
        return supervised_cycle(args.output, args.opening_ms, args.retry_stale, product=args.product)
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        parser.exit(1, f"Banco: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
