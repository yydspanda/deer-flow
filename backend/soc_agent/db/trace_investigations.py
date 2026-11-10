"""Trace admission transactions on the existing SOC store and Processing Jobs."""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Callable
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import func, select

from soc_agent.contracts import ProcessingJobStatus, SocProcessingJobSubmission
from soc_agent.contracts.trace_investigations import TraceInvestigationRecord
from soc_agent.db.models import SocProcessingJobRow, SocTraceInvestigationRow
from soc_agent.integrations.trace_agent.handoff import TraceHandoffMaterial


class TraceConflictError(ValueError):
    pass


def utc(value):
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def trace_queue(scope: str) -> str:
    return "soc-trace:" + hashlib.sha256(scope.encode()).hexdigest()[:24]


class SqlAlchemyTraceInvestigationRepository:
    def __init__(self, repository):
        self.repository = repository

    @contextmanager
    def _transaction(self, scope):
        with self.repository.mutation_transaction() as tx:
            session = tx._transaction_state.session
            connection = session.connection()
            if connection.dialect.name == "sqlite":
                if not connection.connection.driver_connection.in_transaction:
                    connection.exec_driver_sql("BEGIN IMMEDIATE")
            elif connection.dialect.name == "postgresql":
                key = int.from_bytes(hashlib.sha256(("soc-trace:" + scope).encode()).digest()[:8], "big", signed=True)
                connection.execute(select(func.pg_advisory_xact_lock(key)))
            else:
                raise RuntimeError("Trace persistence requires SQLite or PostgreSQL")
            yield tx, session

    def get(self, investigation_id: str) -> TraceInvestigationRecord | None:
        with self.repository._session_factory() as session:
            row = session.get(SocTraceInvestigationRow, investigation_id)
            return self._record(row) if row else None

    def get_for_run(self, scope: str, run_id: str) -> TraceInvestigationRecord | None:
        with self.repository._session_factory() as session:
            row = session.scalar(select(SocTraceInvestigationRow).where(SocTraceInvestigationRow.scope == scope, SocTraceInvestigationRow.run_id == run_id))
            return self._record(row) if row else None

    def daily_used(self, scope: str, day: str) -> int:
        with self.repository._session_factory() as session:
            return self._count_day(session, scope, day)

    @staticmethod
    def _count_day(session, scope, day):
        return session.scalar(select(func.count()).select_from(SocTraceInvestigationRow).where(SocTraceInvestigationRow.scope == scope, SocTraceInvestigationRow.admitted_day == day)) or 0

    def register(self, *, material: TraceHandoffMaterial, scope: str, mode: str, probability: float, manual: bool, now: datetime, target_fingerprint: str = "") -> TraceInvestigationRecord:
        binding = material.binding
        business_key = hashlib.sha256(f"{binding.tenant_id}\0{binding.environment}\0{binding.task_id}".encode()).hexdigest()
        with self._transaction(scope) as (tx, session):
            existing = session.scalar(select(SocTraceInvestigationRow).where(SocTraceInvestigationRow.scope == scope, SocTraceInvestigationRow.run_id == binding.run_id))
            if existing:
                record = self._record(existing)
                if record.alert_id != binding.alert_id or record.tenant_id != binding.tenant_id:
                    raise TraceConflictError("Trace Run binding conflict")
                if manual and record.status == "not_sampled":
                    record.manual = True
                    record.sampled = True
                    record.status = "queued"
                    record.reason = "手工验证已选中的调查问题"
                    self._enqueue(tx, record, "manual", now)
                    self._save(existing, record, now)
                return record
            if session.scalar(select(SocTraceInvestigationRow.investigation_id).where(SocTraceInvestigationRow.scope == scope, SocTraceInvestigationRow.business_key == business_key)):
                raise TraceConflictError("Business task already belongs to another saved Run")
            record = TraceInvestigationRecord(
                investigation_id=uuid4().hex,
                scope=scope,
                run_id=binding.run_id,
                task_id=binding.task_id,
                alert_id=binding.alert_id,
                tenant_id=binding.tenant_id,
                environment=binding.environment,
                mode=mode,
                manual=manual,
                material=material,
                sampling_probability=probability,
                target_fingerprint=target_fingerprint,
                sample_value=secrets.randbits(53) / 2**53,
                request_id="trace-create-" + uuid4().hex,
                created_at=now,
                updated_at=now,
            )
            self._enqueue(tx, record, "initial", now)
            row = SocTraceInvestigationRow(investigation_id=record.investigation_id, business_key=business_key, run_id=record.run_id, scope=scope)
            self._save(row, record, now)
            session.add(row)
            return record

    @staticmethod
    def _enqueue(tx, record, suffix, now):
        job, _ = tx.processing_jobs().submit(
            SocProcessingJobSubmission(
                tenant_id=record.tenant_id,
                workload_kind="trace_investigation",
                queue_name=trace_queue(record.scope),
                concurrency_key="trace:" + record.investigation_id,
                idempotency_key=f"trace:{record.investigation_id}:{suffix}",
                external_ref=record.task_id,
                alert_id=record.alert_id,
                input_payload={"investigation_id": record.investigation_id},
            ),
            now=now,
        )
        record.job_id = job.job_id

    @staticmethod
    def _fence(session, record, job_id, worker_id, now):
        if not job_id:
            return
        job = session.get(SocProcessingJobRow, job_id)
        if record.job_id != job_id or not job or job.lease_owner != worker_id or not job.lease_expires_at or utc(job.lease_expires_at) <= utc(now) or ProcessingJobStatus(job.status).is_terminal:
            raise TraceConflictError("Trace worker lease expired")

    def change(self, investigation_id: str, mutate: Callable, *, expected_version: int | None = None, job_id=None, worker_id=None, now=None) -> TraceInvestigationRecord:
        now = now or datetime.now(UTC)
        previous = self.get(investigation_id)
        if previous is None:
            raise TraceConflictError("Trace investigation not found")
        with self._transaction(previous.scope) as (tx, session):
            row = session.get(SocTraceInvestigationRow, investigation_id)
            record = self._record(row)
            self._fence(session, record, job_id, worker_id, now)
            if expected_version is not None and record.version != expected_version:
                raise TraceConflictError("Trace investigation version changed")
            mutate(record, tx, session)
            self._save(row, record, now)
            return record

    def admit(self, investigation_id, *, day, daily_limit, max_in_flight, timeout_seconds, job_id, worker_id, now):
        def mutate(record, _tx, session):
            if record.remote_active:
                return
            if record.status != "queued" and not (record.operation and record.operation["name"] == "resume"):
                raise TraceConflictError("Trace admission requires queued work")
            if record.admitted_day is None and self._count_day(session, record.scope, day) >= daily_limit:
                record.status, record.reason = "quota_exhausted", "今日调查额度已用完"
                return
            active = session.scalar(select(func.count()).select_from(SocTraceInvestigationRow).where(SocTraceInvestigationRow.scope == record.scope, SocTraceInvestigationRow.remote_active.is_(True))) or 0
            if active >= max_in_flight:
                record.reason = "等待Trace调查空位"
                return
            if record.admitted_day is None:
                record.admitted_day = day
            record.remote_active = True
            record.deadline = now + timedelta(seconds=timeout_seconds)
            record.status, record.reason = "submitting", "调查已登记，正在提交"

        return self.change(investigation_id, mutate, job_id=job_id, worker_id=worker_id, now=now)

    def operate(self, investigation_id, *, name, expected_version, request_id, now):
        previous = self.get(investigation_id)
        if not previous:
            raise TraceConflictError("Trace investigation not found")
        fingerprint = {"name": name, "expected_version": expected_version}

        def mutate(record, tx, _session):
            existing = record.operations.get(request_id)
            if existing:
                if existing != fingerprint:
                    raise TraceConflictError("Trace operation identifier reused with different content")
                return
            if record.version != expected_version or record.operation:
                raise TraceConflictError("Trace operation version changed")
            if name == "resume":
                if record.status != "failed" or record.remote_status != "FAILED" or record.remote_active:
                    raise TraceConflictError("Only a confirmed failed Trace can resume")
            elif name == "cancel":
                if not record.remote_active or record.remote_revision < 1 or record.remote_status not in {"PENDING", "RUNNING", "RETRYING"}:
                    raise TraceConflictError("Trace cancellation requires a confirmed active remote task")
            else:
                raise TraceConflictError("Unsupported Trace operation")
            record.operations[request_id] = fingerprint
            record.operation = {"name": name, "request_id": request_id, "expected_revision": record.remote_revision}
            if name == "resume":
                record.status, record.reason = "queued", "已登记恢复调查"
                self._enqueue(tx, record, "operation:" + hashlib.sha256(request_id.encode()).hexdigest(), now)

        return self.change(investigation_id, mutate, now=now)

    @staticmethod
    def _record(row):
        return TraceInvestigationRecord.model_validate(row.record_payload)

    @staticmethod
    def _save(row, record, now):
        record.version += 1
        record.updated_at = now
        row.admitted_day, row.remote_active, row.version = record.admitted_day, record.remote_active, record.version
        row.record_payload = record.model_dump(mode="json")
