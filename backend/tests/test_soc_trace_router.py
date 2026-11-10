"""DEV-only Trace controls use authenticated, durable application commands."""

from __future__ import annotations

from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from app.gateway.routers.soc_trace import router
from soc_agent.integrations.trace_agent.config import TraceDispatchSettings


class Application:
    def __init__(self):
        self.settings = TraceDispatchSettings(enabled=True)
        self.calls = []
        self.service = SimpleNamespace(operate=self.operate)
        self.dispatcher = SimpleNamespace(start=self.start)

    async def start(self):
        self.calls.append(("start",))

    def register_run(self, run_id, *, manual):
        self.calls.append(("register", run_id, manual))
        return SimpleNamespace(investigation_id="trace-1")

    def snapshot(self, run_id):
        self.calls.append(("snapshot", run_id))
        return {
            "enabled": True,
            "automatic_enabled": False,
            "mode": "mock",
            "sampling_probability": 0.3,
            "daily_limit": 100,
            "daily_used": 1,
            "max_in_flight": 2,
            "can_manual": True,
            "investigation": {"investigation_id": "trace-1", "status": "queued", "can_cancel": True, "can_resume": False},
        }

    def operate(self, investigation_id, operation, *, expected_version, request_id):
        self.calls.append((operation, investigation_id, expected_version, request_id))
        return {"investigation_id": investigation_id, "status": "queued", "can_cancel": True, "can_resume": False}


def app(*, authorized=True, application=None):
    result = FastAPI()

    @result.middleware("http")
    async def user(request, call_next):
        if authorized:
            request.state.user = SimpleNamespace(id="synthetic-operator", system_role="admin")
            request.state.auth_source = "session"
        return await call_next(request)

    if application is not None:
        result.state.soc_trace_application = application
    result.include_router(router)
    return result


@pytest.mark.asyncio
async def test_non_dev_returns_404_even_if_application_is_injected(monkeypatch):
    monkeypatch.setenv("SOC_AUTOMATION_ENVIRONMENT", "prd")
    application = Application()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app(application=application)), base_url="http://test") as client:
        response = await client.get("/api/soc/trace/runs/RUN-1")
    assert response.status_code == 404 and application.calls == []


@pytest.mark.asyncio
async def test_disabled_dev_read_returns_disabled_without_repository_or_model(monkeypatch):
    monkeypatch.setenv("SOC_AUTOMATION_ENVIRONMENT", "dev")
    monkeypatch.delenv("SOC_TRACE_DISPATCH_ENABLED", raising=False)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app()), base_url="http://test") as client:
        response = await client.get("/api/soc/trace/runs/RUN-1")
    assert response.status_code == 200
    assert response.json()["enabled"] is False and response.json()["can_manual"] is False


@pytest.mark.asyncio
async def test_missing_auth_cannot_be_replaced_by_actor_headers(monkeypatch):
    monkeypatch.setenv("SOC_AUTOMATION_ENVIRONMENT", "dev")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app(authorized=False)), base_url="http://test") as client:
        response = await client.get("/api/soc/trace/runs/RUN-1", headers={"X-Soc-Actor-Id": "admin"})
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_manual_register_requires_idempotency_and_never_accepts_engine_scenario(monkeypatch):
    monkeypatch.setenv("SOC_AUTOMATION_ENVIRONMENT", "dev")
    application = Application()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app(application=application)), base_url="http://test") as client:
        assert (await client.post("/api/soc/trace/runs/RUN-1/investigations", json={"manual": True})).status_code == 400
        assert (await client.post("/api/soc/trace/runs/RUN-1/investigations", json={"manual": True, "scenario": "success"}, headers={"Idempotency-Key": "manual-1"})).status_code == 422
        response = await client.post("/api/soc/trace/runs/RUN-1/investigations", json={"manual": True}, headers={"Idempotency-Key": "manual-1"})
    assert response.status_code == 202
    assert response.json()["investigation"]["investigation_id"] == "trace-1"
    assert ("register", "RUN-1", True) in application.calls


@pytest.mark.asyncio
async def test_operate_passes_optimistic_version_and_stable_request_id(monkeypatch):
    monkeypatch.setenv("SOC_AUTOMATION_ENVIRONMENT", "dev")
    application = Application()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app(application=application)), base_url="http://test") as client:
        for operation in ("cancel", "resume"):
            response = await client.post(f"/api/soc/trace/investigations/trace-1/{operation}", json={"expected_version": 4}, headers={"Idempotency-Key": "stable-" + operation})
            assert response.status_code == 202
            assert (operation, "trace-1", 4, "stable-" + operation) in application.calls


@pytest.mark.asyncio
async def test_invalid_optional_trace_configuration_does_not_abort_gateway_lifespan(monkeypatch):
    from app.gateway.routers.soc_trace import trace_lifespan

    monkeypatch.setenv("SOC_TRACE_DISPATCH_ENABLED", "invalid")
    async with trace_lifespan(FastAPI()):
        pass
