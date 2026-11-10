"""Trace application composition stays off the initial-analysis critical path."""

from __future__ import annotations

import asyncio
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from soc_agent.application.trace_investigations import TraceApplicationError, TraceInvestigationApplication, TracePostAnalysisObserver, load_trace_dispatch_settings
from soc_agent.contracts import AlertInput, AnalysisResult, AnalysisRun, SocCaseOutcomeView
from soc_agent.integrations.trace_agent.config import TraceDispatchSettings


def context():
    run = AnalysisRun(run_id="RUN-1", alert_id="alert-1", status="success", input_payload={"alertId": "alert-1"}, normalized_alert=AlertInput(alert_id="alert-1", tenant_id="synthetic"))
    run.analysis = AnalysisResult(
        verdict="false_positive",
        confidence=0.8,
        summary="合成历史分析",
        evidence=[{"evidence_ref": "E-000000000001", "source": "event_content", "description": "合成日志"}],
        reasoning=[{"reasoning_id": "R-01", "statement": "合成推断", "basis": ["current_evidence"], "evidence_refs": ["E-000000000001"], "confidence": 0.8}],
        evidence_gaps=[],
        manual_checks=[],
        reason="保留既有分析供审计",
        recommended_action="按当前有效结论处理",
    )
    return SimpleNamespace(run=run, operator_outcome=SocCaseOutcomeView(event_summary="合成", security_verdict="false_positive", closure_status="closed", evidence_gaps=[]))


class Service:
    def __init__(self):
        self.records = {}
        self.registered = []
        self.tick = AsyncMock()

    def get_for_run(self, run_id):
        return self.records.get(run_id)

    def register(self, run, outcome, binding, *, manual=False):
        self.registered.append((run, outcome, binding, manual))
        record = self.records.setdefault(run.run_id, SimpleNamespace(task_id=binding.task_id, investigation_id="trace-1"))
        return record


def application(*, environment="dev", mode="mock"):
    saved = context()
    service = Service()
    repository = SimpleNamespace(trace_investigations=lambda: SimpleNamespace(resolve_business_task=lambda run_id: None))
    review = SimpleNamespace(get_alert_investigation_context=lambda run_id: saved)
    return TraceInvestigationApplication(repository=repository, review_service=review, service=service, settings=TraceDispatchSettings(enabled=True, mode=mode, environment=environment)), service, saved


def test_dev_registers_stable_explicit_business_uuid_and_uses_current_effective_outcome():
    app, service, saved = application()
    app.register_run("RUN-1", manual=True)
    app.register_run("RUN-1", manual=True)
    assert len(service.registered) == 2
    first, second = service.registered
    assert first[2].task_id == second[2].task_id
    assert first[2].task_id != "RUN-1"
    assert first[0] is saved.run and first[1] is saved.operator_outcome
    assert first[3] is True
    service.tick.assert_not_called()


def test_live_missing_business_task_never_uses_internal_run_or_processing_job_id():
    app, service, _ = application(environment="prd", mode="live")
    with pytest.raises(TraceApplicationError, match="missing_business_task"):
        app.register_run("RUN-1", manual=True)
    assert service.registered == []


def test_post_analysis_observer_only_registers_and_does_not_wait_for_trace():
    calls = []
    app = SimpleNamespace(settings=SimpleNamespace(automatic_enabled=True), register_run=lambda run_id, manual: calls.append((run_id, manual)))
    TracePostAnalysisObserver(app).observe(context().run, context=SimpleNamespace())
    assert calls == [("RUN-1", False)]


@pytest.mark.parametrize("status,with_analysis", [("failed", True), ("running", True), ("success", False)])
def test_failed_or_incomplete_initial_run_cannot_register(status, with_analysis):
    app, service, saved = application()
    saved.run.status = status
    if not with_analysis:
        saved.run.analysis = None
    with pytest.raises(TraceApplicationError, match="initial_analysis_not_complete"):
        app.register_run("RUN-1", manual=True)
    assert service.registered == []


def test_environment_loader_is_explicit_and_dispatch_disabled_by_default():
    settings = load_trace_dispatch_settings({})
    assert not settings.enabled and not settings.automatic_enabled
    settings = load_trace_dispatch_settings({"SOC_TRACE_DISPATCH_ENABLED": "true", "SOC_TRACE_AUTOMATIC_ENABLED": "true", "SOC_TRACE_CAPABILITIES_JSON": '["查询进程日志"]'})
    assert settings.capabilities == ["查询进程日志"]
    with pytest.raises(ValueError):
        load_trace_dispatch_settings({"SOC_TRACE_DISPATCH_ENABLED": "yes definitely"})


@pytest.mark.parametrize("mode", ["mock", "live"])
@pytest.mark.parametrize("configuration", [{}, {"SOC_TRACE_AGENT_ENABLED": "true"}, {"SOC_TRACE_AGENT_BASE_URL": "http://trace.example.invalid/v1", "SOC_TRACE_AGENT_API_KEY": "synthetic-key"}])
def test_dispatch_requires_explicit_enabled_http_configuration_in_every_mode(monkeypatch, mode, configuration):
    from soc_agent.application.trace_investigations import _trace_client

    monkeypatch.setitem(sys.modules, "trace_agent.mock", None)
    monkeypatch.setitem(sys.modules, "trace_agent.service", None)
    with pytest.raises(ValueError):
        _trace_client(TraceDispatchSettings(enabled=True, mode=mode), configuration)


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["mock", "live"])
async def test_both_modes_use_only_the_explicit_external_http_endpoint(monkeypatch, mode):
    import httpx

    from soc_agent.application.trace_investigations import _trace_client

    monkeypatch.setitem(sys.modules, "trace_agent.mock", None)
    monkeypatch.setitem(sys.modules, "trace_agent.service", None)
    requests = []
    async_client = httpx.AsyncClient

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={"status": "ok", "mode": mode})

    def build_http_client(**kwargs):
        assert kwargs["transport"] is None
        return async_client(**{**kwargs, "transport": httpx.MockTransport(handle)})

    monkeypatch.setattr("soc_agent.integrations.trace_agent.client.httpx.AsyncClient", build_http_client)
    configured = {"SOC_TRACE_AGENT_ENABLED": "true", "SOC_TRACE_AGENT_BASE_URL": "http://external-trace.example.invalid/v1", "SOC_TRACE_AGENT_API_KEY": "synthetic-key"}
    async with _trace_client(TraceDispatchSettings(enabled=True, mode=mode), configured) as client:
        health = await client.health()
    assert health.status == "ok"
    assert len(requests) == 1
    assert str(requests[0].url) == "http://external-trace.example.invalid/v1/health?full=false"
    assert requests[0].headers["X-API-Key"] == "synthetic-key"


@pytest.mark.asyncio
async def test_dispatcher_start_stop_owns_only_its_worker_and_drains_tick():
    from soc_agent.application.trace_investigations import TraceInvestigationDispatcher

    entered = asyncio.Event()
    finished = []

    async def tick():
        entered.set()
        finished.append("tick")

    dispatcher = TraceInvestigationDispatcher(SimpleNamespace(tick=tick), interval_seconds=0.1)
    await dispatcher.start()
    await asyncio.wait_for(entered.wait(), 1)
    await dispatcher.stop()
    assert finished and not dispatcher.is_running


def test_selector_composition_caps_timeout_and_disables_sdk_retries_without_mutating_config(monkeypatch):
    from deerflow.config.app_config import AppConfig
    from soc_agent.application.trace_investigations import _ConfiguredSelector

    configuration = AppConfig(sandbox={"use": "deerflow.sandbox.local:LocalSandboxProvider"}, models=[{"name": "synthetic-model", "model": "synthetic-model", "use": "langchain_openai.ChatOpenAI", "max_retries": 3}])
    original = configuration.model_dump(round_trip=True)
    monkeypatch.setenv("SOC_LLM_CALL_TIMEOUT_SECONDS", "600")
    monkeypatch.setattr("deerflow.config.get_app_config", lambda: configuration)
    calls = []

    def build(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(complete=lambda *a, **kw: '{"selections":[]}'), "synthetic-model"

    monkeypatch.setattr("soc_agent.llm.build_configured_chat_client", build)
    selector = _ConfiguredSelector(TraceDispatchSettings(selector_model_name="synthetic-model"))
    selector.select(context().operator_outcome.model_copy(update={"evidence_gaps": ["查询相邻日志"]}), ["查询日志"])
    assert len(calls) == 1
    assert calls[0]["app_config"] is not configuration
    assert calls[0]["settings"].call_timeout_seconds <= 120
    assert calls[0]["app_config"].get_model_config("synthetic-model").max_retries == 0
    assert calls[0]["app_config"].get_model_config("synthetic-model").timeout <= 120
    assert configuration.get_model_config("synthetic-model").max_retries == 3
    assert configuration.model_dump(round_trip=True) == original
