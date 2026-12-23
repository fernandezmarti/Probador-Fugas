import csv
from io import StringIO
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from scripts import identify_plant as plant
from scripts import run_bench_v1 as bench


def test_unconfirmed_bench_exits_before_io(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "spidev", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "gpiozero", SimpleNamespace(DigitalOutputDevice=None))
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: True))
    answers = iter(["35", "60", "6", ""])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    monkeypatch.setattr(bench, "reserve_spi", lambda: pytest.fail("SPI reservado"))
    output = tmp_path / "step.csv"
    assert plant.main(["--experimental", "--controlled", str(output)]) == 2
    assert not output.exists()


@pytest.mark.parametrize("scenario", ["normal", "sobrepresion"])
def test_step(tmp_path: Path, scenario: str) -> None:
    path = tmp_path / "step.csv"
    assert plant.main([str(path), "--simulate", scenario]) == 0
    with path.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert all(r["mode"] == "SIMULACION" for r in rows)
    start = next(r for r in rows if r["event"] == "encender_bomba")
    stop = next(r for r in rows if r["event"] == "apagar_bomba")
    ms = int(stop["elapsed_ms"]) - int(start["elapsed_ms"])
    fill = [float(r["pressure_cmh2o"]) for r in rows if r["event"] == "llenado"]
    assert 35 < max(fill) < 160
    if scenario == "normal":
        assert ms == 10000 and stop["stop_reason"] == "tiempo"
    else:
        assert ms < 10000 and stop["stop_reason"] == "sobrepresion"
        assert float(stop["pressure_cmh2o"]) >= 160
    assert stop["pump_on"] == "False"
    post = [r for r in rows if r["event"] == "registro"]
    assert len(post) == 2001 and float(post[-1]["since_close_s"]) == 20
    with pytest.raises(SystemExit):
        plant.main([str(path), "--simulate", scenario])


def test_passive_readings(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = 0.0
    data = iter([0x2000, 0xA000, 0x0000, 0x3200])

    def sleep(seconds: float) -> None:
        nonlocal clock
        clock += seconds

    def read() -> bytes:
        sleep(.001)
        return next(data).to_bytes(2, "big")

    monkeypatch.setattr(plant, "time", SimpleNamespace(monotonic=lambda: clock, sleep=sleep))
    output = StringIO()
    with pytest.raises(StopIteration):
        plant.record(output, read)
    rows = list(csv.DictReader(StringIO(output.getvalue())))
    assert [float(r["elapsed_s"]) for r in rows] == pytest.approx([.001, .011, .021, .031])
    assert rows[1]["status"] == "2"
    assert rows[1]["pressure_cmh2o"] == rows[2]["pressure_cmh2o"] == ""
    assert float(rows[3]["pressure_cmh2o"]) > 110


@pytest.mark.parametrize("limit", [0, -1, float("nan"), float("inf"), 160.1])
def test_invalid_step_limit(limit: float) -> None:
    with pytest.raises(ValueError, match="corte"):
        bench.validate_step_limit(limit)


@pytest.mark.parametrize("fault", [None, "pressure", "sensor", "custom_limit"])
def test_step_controller(monkeypatch: pytest.MonkeyPatch, fault: str) -> None:
    clock = 0.0
    running = False
    output = StringIO()

    def sleep(seconds: float) -> None:
        nonlocal clock
        clock += seconds

    def start() -> None:
        nonlocal running
        running = True

    def stop() -> None:
        nonlocal running
        running = False

    def reading(data):
        if not running:
            return 0, 8192, 0.0
        if fault == "sensor":
            return 2, 8192, None
        return 0, 12000, 160.0 if fault == "pressure" else 70.0

    monkeypatch.setattr(bench, "time", SimpleNamespace(monotonic=lambda: clock, sleep=sleep))
    monkeypatch.setattr(bench, "decode_pressure", reading)
    valve = SimpleNamespace(on=lambda: None, off=lambda: None)
    args = (SimpleNamespace(on=start, off=stop), [valve]*4, lambda: [], output)
    if fault:
        with pytest.raises(RuntimeError):
            bench.run_cycle(*args, identification=True, step_limit=70 if fault == "custom_limit" else 160)
    else:
        bench.run_cycle(*args, identification=True)
    assert not running
    rows = list(csv.DictReader(StringIO(output.getvalue())))
    assert all(r["mode"] == "ESCALON_P1" and not r["median3_cmh2o"] for r in rows)
    on = next(r for r in rows if r["command"] == "encender_bomba")
    off = next(r for r in rows if r["command"] == "apagar_bomba" and r["stop_reason"])
    assert float(on["elapsed_s"]) == pytest.approx(.030)
    elapsed = float(off["elapsed_s"]) - float(on["elapsed_s"])
    if fault:
        assert elapsed == pytest.approx(0)
        assert off["stop_reason"] == ("fallo" if fault == "sensor" else "sobrepresion")
        assert rows[-1]["phase"] == "interrumpido"
    else:
        assert elapsed == pytest.approx(10)
        assert off["stop_reason"] == "tiempo"
        assert float(rows[-1]["since_close_s"]) >= 20


@pytest.mark.parametrize("values", [
    ("36", "60", "3"), ("35", "61", "1"), ("30", "30", "2"),
    ("nan", "50", "2"), ("30", "50", "0"), ("30", "50", "2.5"),
])
def test_invalid_control_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, values: tuple) -> None:
    answers = iter(values)
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    with pytest.raises(SystemExit):
        plant.main(["--experimental", "--controlled", str(tmp_path / "test.csv")])
    assert not list(tmp_path.iterdir())


def test_prompt_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert plant.prompt_profile() == plant.PROBE
