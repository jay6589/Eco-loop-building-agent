from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from agent.decision_engine import DecisionEngine, OllamaDecisionEngine, RuleBasedFallbackEngine
from agent.schemas import AgentDecision, AgentState, BuildingAnalysis, ValidationResult
from agent.tools import BuildingTools
from config.settings import Settings, get_settings
from models.schemas import ControlRequest


def _analyse_state(state: AgentState) -> dict[str, BuildingAnalysis]:
    current = state["current_state"]
    analysis = BuildingAnalysis(
        occupied=current.occupancy > 0,
        comfort_within_band=-0.5 <= current.pmv <= 0.5,
        pmv_deviation=abs(current.pmv),
        high_carbon_period=current.carbon_intensity_gco2_kwh >= 500,
        cooling_dominant=current.cooling_load_kw > current.heating_load_kw,
        summary=(
            f"{'Occupied' if current.occupancy else 'Unoccupied'}; PMV {current.pmv:.2f}; "
            f"electricity {current.electricity_kw:.1f} kW; carbon "
            f"{current.carbon_intensity_gco2_kwh:.0f} gCO2/kWh."
        ),
    )
    return {"analysis": analysis}


def _validate_decision(state: AgentState) -> dict[str, ValidationResult]:
    current, decision = state["current_state"], state["decision"]
    if decision.action == "hold":
        return {"validation": ValidationResult(approved=False, reason="No control change requested.")}

    proposed_setpoint = decision.temperature_setpoint_c
    if current.occupancy > 0 and proposed_setpoint is not None and not 21 <= proposed_setpoint <= 26:
        return {
            "validation": ValidationResult(
                approved=False,
                reason="Rejected: occupied-zone setpoint must remain between 21°C and 26°C.",
            )
        }

    return {
        "validation": ValidationResult(
            approved=True,
            reason="Approved by deterministic comfort and actuator constraints.",
            request=ControlRequest(
                temperature_setpoint_c=proposed_setpoint,
                fan_speed_pct=decision.fan_speed_pct,
                hvac_mode=decision.hvac_mode,
                reason=decision.rationale,
                issued_by="eco-loop-agent",
            ),
        )
    }


def build_agent_graph(tools: BuildingTools, engine: DecisionEngine) -> Any:
    """Build Observe → Analyse → Reason → Generate → Validate → Execute → Observe."""

    def observe(_: AgentState) -> dict[str, object]:
        return {"current_state": tools.read_current_state()}

    def reason(state: AgentState) -> dict[str, AgentDecision]:
        return {"decision": engine.decide(state["current_state"], state["analysis"])}

    def generate_action(state: AgentState) -> dict[str, AgentDecision]:
        # The structured decision is intentionally separated from safety validation.
        return {"decision": state["decision"]}

    def validate(state: AgentState) -> dict[str, ValidationResult]:
        return _validate_decision(state)

    def execute(state: AgentState) -> dict[str, object]:
        validation = state["validation"]
        if not validation.approved or validation.request is None:
            return {"action": None}
        return {"action": tools.execute_control(validation.request)}

    def observe_again(_: AgentState) -> dict[str, object]:
        return {"current_state": tools.read_current_state()}

    graph = StateGraph(AgentState)
    graph.add_node("observe", observe)
    graph.add_node("analyse", _analyse_state)
    graph.add_node("reason", reason)
    graph.add_node("generate_action", generate_action)
    graph.add_node("validate", validate)
    graph.add_node("execute", execute)
    graph.add_node("observe_again", observe_again)
    graph.add_edge(START, "observe")
    graph.add_edge("observe", "analyse")
    graph.add_edge("analyse", "reason")
    graph.add_edge("reason", "generate_action")
    graph.add_edge("generate_action", "validate")
    graph.add_edge("validate", "execute")
    graph.add_edge("execute", "observe_again")
    graph.add_edge("observe_again", END)
    return graph.compile()


class BuildingAgent:
    """Application service that runs one safe optimisation cycle at a time."""

    def __init__(
        self,
        gateway: object,
        settings: Settings | None = None,
        engine: DecisionEngine | None = None,
    ) -> None:
        runtime_settings = settings or get_settings()
        self._tools = BuildingTools(gateway)
        self._fallback = RuleBasedFallbackEngine()
        self._engine = engine or OllamaDecisionEngine(
            model=runtime_settings.ollama_model,
            base_url=runtime_settings.ollama_base_url,
        )
        self._allow_fallback = runtime_settings.allow_rule_based_fallback
        self._graph = build_agent_graph(self._tools, self._engine)

    def run_once(self) -> dict[str, object]:
        """Execute a full observation-to-verification closed-loop cycle."""

        try:
            return dict(self._graph.invoke({}))
        except Exception as error:
            if not self._allow_fallback:
                raise
            fallback_graph = build_agent_graph(self._tools, self._fallback)
            result = dict(fallback_graph.invoke({}))
            result["error"] = f"Local LLM unavailable; conservative fallback used: {error}"
            return result
