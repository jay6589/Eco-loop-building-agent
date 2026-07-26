"""FastAPI application for the Eco-Loop Building Agent."""

from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware

from app.simulation_gateway import DevelopmentSimulationGateway, SimulationGateway
from agent.graph import BuildingAgent
from config.settings import get_settings
from models.schemas import (
    BuildingState,
    ControlAction,
    ControlRequest,
    DashboardData,
    SimulationStatus,
    StatusResponse,
)


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Attach process-scoped dependencies and release them at shutdown."""

    application.state.simulation_gateway = DevelopmentSimulationGateway()
    yield


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Closed-loop HVAC optimisation API backed by EnergyPlus.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_gateway(request: Request) -> SimulationGateway:
    """Resolve the active simulation implementation from application state."""

    return request.app.state.simulation_gateway


Gateway = Annotated[SimulationGateway, Depends(get_gateway)]


@app.get("/health", tags=["operations"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "environment": settings.environment}


@app.post("/start", response_model=StatusResponse, tags=["simulation"])
def start_simulation(gateway: Gateway) -> StatusResponse:
    return gateway.start()


@app.post("/stop", response_model=StatusResponse, tags=["simulation"])
def stop_simulation(gateway: Gateway) -> StatusResponse:
    return gateway.stop()


@app.get("/status", response_model=StatusResponse, tags=["simulation"])
def simulation_status(gateway: Gateway) -> StatusResponse:
    return gateway.status()


@app.get("/current-state", response_model=BuildingState, tags=["telemetry"])
def current_state(gateway: Gateway) -> BuildingState:
    return gateway.current_state()


@app.post("/control", response_model=ControlAction, tags=["control"])
def apply_control(request: ControlRequest, gateway: Gateway) -> ControlAction:
    try:
        return gateway.apply_control(request)
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error


@app.get("/history", response_model=list[BuildingState], tags=["telemetry"])
def state_history(
    gateway: Gateway,
    limit: int = Query(default=100, ge=1, le=1_000),
) -> list[BuildingState]:
    return gateway.history(limit)


@app.get("/dashboard-data", response_model=DashboardData, tags=["dashboard"])
def dashboard_data(gateway: Gateway) -> DashboardData:
    return gateway.dashboard_data()


@app.post("/agent/run", tags=["agent"])
def run_agent_cycle(gateway: Gateway) -> dict[str, Any]:
    """Run one full Observe → Analyse → Reason → Validate → Execute cycle."""

    result = BuildingAgent(gateway).run_once()
    decision = result.get("decision")
    validation = result.get("validation")
    action = result.get("action")
    return {
        "decision": decision.model_dump(mode="json") if decision else None,
        "validation": validation.model_dump(mode="json") if validation else None,
        "action": action.model_dump(mode="json") if action else None,
        "error": result.get("error"),
    }
