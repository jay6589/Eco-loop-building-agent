# Architecture

## Components

| Component | Responsibility | Main files |
| --- | --- | --- |
| API | Validates requests and exposes operational state | `app/main.py`, `models/schemas.py` |
| Gateway | Supplies a simulation-independent control contract | `app/simulation_gateway.py` |
| EnergyPlus | IDF/EPW validation, callbacks, variable reads, actuator writes | `energyplus/` |
| Agent | Local-LLM decisions and deterministic comfort enforcement | `agent/` |
| MCP | Restricted telemetry/control tools | `app/mcp_server.py` |
| Dashboard | HTTP-only live operations interface | `dashboard/` |

## Control sequence

```mermaid
sequenceDiagram
    participant E as EnergyPlus
    participant G as Gateway
    participant A as LangGraph Agent
    participant L as Local LLM
    participant D as Dashboard
    E->>G: Zone-timestep telemetry
    G->>A: Current state
    A->>A: Analyse comfort, load, carbon
    A->>L: Structured decision prompt
    L-->>A: Proposed action + rationale
    A->>A: Validate constraints
    A->>G: Approved action
    G->>E: EMS actuator at HVAC callback
    G-->>D: Telemetry and action history
```

`EnergyPlusRunner` waits for EnergyPlus API data readiness, reads variables during the zone callback, converts W to kW, and writes queued actuator commands from the HVAC callback. Variable and actuator names must match the actual IDF.

The development gateway is intentionally deterministic and not performance evidence. Production deployment should configure a gateway backed by `EnergyPlusRunner` and retain raw baseline/control telemetry for comparison.
