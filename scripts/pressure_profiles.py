"""Criterios del banco experimental, independientes de la GUI."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class FillProfile:
    target_cmh2o: float
    peak_cmh2o: float
    required_samples: int

    def __post_init__(self) -> None:
        if not 0 < self.target_cmh2o < self.peak_cmh2o < float("inf") or self.required_samples < 1:
            raise ValueError("Perfil de llenado inválido")


PROBE = FillProfile(target_cmh2o=35, peak_cmh2o=80, required_samples=6)
PLANT_PROBE = FillProfile(target_cmh2o=35, peak_cmh2o=60, required_samples=6)
PROFILES: dict[str, Optional[FillProfile]] = {
    "sondas": PROBE,
    "sensores": None,
    "equipos": None,
}


def get_profile(product: str) -> FillProfile:
    profile = PROFILES.get(product)
    if profile is None:
        raise ValueError(f"Perfil físico pendiente para {product}")
    return profile


@dataclass
class ConsecutiveTarget:
    profile: FillProfile
    count: int = 0

    def update(self, pressure: float) -> bool:
        """Contar solo lecturas válidas de llenado tras verificar el límite."""
        self.count = self.count + 1 if pressure >= self.profile.target_cmh2o else 0
        return self.count >= self.profile.required_samples
