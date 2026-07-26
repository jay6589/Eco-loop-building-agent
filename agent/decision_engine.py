from typing import Protocol

from agent.prompts import SYSTEM_PROMPT
from agent.schemas import AgentDecision, BuildingAnalysis
from models.schemas import BuildingState, HVACMode


class DecisionEngine(Protocol):
    """A structured decision provider; implemented by Ollama or a safe fallback."""

    def decide(self, state: BuildingState, analysis: BuildingAnalysis) -> AgentDecision: ...


class OllamaDecisionEngine:
    """Uses a locally hosted, open-source chat model through Ollama."""

    def __init__(self, model: str, base_url: str) -> None:
        self._model = model
        self._base_url = base_url

    def decide(self, state: BuildingState, analysis: BuildingAnalysis) -> AgentDecision:
        try:
            from langchain_ollama import ChatOllama
        except ImportError as error:
            raise RuntimeError("langchain-ollama is not installed.") from error

        model = ChatOllama(model=self._model, base_url=self._base_url, temperature=0)
        structured_model = model.with_structured_output(AgentDecision)
        result = structured_model.invoke(
            [
                ("system", SYSTEM_PROMPT),
                (
                    "human",
                    "Current building state:\n"
                    f"{state.model_dump_json()}\n\n"
                    "Computed analysis:\n"
                    f"{analysis.model_dump_json()}",
                ),
            ]
        )
        if not isinstance(result, AgentDecision):
            raise RuntimeError("The local model did not produce a valid control decision.")
        return result


class RuleBasedFallbackEngine:
    """Conservative, auditable fallback when the configured local model is unavailable."""

    def decide(self, state: BuildingState, analysis: BuildingAnalysis) -> AgentDecision:
        if state.occupancy > 0 and state.pmv > 0.5 and state.indoor_temperature_c > 25:
            return AgentDecision(
                action="adjust_setpoint",
                temperature_setpoint_c=max(21.0, state.temperature_setpoint_c - 0.5),
                rationale="Fallback: occupied zone is warm and above the PMV comfort band.",
            )
        if state.occupancy > 0 and state.pmv < -0.5 and state.indoor_temperature_c < 22:
            return AgentDecision(
                action="adjust_setpoint",
                temperature_setpoint_c=min(26.0, state.temperature_setpoint_c + 0.5),
                rationale="Fallback: occupied zone is cool and below the PMV comfort band.",
            )
        if (
            state.occupancy > 0
            and analysis.comfort_within_band
            and analysis.high_carbon_period
            and state.temperature_setpoint_c < 26
        ):
            return AgentDecision(
                action="adjust_setpoint",
                temperature_setpoint_c=min(26.0, state.temperature_setpoint_c + 0.5),
                rationale=(
                    "Fallback: comfort is within the PMV band; raise the setpoint slightly "
                    "to reduce demand during a high-carbon period."
                ),
            )
        if state.occupancy == 0 and analysis.high_carbon_period:
            return AgentDecision(
                action="change_mode",
                hvac_mode=HVACMode.ENERGY_SAVING,
                rationale="Fallback: unoccupied building can use energy-saving mode during high carbon.",
            )
        return AgentDecision(action="hold", rationale="Fallback: current conditions require no safe change.")
