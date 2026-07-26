# Usage

## Start the services

```bash
uvicorn app.main:app --reload
streamlit run dashboard/app.py
```

Open `http://localhost:8501` for the dashboard and `http://localhost:8000/docs` for interactive API documentation.

## Closed-loop demo

1. Select **Start** in Streamlit or send `POST /start`.
2. Confirm `/current-state` returns telemetry.
3. Run `BuildingAgent.run_once()` from the application service, or connect an MCP-capable local model to `python -m app.mcp_server`.
4. Observe the rationale, accepted action, setpoint, PMV, and demand charts.
5. Stop the simulation after the selected interval.

## Manual control example

```bash
curl -X POST http://localhost:8000/start
curl -X POST http://localhost:8000/control \
  -H 'Content-Type: application/json' \
  -d '{"temperature_setpoint_c":24.5,"reason":"Operator test","issued_by":"demo"}'
```

## MCP server

From the repository root, after activating the virtual environment:

```bash
python -m app.mcp_server
```

It offers telemetry reads plus `change_setpoint`, `change_fan_speed`, `change_schedule`, and `change_hvac_mode`. A simulation must be running before it will accept control commands.

## Baseline comparison protocol

Use identical IDF, EPW, simulation period, occupancy schedules, and reporting intervals in both cases:

1. Run normal HVAC schedules with no AI controls.
2. Run with the agent enabled.
3. Export facility electricity, zone temperature, PMV, and occupancy time series.
4. Calculate total kWh reduction and occupied PMV-comfort compliance.
5. Present energy and comfort together; savings that harm comfort are not a success.
