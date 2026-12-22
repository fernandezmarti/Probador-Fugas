"""Record one bench pressure sensor over SPI0/CE0 to a CSV file."""

import argparse
import csv
from contextlib import ExitStack, contextmanager
from pathlib import Path
import time
from typing import Iterator, Optional, Sequence


PA_PER_CMH2O = 98.0665
RAW_MIN = 1638
RAW_MAX = 14745
MBAR_MIN = -160.0
MBAR_MAX = 160.0
SAMPLE_INTERVAL_S = 0.02


@contextmanager
def reserve_spi() -> Iterator[None]:
    """Excluir otros registradores del proyecto mientras se usa P1."""
    import fcntl
    with open("/dev/spidev0.0", "rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def decode_pressure(data: Sequence[int]) -> tuple[int, int, Optional[float]]:
    status = data[0] >> 6
    raw = ((data[0] & 0x3F) << 8) | data[1]
    if status != 0:
        return status, raw, None
    mbar = MBAR_MIN + (raw - RAW_MIN) * (MBAR_MAX - MBAR_MIN) / (RAW_MAX - RAW_MIN)
    return status, raw, mbar * 100 / PA_PER_CMH2O


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Registrar presión de banco en un archivo CSV nuevo.")
    parser.add_argument("output", type=Path, metavar="ARCHIVO.csv")
    parser.add_argument(
        "--v1-passive", action="store_true",
        help="Registrar hasta 20 s después de detectar 35 cmH₂O en P1. Sin actuar sobre bomba ni V1.",
    )
    args = parser.parse_args(argv)

    try:
        import spidev
    except ImportError:
        parser.exit(1, "Falta spidev en el Python que ejecuta el registrador.\n")

    spi = spidev.SpiDev()
    resources = ExitStack()
    try:
        resources.enter_context(reserve_spi())
        resources.callback(spi.close)
        spi.open(0, 0)
        spi.max_speed_hz = 500_000
        spi.mode = 0
        spi.bits_per_word = 8
        with args.output.open("x", encoding="utf-8", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(("elapsed_s", "pressure_cmh2o", "raw_pressure", "status"))
            print(f"Registrando en {args.output}. Presioná Ctrl+C para terminar.", flush=True)
            start = time.monotonic()
            trigger = None
            if args.v1_passive:
                print("Solo lectura de P1. No controla la bomba ni V1.", flush=True)
            while True:
                data = spi.xfer2([0, 0])
                elapsed = time.monotonic() - start
                status, raw, pressure = decode_pressure(data)
                writer.writerow((f"{elapsed:.6f}", None if pressure is None else f"{pressure:.4f}", raw, status))
                output.flush()
                if args.v1_passive:
                    if trigger is None and pressure is not None and pressure >= 35.0:
                        trigger = elapsed
                        print(f"Umbral detectado a los {trigger:.6f} s. Registro pasivo durante 20 s.", flush=True)
                    if trigger is not None and elapsed >= trigger + 20.0:
                        print("Registro completo. El script no modifica los actuadores.")
                        break
                time.sleep(SAMPLE_INTERVAL_S)
    except KeyboardInterrupt:
        print("Registro finalizado.")
    except OSError as error:
        parser.exit(1, f"No se pudo completar el registro: {error}\n")
    finally:
        resources.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
