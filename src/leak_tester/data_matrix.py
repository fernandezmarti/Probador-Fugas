"""Lecturas con identificadores numéricos entre paréntesis."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class DataMatrix:
    fields: tuple[tuple[str, str], ...]
    lot: str

    @classmethod
    def parse(cls, text: str) -> "DataMatrix":
        """Conservar el orden, las repeticiones y los ceros iniciales."""
        prefix, *parts = re.split(r"\(([0-9]+)\)", text)
        fields = tuple(zip(parts[::2], parts[1::2]))
        if prefix or any(not value.strip() for _, value in fields):
            raise ValueError("Data Matrix inválido. Volvé a escanear.")
        lots = [value for key, value in fields if key == "10"]
        if len(lots) != 1:
            raise ValueError("Se requiere un único lote (10). Volvé a escanear.")
        return cls(fields, lots[0])
