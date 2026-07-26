"""API contract tests for the FastAPI control surface."""

from fastapi.testclient import TestClient

from app.main import app


def test_health_and_lifecycle_endpoints() -> None:
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"
        assert client.get("/status").json()["status"] == "stopped"
        assert client.post("/start").json()["status"] == "running"
        assert client.post("/stop").json()["status"] == "stopped"


def test_control_requires_a_running_simulation() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/control",
            json={"temperature_setpoint_c": 24, "reason": "Test endpoint validation"},
        )

    assert response.status_code == 409


def test_control_and_dashboard_contract() -> None:
    with TestClient(app) as client:
        client.post("/start")
        control = client.post(
            "/control",
            json={
                "temperature_setpoint_c": 23.5,
                "reason": "Test dashboard action.",
                "issued_by": "test-suite",
            },
        )
        dashboard = client.get("/dashboard-data")

    assert control.status_code == 200
    assert dashboard.status_code == 200
    assert dashboard.json()["current_state"]["temperature_setpoint_c"] == 23.5
    assert len(dashboard.json()["recent_actions"]) == 1
