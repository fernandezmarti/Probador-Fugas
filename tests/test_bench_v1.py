import csv
from contextlib import nullcontext
from io import StringIO
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from scripts import record_pressure, run_bench_v1
from scripts.bench_v1 import simulate


def test_threshold_and_isolation_order() -> None:
    rows = list(simulate())
    assert all(row[0] == "SIMULACION" for row in rows)
    assert [row[2] for row in rows[:2]] == ["abrir_v1", "encender_bomba"]
    index = next(i for i, row in enumerate(rows) if row[3] >= 35)
    assert rows[index][3:] == (35, True, True)
    stop, close = rows[index + 1:index + 3]
    assert stop[2:] == ("apagar_bomba", 35, False, True)
    assert close[2:] == ("cerrar_v1", 35, False, False)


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
    answers = iter(["PREPARAR", "INICIAR", "CORTADA"])

    def sleep(seconds: float) -> None:
        nonlocal clock
        clock += seconds

    def answer(prompt: str) -> str:
        value = next(answers)
        if value == "INICIAR":
            assert state == dict.fromkeys([27, 2, 3, 4, 17], False)
        if value == "CORTADA":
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
            assert clock == 5
