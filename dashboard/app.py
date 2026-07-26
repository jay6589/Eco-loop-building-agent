from __future__ import annotations

from datetime import timedelta
from html import escape
from pathlib import Path
from typing import Any
import sys

import pandas as pd
import plotly.express as px
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from dashboard.api_client import APIClientError, EcoLoopAPIClient


st.set_page_config(page_title="Eco-Loop Building Agent", page_icon="🌿", layout="wide")
st.markdown(
    """<style>
    .block-container { padding-top: 1.5rem; max-width: 1500px; }
    [data-testid="stMetricValue"] { font-size: 1.55rem; }
    .reasoning { background: #eff8f2; border-left: 4px solid #22a06b; border-radius: 5px;
                 padding: 0.8rem 1rem; color: #173f2c; }
    </style>""",
    unsafe_allow_html=True,
)


def _metric(column: Any, label: str, value: str, help_text: str | None = None) -> None:
    column.metric(label, value, help=help_text)


def _history_frame(states: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(states)
    if frame.empty:
        return frame
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    return frame.sort_values("timestamp")


def _render_charts(states: list[dict[str, Any]]) -> None:
    frame = _history_frame(states)
    if frame.empty:
        st.info("Waiting for EnergyPlus telemetry.")
        return

    left, right = st.columns(2)
    with left:
        temperature = px.line(
            frame,
            x="timestamp",
            y=["indoor_temperature_c", "outdoor_temperature_c", "temperature_setpoint_c"],
            labels={"value": "Temperature (°C)", "variable": "Series", "timestamp": "Time"},
            title="Temperature and Setpoint",
            color_discrete_sequence=["#22a06b", "#ef8354", "#5865f2"],
        )
        st.plotly_chart(temperature, use_container_width=True)
    with right:
        energy = px.area(
            frame,
            x="timestamp",
            y=["electricity_kw", "cooling_load_kw", "heating_load_kw"],
            labels={"value": "Power (kW)", "variable": "Series", "timestamp": "Time"},
            title="Building Energy Demand",
            color_discrete_sequence=["#5865f2", "#35b6c6", "#f4b942"],
        )
        st.plotly_chart(energy, use_container_width=True)

    comfort = px.line(
        frame,
        x="timestamp",
        y="pmv",
        title="Thermal Comfort (PMV)",
        labels={"pmv": "PMV", "timestamp": "Time"},
        color_discrete_sequence=["#7d4cdb"],
    )
    comfort.add_hrect(y0=-0.5, y1=0.5, fillcolor="#b8e6c5", opacity=0.28, line_width=0)
    st.plotly_chart(comfort, use_container_width=True)


def _render_live_data(client: EcoLoopAPIClient) -> None:
    try:
        payload = client.dashboard_data()
    except APIClientError as error:
        st.error(str(error))
        return

    state = payload["current_state"]
    comparison = payload["energy_comparison"]
    actions = payload.get("recent_actions", [])

    top = st.columns(5)
    _metric(top[0], "Indoor temperature", f"{state['indoor_temperature_c']:.1f} °C")
    _metric(top[1], "Humidity", f"{state['relative_humidity_pct']:.0f} %")
    _metric(top[2], "Occupancy", str(state["occupancy"]))
    _metric(top[3], "HVAC mode", state["hvac_mode"].replace("_", " ").title())
    _metric(top[4], "PMV", f"{state['pmv']:+.2f}", "Target comfort band: -0.5 to +0.5")

    middle = st.columns(5)
    _metric(middle[0], "Cooling power", f"{state['cooling_load_kw']:.1f} kW")
    _metric(middle[1], "Heating power", f"{state['heating_load_kw']:.1f} kW")
    _metric(middle[2], "Electricity", f"{state['electricity_kw']:.1f} kW")
    _metric(middle[3], "Carbon intensity", f"{state['carbon_intensity_gco2_kwh']:.0f} gCO₂/kWh")
    _metric(middle[4], "Energy savings", f"{comparison['savings_pct']:.1f} %")

    last_action = actions[-1] if actions else None
    reasoning = (
        last_action["reason"]
        if last_action
        else "No control decision has been recorded. Start the simulation and run an agent cycle."
    )
    st.markdown("#### AI reasoning and current action")
    st.markdown(f'<div class="reasoning">{escape(reasoning)}</div>', unsafe_allow_html=True)
    if last_action:
        st.caption(
            f"Current action: {last_action['status']} · issued by "
            f"{last_action['issued_by']} at {last_action['issued_at']}"
        )

    _render_charts(payload.get("recent_states", []))

    st.markdown("#### Recent control actions")
    if actions:
        action_frame = pd.DataFrame(actions).drop(columns=["action_id"], errors="ignore")
        st.dataframe(action_frame, use_container_width=True, hide_index=True)
    else:
        st.caption("No control action yet.")


st.title("🌿 Eco-Loop Building Agent")
st.caption("Closed-loop EnergyPlus control · comfort-first optimisation · local AI")

with st.sidebar:
    st.header("Connection")
    backend_url = st.text_input("FastAPI URL", value="http://localhost:8000")
    refresh_seconds = st.slider("Refresh interval (seconds)", min_value=2, max_value=30, value=5)
    client = EcoLoopAPIClient(backend_url)

    st.divider()
    st.header("Simulation")
    start_col, stop_col = st.columns(2)
    if start_col.button("Start", use_container_width=True, type="primary"):
        try:
            st.success(client.start()["message"])
        except APIClientError as error:
            st.error(str(error))
    if stop_col.button("Stop", use_container_width=True):
        try:
            st.warning(client.stop()["message"])
        except APIClientError as error:
            st.error(str(error))

    if st.button("Run AI control cycle", use_container_width=True):
        try:
            cycle = client.run_agent_cycle()
            validation = cycle.get("validation") or {}
            if cycle.get("action"):
                st.success("AI loop completed and a control action was accepted.")
            else:
                st.info(f"AI loop completed: {validation.get('reason', 'no action required')}")
        except APIClientError as error:
            st.error(str(error))

    try:
        backend_status = client.status()
        st.caption(f"Status: **{backend_status['status']}**")
        st.caption(f"Source: `{backend_status['simulation_source']}`")
    except APIClientError:
        st.caption("Status: backend unavailable")

    st.divider()
    st.header("Manual override")
    with st.form("manual-control", clear_on_submit=True):
        action_type = st.selectbox("Action", ["Set temperature", "Set fan speed", "Set HVAC mode"])
        value: float | None = None
        mode: str | None = None
        if action_type == "Set temperature":
            value = st.number_input("Setpoint (°C)", min_value=16.0, max_value=30.0, value=24.0, step=0.5)
        elif action_type == "Set fan speed":
            value = st.number_input("Fan speed (%)", min_value=0.0, max_value=100.0, value=65.0, step=1.0)
        else:
            mode = st.selectbox("HVAC mode", ["auto", "cooling", "heating", "ventilation", "energy_saving", "off"])
        reason = st.text_input("Reason", value="Operator override")
        submitted = st.form_submit_button("Send control")
    if submitted:
        request: dict[str, Any] = {"reason": reason, "issued_by": "dashboard-operator"}
        if action_type == "Set temperature":
            request["temperature_setpoint_c"] = value
        elif action_type == "Set fan speed":
            request["fan_speed_pct"] = value
        else:
            request["hvac_mode"] = mode
        try:
            st.success(f"Control {client.control(request)['status']}.")
        except APIClientError as error:
            st.error(str(error))


@st.fragment(run_every=timedelta(seconds=refresh_seconds))
def live_dashboard() -> None:
    _render_live_data(EcoLoopAPIClient(backend_url))


live_dashboard()
