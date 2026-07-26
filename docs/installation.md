# Installation

## Prerequisites

- Python 3.11–3.13 (3.12 recommended)
- Ollama for local inference
- EnergyPlus for a real building-model run
- Docker Desktop and Docker Compose for containers

## Local setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
ollama pull qwen2.5:7b-instruct
```

Set configuration with the `ECO_LOOP_` prefix:

```bash
export ECO_LOOP_OLLAMA_MODEL=qwen2.5:7b-instruct
export ECO_LOOP_OLLAMA_BASE_URL=http://localhost:11434
export ECO_LOOP_ENERGYPLUS_HOME=/path/to/EnergyPlus
export ECO_LOOP_ENERGYPLUS_IDF_PATH=/absolute/path/to/building.idf
export ECO_LOOP_ENERGYPLUS_WEATHER_PATH=/absolute/path/to/weather.epw
export ECO_LOOP_ENERGYPLUS_ZONE_NAME="THERMAL ZONE 1"
```

## EnergyPlus preparation

1. Install EnergyPlus for the host platform.
2. Supply an IDF and EPW, either in `models/` or via environment variables.
3. Ensure the IDF requests the variables in `EnergyPlusRunner._VARIABLES`.
4. Add matching EMS actuators for every control action to be used.
5. Complete a normal EnergyPlus baseline run before enabling AI actuation.

## Docker

```bash
cp docker/.env.example .env
docker compose up --build
```

The initial build downloads EnergyPlus and the first run pulls the local Ollama model, so it can take several minutes.
