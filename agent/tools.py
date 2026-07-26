from models.schemas import BuildingState, ControlAction, ControlRequest


class BuildingTools:
    """Expose the smallest possible building-control surface to the agent.

    This class deliberately depends on the gateway protocol rather than an
    EnergyPlus implementation. Step 6 exposes these same operations via MCP.
    """

    def __init__(self, gateway: object) -> None:
        self._gateway = gateway

    def read_current_state(self) -> BuildingState:
        return self._gateway.current_state()

    def read_temperature(self) -> float:
        return self.read_current_state().indoor_temperature_c

    def read_energy(self) -> float:
        return self.read_current_state().electricity_kw

    def read_humidity(self) -> float:
        return self.read_current_state().relative_humidity_pct

    def read_pmv(self) -> float:
        return self.read_current_state().pmv

    def read_weather(self) -> float:
        return self.read_current_state().outdoor_temperature_c

    def execute_control(self, request: ControlRequest) -> ControlAction:
        return self._gateway.apply_control(request)
