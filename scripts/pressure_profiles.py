"""Criterios del banco experimental, independientes de la GUI."""

from dataclasses import dataclass
from statistics import mean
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

@dataclass(frozen=True)
class ProbeProfile:
    pwm_percent: int
    increment_cmh2o: float


PROBE_PROFILES = {
    "fr6": ProbeProfile(45, 40),
    "fr8": ProbeProfile(85, 40),
    "fr12": ProbeProfile(75, 35),
}


class RelativeTarget:
    """Estimar P1 al arrancar y contar cruces consecutivos tras la ventana."""

    window_s = 0.100
    required_samples = 3

    def __init__(self, increment_cmh2o: float) -> None:
        self.increment = increment_cmh2o
        self.samples: list[float] = []
        self.baseline: Optional[float] = None
        self.threshold: Optional[float] = None
        self.count = 0

    def update(self, elapsed: float, pressure: float) -> bool:
        # Redondear a nanosegundos al restar dos marcas del reloj monotónico.
        if round(elapsed, 9) < self.window_s:
            self.samples.append(pressure)
            return False
        if self.threshold is None:
            if not self.samples:
                raise RuntimeError("Sin muestras de referencia en los primeros 100 ms")
            self.baseline = mean(self.samples)
            self.threshold = self.baseline + self.increment
        self.count = self.count + 1 if pressure > self.threshold else 0
        return self.count >= self.required_samples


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
