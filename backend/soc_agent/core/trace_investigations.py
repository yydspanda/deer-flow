"""Optional post-analysis Trace coordination; no change to initial decisions."""

from __future__ import annotations

import asyncio
import hashlib
import random
from datetime import UTC, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from soc_agent.contracts import ProcessingJobStatus
from soc_agent.contracts.trace_investigations import TraceInvestigationView, TraceQuestionChoice
from soc_agent.db.jobs import ProcessingJobConflictError
from soc_agent.db.trace_investigations import TraceConflictError, trace_queue, utc
from soc_agent.integrations.trace_agent.client import TraceClientError
from soc_agent.integrations.trace_agent.handoff import build_trace_handoff


def quota_day(now: datetime) -> str:
    return utc(now).astimezone(ZoneInfo("Asia/Shanghai")).date().isoformat()


class TraceInvestigationService:
    def __init__(self, repository, settings, selector, client, *, clock=None):
        self.repository, self.settings, self.selector, self.client = repository, settings, selector, client
        self.store = repository.trace_investigations()
        self.clock = clock or (lambda: datetime.now(UTC))
        self.scope = f"{settings.scope}:{settings.environment.lower()}:{settings.mode}"
        self.queue = trace_queue(self.scope)
        endpoint = getattr(getattr(client, "settings", None), "base_url", "") or ""
        self.target_fingerprint = hashlib.sha256(endpoint.rstrip("/").encode()).hexdigest()

    def register(self, run, outcome, binding, manual=False):
        if not self.settings.enabled or (not manual and not self.settings.automatic_enabled):
            return None
        if binding.environment.lower() != self.settings.environment.lower():
            raise TraceConflictError("Trace environment binding mismatch")
        material = build_trace_handoff(run=run, outcome=outcome, binding=binding, questions=[])
        return self.store.register(material=material, scope=self.scope, mode=self.settings.mode, probability=self.settings.sampling_probability, manual=manual, now=self.clock(), target_fingerprint=self.target_fingerprint)

    def get_for_run(self, run_id):
        return self.store.get_for_run(self.scope, run_id)

    def get(self, investigation_id):
        record = self.store.get(investigation_id)
        if record and record.scope != self.scope:
            raise TraceConflictError("Trace investigation belongs to another deployment")
        return record

    def snapshot(self, run_id):
        record = self.get_for_run(run_id) if self.settings.enabled else None
        used = self.store.daily_used(self.scope, quota_day(self.clock())) if self.settings.enabled else 0
        payload = None
        if record:
            payload = record.model_dump(
                mode="json",
                include={
                    "investigation_id",
                    "run_id",
                    "task_id",
                    "alert_id",
                    "status",
                    "reason",
                    "questions",
                    "sampled",
                    "manual",
                    "mode",
                    "remote_status",
                    "error_code",
                    "created_at",
                    "updated_at",
                    "version",
                },
            )
            result = (record.remote_snapshot or {}).get("result", {}) if record.status == "success" else {}
            payload.update({key: result.get(key) for key in ("report", "verdict", "verdict_reason")})
            payload["can_cancel"] = record.remote_active and record.remote_revision > 0 and record.remote_status in {"PENDING", "RUNNING", "RETRYING"} and not record.operation
            payload["can_resume"] = record.status == "failed" and record.remote_status == "FAILED" and not record.remote_active and not record.operation
        return TraceInvestigationView(
            enabled=self.settings.enabled,
            automatic_enabled=self.settings.automatic_enabled,
            mode=self.settings.mode,
            sampling_probability=self.settings.sampling_probability,
            daily_limit=self.settings.daily_limit,
            daily_used=used,
            max_in_flight=self.settings.max_in_flight,
            can_manual=self.settings.enabled and used < self.settings.daily_limit and (record is None or record.status == "not_sampled"),
            investigation=payload,
        )

    def operate(self, investigation_id, operation, expected_version, request_id):
        if not self.settings.enabled or not self.get(investigation_id):
            raise TraceConflictError("Trace investigation unavailable")
        if not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 200 or not request_id.isascii():
            raise TraceConflictError("Invalid Trace operation identifier")
        return self.store.operate(investigation_id, name=operation, expected_version=expected_version, request_id=request_id, now=self.clock())

    async def tick(self):
        """One leased unit of work. Waiting remote tasks are durably requeued."""
        if not self.settings.enabled:
            return False
        jobs = self.repository.processing_jobs()
        worker = "trace-" + uuid4().hex
        await asyncio.to_thread(jobs.recover_expired_leases, now=self.clock(), queue_name=self.queue)
        job = await asyncio.to_thread(jobs.claim_next, queue_name=self.queue, workload_kind="trace_investigation", worker_id=worker, lease_seconds=900, now=self.clock())
        if not job:
            return False
        try:
            job = await asyncio.to_thread(jobs.transition, job.job_id, worker_id=worker, expected_status=ProcessingJobStatus.CLAIMED, target_status=ProcessingJobStatus.PRECHECKING, event_type="trace_step_started", now=self.clock())
            record = await asyncio.to_thread(self.get, job.input_payload["investigation_id"])
            if record is None:
                raise TraceConflictError("Trace record missing")
            job = await asyncio.to_thread(jobs.transition, job.job_id, worker_id=worker, expected_status=ProcessingJobStatus.PRECHECKING, target_status=ProcessingJobStatus.ANALYZING, event_type="trace_step_running", now=self.clock())
            await self._step(record, job.job_id, worker)
        except (TraceConflictError, ProcessingJobConflictError):
            # A concurrent operation or lease recovery owns the newer record.
            pass
        except Exception:
            # Persist safe diagnostics; no exception text or source data leaves the service.
            try:
                await self._change(job.input_payload["investigation_id"], job.job_id, worker, lambda r, *_: self._error(r, "trace_step_failed"))
            except (TraceConflictError, ProcessingJobConflictError):
                pass
        finally:
            await self._finish(job.job_id, worker)
        return True

    async def _change(self, record_id, job_id, worker, mutate, expected_version=None):
        return await asyncio.to_thread(self.store.change, record_id, mutate, job_id=job_id, worker_id=worker, expected_version=expected_version, now=self.clock())

    async def _step(self, record, job_id, worker):
        if record.target_fingerprint != self.target_fingerprint:
            await self._change(record.investigation_id, job_id, worker, lambda r, *_: self._error(r, "trace_target_changed"), record.version)
            return
        if record.status == "decision_pending":
            try:
                outcome = record.material.effective_outcome
                if not outcome.evidence_gaps and not outcome.next_steps:
                    choices = []
                else:
                    choices = await asyncio.to_thread(self.selector.select, outcome, self.settings.capabilities)
                choices = [TraceQuestionChoice.model_validate(item) for item in choices]
                sources = {"effective_gap": outcome.evidence_gaps, "effective_next_step": outcome.next_steps}
                selected, seen = [], set()
                for item in choices:
                    identity = (item.source, item.source_index)
                    if identity in seen or item.source_index >= len(sources[item.source]):
                        raise ValueError("Invalid selected advice reference")
                    seen.add(identity)
                    text = sources[item.source][item.source_index]
                    if "\n" in text or "\r" in text:
                        raise ValueError("Selected advice is not one question line")
                    selected.append({"source": item.source, "source_index": item.source_index, "text": text, "reason": item.reason})

                def save(r, *_):
                    r.questions = selected
                    if not selected:
                        r.status, r.reason = "not_needed", "当前没有适合交给Trace查询的后续问题"
                    else:
                        r.sampled = r.manual or r.sample_value < r.sampling_probability
                        r.status = "queued" if r.sampled else "not_sampled"
                        r.reason = "已选中，等待调查" if r.sampled else "本次概率抽样未选中"

                record = await self._change(record.investigation_id, job_id, worker, save, record.version)
            except (TraceConflictError, ProcessingJobConflictError):
                raise
            except Exception:
                await self._change(record.investigation_id, job_id, worker, lambda r, *_: self._error(r, "trace_selection_failed"), record.version)
                return
        if record.status == "queued":
            record = await asyncio.to_thread(
                self.store.admit,
                record.investigation_id,
                day=quota_day(self.clock()),
                daily_limit=self.settings.daily_limit,
                max_in_flight=self.settings.max_in_flight,
                timeout_seconds=self.settings.wait_timeout_seconds,
                job_id=job_id,
                worker_id=worker,
                now=self.clock(),
            )
            if record.status != "submitting":
                return
            if record.operation:
                await self._operation(record, job_id, worker)
            else:
                await self._create(record, job_id, worker)
            return
        if not record.remote_active:
            return
        if record.operation:
            await self._operation(record, job_id, worker)
            return
        if record.deadline and utc(record.deadline) <= utc(self.clock()) and record.status != "timed_out":

            def timeout(r, *_):
                r.status, r.reason, r.error_code = "timed_out", "调查等待超时，初判保留；后台继续核对远端是否结束", "trace_wait_timeout"

            record = await self._change(record.investigation_id, job_id, worker, timeout, record.version)
        try:
            reply = await self.client.get(record.task_id, expected_alert_id=record.alert_id)
        except TraceClientError as exc:
            error_code, http_status = exc.code, exc.http_status
            if http_status == 404 and record.status in {"submitting", "submission_unknown"}:
                if record.admitted_day != quota_day(self.clock()):

                    def expire(r, *_):
                        r.status, r.reason, r.error_code, r.remote_active = "failed", "前日提交未在远端登记，停止自动重发", "trace_admission_expired", False

                    await self._change(record.investigation_id, job_id, worker, expire, record.version)
                else:
                    await self._create(record, job_id, worker)
            else:
                await self._change(record.investigation_id, job_id, worker, lambda r, *_: self._error(r, error_code), record.version)
            return
        await self._accept(record, reply, job_id, worker)

    async def _create(self, record, job_id, worker):
        try:
            health = await self.client.health()
            advertised_mode = (health.model_extra or {}).get("mode")
            if health.status != "ok" or (advertised_mode == "mock") != (self.settings.mode == "mock"):

                def unavailable(r, *_):
                    r.status, r.reason, r.error_code, r.remote_active = "failed", "Trace尚未就绪或模拟模式不匹配", "trace_not_ready", False

                await self._change(record.investigation_id, job_id, worker, unavailable, record.version)
                return
            reply = await self.client.create(task_id=record.task_id, expected_alert_id=record.alert_id, alert=record.material.alert, request_id=record.request_id, evidence_gaps="\n".join(q["text"] for q in record.questions))
        except TraceClientError as exc:
            error_code = exc.code

            def unknown(r, *_):
                r.status, r.reason, r.error_code = "submission_unknown", "提交结果待核对，将查询原任务", error_code

            await self._change(record.investigation_id, job_id, worker, unknown, record.version)
            return

        def ack(r, *_):
            r.remote_revision = max(r.remote_revision, reply.revision)
            r.remote_status = reply.data.status.value
            r.status, r.reason, r.error_code = "pending", "远端已受理，等待完整调查状态", None

        await self._change(record.investigation_id, job_id, worker, ack, record.version)

    async def _operation(self, record, job_id, worker):
        operation = record.operation
        try:
            call = getattr(self.client, operation["name"])
            reply = await call(record.task_id, expected_alert_id=record.alert_id, request_id=operation["request_id"], expected_revision=operation["expected_revision"])
        except TraceClientError as exc:
            error_code, http_status = exc.code, exc.http_status

            def failure(r, *_):
                r.error_code = error_code
                r.reason = "调查操作结果待核对"
                if http_status == 409:
                    r.operation = None

            await self._change(record.investigation_id, job_id, worker, failure, record.version)
            return

        def ack(r, *_):
            r.operation = None
            r.remote_revision = max(r.remote_revision, reply.revision)
            r.remote_status = reply.data.status.value
            if r.status != "timed_out":
                r.status, r.reason = "pending", "操作已受理，等待完整状态"

        await self._change(record.investigation_id, job_id, worker, ack, record.version)

    async def _accept(self, record, reply, job_id, worker):
        body = reply.data.model_dump(mode="json")

        def accept(r, *_):
            if reply.revision < r.remote_revision or reply.revision < r.snapshot_revision:
                return
            if reply.revision == r.snapshot_revision:
                if r.remote_snapshot != body:
                    r.error_code, r.reason = "trace_revision_conflict", "远端相同版本返回不同内容，暂不采纳"
                return
            r.remote_revision = r.snapshot_revision = reply.revision
            r.remote_snapshot = body
            r.remote_status = body["status"]
            r.remote_active = body["status"] in {"PENDING", "RUNNING", "RETRYING"}
            if r.status == "timed_out":
                r.late_snapshot = body
                return
            r.status, r.error_code = body["status"].lower(), body.get("errorCode")
            r.reason = {"PENDING": "远端等待调查", "RUNNING": "正在调查", "RETRYING": "远端正在恢复调查", "SUCCESS": "调查报告已保存", "FAILED": "调查失败，初判保留", "CANCELLED": "调查已取消，初判保留"}[body["status"]]

        await self._change(record.investigation_id, job_id, worker, accept, record.version)

    @staticmethod
    def _error(record, code):
        record.error_code = code
        if record.status == "decision_pending":
            record.status, record.reason = "decision_failed", "调查选择失败，初判保留"
        elif record.remote_active:
            record.reason = "暂未取得有效远端状态，保留上次结果并继续核对"
        else:
            record.status, record.reason = "failed", "调查步骤失败，初判保留"

    async def _finish(self, job_id, worker):
        jobs = self.repository.processing_jobs()
        try:
            job = await asyncio.to_thread(jobs.get, job_id)
            if not job or job.lease_owner != worker:
                return
            record = await asyncio.to_thread(self.get, job.input_payload["investigation_id"])
            if job.status == ProcessingJobStatus.PRECHECKING:
                job = await asyncio.to_thread(jobs.transition, job_id, worker_id=worker, expected_status=job.status, target_status=ProcessingJobStatus.ANALYZING, event_type="trace_step_finished", now=self.clock())
            if job.status == ProcessingJobStatus.ANALYZING:
                job = await asyncio.to_thread(jobs.transition, job_id, worker_id=worker, expected_status=job.status, target_status=ProcessingJobStatus.PROJECTING, event_type="trace_step_saved", now=self.clock())
            if job.status != ProcessingJobStatus.PROJECTING:
                return
            pending = record and (record.remote_active or record.status in {"decision_pending", "queued"})
            delay = min(30, 5 * 2 ** min(job.attempt_count // 3, 3)) + random.uniform(0, 1)
            await asyncio.to_thread(
                jobs.transition,
                job_id,
                worker_id=worker,
                expected_status=job.status,
                target_status=ProcessingJobStatus.QUEUED if pending else ProcessingJobStatus.COMPLETED,
                event_type="trace_waiting" if pending else "trace_tracking_finished",
                now=self.clock(),
                available_at=self.clock() + timedelta(seconds=delay),
                result_payload={"investigation_id": record.investigation_id, "trace_status": record.status} if record else {"error": "missing_trace_record"},
            )
        except (TraceConflictError, ProcessingJobConflictError):
            pass
