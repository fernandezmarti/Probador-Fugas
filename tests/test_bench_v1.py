import csv
import json
from contextlib import nullcontext
from io import StringIO
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from scripts import gui_probe, identify_plant, record_pressure, run_bench_v1
from scripts.bench_v1 import SimulatedFill, simulate
from scripts.pressure_profiles import RelativeTarget


def test_relative_target_uses_fixed_initial_mean_and_strict_threshold() -> None:
    target = RelativeTarget(40)
    for i in range(10):
        assert not target.update(i / 100, 100 if i == 9 else 0)
    for i, pressure in enumerate([51, 52, 50, 51, 49, 51, 52], 10):
        assert not target.update(i / 100, pressure)
    assert target.baseline == 10 and target.threshold == 50
    assert target.update(.17, 53)
    with pytest.raises(RuntimeError, match="referencia"):
        RelativeTarget(40).update(.100, 42)


def test_threshold_and_isolation_order() -> None:
    rows = list(simulate())
    assert all(row[0] == "SIMULACION" for row in rows)
    assert [row[2] for row in rows[:2]] == ["abrir_v1", "encender_bomba"]
    assert rows[1][1] - rows[0][1] == 20
    assert next(row[1] for row in rows if row[2] == "activar_control") == 20
    index = next(i for i, row in enumerate(rows) if row[3] >= 35)
    assert rows[index][3:] == (35, True, True)
    assert [row[3] for row in rows[index-1:index+2]] == [34.875, 35, 35.125]
    stop, close = rows[index + 6:index + 8]
    assert stop[2:] == ("apagar_bomba", 35.625, False, True)
    assert close[2:] == ("cerrar_v1", 35.625, False, False)


def test_consecutive_target_resets_below_threshold() -> None:
    controller = SimulatedFill()
    for i, p in enumerate([59] * 5 + [34.99] + [35] * 5):
        assert controller.update(i * 10, p) == "llenado"
    assert controller.update(110, 35) == "objetivo"


@pytest.mark.parametrize("product", ["equipos", "sensores"])
def test_pending_profile_blocks_before_hardware(product: str) -> None:
    with pytest.raises(ValueError, match="pendiente"):
        run_bench_v1.supervised_cycle(Path("unused.csv"), 0, False, product=product)


def test_simulated_peak_precedes_filter() -> None:
    assert SimulatedFill().update(0, 80) == "sobrepresión"
    controller = SimulatedFill()
    for i in range(4):
        assert controller.update(i * 20, 36) == "llenado"
    assert controller.update(80, 81) == "sobrepresión"
    assert SimulatedFill().update(100, 80) == "sobrepresión"
    assert SimulatedFill().update(7999, 32) == "llenado"
    assert SimulatedFill().update(8000, 32) == "tiempo"
    assert SimulatedFill().update(0, float("nan")) == "error"


def test_full_window_from_closure() -> None:
    rows = list(simulate())
    index = next(i for i, row in enumerate(rows) if row[2] == "cerrar_v1")
    samples = rows[index + 1:]
    assert [row[1] - rows[index][1] for row in samples] == list(range(0, 20_001, 10))
    assert all(row[2] == "registro" and row[4:] == (False, False) for row in samples)


def test_passive_capture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(record_pressure, "reserve_spi", nullcontext)
    times = iter([0, 1, 2, 3, 21, 22, 22.99, 23])
    frames = iter([0x7000, 0x2000, 0x3000, 0x2000, 0x7000, 0x3000, 0x2000])
    spi = SimpleNamespace(open=lambda bus, ce: None, close=lambda: None,
                          xfer2=lambda _: next(frames).to_bytes(2, "big"))
    monkeypatch.setitem(sys.modules, "spidev", SimpleNamespace(SpiDev=lambda: spi))
    monkeypatch.setattr(record_pressure, "time", SimpleNamespace(
        monotonic=lambda: next(times), sleep=lambda _: None))
    output = tmp_path / "p1.csv"
    assert record_pressure.main(["--v1-passive", str(output)]) == 0
    with output.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 7
    assert rows[0]["pressure_cmh2o"] == rows[4]["pressure_cmh2o"] == ""
    assert float(rows[2]["pressure_cmh2o"]) >= 35
    assert float(rows[-1]["elapsed_s"]) == 23


def test_requires_experimental_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["run_bench_v1.py", "test.csv"])
    with pytest.raises(SystemExit) as result:
        run_bench_v1.main()
    assert result.value.code == 2


@pytest.mark.parametrize("cancel", [False, True])
@pytest.mark.parametrize("step", ["auto", "pwm", "paused", "open", "controlled", "fr6", "fr8", "fr12", "gui"])
def test_supervised_io(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cancel: bool, step: str, capsys) -> None:
    gui = step == "gui"
    if gui:
        step = "fr8"
    state = {}
    clock = 0.0
    settings = ["32,5", "55", "2"] if step == "controlled" else []
    probe = step in ("fr6", "fr8", "fr12")
    bench = probe or step in ("auto", "pwm", "paused")
    pwm = probe or step in ("pwm", "paused", "open")
    percent = {"fr6": 45, "fr8": 85, "fr12": 75}.get(step, 62.5 if pwm else 100)
    samples = 0
    if probe:
        settings = ["" if step == "fr6" else "20,5"]
    if step == "open":
        settings = ["62,5", "160"]
    if bench and not probe:
        settings = ["62,5" if pwm else "100"]
        if step == "paused":
            settings.extend(["50,5", "100", "30", "10,5"])
    commands = "PIC" if step == "controlled" else ""
    answers = iter(settings + list(commands.lower() if cancel else commands))

    def sleep(seconds: float) -> None:
        nonlocal clock
        clock += seconds

    def answer(prompt: str) -> str:
        if step != "controlled":
            assert not state
        value = next(answers)
        if value.upper() == "I":
            assert list(state) == [27, 22, 23, 4, 17]
            assert not any(state.values())
        if value.upper() == "C":
            assert not state[27]
            assert all(state[pin] == cancel for pin in (22, 23, 4, 17))
        return value

    def device(pin: int, active_high: bool, initial_value: bool) -> nullcontext:
        assert active_high and not initial_value
        state[pin] = initial_value
        return nullcontext(SimpleNamespace(on=lambda: state.update({pin: True}),
                                           off=lambda: state.update({pin: False})))

    class FakePWM:
        def __init__(self, pin: int, active_high: bool, initial_value: float, frequency: int):
            assert pwm and pin == 27 and active_high
            assert initial_value == 0 and frequency == 100
            state[pin] = initial_value

        @property
        def value(self) -> float:
            return state[27]

        @value.setter
        def value(self, duty: float) -> None:
            assert duty == percent / 100 and state[22]
            state[27] = duty

        def off(self) -> None:
            state[27] = 0

    conversions = []

    def transfer(data: list[int]) -> bytes:
        nonlocal samples
        if conversions:
            assert clock - conversions[-1] >= .010 - 1e-9
        conversions.append(clock)
        if step == "paused" and not state[22] and clock > .06 and not state[27]:
            return b"\x23\x00"
        if state[27]:
            assert state[22] and not state[23]
            if cancel:
                raise KeyboardInterrupt
            if probe:
                samples += 1
                return b"\x26\x00" if samples <= 10 else b"\x2e\x00"
            return b"\x26\x00"
        return b"\x20\x00"

    spi = SimpleNamespace(open=lambda bus, ce: None, close=lambda: None, xfer2=transfer)
    monkeypatch.setitem(sys.modules, "spidev", SimpleNamespace(SpiDev=lambda: spi))
    monkeypatch.setitem(sys.modules, "gpiozero", SimpleNamespace(
        DigitalOutputDevice=device, PWMOutputDevice=lambda *a, **kw: nullcontext(FakePWM(*a, **kw))))
    monkeypatch.setattr(run_bench_v1, "reserve_spi", nullcontext)
    monkeypatch.setattr(run_bench_v1, "time", SimpleNamespace(monotonic=lambda: clock, sleep=sleep))
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", answer)
    output = tmp_path / "cycle.csv"
    options = ["--pauses"] if step == "paused" else []
    if probe:
        options = ["--probe", step.upper()]
    monkeypatch.setattr(sys, "argv", ["run_bench_v1.py", "--experimental", *options, str(output)])
    flags = ["--controlled"] if step == "controlled" else []
    if gui:
        request = json.dumps({"probe": step, "seconds": 20.5, "output": str(output)})
        monkeypatch.setattr(gui_probe, "sys", SimpleNamespace(stdin=StringIO(request), platform="linux"))
        monkeypatch.setattr(sys, "stdin", StringIO(""))
        monkeypatch.setattr(gui_probe.select, "select", lambda *args: ([], [], []))
        try:
            result = gui_probe.main()
        except KeyboardInterrupt:
            result = 130
        messages = [json.loads(line[6:]) for line in capsys.readouterr().out.splitlines()
                    if line.startswith("BENCH ")]
        assert messages[0][0] == "sample"
        assert (messages[-1][0] == "result") == (not cancel)
    else:
        result = (run_bench_v1.main() if bench else
                  identify_plant.main(["--experimental", str(output), *flags]))
    with output.open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            assert float(row["pump_pwm_percent"]) == percent
            assert row["pump_pwm_hz"] == ("100" if pwm else "")
            if step == "open":
                assert float(row["peak_cmh2o"]) == 160
            if step == "paused":
                assert row["rest_target_cmh2o"] == "10.5"
                assert row["pause_trigger_cmh2o"] == "50.5"
    if probe and not cancel:
        with output.open(encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        fill = [r for r in rows if r["phase"] == "llenado"]
        assert samples == 13
        assert [r["consecutive_samples"] for r in fill[-3:]] == ["1", "2", "3"]
        assert fill[-1]["probe"] == step and fill[-1]["peak_cmh2o"] == ""
        assert fill[-1]["baseline_samples"] == "10"
        increment = 35 if step == "fr12" else 40
        assert float(fill[-1]["target_cmh2o"]) == pytest.approx(float(fill[0]["pressure_cmh2o"]) + increment)
        commands = [r for r in rows if r["command"]]
        assert commands[-2]["stop_reason"] == "objetivo_relativo"
        assert commands[-1]["command"] == "cerrar_v1"
        second = 15 if step == "fr6" else 20.5
        assert float(rows[-1]["since_close_s"]) >= max(20, second + 1)
        assert float(rows[-1]["comparison_s"]) == second
        assert float(rows[-1]["drop_cmh2o"]) == 0
        assert all(r["leak_observed"] == "" for r in rows)
        assert int(rows[-1]["initial_samples"]) == int(rows[-1]["final_samples"]) == 100
        assert all(not r["drop_cmh2o"] for r in rows[:-1])
    if step == "controlled" and not cancel:
        with output.open(encoding="utf-8") as stream:
            fill = [r for r in csv.DictReader(stream) if r["phase"] == "llenado"]
        assert len(fill) == 2
        assert float(fill[-1]["target_cmh2o"]) == 32.5
        assert float(fill[-1]["peak_cmh2o"]) == 55
        assert fill[-1]["required_samples"] == "2"
    assert result == (130 if cancel else 0)
    assert not state[27]
    assert all(state[pin] == cancel for pin in (22, 23, 4, 17))
    assert ("interrumpido" if cancel else "registro") in output.read_text(encoding="utf-8")


@pytest.mark.parametrize("raw", ["0", "1,049", "nan", "inf", "abc"])
def test_invalid_comparison(monkeypatch: pytest.MonkeyPatch, raw: str) -> None:
    monkeypatch.setattr("builtins.input", lambda _: raw)
    with pytest.raises(ValueError):
        run_bench_v1.prompt_comparison()


def test_pressure_means_use_timestamps() -> None:
    readings = [(0.049, 90), (0.05, 17), (1.049, 13), (1.05, 80),
                (14.999, 70), (15, 11), (15.4, 12), (15.999, 13), (16, 60)]
    rows = [("registro", 0, t, p) for t, p in readings]
    assert run_bench_v1.pressure_means(rows, 15) == (15, 12, 2, 3)
    with pytest.raises(RuntimeError, match="Faltan"):
        run_bench_v1.pressure_means(rows, 17)


@pytest.mark.parametrize("raw", ["", "abc", "nan", "inf", "-5", "0", "100,1"])
def test_invalid_pwm(monkeypatch: pytest.MonkeyPatch, raw: str) -> None:
    monkeypatch.setattr("builtins.input", lambda _: raw)
    with pytest.raises(ValueError, match="PWM"):
        run_bench_v1.prompt_pwm()


@pytest.mark.parametrize("scenario", ["held", "retry", "peak", "timeout", "invalid", "trigger", "jump", "reopen"])
def test_pause_control(monkeypatch: pytest.MonkeyPatch, scenario: str) -> None:
    clock = 0.0
    starts = 0
    running = opened = False
    output = StringIO()

    def sleep(seconds: float) -> None:
        nonlocal clock
        clock += seconds

    def start() -> None:
        nonlocal starts, running
        assert opened and not running
        starts += 1
        running = True

    def stop() -> None:
        nonlocal running
        running = False

    def valve(value: bool) -> None:
        nonlocal opened
        assert not running
        opened = value

    def read() -> bytes:
        if running:
            if scenario == "trigger":
                return b"\x2b\x00"
            if scenario == "jump":
                return b"\x2e\x00"
            return b"\x26\x00"
        if scenario == "reopen" and opened and starts:
            return b"\x60\x00"
        if opened or not starts or scenario == "reopen":
            return b"\x20\x00"
        if scenario == "timeout" or (scenario in ("retry", "trigger") and starts == 1):
            return b"\x20\x00"
        return {"peak": b"\x2e\x00", "invalid": b"\x60\x00"}.get(scenario, b"\x23\x00")

    monkeypatch.setattr(run_bench_v1, "time", SimpleNamespace(monotonic=lambda: clock, sleep=sleep))
    v1 = SimpleNamespace(on=lambda: valve(True), off=lambda: valve(False))
    pulse = 200 if scenario == "held" else 33
    error = {"peak": RuntimeError, "jump": RuntimeError, "invalid": RuntimeError,
             "reopen": RuntimeError, "timeout": TimeoutError}.get(scenario)
    trigger = 65 if scenario in ("trigger", "jump") else None
    with pytest.raises(error) if error else nullcontext():
        run_bench_v1.run_cycle(SimpleNamespace(on=start, off=stop), [v1], read, output,
                               pauses=run_bench_v1.Pauses(pulse, 20, 10, trigger))
    assert not running
    rows = list(csv.DictReader(StringIO(output.getvalue())))
    assert all(r["mode"] == "PAUSAS_P1" for r in rows)
    stamps = [float(r["elapsed_s"]) for r in rows if r["status"]]
    assert all(b - a >= .010 - 1e-9 for a, b in zip(stamps, stamps[1:]))
    if error:
        assert opened
        if scenario == "timeout":
            assert 8 <= clock < 8.1
        else:
            assert starts == 1
        return
    assert not opened and starts == (2 if scenario in ("retry", "trigger") else 1)
    assert any(r["stop_reason"] == "objetivo_reposo" for r in rows)
    assert len([r for r in rows if r["phase"] == "reposo"]) == starts * 6
    command = "pausar_bomba_por_pico" if scenario == "trigger" else "pausar_bomba"
    pauses = [r for r in rows if r["command"] == command]
    assert len(pauses) == starts and all(not r["stop_reason"] for r in pauses)
    openings = [r for r in rows if r["command"] == "abrir_v1"]
    pulses = [r for r in rows if r["command"] == "encender_bomba"]
    assert len(openings) == len(pulses) == starts
    for opening, pulse_row in zip(openings, pulses):
        assert float(pulse_row["elapsed_s"]) - float(opening["command_end_s"]) >= .019999
    for pause in pauses:
        assert rows[rows.index(pause) + 1]["command"] == "cerrar_v1"
    assert sum(r["command"] == "cerrar_v1" for r in rows) == starts + 1
    first = next(r for r in rows if r["command"] == "encender_bomba")
    assert float(pauses[0]["elapsed_s"]) - float(first["command_end_s"]) == pytest.approx(
        {"held": .05, "trigger": 0}.get(scenario, .033))
    assert float(rows[-1]["since_close_s"]) >= 20


@pytest.mark.parametrize("trigger", [34, 80, 81, float("nan")])
def test_invalid_pause_trigger(trigger: float) -> None:
    with pytest.raises(ValueError, match="umbral"):
        run_bench_v1.Pauses(100, 30, 10, trigger).validate(run_bench_v1.get_profile("sondas"))


@pytest.mark.parametrize("scenario", [
    "normal", "timeout", "pressure", "invalid", "cancel", "spi", "late_pressure",
])
def test_controller(monkeypatch: pytest.MonkeyPatch, scenario: str) -> None:
    clock = 0.0
    events = []
    output = StringIO()

    def sleep(seconds: float) -> None:
        nonlocal clock
        clock += seconds

    def device(name: str) -> SimpleNamespace:
        return SimpleNamespace(on=lambda: events.append((name, True)),
                               off=lambda: events.append((name, False)))

    def read() -> bytes:
        if ("pump", True) not in events or scenario == "timeout":
            return b"\x20\x00"
        if scenario == "cancel":
            raise KeyboardInterrupt
        if scenario == "invalid":
            return b"\x60\x00"
        if scenario == "pressure" or (clock > 1 and scenario == "late_pressure"):
            return b"\x2e\x00"
        if scenario == "spi" and clock > 1:
            raise OSError("SPI")
        return b"\x26\x00"

    monkeypatch.setattr(run_bench_v1, "time", SimpleNamespace(monotonic=lambda: clock, sleep=sleep))
    args = (device("pump"), [device(str(i)) for i in range(1, 5)], read, output)
    if scenario == "normal":
        run_bench_v1.run_cycle(*args)
        assert events[-4:] == [("1", True), ("pump", True), ("pump", False), ("1", False)]
        rows = list(csv.DictReader(StringIO(output.getvalue())))
        assert float(rows[-1]["since_close_s"]) >= 20
        assert float(rows[-2]["since_close_s"]) < 20
    else:
        expected = {"cancel": KeyboardInterrupt, "spi": OSError, "timeout": TimeoutError}
        with pytest.raises(expected.get(scenario, RuntimeError)):
            run_bench_v1.run_cycle(*args)
        assert events[-5:] == [("pump", False)] + [(str(i), True) for i in range(1, 5)]
        assert "interrumpido" in output.getvalue()
        if scenario == "pressure":
            rows = list(csv.DictReader(StringIO(output.getvalue())))
            assert sum(r["phase"] == "llenado" for r in rows) == 1
            assert "Sobrepresión" in rows[-1]["error"]
        if scenario == "timeout":
            rows = list(csv.DictReader(StringIO(output.getvalue())))
            start = next(float(r["elapsed_s"]) for r in rows if r["command"] == "encender_bomba")
            assert start >= .020
            assert clock - start == pytest.approx(8)


@pytest.mark.parametrize("scenario", ["median", "stale", "persistent", "disabled", "during", "peak"])
def test_opening_and_logging(monkeypatch: pytest.MonkeyPatch, scenario: str) -> None:
    clock = 0.0
    output = StringIO()
    device = SimpleNamespace(on=lambda: None, off=lambda: None)
    stale = 0xA000
    extra = {"stale": [stale], "persistent": [stale]*3, "disabled": [stale]}
    last = {"during": stale, "peak": 0x2E00}.get(scenario, 0x2600)
    opening = [0x2000] * (11 if scenario == "stale" else 13)
    frames = iter([0x2000, *extra.get(scenario, []), *opening,
                   0x2000, 0x2100, 0x2300, 0x2200, last, *([0x2600]*10)])

    def sleep(seconds: float) -> None:
        nonlocal clock
        clock += seconds

    monkeypatch.setattr(run_bench_v1, "time", SimpleNamespace(monotonic=lambda: clock, sleep=sleep))
    success = scenario in ("median", "stale")
    with nullcontext() if success else pytest.raises(RuntimeError):
        run_bench_v1.run_cycle(device, [device]*4, lambda: next(frames, 0x2000).to_bytes(2, "big"),
                               output, opening_ms=125, retry_stale=scenario != "disabled")
    rows = list(csv.DictReader(StringIO(output.getvalue())))
    commands = [r for r in rows if r["command"]]
    starts = [r for r in commands if r["command"] == "encender_bomba"]
    if scenario in ("persistent", "disabled"):
        assert not starts
        assert sum(r["status"] == "2" for r in rows) == (3 if scenario == "persistent" else 1)
        return
    assert float(starts[0]["elapsed_s"]) >= .125
    if not success:
        assert rows[-1]["phase"] == "interrumpido"
        assert sum(r["phase"] == "llenado" for r in rows) == 5
        assert ("Sobrepresión" if scenario == "peak" else "inválida") in rows[-1]["error"]
        if scenario == "during":
            assert "llenado (status=2, raw=8192)" in rows[-1]["error"]
        return
    fill = [r for r in rows if r["phase"] == "llenado"]
    register = [r for r in rows if r["phase"] == "registro"]
    if scenario == "median":
        assert fill[4]["median5_cmh2o"] == fill[3]["pressure_cmh2o"]
    assert all(not row["median5_cmh2o"] for row in register[:4])
    expected = sorted(float(row["pressure_cmh2o"]) for row in register[:5])[2]
    assert float(register[4]["median5_cmh2o"]) == expected
    assert [r["command"] for r in commands[-2:]] == ["apagar_bomba", "cerrar_v1"]


def test_peak_at_limit_during_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = 0.0
    running = False

    def sleep(seconds: float) -> None:
        nonlocal clock
        clock += seconds

    def start() -> None:
        nonlocal running
        running = True

    def stop() -> None:
        nonlocal running
        running = False

    monkeypatch.setattr(run_bench_v1, "time", SimpleNamespace(monotonic=lambda: clock, sleep=sleep))
    monkeypatch.setattr(run_bench_v1, "decode_pressure", lambda _: (0, 8192, 80.0 if running else 0.0))
    valve = SimpleNamespace(on=lambda: None, off=lambda: None)
    output = StringIO()
    with pytest.raises(RuntimeError, match="Sobrepresión"):
        run_bench_v1.run_cycle(SimpleNamespace(on=start, off=stop), [valve]*4, lambda: [], output)
    assert not running
    assert clock == pytest.approx(.030)


def test_fill_counts_from_start_and_resets(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = 0.0
    running = False
    output = StringIO()
    frames = iter([0x2800]*5 + [0x2000] + [0x2600]*6)

    def sleep(seconds: float) -> None:
        nonlocal clock
        clock += seconds

    def start() -> None:
        nonlocal running
        running = True

    def stop() -> None:
        nonlocal running
        running = False

    def read() -> bytes:
        sleep(.001)
        return (next(frames) if running else 0x2000).to_bytes(2, "big")

    monkeypatch.setattr(run_bench_v1, "time", SimpleNamespace(monotonic=lambda: clock, sleep=sleep))
    valve = SimpleNamespace(on=lambda: None, off=lambda: None)
    run_bench_v1.run_cycle(SimpleNamespace(on=start, off=stop), [valve]*4, read, output)
    rows = list(csv.DictReader(StringIO(output.getvalue())))
    commands = {r["command"]: r for r in rows if r["command"]}
    opened = float(commands["abrir_v1"]["command_end_s"])
    delay = float(commands["encender_bomba"]["elapsed_s"]) - opened
    assert delay == pytest.approx(.030)
    fill = [r for r in rows if r["phase"] == "llenado"]
    assert [float(r["since_pump_on_s"]) for r in fill] == pytest.approx(
        [.001 + i * .010 for i in range(12)])
    assert [int(r["consecutive_samples"]) for r in fill] == [1, 2, 3, 4, 5, 0, 1, 2, 3, 4, 5, 6]
    assert all(r["product"] == "sondas" for r in rows)
    assert float(fill[2]["median3_cmh2o"]) > 35
    assert all(not r["median3_cmh2o"] for r in rows if r["phase"] != "llenado")
    post = [float(r["since_close_s"]) for r in rows if r["phase"] == "registro"]
    assert post[1] - post[0] == pytest.approx(.010)
    assert post[-2] < 20 <= post[-1]
