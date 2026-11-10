from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy.orm import sessionmaker
from test_soc_trace_handoff import materials

from soc_agent.contracts.trace_investigations import TraceQuestionChoice
from soc_agent.core.trace_investigations import TraceInvestigationService
from soc_agent.db import SqlAlchemyAlertRepository, create_soc_engine
from soc_agent.db.base import SocBase
from soc_agent.db.trace_investigations import TraceConflictError
from soc_agent.integrations.trace_agent.client import TraceClient, TraceClientError, TraceClientReply
from soc_agent.integrations.trace_agent.config import TraceClientSettings, TraceDispatchSettings
from soc_agent.integrations.trace_agent.contracts import TraceCreateResponse, TraceHealth, TraceTaskResponse


class Clock:
    now = datetime(2026, 11, 6, 10, tzinfo=UTC)

    def __call__(self):
        return self.now

    def advance(self, seconds=40):
        self.now += timedelta(seconds=seconds)


class Selector:
    def __init__(self, choices=None):
        self.calls = 0
        self.choices = choices if choices is not None else [TraceQuestionChoice(source="effective_gap", source_index=0, reason="查询已有日志可回答")]

    def select(self, outcome, capabilities):
        self.calls += 1
        return self.choices


class Client:
    def __init__(self):
        self.created = []
        self.revision = 1
        self.status = "RUNNING"
        self.lose_create_reply = False

    async def health(self):
        return TraceHealth(status="ok", mode="mock")

    async def create(self, **kwargs):
        self.created.append(kwargs)
        if self.lose_create_reply:
            raise TraceClientError("transport_error", operation="create")
        return TraceClientReply(TraceCreateResponse(taskId=kwargs["task_id"], status="PENDING"), 1, False)

    async def get(self, task_id, *, expected_alert_id):
        result = dict(alert_id=expected_alert_id, report=None, verdict=None, verdict_reason=None, riskLevel=None, completeness=None, confidence=None)
        if self.status == "SUCCESS":
            result.update(report="# 模拟报告", verdict="待核实", verdict_reason="仍需人工确认授权", riskLevel="", completeness=0.8, confidence=0.7)
        return TraceClientReply(TraceTaskResponse(taskId=task_id, status=self.status, result=result), self.revision, True)


def setup_service(tmp_path, *, client=None, **settings):
    engine = create_soc_engine(f"sqlite+pysqlite:///{tmp_path / 'trace.sqlite'}")
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN")
        SocBase.metadata.create_all(connection)
    repository = SqlAlchemyAlertRepository(sessionmaker(bind=engine, expire_on_commit=False))
    selector, client, clock = Selector(), client or Client(), Clock()
    policy = TraceDispatchSettings(enabled=True, automatic_enabled=True, sampling_probability=1.0, capabilities=["查询账号日志"], **settings)
    service = TraceInvestigationService(repository, policy, selector, client, clock=clock)
    return service, selector, client, clock


def http_client(handle):
    settings = TraceClientSettings(enabled=True, base_url="https://trace.example.invalid/v1", api_key="synthetic-key")
    return TraceClient(settings, transport=httpx.MockTransport(handle))


def register(service, index=0, manual=False):
    run, outcome, binding = materials()
    run.run_id = f"run-{index}"
    binding = binding.model_copy(update={"task_id": f"public-task-{index}", "run_id": run.run_id})
    outcome.evidence_gaps = ["缺少同一账号的后续登录记录"]
    return service.register(run, outcome, binding, manual=manual)


def test_dispatch_defaults_and_production_mock_guard():
    settings = TraceDispatchSettings()
    assert not settings.enabled and not settings.automatic_enabled
    assert settings.sampling_probability == 0.3
    assert settings.daily_limit == 100 and settings.max_in_flight == 2
    with pytest.raises(ValueError):
        TraceDispatchSettings(enabled=True, mode="mock", environment="prd")
    with pytest.raises(ValueError):
        TraceDispatchSettings(daily_limit=101)
    with pytest.raises(ValueError):
        TraceDispatchSettings(sampling_probability=float("nan"))


def test_quota_day_uses_shanghai_midnight():
    from soc_agent.core.trace_investigations import quota_day

    assert quota_day(datetime(2026, 11, 6, 15, 59, tzinfo=UTC)) == "2026-11-06"
    assert quota_day(datetime(2026, 11, 6, 16, 0, tzinfo=UTC)) == "2026-11-07"


@pytest.mark.asyncio
async def test_selected_questions_dispatch_and_get_same_revision_after_ack(tmp_path):
    service, selector, client, clock = setup_service(tmp_path)
    record = register(service)
    assert selector.calls == 0 and client.created == []
    await service.tick()
    assert len(client.created) == 1
    assert client.created[0]["evidence_gaps"] == "缺少同一账号的后续登录记录"
    assert client.created[0]["task_id"] != record.run_id
    clock.advance()
    await service.tick()
    assert service.get(record.investigation_id).status == "running"
    client.status, client.revision = "SUCCESS", 2
    clock.advance()
    await service.tick()
    view = service.snapshot(record.run_id)
    assert view.investigation["report"] == "# 模拟报告"
    assert view.investigation["status"] == "success" and view.daily_used == 1
    assert selector.calls == 1
    assert register(service).investigation_id == record.investigation_id
    assert len(client.created) == 1


@pytest.mark.asyncio
async def test_empty_effective_advice_never_calls_selector_or_trace(tmp_path):
    service, selector, client, _ = setup_service(tmp_path)
    run, outcome, binding = materials()
    outcome.next_steps = []
    record = service.register(run, outcome, binding)
    await service.tick()
    assert service.get(record.investigation_id).status == "not_needed"
    assert selector.calls == 0 and client.created == []


@pytest.mark.asyncio
async def test_human_only_selection_and_invalid_index_never_dispatch(tmp_path):
    service, selector, client, _ = setup_service(tmp_path)
    selector.choices = []
    first = register(service)
    await service.tick()
    assert service.get(first.investigation_id).status == "not_needed"
    selector.choices = [TraceQuestionChoice(source="effective_gap", source_index=99, reason="invalid")]
    second = register(service, 1)
    await service.tick()
    assert service.get(second.investigation_id).status == "decision_failed"
    assert client.created == []


@pytest.mark.asyncio
async def test_sampling_is_fixed_and_manual_bypasses_only_sampling(tmp_path):
    service, selector, client, _ = setup_service(tmp_path)
    service.settings = service.settings.model_copy(update={"sampling_probability": 0.0})
    first = register(service)
    await service.tick()
    assert service.get(first.investigation_id).status == "not_sampled"
    assert register(service).sample_value == first.sample_value
    restarted = TraceInvestigationService(service.repository, service.settings, selector, client, clock=service.clock)
    register(restarted, manual=True)
    await restarted.tick()
    assert len(client.created) == 1 and selector.calls == 1


@pytest.mark.asyncio
async def test_unknown_creation_keeps_slot_and_recovers_without_second_create(tmp_path):
    service, _, client, clock = setup_service(tmp_path, max_in_flight=1)
    client.lose_create_reply = True
    first = register(service)
    await service.tick()
    clock.advance(1)  # Give queued jobs a stable creation order before recovery.
    second = register(service, 1)
    await service.tick()
    assert service.get(first.investigation_id).status == "submission_unknown"
    assert service.get(second.investigation_id).status == "queued"
    assert len(client.created) == 1
    clock.advance()
    await service.tick()
    assert service.get(first.investigation_id).status == "running"
    assert len(client.created) == 1


@pytest.mark.asyncio
async def test_http_get_failure_preserves_last_snapshot_and_remote_slot(tmp_path):
    requests = []

    def handle(request):
        requests.append(request)
        if request.url.path == "/v1/health":
            return httpx.Response(200, json={"status": "ok", "mode": "mock"})
        if request.method == "POST":
            return httpx.Response(202, json={"taskId": record.task_id, "status": "PENDING"}, headers={"X-Trace-Revision": "1"})
        if sum(item.method == "GET" and item.url.path != "/v1/health" for item in requests) == 1:
            return httpx.Response(200, json={"taskId": record.task_id, "status": "RUNNING", "result": {"alert_id": record.alert_id}}, headers={"X-Trace-Revision": "2"})
        return httpx.Response(503)

    async with http_client(handle) as client:
        service, _, _, clock = setup_service(tmp_path, client=client, max_in_flight=1)
        record = register(service)
        await service.tick()
        clock.advance()
        await service.tick()
        previous = service.get(record.investigation_id)
        clock.advance()
        await service.tick()
        stored = service.get(record.investigation_id)
        assert stored.status == "running" and stored.error_code == "http_error"
        assert stored.remote_active and stored.remote_snapshot == previous.remote_snapshot
        assert stored.remote_revision == previous.remote_revision == 2
        assert service.snapshot(record.run_id).daily_used == 1
    assert [request.method for request in requests] == ["GET", "POST", "GET", "GET"]


@pytest.mark.asyncio
async def test_http_create_timeout_reconciles_same_task_without_resubmission(tmp_path):
    requests = []

    def handle(request):
        requests.append(request)
        if request.url.path == "/v1/health":
            return httpx.Response(200, json={"status": "ok", "mode": "mock"})
        if request.method == "POST":
            raise httpx.ReadTimeout("synthetic timeout", request=request)
        return httpx.Response(200, json={"taskId": record.task_id, "status": "RUNNING", "result": {"alert_id": record.alert_id}}, headers={"X-Trace-Revision": "1"})

    async with http_client(handle) as client:
        service, _, _, clock = setup_service(tmp_path, client=client, max_in_flight=1)
        record = register(service)
        await service.tick()
        unknown = service.get(record.investigation_id)
        assert unknown.status == "submission_unknown" and unknown.error_code == "timeout"
        assert unknown.remote_active and service.snapshot(record.run_id).daily_used == 1
        clock.advance()
        await service.tick()
        assert service.get(record.investigation_id).status == "running"
        assert service.snapshot(record.run_id).daily_used == 1
    assert [request.method for request in requests] == ["GET", "POST", "GET"]
    assert requests[1].headers["X-Request-Id"] == record.request_id
    assert requests[2].url.path == f"/v1/traces/{record.task_id}"


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["resume", "cancel"])
@pytest.mark.parametrize("http_status", [409, 503])
async def test_http_operation_failure_preserves_retry_identity_except_on_conflict(tmp_path, operation, http_status):
    requests = []

    def handle(request):
        requests.append(request)
        if request.url.path == "/v1/health":
            return httpx.Response(200, json={"status": "ok", "mode": "mock"})
        if request.url.path.endswith(f"/{operation}"):
            return httpx.Response(http_status)
        if request.method == "POST":
            return httpx.Response(202, json={"taskId": record.task_id, "status": "PENDING"}, headers={"X-Trace-Revision": "1"})
        status = "FAILED" if operation == "resume" else "RUNNING"
        return httpx.Response(200, json={"taskId": record.task_id, "status": status, "result": {"alert_id": record.alert_id}}, headers={"X-Trace-Revision": "2"})

    async with http_client(handle) as client:
        service, _, _, clock = setup_service(tmp_path, client=client)
        record = register(service)
        await service.tick()
        clock.advance()
        await service.tick()
        previous = service.get(record.investigation_id)
        pending = service.operate(record.investigation_id, operation, previous.version, f"{operation}-stable")
        clock.advance()
        await service.tick()
        stored = service.get(record.investigation_id)
        assert stored.error_code == "http_error"
        assert stored.reason == "调查操作结果待核对"
        assert stored.status == ("submitting" if operation == "resume" else "running")
        assert stored.remote_active and stored.remote_revision == 2
        assert stored.remote_snapshot == previous.remote_snapshot
        assert stored.operation == (None if http_status == 409 else pending.operation)
        assert stored.operations == pending.operations
        assert service.snapshot(record.run_id).daily_used == 1
        if http_status != 409:
            clock.advance()
            await service.tick()
            assert service.get(record.investigation_id).operation == pending.operation
    operation_requests = [request for request in requests if request.url.path.endswith(f"/{operation}")]
    assert len(operation_requests) == (1 if http_status == 409 else 2)
    assert all(request.method == "POST" for request in operation_requests)
    assert all(request.headers["X-Request-Id"] == f"{operation}-stable" for request in operation_requests)
    assert all(request.headers["X-Expected-Trace-Revision"] == "2" for request in operation_requests)


@pytest.mark.asyncio
async def test_deadline_keeps_remote_slot_and_late_report_does_not_replace_timeout(tmp_path):
    service, _, client, clock = setup_service(tmp_path, wait_timeout_seconds=60)
    record = register(service)
    await service.tick()
    clock.advance(70)
    await service.tick()
    assert service.get(record.investigation_id).status == "timed_out"
    assert service.get(record.investigation_id).remote_active
    client.status, client.revision = "SUCCESS", 2
    clock.advance()
    await service.tick()
    stored = service.get(record.investigation_id)
    assert stored.late_snapshot["status"] == "SUCCESS" and not stored.remote_active
    assert service.snapshot(record.run_id).investigation["report"] is None


def test_concurrent_daily_admission_never_exceeds_limit(tmp_path):
    service, _, _, clock = setup_service(tmp_path)
    records = [register(service, i) for i in range(12)]
    for record in records:
        service.store.change(record.investigation_id, lambda r, *_: setattr(r, "status", "queued"), now=clock())

    def admit(record):
        worker = record.investigation_id
        job = service.repository.processing_jobs().claim_next(queue_name=service.queue, job_ids=[record.job_id], worker_id=worker, lease_seconds=90, now=clock())
        return service.store.admit(record.investigation_id, day="2026-11-06", daily_limit=5, max_in_flight=100, timeout_seconds=3600, job_id=job.job_id, worker_id=worker, now=clock())

    with ThreadPoolExecutor(max_workers=6) as pool:
        admitted = list(pool.map(admit, records))
    assert sum(r.remote_active for r in admitted) == 5
    assert sum(r.status == "quota_exhausted" for r in admitted) == 7
    assert service.store.daily_used(service.scope, "2026-11-06") == 5


def test_mutations_from_expired_worker_rejected(tmp_path):
    service, _, _, clock = setup_service(tmp_path)
    record = register(service)
    job = service.repository.processing_jobs().claim_next(queue_name=service.queue, worker_id="old", lease_seconds=1, now=clock())
    clock.advance(2)
    with pytest.raises(TraceConflictError, match="lease"):
        service.store.change(record.investigation_id, lambda r, *_: setattr(r, "status", "success"), job_id=job.job_id, worker_id="old", now=clock())
