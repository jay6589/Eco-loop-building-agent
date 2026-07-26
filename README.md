# Eco-Loop Building Agent

Eco-Loop is a local-AI, closed-loop building-operations proof of concept for the Honeywell AI Building Agent Hackathon. It observes building telemetry, asks a local Ollama-hosted model for a structured HVAC recommendation, validates comfort limits, applies an auditable control action, and presents results through FastAPI and Streamlit.

> Current mode: the API starts with a deterministic `EnergyPlusSimulationGateway` so the UI and agent can be demonstrated without a building model. The EnergyPlus callback runner is included, but a real run requires a valid IDF, EPW, output variables, and EMS actuators.

## Highlights

- FastAPI lifecycle, telemetry, control, history, and dashboard endpoints.
- EnergyPlus IDF validation plus callback-driven telemetry and EMS actuator runner.
- LangGraph cycle: Observe → Analyse → Reason → Generate Action → Validate → Execute → Observe Again.
- Local Qwen, Llama, or Mistral model through Ollama; no paid API.
- MCP server with restricted telemetry/control tools and JSONL audit logging.
- Streamlit live dashboard, controls, charts, action rationale, and energy-comparison panel.
- Docker Compose stack for API, dashboard, Ollama, and model download.

## Architecture

```mermaid
flowchart LR
    EP["EnergyPlus IDF + EPW"] --> R["EnergyPlusRunner"]
    R --> G["Simulation Gateway"]
    G --> API["FastAPI"]
    API --> UI["Streamlit"]
    G --> A["LangGraph agent"]
    A --> LLM["Ollama local LLM"]
    LLM --> A
    A -->|"validated action"| G
    G --> MCP["MCP building tools"]
```

See [architecture details](docs/architecture.md).

## Quick start

Place `building.idf` and `weather.epw` in `models/` for an EnergyPlus run, then:

```bash
docker compose up --build
```

Open the dashboard at `http://localhost:8501` and API documentation at `http://localhost:8000/docs`.

The Compose API image uses Linux/amd64 because it includes the pinned EnergyPlus Linux amd64 artifact. Docker Desktop can emulate this on Apple Silicon, though native Linux amd64 is faster. The artifact is from the official [EnergyPlus 26.1.0 release](https://github.com/NatLabRockies/EnergyPlus/releases/tag/v26.1.0).

## Local setup

Use Python 3.11–3.13 (3.12 recommended):

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ollama pull qwen2.5:7b-instruct
uvicorn app.main:app --reload
```

In another terminal:

```bash
source .venv/bin/activate
streamlit run dashboard/app.py
```

See [installation](docs/installation.md) and [usage](docs/usage.md).

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Service health |
| `POST` | `/start`, `/stop` | Simulation lifecycle |
| `GET` | `/status`, `/current-state` | Runtime and telemetry |
| `POST` | `/control` | Validated manual or agent action |
| `GET` | `/history`, `/dashboard-data` | Dashboard data |

## Safety

- LLMs emit structured recommendations, never executable code.
- Occupied-zone setpoints outside 21–26°C are rejected.
- Controls require a rationale and issuer, and are rejected while stopped.
- MCP exposes fixed typed tools and does not allow arbitrary file writes.

## Tests

```bash
pytest -q
```

The suite covers API contracts, gateway behavior, comfort validation, MCP audit logging, and EnergyPlus input validation. It does not need an installed EnergyPlus binary.

## Submission evidence

Follow the [screenshot checklist](docs/screenshots/README.md). Demonstrate measured baseline versus controlled kWh and comfort, not development-stub values.

## Layout

```text
app/          FastAPI application, gateway, MCP server
agent/        LangGraph workflow, prompts, decision engines, tools
energyplus/   IDF validation, pyenergyplus runner, telemetry/actuators
dashboard/    Streamlit UI and HTTP client
models/       User-provided IDF/EPW files (not versioned)
config/       Typed environment configuration
tests/        Unit and API-contract tests
data/          Runtime data and exports
logs/          Audit and application logs
docker/        Dockerfile and Compose environment template
docs/          Architecture, setup, usage, screenshots, roadmap
```

## Roadmap

See [future improvements](docs/future-improvements.md) for persistent storage/reports, production gateway selection, security, and calibrated evaluation.
