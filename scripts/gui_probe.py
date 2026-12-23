"""Proceso de banco exclusivo de la interfaz experimental de Raspberry Pi."""

import csv
import json
from pathlib import Path
import select
import sys

if __package__:
    from .run_bench_v1 import supervised_cycle
else:
    from run_bench_v1 import supervised_cycle


def send(*values: object) -> None:
    print("BENCH " + json.dumps(values, allow_nan=False), flush=True)


def main() -> int:
    if sys.stdin.isatty() or not sys.platform.startswith("linux"):
        raise RuntimeError("Iniciar el banco desde la interfaz de la Raspberry Pi")
    request = json.loads(sys.stdin.readline())
    output = Path(request["output"])
    output.parent.mkdir(parents=True, exist_ok=True)
    last = -1.0
    previous = ""

    def report(phase: str, elapsed: float, pressure: float, closed_s: float) -> None:
        nonlocal last, previous
        # Un mensaje de cancelación o el cierre de la aplicación interrumpe el ciclo.
        if select.select([sys.stdin], [], [], 0)[0]:
            raise KeyboardInterrupt
        if phase != previous or elapsed - last >= .1:
            send("sample", phase, elapsed, pressure, closed_s)
            previous, last = phase, elapsed

    result = supervised_cycle(output, 20, False, probe=request["probe"],
                              gui_seconds=request["seconds"], report=report)
    if result:
        return result
    with output.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["drop_cmh2o"]:
                send("result", float(row["initial_mean_cmh2o"]), float(row["final_mean_cmh2o"]),
                     float(row["drop_cmh2o"]))
                return 0
    raise RuntimeError("CSV sin comparación completa")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
