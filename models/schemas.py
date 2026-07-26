from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SimulationStatus(str, Enum):
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    FAILED = "failed"


class HVACMode(str, Enum):
    AUTO = "auto"
    COOLING = "cooling"
    HEATING = "heating"
    VENTILATION = "ventilation"
    ENERGY_SAVING = "energy_saving"
    OFF = "off"


class BuildingState(BaseModel):
    """A single, time-stamped snapshot of building telemetry."""

    model_config = ConfigDict(from_attributes=True)

    timestamp: datetime
    indoor_temperature_c: float
    outdoor_temperature_c: float
    relative_humidity_pct: float = Field(ge=0, le=100)
    occupancy: int = Field(ge=0)
    pmv: float = Field(ge=-3, le=3)
    cooling_load_kw: float = Field(ge=0)
    heating_load_kw: float = Field(ge=0)
    electricity_kw: float = Field(ge=0)
    carbon_intensity_gco2_kwh: float = Field(ge=0)
    hvac_mode: HVACMode
    temperature_setpoint_c: float
    fan_speed_pct: float = Field(ge=0, le=100)
    source: str


class ControlRequest(BaseModel):
    """A validated manual or agent-issued HVAC override."""

    temperature_setpoint_c: float | None = Field(default=None, ge=16, le=30)
    fan_speed_pct: float | None = Field(default=None, ge=0, le=100)
    hvac_mode: HVACMode | None = None
    schedule_name: str | None = Field(default=None, min_length=1, max_length=80)
    reason: str = Field(min_length=3, max_length=500)
    issued_by: str = Field(default="operator", min_length=2, max_length=80)

    @model_validator(mode="after")
    def includes_an_override(self) -> "ControlRequest":
        if not any(
            value is not None
            for value in (
                self.temperature_setpoint_c,
                self.fan_speed_pct,
                self.hvac_mode,
                self.schedule_name,
            )
        ):
            raise ValueError("At least one control override must be provided.")
        return self


class ControlAction(ControlRequest):
    """A control request after it has been accepted by the simulation gateway."""

    action_id: str
    issued_at: datetime
    status: str


class StatusResponse(BaseModel):
    status: SimulationStatus
    simulation_source: str
    started_at: datetime | None
    message: str


class EnergyComparison(BaseModel):
    baseline_kwh: float = Field(ge=0)
    controlled_kwh: float = Field(ge=0)
    savings_pct: float = Field(ge=0)
    comfort_score_pct: float = Field(ge=0, le=100)


class DashboardData(BaseModel):
    current_state: BuildingState
    energy_comparison: EnergyComparison
    recent_actions: list[ControlAction]
    recent_states: list[BuildingState]
