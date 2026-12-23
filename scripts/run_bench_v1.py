"""Ensayo experimental supervisado con P1. Acciona el banco físico."""

import argparse
from collections import deque
from contextlib import ExitStack
import csv
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
import signal
from statistics import mean, median
import sys
from threading import Timer
import time
from typing import Callable, Optional, Protocol, Sequence, TextIO

if __package__:
    from .pressure_profiles import PROBE_PROFILES, RelativeTarget
    from .record_pressure import MBAR_MAX, PA_PER_CMH2O
    from .pressure_profiles import PLANT_PROBE, PROFILES, ConsecutiveTarget, FillProfile, get_profile
    from .record_pressure import RAW_MAX, RAW_MIN, decode_pressure, reserve_spi
else:
    from pressure_profiles import PROBE_PROFILES, RelativeTarget
    from record_pressure import MBAR_MAX, PA_PER_CMH2O
    from pressure_profiles import PLANT_PROBE, PROFILES, ConsecutiveTarget, FillProfile, get_profile
    from record_pressure import RAW_MAX, RAW_MIN, decode_pressure, reserve_spi


SAMPLE_INTERVAL_S = 0.010
OPENING_MIN_S = 0.020
STEP_LIMIT_CMH2O = 160.0
STEP_DURATION_S = 10.0
CONTROLLED_DURATION_S = 3.0
RETRY_INTERVAL_S = 0.020
PWM_FREQUENCY_HZ = 100
FILL_DURATION_S = 8.0
DEFAULT_COMPARISON_S = 15.0
SETTLING_S = 0.050
AVERAGE_S = 1.0


def validate_comparison(seconds: float) -> float:
    if not isfinite(seconds) or seconds < SETTLING_S + AVERAGE_S:
        raise ValueError("La segunda media debe comenzar al menos 1,05 s después del cierre")
    return seconds


def prompt_comparison() -> float:
    raw = input("Inicio de la segunda media desde el cierre de V1, en segundos [15]: ")
    return validate_comparison(float(raw.strip().replace(",", ".") or DEFAULT_COMPARISON_S))


def pressure_means(rows: list, second_s: float) -> tuple[float, float, int, int]:
    """Comparar dos ventanas de P1 según la marca real de cada lectura."""
    initial = []
    final = []
    for row in rows:
        if row[0] != "registro":
            continue
        t = round(row[2], 9)
        if SETTLING_S <= t < SETTLING_S + AVERAGE_S:
            initial.append(row[3])
        elif second_s <= t < second_s + AVERAGE_S:
            final.append(row[3])
    if not initial or not final:
        raise RuntimeError("Faltan lecturas para comparar las dos ventanas de P1")
    return mean(initial), mean(final), len(initial), len(final)


@dataclass(frozen=True)
class Pauses:
    pulse_ms: float
    settle_ms: float
    target_cmh2o: float
    trigger_cmh2o: Optional[float] = None

    def validate(self, profile: FillProfile) -> None:
        if self.trigger_cmh2o is not None and not (
                profile.target_cmh2o <= self.trigger_cmh2o < profile.peak_cmh2o):
            raise ValueError("El umbral de pausa debe ser ≥ al objetivo de llenado y menor al corte")
        if not 0 < self.target_cmh2o <= profile.target_cmh2o:
            raise ValueError("El objetivo en reposo debe ser positivo y no superar el de llenado")
        if not (self.pulse_ms >= SAMPLE_INTERVAL_S * 1000 and self.settle_ms > 0
                and (self.pulse_ms + self.settle_ms) / 1000
                + profile.required_samples * SAMPLE_INTERVAL_S < FILL_DURATION_S):
            raise ValueError("Usá pulsos de al menos 10 ms y espera positiva dentro de los 8 s")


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


class PwmPin(Protocol):
    value: float
    def off(self) -> None: ...


class PwmPump:
    """Aplicar el ciclo útil solicitado sin pasar por el encendido al 100 %."""

    def __init__(self, pin: PwmPin, percent: float) -> None:
        self.pin = pin
        self.percent = percent

    def on(self) -> None:
        self.pin.value = self.percent / 100

    def off(self) -> None:
        self.pin.off()


def prompt_pwm() -> float:
    raw = input("PWM de bomba en % (0 < PWM ≤ 100, 100 = continuo): ")
    try:
        percent = float(raw.strip().replace(",", "."))
    except ValueError:
        raise ValueError("Ingresá un porcentaje numérico de PWM") from None
    if not 0 < percent <= 100:
        raise ValueError("El PWM debe ser mayor que 0 y como máximo 100 %")
    return percent


def validate_step_limit(limit: float) -> None:
    if not 0 < limit <= STEP_LIMIT_CMH2O:
        raise ValueError(f"El corte del escalón debe ser positivo y ≤ {STEP_LIMIT_CMH2O:g} cmH₂O")


def cycle_profile(product: str, identification: bool, custom: Optional[FillProfile]) -> FillProfile:
    base = get_profile(product)
    if custom is None:
        return base
    if identification or custom.target_cmh2o > base.target_cmh2o or custom.peak_cmh2o > PLANT_PROBE.peak_cmh2o:
        raise ValueError("Configuración incompatible con los límites del perfil de banco")
    return custom


def run_cycle(
    pump: Output, valves: Sequence[Output], read: Callable[[], Sequence[int]], file: TextIO,
    *, opening_ms: float = 0, retry_stale: bool = False, product: str = "sondas", identification: bool = False,
    custom: Optional[FillProfile] = None, pauses: Optional[Pauses] = None,
    step_limit: float = STEP_LIMIT_CMH2O, probe: Optional[str] = None,
    comparison_s: float = DEFAULT_COMPARISON_S,
    report: Optional[Callable[[str, float, float, float], None]] = None,
) -> None:
    """Ejecutar una vez. El propietario de las salidas debe mantener su estado final."""
    profile = cycle_profile(product, identification, custom)
    relative = None
    if probe is not None:
        validate_comparison(comparison_s)
        if probe not in PROBE_PROFILES or identification or custom or pauses or product != "sondas":
            raise ValueError("Modo de sonda incompatible")
        probe_profile = PROBE_PROFILES[probe]
        if not isinstance(pump, PwmPump) or pump.percent != probe_profile.pwm_percent:
            raise ValueError("PWM incompatible con la sonda")
        relative = RelativeTarget(probe_profile.increment_cmh2o)
    target = ConsecutiveTarget(profile)
    writer = csv.writer(file)
    if not isfinite(opening_ms) or opening_ms < 0:
        raise ValueError("Tiempo de apertura inválido")
    duration = CONTROLLED_DURATION_S if custom is not None else FILL_DURATION_S
    limit = profile.peak_cmh2o
    if identification:
        validate_step_limit(step_limit)
        duration = STEP_DURATION_S
        limit = step_limit
    mode = "ESCALON_P1" if identification else "CICLO_P1"
    if custom is not None:
        mode = "PLANTA_CONTROLADA_P1"
    if relative:
        mode = "RELATIVO_P1"
        limit = None
    settings = ("", limit, "") if identification else (profile.target_cmh2o, limit, profile.required_samples)
    settings += (pump.percent, PWM_FREQUENCY_HZ) if isinstance(pump, PwmPump) else (100, "")
    if pauses:
        if identification or custom is not None:
            raise ValueError("Pausas exclusivas del ciclo automático")
        pauses.validate(profile)
        mode = "PAUSAS_P1"
        settings += (pauses.pulse_ms, pauses.settle_ms, pauses.target_cmh2o, pauses.trigger_cmh2o)
    else:
        settings += ("", "", "", "")
    stop_reason = ""
    writer.writerow(("phase", "elapsed_s", "since_close_s", "pressure_cmh2o", "raw_pressure",
                     "status", "error", "median5_cmh2o", "command", "command_end_s",
                     "median3_cmh2o", "since_pump_on_s", "mode", "stop_reason",
                     "product", "consecutive_samples", "target_cmh2o", "peak_cmh2o", "required_samples",
                     "pump_pwm_percent", "pump_pwm_hz", "pulse_ms", "settle_ms", "rest_target_cmh2o",
                     "pause_trigger_cmh2o", "probe", "baseline_cmh2o", "baseline_samples",
                     "comparison_s", "initial_mean_cmh2o", "final_mean_cmh2o", "drop_cmh2o",
                     "initial_samples", "final_samples", "leak_observed"))
    file.flush()
    start = time.monotonic()
    closed = None
    rows = []
    writing = False
    diagnostic = deque(maxlen=3)
    summary = (None,) * 5

    def csv_settings() -> tuple:
        if relative:
            return (relative.threshold, None, relative.required_samples, *settings[3:],
                    probe, relative.baseline, len(relative.samples), comparison_s)
        return (*settings, None, None, None, None)

    def save_rows() -> None:
        """Conservar la mediana de cinco para comparar con ensayos anteriores."""
        window = deque(maxlen=5)
        previous = None
        pulse_start = None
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
            if command == "encender_bomba":
                pulse_start = end
            since_pump = elapsed - pulse_start if phase == "llenado" else None
            reason = ""
            if command.startswith("apagar_bomba") and pulse_start is not None:
                reason = stop_reason
            writer.writerow((*row[:7], filtered, command, end, median3, since_pump, mode, reason,
                             "" if identification else product, count, *csv_settings(),
                             *(summary if row is rows[-1] else (None,) * 5), None))

    def order(name: str, action: Callable[[], None]) -> float:
        before = time.monotonic()
        try:
            action()
        finally:
            after = time.monotonic()
            rows.append(("orden", before - start, None, None, None, None, "", name, after - start, None, None))
        return after

    watchdog = Timer(duration, order, args=("apagar_bomba_timer", pump.off))

    last_read = None

    def sample(phase: str) -> float:
        nonlocal stop_reason, last_read
        # Nunca esperar una nueva conversión con la bomba encendida.
        retries = 2 if retry_stale and phase in ("inicial", "apertura") else 0
        for attempt in range(retries + 1):
            last_read = time.monotonic()
            status, raw, pressure = decode_pressure(read())
            now = time.monotonic()
            median3 = None
            count = None
            if (not identification and phase == "llenado"
                    and pressure is not None and RAW_MIN <= raw <= RAW_MAX):
                diagnostic.append(pressure)
                if len(diagnostic) == 3:
                    median3 = median(diagnostic)
                if relative:
                    relative.update(now - pump_started, pressure)
                    if relative.threshold is not None:
                        count = relative.count
                elif pressure < limit:
                    target.update(pressure)
                    count = target.count
            rows.append((phase, now - start, None if closed is None else now - closed,
                         pressure, raw, status, "", "", None, median3, count))
            if status != 2 or attempt == retries:
                break
            time.sleep(RETRY_INTERVAL_S)
        if pressure is None or not RAW_MIN <= raw <= RAW_MAX:
            raise RuntimeError(f"Lectura P1 inválida en {phase} (status={status}, raw={raw})")
        if relative and relative.threshold is not None and relative.threshold >= MBAR_MAX * 100 / PA_PER_CMH2O:
            raise RuntimeError("Objetivo fuera del rango medible de P1")
        if limit is not None and pressure >= limit:
            if closed is None:
                stop_reason = "sobrepresion"
            raise RuntimeError("Sobrepresión en P1")
        if report is not None:
            report(phase, now - start, pressure, now - closed if closed is not None else 0.0)
        return pressure

    opening_s = max(OPENING_MIN_S, opening_ms / 1000)

    def pause_pump(command: str) -> float:
        order(command, pump.off)
        return order("cerrar_v1", valves[0].off)

    def open_valve(until: Optional[float] = None) -> None:
        opened = order("abrir_v1", valves[0].on)
        ready = opened + opening_s
        next_check = opened
        while True:
            wait_next(next_check, until)
            next_check = time.monotonic()
            if until is not None and next_check >= until:
                raise TimeoutError("Llenado agotado al reabrir V1")
            opening_pressure = sample("apertura" if until is None else "reapertura")
            if not relative and opening_pressure >= profile.target_cmh2o:
                raise RuntimeError("Presión residual al abrir V1")
            if time.monotonic() >= ready:
                # Separar la última lectura de apertura de la primera de llenado.
                wait_next(last_read, until)
                break

    try:
        order("apagar_bomba", pump.off)
        for i, valve in enumerate(valves, 1):
            order(f"cerrar_v{i}", valve.off)
        initial_pressure = sample("inicial")
        if not relative and initial_pressure >= profile.target_cmh2o:
            raise RuntimeError("P1 ya alcanzó el objetivo")
        open_valve()
        deadline = time.monotonic() + duration
        watchdog.start()
        if time.monotonic() >= deadline:
            raise TimeoutError("Tiempo agotado antes del arranque")
        pump_started = order("encender_bomba", pump.on)
        resting_since = None
        above = below = 0
        while True:
            tick = time.monotonic()
            if tick < deadline:
                if pauses and resting_since is None and tick >= pump_started + pauses.pulse_ms / 1000:
                    resting_since = pause_pump("pausar_bomba")
                    wait_next(last_read, deadline)
                    continue
                phase = "llenado"
                if pauses and resting_since is not None:
                    phase = "reposo" if tick >= resting_since + pauses.settle_ms / 1000 else "pausa"
                pressure = sample(phase)
            if time.monotonic() >= deadline:
                if identification:
                    stop_reason = "tiempo"
                    break
                raise TimeoutError("Llenado agotado")
            if relative:
                if relative.count >= relative.required_samples:
                    stop_reason = "objetivo_relativo"
                    break
            elif pauses and phase == "reposo":
                above = above + 1 if pressure >= pauses.target_cmh2o else 0
                below = below + 1 if pressure < pauses.target_cmh2o else 0
                if above >= profile.required_samples:
                    stop_reason = "objetivo_reposo"
                    break
                if below >= profile.required_samples:
                    # No iniciar otro pulso si ya no cabe una comprobación en reposo.
                    remaining = deadline - time.monotonic()
                    if remaining <= opening_s + pauses.settle_ms / 1000 + profile.required_samples * SAMPLE_INTERVAL_S:
                        wait_next(tick, deadline)
                        continue
                    open_valve(deadline)
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Llenado agotado al reabrir V1")
                    target.count = above = below = 0
                    diagnostic.clear()
                    resting_since = None
                    pump_started = order("encender_bomba", pump.on)
                    continue
            elif pauses and phase == "llenado":
                if pauses.trigger_cmh2o is not None and pressure >= pauses.trigger_cmh2o:
                    resting_since = pause_pump("pausar_bomba_por_pico")
                elif target.count >= profile.required_samples:
                    resting_since = pause_pump("pausar_bomba")
            elif not pauses and not identification and target.count >= profile.required_samples:
                stop_reason = "objetivo"
                break
            wake = deadline
            if pauses and resting_since is None:
                wake = min(deadline, pump_started + pauses.pulse_ms / 1000)
            wait_next(tick, wake)
        order("apagar_bomba", pump.off)
        watchdog.cancel()
        closed = resting_since if resting_since is not None else order("cerrar_v1", valves[0].off)
        record_start = time.monotonic()
        record_duration = max(20.0, comparison_s + AVERAGE_S) if relative else 20.0
        wait_next(last_read)
        while True:
            tick = time.monotonic()
            sample("registro")
            if time.monotonic() - record_start >= record_duration:
                break
            wait_next(tick)
        watchdog.join()
        if relative:
            first, last, n_first, n_last = pressure_means(rows, comparison_s)
            summary = (first, last, first - last, n_first, n_last)
        writing = True
        save_rows()
        file.flush()
        if relative:
            print(f"Media inicial {first:.2f} cmH2O | Media final {last:.2f} cmH2O | "
                  f"Caída {first - last:+.2f} cmH2O")
        if pauses:
            print(f"Objetivo en reposo alcanzado con V1 cerrada: {pressure:.2f} cmH₂O.")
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
                         "" if identification else product, None, *csv_settings(), *(None,) * 6))
        file.flush()
        if failures:
            raise RuntimeError(f"Fallo de salidas: {failures}") from error
        raise


def interrupt(signum: int, frame: object) -> None:
    raise KeyboardInterrupt


def supervised_cycle(output: Path, opening_ms: float, retry_stale: bool, *,
                     product: str = "sondas", identification: bool = False,
                     custom: Optional[FillProfile] = None, use_pauses: bool = False,
                     probe: Optional[str] = None, gui_seconds: Optional[float] = None,
                     report: Optional[Callable[[str, float, float, float], None]] = None) -> int:
    profile = cycle_profile(product, identification, custom)
    if probe is not None and (probe not in PROBE_PROFILES or identification or custom or use_pauses):
        raise ValueError("Modo de sonda incompatible")
    import spidev
    from gpiozero import DigitalOutputDevice

    if gui_seconds is not None:
        if not probe or report is None:
            raise ValueError("La interfaz física requiere un perfil de sonda y supervisión")
        validate_comparison(gui_seconds)
    elif not sys.stdin.isatty():
        raise RuntimeError("Se requiere una terminal presencial")
    print("BANCO REAL. Sin P0 ni venteo. Una falla puede comunicar V1–V4.")
    percent = 100.0
    step_limit = STEP_LIMIT_CMH2O
    comparison_s = DEFAULT_COMPARISON_S
    if probe:
        probe_profile = PROBE_PROFILES[probe]
        percent = probe_profile.pwm_percent
        print(f"{probe.upper()} al {percent:g} % PWM. Media inicial de 100 ms + "
              f"{probe_profile.increment_cmh2o:g} cmH₂O, "
              "3 muestras superiores. Sin corte fijo por sobrepresión. Inicio automático.")
        comparison_s = prompt_comparison() if gui_seconds is None else gui_seconds
    elif identification:
        print(f"IDENTIFICACIÓN EN BANCO. Sin paciente. Pulso de hasta {STEP_DURATION_S:g} s "
              "sin objetivo de presión. P1 no supervisa la bomba si V1 queda cerrada. "
              "Inicio automático tras ingresar PWM y corte y comprobar P1.")
        percent = prompt_pwm()
        raw_limit = input(f"Corte instantáneo de P1 en cmH₂O (máximo {STEP_LIMIT_CMH2O:g}): ")
        step_limit = float(raw_limit.strip().replace(",", "."))
        validate_step_limit(step_limit)
        print(f"Bomba al {percent:g} %. Fallo por P1 ≥ {step_limit:g} cmH₂O.")
    else:
        print(f"{product}: {profile.required_samples} lecturas consecutivas ≥ "
              f"{profile.target_cmh2o} cmH₂O desde el arranque. Fallo ≥ {profile.peak_cmh2o} cmH₂O.")
    interactive = custom is not None
    pauses = None
    if interactive:
        print("P confirma alimentación de actuadores cortada, protección independiente "
              "y respuesta ante fallos verificadas.")
        if input("P + Enter para confirmar y preparar. Enter para cancelar: ").strip().upper() != "P":
            print("Preparación cancelada antes de reservar GPIO.")
            return 2
    elif not identification and not probe:
        percent = prompt_pwm()
        if use_pauses:
            trigger = input(
                f"Pausa instantánea en cmH₂O ({profile.target_cmh2o} ≤ P < {profile.peak_cmh2o}, "
                "Enter para desactivar): ").strip().replace(",", ".")
            pauses = Pauses(
                float(input("Duración máxima de cada pulso (ms): ").replace(",", ".")),
                float(input("Espera con bomba apagada antes de evaluar P1 (ms): ").replace(",", ".")),
                float(input("Objetivo de P1 en reposo (cmH₂O): ").replace(",", ".")),
                float(trigger) if trigger else None,
            )
            pauses.validate(profile)
        print(f"Bomba al {percent:g} %. Inicio automático tras verificar P1.", flush=True)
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

        pump: Output
        if percent == 100:
            pump = device(27)
        else:
            from gpiozero import PWMOutputDevice

            pin = stack.enter_context(PWMOutputDevice(
                27, active_high=True, initial_value=0, frequency=PWM_FREQUENCY_HZ))
            pump = PwmPump(pin, percent)
        valves = [device(pin) for pin in (22, 23, 4, 17)]
        precheck = time.monotonic()
        status, raw, pressure = decode_pressure(read())
        if pressure is None or not RAW_MIN <= raw <= RAW_MAX:
            raise RuntimeError(f"Lectura P1 inválida antes del ciclo (status={status}, raw={raw})")
        if identification and pressure >= step_limit:
            raise RuntimeError("P1 inicial alcanza el corte del escalón. Arranque inhibido")
        if not probe and pressure >= profile.target_cmh2o:
            raise RuntimeError(f"P1 inicial de {pressure:.2f} cmH₂O alcanza el objetivo. Arranque inhibido")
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
            wait_next(precheck)
            run_cycle(pump, valves, read, file, opening_ms=opening_ms, retry_stale=retry_stale,
                      product=product, identification=identification, custom=custom, pauses=pauses,
                      step_limit=step_limit, probe=probe, comparison_s=comparison_s, report=report)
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
                        help="Iniciar un ciclo físico tras los controles previos")
    parser.add_argument("--opening-ms", type=float, default=0,
                        help="Espera tras ordenar la apertura de V1 (mínimo 20 ms)")
    parser.add_argument("--retry-stale", action="store_true",
                        help="Solo para P1 con estado 2 confirmado como dato repetido")
    parser.add_argument("--product", choices=PROFILES, default="sondas",
                        help="Perfil de llenado (solo sondas habilitado)")
    strategy = parser.add_mutually_exclusive_group()
    strategy.add_argument("--pauses", action="store_true", help="Alternar pulsos y mediciones con V1 cerrada")
    strategy.add_argument("--probe", type=str.lower, choices=PROBE_PROFILES,
                          help="Usar PWM por sonda y corte relativo, sin pedir PWM")
    args = parser.parse_args()
    if not isfinite(args.opening_ms) or args.opening_ms < 0:
        parser.error("Tiempo de apertura inválido")
    try:
        return supervised_cycle(args.output, args.opening_ms, args.retry_stale, product=args.product,
                                use_pauses=args.pauses, probe=args.probe)
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        parser.exit(1, f"Banco: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
