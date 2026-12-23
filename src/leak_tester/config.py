"""Illustrative demonstration profiles."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Stage:
    label: str
    duration_ms: int

    def __post_init__(self) -> None:
        if not self.label.strip() or self.duration_ms <= 0:
            raise ValueError("Invalid demonstration stage")


@dataclass(frozen=True)
class Product:
    key: str
    name: str
    image: str
    visual_checks: bool = False


PROFILES = (
    Product("probes", "Sondas", "probes.png", visual_checks=True),
    Product("sensors", "Sensores", "sensors.png", visual_checks=True),
    Product("equipment", "Equipos", "equipment.png"),
)
PROBE_MODELS = ("BA-A-SEMI", "BA-006-SEMI", "BA-012-SEMI")
COMPARISON_PROBES = {"BA-A-SEMI": "fr8", "BA-006-SEMI": "fr6", "BA-012-SEMI": "fr12"}
EQUIPMENT_MODELS = ("Gr/GrH", "GrE", "GrT/GrE Plus")
MODELS_BY_PRODUCT = {"probes": PROBE_MODELS, "equipment": EQUIPMENT_MODELS}
PRODUCTS = tuple(product.name for product in PROFILES)
PROTOCOL_NAME = "Protocolo demo"
UNIT = "cmH₂O"
STAGES = (
    Stage("Preparación virtual", 2000),
    Stage("Medición simulada", 4000),
    Stage("Evaluación demo", 2000),
)
TOTAL_MS = sum(stage.duration_ms for stage in STAGES)
