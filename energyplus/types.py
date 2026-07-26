"""Typed models for EnergyPlus files, telemetry, and actuator commands."""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path


@dataclass(frozen=True, slots=True)
class EnergyPlusPaths:
    """Filesystem locations required for an EnergyPlus simulation."""

    idf_path: Path
    weather_path: Path
    energyplus_home: Path | None = None
    output_directory: Path = Path("data/energyplus-output")

    def validate(self) -> None:
        """Fail early with actionable messages for missing simulation inputs."""

        for label, path, suffix in (
            ("IDF", self.idf_path, ".idf"),
            ("weather", self.weather_path, ".epw"),
        ):
            if not path.is_file():
                raise FileNotFoundError(f"EnergyPlus {label} file was not found: {path}")
            if path.suffix.lower() != suffix:
                raise ValueError(f"EnergyPlus {label} file must use the {suffix} extension: {path}")


@dataclass(frozen=True, slots=True)
class ActuatorCommand:
    """An EMS actuator value to write during the EnergyPlus control callback."""

    component_type: str
    control_type: str
    actuator_key: str
    value: float


@dataclass(frozen=True, slots=True)
class TelemetrySnapshot:
    """Telemetry read at the end of an EnergyPlus zone timestep."""

    timestamp: datetime
    indoor_temperature_c: float | None = None
    outdoor_temperature_c: float | None = None
    relative_humidity_pct: float | None = None
    pmv: float | None = None
    cooling_load_kw: float | None = None
    heating_load_kw: float | None = None
    electricity_kw: float | None = None

    @classmethod
    def empty(cls) -> "TelemetrySnapshot":
        return cls(timestamp=datetime.now(UTC))
