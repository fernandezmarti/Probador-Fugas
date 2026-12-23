"""Lecturas con paréntesis o con el formato compacto del GM65."""

import re
from dataclasses import dataclass


# Las fechas de longitud fija delimitan el lote si el teclado omite GS.
_COMPACT = re.compile(
    r"(?:\]d2)?01([0-9]{14})10([!-~]{1,20})\x1d?11([0-9]{6})17([0-9]{6})"
)


@dataclass(frozen=True)
class DataMatrix:
    fields: tuple[tuple[str, str], ...]
    lot: str

    @classmethod
    def parse(cls, text: str) -> "DataMatrix":
        """Conservar el orden, las repeticiones y los ceros iniciales."""
        compact = _COMPACT.fullmatch(text)
        if compact:
            gtin, lot, production, expiry = compact.groups()
            return cls((("01", gtin), ("10", lot), ("11", production), ("17", expiry)), lot)

        prefix, *parts = re.split(r"\(([0-9]+)\)", text)
        fields = tuple(zip(parts[::2], parts[1::2]))
        if prefix or any(not value.strip() for _, value in fields):
            raise ValueError("Data Matrix inválido. Volvé a escanear.")
        lots = [value for key, value in fields if key == "10"]
        if len(lots) != 1:
            raise ValueError("Se requiere un único lote (10). Volvé a escanear.")
        return cls(fields, lots[0])
