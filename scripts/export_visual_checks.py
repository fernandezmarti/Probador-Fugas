"""Export the editable list of demo controls to application package data."""

import argparse
import json
import re
from pathlib import Path

from leak_tester.config import MODELS_BY_PRODUCT
from leak_tester.inspection import parse_check_list


def export(source: Path, destination: Path, product: str) -> None:
    metadata = {}
    checks = []
    fields = None
    in_checks = False
    for line in source.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            in_checks = line == "## Controles"
            fields = metadata if line == "## Metadatos" else None
        elif in_checks and line.startswith("### "):
            fields = {"id": line[4:].strip()}
            checks.append(fields)
        elif fields is not None and line.strip():
            match = re.fullmatch(r"- (\w+):\s*(.+)", line)
            if match is None or match[1].lower() in fields:
                raise ValueError(f"Campo inválido o repetido en {line!r}")
            fields[match[1].lower()] = match[2].strip()
        elif in_checks and line.strip():
            raise ValueError(f"Contenido fuera de un control en {line!r}")
    if set(metadata) != {"product", "version", "status"}:
        raise ValueError("La sección Metadatos debe definir Product, Version y Status.")
    data = {**metadata, "checks": checks}
    for model in MODELS_BY_PRODUCT.get(product, ("",)):
        parse_check_list(data, product, model)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--product", default="probes")
    args = parser.parse_args()
    try:
        export(args.source, args.destination, args.product)
    except (OSError, ValueError) as error:
        parser.error(str(error))
