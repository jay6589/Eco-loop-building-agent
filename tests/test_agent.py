"""Tests for LangGraph control decisions and deterministic comfort guardrails."""

from agent.graph import BuildingAgent
from agent.schemas import AgentDecision
from app.simulation_gateway import DevelopmentSimulationGateway


class StaticDecisionEngine:
    """Predictable local-model substitute for agent unit tests."""

    def __init__(self, decision: AgentDecision) -> None:
        self._decision = decision

    def decide(self, *_: object) -> AgentDecision:
        return self._decision


def test_agent_executes_a_valid_occupied_zone_setpoint() -> None:
    gateway = DevelopmentSimulationGateway()
    gateway.start()
    agent = BuildingAgent(
        gateway,
        engine=StaticDecisionEngine(
            AgentDecision(
                action="adjust_setpoint",
                temperature_setpoint_c=24.5,
                rationale="Small comfort-preserving setpoint adjustment.",
            )
        ),
    )

    result = agent.run_once()

    assert result["validation"].approved is True
    assert result["action"] is not None
    assert gateway.current_state().temperature_setpoint_c == 24.5


def test_agent_rejects_an_unsafe_occupied_zone_setpoint() -> None:
    gateway = DevelopmentSimulationGateway()
    gateway.start()
    agent = BuildingAgent(
        gateway,
        engine=StaticDecisionEngine(
            AgentDecision(
                action="adjust_setpoint",
                temperature_setpoint_c=20,
                rationale="Intentionally invalid occupied-zone request.",
            )
        ),
    )

    result = agent.run_once()

    assert result["validation"].approved is False
    assert result["action"] is None
    assert gateway.current_state().temperature_setpoint_c == 24.0
