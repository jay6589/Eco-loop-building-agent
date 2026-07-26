"""Unit tests for MCP service behavior without launching a stdio process."""

import json

from app.mcp_server import BuildingMCPService
from app.simulation_gateway import DevelopmentSimulationGateway
from models.schemas import ControlRequest


def test_mcp_service_reads_telemetry(tmp_path) -> None:
    service = BuildingMCPService(DevelopmentSimulationGateway(), tmp_path / "mcp.jsonl")

    assert service.read_temperature()["indoor_temperature_c"] == 23.5
    assert "electricity_kw" in service.read_energy()
    assert "pmv" in service.read_pmv()


def test_mcp_control_writes_an_audit_record(tmp_path) -> None:
    gateway = DevelopmentSimulationGateway()
    gateway.start()
    audit_log = tmp_path / "mcp.jsonl"
    service = BuildingMCPService(gateway, audit_log)

    response = service.apply_control(
        ControlRequest(temperature_setpoint_c=24.5, reason="MCP audit test.")
    )

    assert response["status"] == "accepted"
    record = json.loads(audit_log.read_text(encoding="utf-8").strip())
    assert record["event_type"] == "control_action"
