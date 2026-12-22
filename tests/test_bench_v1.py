import csv
from contextlib import nullcontext
from io import StringIO
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from scripts import record_pressure, run_bench_v1
from scripts.bench_v1 import SimulatedFill, simulate


def test_threshold_and_isolation_order() -> None:
    rows = list(simulate())
    assert all(row[0] == "SIMULACION" for row in rows)
    assert [row[2] for row in rows[:2]] == ["abrir_v1", "encender_bomba"]
    index = next(i for i, row in enumerate(rows) if row[3] >= 35)
    assert rows[index][3:] == (35, True, True)
    assert [row[3] for row in rows[index-2:index+3]] == [34.5, 34.75, 35, 35.25, 35.5]
    stop, close = rows[index + 3:index + 5]
    assert stop[2:] == ("apagar_bomba", 35.5, False, True)
    assert close[2:] == ("cerrar_v1", 35.5, False, False)


def test_simulated_fill_rejects_two_spikes_and_slides() -> None:
    controller = SimulatedFill()
    for i, p in enumerate([15, 59, 20, 36, 22]):
        assert controller.update(i * 20, p) == "llenado"
    assert controller.update(100, 35) == "objetivo"


def test_simulated_peak_precedes_filter() -> None:
    assert SimulatedFill().update(0, 60) == "sobrepresión"
    controller = SimulatedFill()
    for i in range(4):
        assert controller.update(i * 20, 36) == "llenado"
    assert controller.update(80, 61) == "sobrepresión"
    assert SimulatedFill().update(5000, 32) == "tiempo"
    assert SimulatedFill().update(0, float("nan")) == "error"


def test_full_window_from_closure() -> None:
    rows = list(simulate())
    index = next(i for i, row in enumerate(rows) if row[2] == "cerrar_v1")
    samples = rows[index + 1:]
    assert [row[1] - rows[index][1] for row in samples] == list(range(0, 20_001, 20))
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
def test_supervised_io(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cancel: bool) -> None:
    state = {}
    clock = 0.0
    answers = iter(["p", "i", "c"] if cancel else ["P", "I", "C"])

    def sleep(seconds: float) -> None:
        nonlocal clock
        clock += seconds

    def answer(prompt: str) -> str:
        value = next(answers)
        if value.upper() == "I":
            assert state == dict.fromkeys([27, 2, 3, 4, 17], False)
        if value.upper() == "C":
            assert not state[27]
            assert all(state[pin] == cancel for pin in (2, 3, 4, 17))
        return value

    def device(pin: int, active_high: bool, initial_value: bool) -> nullcontext:
        assert active_high and not initial_value
        state[pin] = initial_value
        return nullcontext(SimpleNamespace(on=lambda: state.update({pin: True}),
                                           off=lambda: state.update({pin: False})))

    def transfer(data: list[int]) -> bytes:
        if state[27]:
            assert state[2]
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
    assert run_bench_v1.main() == (130 if cancel else 0)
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
            return b"\x28\x00"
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
        if scenario == "timeout":
            rows = list(csv.DictReader(StringIO(output.getvalue())))
            start = next(float(r["elapsed_s"]) for r in rows if r["command"] == "encender_bomba")
            assert start >= .100
            assert clock - start == pytest.approx(5)


@pytest.mark.parametrize("scenario", ["median", "stale", "persistent", "disabled", "during", "peak"])
def test_opening_and_logging(monkeypatch: pytest.MonkeyPatch, scenario: str) -> None:
    clock = 0.0
    output = StringIO()
    device = SimpleNamespace(on=lambda: None, off=lambda: None)
    stale = 0xA000
    extra = {"stale": [stale], "persistent": [stale]*3, "disabled": [stale]}
    last = {"during": stale, "peak": 0x2800}.get(scenario, 0x2600)
    opening = [0x2000] * (11 if scenario == "stale" else 13)
    frames = iter([0x2000, *extra.get(scenario, []), *opening,
                   0x2000, 0x2100, 0x2300, 0x2200, last, 0x2600])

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
        return
    fill = [r for r in rows if r["phase"] == "llenado"]
    register = [r for r in rows if r["phase"] == "registro"]
    if scenario == "median":
        assert fill[4]["median5_cmh2o"] == fill[3]["pressure_cmh2o"]
    assert all(not row["median5_cmh2o"] for row in register[:4])
    assert register[4]["median5_cmh2o"] == register[0]["pressure_cmh2o"]
    assert [r["command"] for r in commands[-2:]] == ["apagar_bomba", "cerrar_v1"]


def test_median_starts_with_pump_and_ignores_isolated_peak(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = 0.0
    running = False
    output = StringIO()
    frames = iter([0x2600, 0x2000, 0x2000, 0x2600, 0x2600])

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
    assert .100 <= delay < .111
    fill = [r for r in rows if r["phase"] == "llenado"]
    assert [float(r["since_pump_on_s"]) for r in fill] == pytest.approx([.001,.011,.021,.031,.041])
    assert all(not r["median3_cmh2o"] for r in fill[:2])
    assert float(fill[2]["median3_cmh2o"]) < 35 <= float(fill[-1]["median3_cmh2o"])
    assert all(not r["median3_cmh2o"] for r in rows if r["phase"] != "llenado")
    post = [float(r["since_close_s"]) for r in rows if r["phase"] == "registro"]
    assert post[1] - post[0] == pytest.approx(.010)
    assert post[-2] < 20 <= post[-1]
