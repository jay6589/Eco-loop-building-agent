from __future__ import annotations

from typing import Literal, TypedDict

from pydantic import BaseModel, Field, model_validator

from models.schemas import BuildingState, ControlAction, ControlRequest, HVACMode


class BuildingAnalysis(BaseModel):
    """Deterministic features supplied to the LLM for a control decision."""

    occupied: bool
    comfort_within_band: bool
    pmv_deviation: float = Field(ge=0)
    high_carbon_period: bool
    cooling_dominant: bool
    summary: str


class AgentDecision(BaseModel):
    """The constrained structured output expected from a local LLM."""

    action: Literal["hold", "adjust_setpoint", "adjust_fan", "change_mode"]
    temperature_setpoint_c: float | None = Field(default=None, ge=16, le=30)
    fan_speed_pct: float | None = Field(default=None, ge=0, le=100)
    hvac_mode: HVACMode | None = None
    rationale: str = Field(min_length=3, max_length=500)

    @model_validator(mode="after")
    def action_has_parameters(self) -> "AgentDecision":
        if self.action == "adjust_setpoint" and self.temperature_setpoint_c is None:
            raise ValueError("adjust_setpoint requires temperature_setpoint_c")
        if self.action == "adjust_fan" and self.fan_speed_pct is None:
            raise ValueError("adjust_fan requires fan_speed_pct")
        if self.action == "change_mode" and self.hvac_mode is None:
            raise ValueError("change_mode requires hvac_mode")
        return self


class ValidationResult(BaseModel):
    approved: bool
    reason: str
    request: ControlRequest | None = None


class AgentState(TypedDict, total=False):
    """State passed through the explicit Observe → Execute LangGraph flow."""

    current_state: BuildingState
    analysis: BuildingAnalysis
    decision: AgentDecision
    validation: ValidationResult
    action: ControlAction | None
    error: str | None
