"""Validated visual check lists and in-memory operator responses."""

import json
import re
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from importlib.resources import files
from typing import Optional

from .config import MODELS_BY_PRODUCT


@dataclass(frozen=True)
class Check:
    id: str
    title: str
    instruction: str
    image: str
    acceptance: Optional[str] = None


class Response(Enum):
    CONFIRMED = "Confirmado"
    ANOMALY = "Anomalía"


@dataclass(frozen=True)
class CheckRecord:
    check_id: str
    response: Response
    timestamp: datetime


@dataclass(frozen=True)
class CheckList:
    product: str
    version: str
    checks: tuple[Check, ...]


def parse_check_list(data: object, product: str, model: str = "") -> CheckList:
    if not isinstance(data, dict) or data.get("product") != product or data.get("status") != "demo":
        raise ValueError("El producto o el estado demo de la lista es inválido.")
    version = data.get("version")
    if not isinstance(version, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,39}", version):
        raise ValueError("La versión de la lista es inválida.")
    entries = data.get("checks")
    if not isinstance(entries, list) or not entries:
        raise ValueError("La lista debe incluir al menos un control.")
    checks = []
    seen = set()
    models = MODELS_BY_PRODUCT.get(product, ())
    if model and model not in models:
        raise ValueError("El modelo de la lista es inválido.")
    required = {"id", "title", "instruction", "image"}
    for position, entry in enumerate(entries, 1):
        if not isinstance(entry, dict) or not required <= entry.keys() <= required | {"acceptance", "model"}:
            raise ValueError(f"Campos inválidos en el control {position}.")
        if "model" in entry and entry["model"] not in models:
            raise ValueError(f"Modelo inválido en el control {position}.")
        for field, limit in (("id", 40), ("title", 60), ("instruction", 100),
                             ("acceptance", 100), ("image", 120)):
            if field == "acceptance" and field not in entry:
                continue
            value = entry[field]
            if (not isinstance(value, str) or not value.strip() or len(value) > limit
                    or not value.isprintable()):
                raise ValueError(f"El campo {field} del control {position} es inválido (máximo {limit} caracteres).")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", entry["id"]) or entry["id"] in seen:
            raise ValueError(f"ID inválido o repetido en el control {position}.")
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9]+", entry["image"]):
            raise ValueError(f"Nombre de imagen inválido en el control {position}.")
        seen.add(entry["id"])
        if not model or entry.get("model", model) == model:
            checks.append(Check(**{field: value for field, value in entry.items() if field != "model"}))
    if not checks:
        raise ValueError(f"La lista debe incluir al menos un control para {model}.")
    return CheckList(product, version, tuple(checks))


def load_check_list(product: str, model: str = "") -> CheckList:
    resource = files("leak_tester").joinpath("assets").joinpath("checks").joinpath(f"{product}.json")
    try:
        data = json.loads(resource.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError("No se pudo leer la lista demo de controles.") from error
    return parse_check_list(data, product, model)
