"""Unit tests for the backend's simulation gateway contract."""

import pytest

from app.simulation_gateway import DevelopmentSimulationGateway
from models.schemas import ControlRequest, HVACMode, SimulationStatus


def test_gateway_starts_and_stops() -> None:
    gateway = DevelopmentSimulationGateway()

    assert gateway.status().status == SimulationStatus.STOPPED
    assert gateway.start().status == SimulationStatus.RUNNING
    assert gateway.stop().status == SimulationStatus.STOPPED


def test_gateway_rejects_controls_while_stopped() -> None:
    gateway = DevelopmentSimulationGateway()

    with pytest.raises(RuntimeError, match="Start the simulation"):
        gateway.apply_control(ControlRequest(temperature_setpoint_c=24, reason="Test control"))


def test_gateway_persists_an_accepted_control_in_history() -> None:
    gateway = DevelopmentSimulationGateway()
    gateway.start()

    action = gateway.apply_control(
        ControlRequest(
            temperature_setpoint_c=23.5,
            fan_speed_pct=55,
            hvac_mode=HVACMode.COOLING,
            reason="Reduce a warm occupied-zone PMV.",
            issued_by="test-suite",
        )
    )

    assert action.status == "accepted"
    assert gateway.current_state().temperature_setpoint_c == 23.5
    assert gateway.current_state().fan_speed_pct == 55
    assert gateway.history(limit=10)[-1].hvac_mode == HVACMode.COOLING
