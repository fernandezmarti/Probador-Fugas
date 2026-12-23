import csv
from contextlib import nullcontext
from io import StringIO
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from scripts import identify_plant, record_pressure, run_bench_v1
from scripts.bench_v1 import SimulatedFill, simulate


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
    assert SimulatedFill().update(0, 60) == "sobrepresión"
    controller = SimulatedFill()
    for i in range(4):
        assert controller.update(i * 20, 36) == "llenado"
    assert controller.update(80, 61) == "sobrepresión"
    assert SimulatedFill().update(100, 60) == "sobrepresión"
    assert SimulatedFill().update(5000, 32) == "tiempo"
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
@pytest.mark.parametrize("step", ["auto", "open", "controlled"])
def test_supervised_io(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cancel: bool, step: str) -> None:
    state = {}
    clock = 0.0
    settings = ["32,5", "55", "2"] if step == "controlled" else []
    commands = "" if step == "auto" else "PIC"
    answers = iter(settings + list(commands.lower() if cancel else commands))

    def sleep(seconds: float) -> None:
        nonlocal clock
        clock += seconds

    def answer(prompt: str) -> str:
        assert step != "auto", prompt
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

    def transfer(data: list[int]) -> bytes:
        if state[27]:
            assert state[22] and not state[23]
            if cancel:
                raise KeyboardInterrupt
            return b"\x26\x00"
        return b"\x20\x00"

    spi = SimpleNamespace(open=lambda bus, ce: None, close=lambda: None, xfer2=transfer)
    monkeypatch.setitem(sys.modules, "spidev", SimpleNamespace(SpiDev=lambda: spi))
    monkeypatch.setitem(sys.modules, "gpiozero", SimpleNamespace(DigitalOutputDevice=device))
    monkeypatch.setattr(run_bench_v1, "reserve_spi", nullcontext)
    monkeypatch.setattr(run_bench_v1, "time", SimpleNamespace(monotonic=lambda: clock, sleep=sleep))
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", answer)
    output = tmp_path / "cycle.csv"
    monkeypatch.setattr(sys, "argv", ["run_bench_v1.py", "--experimental", str(output)])
    flags = ["--controlled"] if settings else []
    result = (run_bench_v1.main() if step == "auto" else
              identify_plant.main(["--experimental", str(output), *flags]))
    if settings and not cancel:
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
            return b"\x2a\x00"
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
            assert clock - start == pytest.approx(5)


@pytest.mark.parametrize("scenario", ["median", "stale", "persistent", "disabled", "during", "peak"])
def test_opening_and_logging(monkeypatch: pytest.MonkeyPatch, scenario: str) -> None:
    clock = 0.0
    output = StringIO()
    device = SimpleNamespace(on=lambda: None, off=lambda: None)
    stale = 0xA000
    extra = {"stale": [stale], "persistent": [stale]*3, "disabled": [stale]}
    last = {"during": stale, "peak": 0x2A00}.get(scenario, 0x2600)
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
    monkeypatch.setattr(run_bench_v1, "decode_pressure", lambda _: (0, 8192, 60.0 if running else 0.0))
    valve = SimpleNamespace(on=lambda: None, off=lambda: None)
    output = StringIO()
    with pytest.raises(RuntimeError, match="Sobrepresión"):
        run_bench_v1.run_cycle(SimpleNamespace(on=start, off=stop), [valve]*4, lambda: [], output)
    assert not running
    assert clock == pytest.approx(.020)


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
    assert .020 <= delay < .031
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
