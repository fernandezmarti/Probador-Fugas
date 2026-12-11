"""Record one bench pressure sensor over SPI0/CE0 to a CSV file."""

import argparse
import csv
from pathlib import Path
import time
from typing import Optional, Sequence


PA_PER_CMH2O = 98.0665
RAW_MIN = 1638
RAW_MAX = 14745
MBAR_MIN = -160.0
MBAR_MAX = 160.0
SAMPLE_INTERVAL_S = 0.02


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
    args = parser.parse_args(argv)

    try:
        import spidev
    except ImportError:
        parser.exit(1, "Falta spidev en el Python que ejecuta el registrador.\n")

    spi = spidev.SpiDev()
    try:
        spi.open(0, 0)
        spi.max_speed_hz = 500_000
        spi.mode = 0
        spi.bits_per_word = 8
        with args.output.open("x", encoding="utf-8", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(("elapsed_s", "pressure_cmh2o", "raw_pressure", "status"))
            print(f"Registrando en {args.output}. Presioná Ctrl+C para terminar.", flush=True)
            start = time.monotonic()
            while True:
                data = spi.xfer2([0, 0])
                elapsed = time.monotonic() - start
                status, raw, pressure = decode_pressure(data)
                writer.writerow((f"{elapsed:.6f}", None if pressure is None else f"{pressure:.4f}", raw, status))
                output.flush()
                time.sleep(SAMPLE_INTERVAL_S)
    except KeyboardInterrupt:
        print("Registro finalizado.")
    except OSError as error:
        parser.exit(1, f"No se pudo completar el registro: {error}\n")
    finally:
        spi.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
