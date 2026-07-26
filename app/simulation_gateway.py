"""Boundary between HTTP endpoints and the EnergyPlus implementation."""

from collections import deque
from datetime import UTC, datetime
from threading import RLock
from typing import Protocol
from uuid import uuid4

from models.schemas import (
    BuildingState,
    ControlAction,
    ControlRequest,
    DashboardData,
    EnergyComparison,
    HVACMode,
    SimulationStatus,
    StatusResponse,
)


class SimulationGateway(Protocol):
    """Operations the API needs from a building simulation runtime."""

    def start(self) -> StatusResponse: ...

    def stop(self) -> StatusResponse: ...

    def status(self) -> StatusResponse: ...

    def current_state(self) -> BuildingState: ...

    def apply_control(self, request: ControlRequest) -> ControlAction: ...

    def history(self, limit: int) -> list[BuildingState]: ...

    def dashboard_data(self) -> DashboardData: ...


class DevelopmentSimulationGateway:
    """Thread-safe, deterministic gateway used before EnergyPlus is configured.

    Step 4 replaces this implementation with an adapter to EnergyPlus callbacks.
    It exists so API consumers can be developed and tested independently.
    """

    _SOURCE = "development_stub"

    def __init__(self) -> None:
        self._lock = RLock()
        self._status = SimulationStatus.STOPPED
        self._started_at: datetime | None = None
        self._actions: deque[ControlAction] = deque(maxlen=200)
        self._states: deque[BuildingState] = deque(maxlen=1_000)
        self._state = self._new_state()
        self._states.append(self._state)

    def _new_state(self) -> BuildingState:
        return BuildingState(
            timestamp=datetime.now(UTC),
            indoor_temperature_c=23.5,
            outdoor_temperature_c=31.2,
            relative_humidity_pct=52.0,
            occupancy=42,
            pmv=0.18,
            cooling_load_kw=18.4,
            heating_load_kw=0.0,
            electricity_kw=24.8,
            carbon_intensity_gco2_kwh=611.0,
            hvac_mode=HVACMode.AUTO,
            temperature_setpoint_c=24.0,
            fan_speed_pct=65.0,
            source=self._SOURCE,
        )

    def start(self) -> StatusResponse:
        with self._lock:
            self._status = SimulationStatus.RUNNING
            self._started_at = datetime.now(UTC)
            return self.status()

    def stop(self) -> StatusResponse:
        with self._lock:
            self._status = SimulationStatus.STOPPED
            return self.status()

    def status(self) -> StatusResponse:
        with self._lock:
            return StatusResponse(
                status=self._status,
                simulation_source=self._SOURCE,
                started_at=self._started_at,
                message=(
                    "Development gateway is running; connect EnergyPlus in Step 4."
                    if self._status == SimulationStatus.RUNNING
                    else "Simulation is stopped."
                ),
            )

    def current_state(self) -> BuildingState:
        with self._lock:
            return self._state

    def apply_control(self, request: ControlRequest) -> ControlAction:
        with self._lock:
            if self._status != SimulationStatus.RUNNING:
                raise RuntimeError("Start the simulation before applying a control action.")

            changes = self._state.model_dump()
            changes["timestamp"] = datetime.now(UTC)
            if request.temperature_setpoint_c is not None:
                changes["temperature_setpoint_c"] = request.temperature_setpoint_c
            if request.fan_speed_pct is not None:
                changes["fan_speed_pct"] = request.fan_speed_pct
            if request.hvac_mode is not None:
                changes["hvac_mode"] = request.hvac_mode
            self._state = BuildingState(**changes)
            self._states.append(self._state)

            action = ControlAction(
                **request.model_dump(),
                action_id=str(uuid4()),
                issued_at=datetime.now(UTC),
                status="accepted",
            )
            self._actions.append(action)
            return action

    def history(self, limit: int) -> list[BuildingState]:
        with self._lock:
            return list(self._states)[-limit:]

    def dashboard_data(self) -> DashboardData:
        with self._lock:
            # These zero-savings figures intentionally avoid inventing results.
            comparison = EnergyComparison(
                baseline_kwh=0.0,
                controlled_kwh=0.0,
                savings_pct=0.0,
                comfort_score_pct=0.0,
            )
            return DashboardData(
                current_state=self._state,
                energy_comparison=comparison,
                recent_actions=list(self._actions)[-10:],
                recent_states=list(self._states)[-100:],
            )
