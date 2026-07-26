"""Model Context Protocol server for Eco-Loop building operations.

Run with: ``python -m app.mcp_server``
The default stdio transport is designed for local LLM hosts such as Claude
Desktop, Cursor, or an MCP-capable LangChain/LangGraph client.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.simulation_gateway import DevelopmentSimulationGateway, SimulationGateway
from models.schemas import ControlRequest, HVACMode


class BuildingMCPService:
    """Application service shared by MCP tool handlers.

    It is transport-agnostic: when the EnergyPlus gateway replaces the
    development gateway, each MCP tool automatically controls that gateway.
    """

    def __init__(self, gateway: SimulationGateway, audit_log_path: Path) -> None:
        self._gateway = gateway
        self._audit_log_path = audit_log_path

    def current_state(self) -> dict[str, Any]:
        return self._gateway.current_state().model_dump(mode="json")

    def read_temperature(self) -> dict[str, float]:
        state = self._gateway.current_state()
        return {"indoor_temperature_c": state.indoor_temperature_c}

    def read_energy(self) -> dict[str, float]:
        state = self._gateway.current_state()
        return {
            "electricity_kw": state.electricity_kw,
            "cooling_load_kw": state.cooling_load_kw,
            "heating_load_kw": state.heating_load_kw,
        }

    def read_humidity(self) -> dict[str, float]:
        return {"relative_humidity_pct": self._gateway.current_state().relative_humidity_pct}

    def read_pmv(self) -> dict[str, float]:
        return {"pmv": self._gateway.current_state().pmv}

    def read_weather(self) -> dict[str, float]:
        state = self._gateway.current_state()
        return {
            "outdoor_temperature_c": state.outdoor_temperature_c,
            "carbon_intensity_gco2_kwh": state.carbon_intensity_gco2_kwh,
        }

    def apply_control(self, request: ControlRequest) -> dict[str, Any]:
        action = self._gateway.apply_control(request)
        self.save_log("control_action", action.model_dump(mode="json"))
        return action.model_dump(mode="json")

    def save_log(self, event_type: str, payload: dict[str, Any]) -> dict[str, str]:
        """Append a JSONL audit record without exposing arbitrary filesystem writes."""

        self._audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event_type": event_type,
            "payload": payload,
        }
        with self._audit_log_path.open("a", encoding="utf-8") as audit_file:
            audit_file.write(json.dumps(entry) + "\n")
        return {"status": "logged", "event_type": event_type}


def create_mcp_server(
    gateway: SimulationGateway | None = None,
    audit_log_path: Path = Path("logs/mcp_audit.jsonl"),
) -> Any:
    """Create a configured FastMCP server with explicit building tools."""

    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as error:
        raise RuntimeError("The MCP SDK is not installed. Install requirements.txt first.") from error

    service = BuildingMCPService(gateway or DevelopmentSimulationGateway(), audit_log_path)
    server = FastMCP("Eco-Loop Building Tools")

    @server.tool()
    def get_current_state() -> dict[str, Any]:
        """Get the latest complete building telemetry snapshot."""

        return service.current_state()

    @server.tool()
    def read_temperature() -> dict[str, float]:
        """Read the current indoor air temperature in degrees Celsius."""

        return service.read_temperature()

    @server.tool()
    def read_energy() -> dict[str, float]:
        """Read facility electricity, cooling, and heating power in kW."""

        return service.read_energy()

    @server.tool()
    def read_humidity() -> dict[str, float]:
        """Read the current zone relative humidity percentage."""

        return service.read_humidity()

    @server.tool()
    def read_pmv() -> dict[str, float]:
        """Read the zone Predicted Mean Vote thermal-comfort index."""

        return service.read_pmv()

    @server.tool()
    def read_weather() -> dict[str, float]:
        """Read outdoor temperature and current grid carbon intensity."""

        return service.read_weather()

    @server.tool()
    def change_setpoint(temperature_setpoint_c: float, reason: str) -> dict[str, Any]:
        """Set the cooling temperature setpoint (16°C–30°C); requires a reason."""

        return service.apply_control(
            ControlRequest(
                temperature_setpoint_c=temperature_setpoint_c,
                reason=reason,
                issued_by="mcp-agent",
            )
        )

    @server.tool()
    def change_fan_speed(fan_speed_pct: float, reason: str) -> dict[str, Any]:
        """Set fan speed (0–100%); requires a reason for the audit trail."""

        return service.apply_control(
            ControlRequest(
                fan_speed_pct=fan_speed_pct,
                reason=reason,
                issued_by="mcp-agent",
            )
        )

    @server.tool()
    def change_schedule(schedule_name: str, reason: str) -> dict[str, Any]:
        """Apply a named EnergyPlus operating schedule; requires a reason."""

        return service.apply_control(
            ControlRequest(
                schedule_name=schedule_name,
                reason=reason,
                issued_by="mcp-agent",
            )
        )

    @server.tool()
    def change_hvac_mode(mode: HVACMode, reason: str) -> dict[str, Any]:
        """Set HVAC mode, including energy_saving, cooling, heating, or ventilation."""

        return service.apply_control(
            ControlRequest(hvac_mode=mode, reason=reason, issued_by="mcp-agent")
        )

    @server.tool()
    def save_log(event_type: str, message: str) -> dict[str, str]:
        """Write a short, structured operational note to the local audit log."""

        return service.save_log(event_type, {"message": message})

    return server


def main() -> None:
    """Launch the server using MCP's standard input/output transport."""

    create_mcp_server().run(transport="stdio")


if __name__ == "__main__":
    main()
