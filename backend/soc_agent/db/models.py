"""ORM models for SOC Agent persistence."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from soc_agent.db.base import SocBase


class SocTraceInvestigationRow(SocBase):
    """One durable selection/admission per trusted business task and Run."""

    __tablename__ = "soc_trace_investigations"
    __table_args__ = (
        UniqueConstraint("scope", "run_id", name="uq_soc_trace_scope_run"),
        UniqueConstraint("scope", "business_key", name="uq_soc_trace_scope_business"),
        Index("ix_soc_trace_daily", "scope", "admitted_day"),
        Index("ix_soc_trace_in_flight", "scope", "remote_active"),
    )
    investigation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scope: Mapped[str] = mapped_column(String(256), nullable=False)
    business_key: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    admitted_day: Mapped[str | None] = mapped_column(String(10))
    remote_active: Mapped[bool] = mapped_column(Boolean, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    record_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocAnalysisRunRow(SocBase):
    """Persisted SOC analysis run.

    The full Pydantic run is stored in ``run_payload`` so schema evolution can
    proceed at the contract layer while indexed columns support common lookups.
    """

    __tablename__ = "soc_analysis_runs"
    __table_args__ = (
        Index("ix_soc_analysis_runs_alert_status", "alert_id", "status"),
        Index("ix_soc_analysis_runs_replay_source", "replay_of_run_id"),
        # Keep corpus revision reads off large Runtime payload records. In
        # SQLite, reading updated_at after run_payload otherwise traverses its
        # overflow pages even when the JSON column is not selected.
        Index("ix_soc_analysis_runs_corpus_revision", "alert_id", "input_hash", "run_id", "started_at", "updated_at", "status"),
    )

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    input_hash: Mapped[str | None] = mapped_column(String(128), index=True)
    replay_of_run_id: Mapped[str | None] = mapped_column(String(64))
    pipeline_version: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(128), nullable=False)
    analysis_verdict: Mapped[str | None] = mapped_column(String(32), index=True)
    runtime_decision_verdict: Mapped[str | None] = mapped_column(String(32), index=True)
    total_duration_ms: Mapped[int | None] = mapped_column(Integer)
    provider_call_count: Mapped[int | None] = mapped_column(Integer)
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    total_tokens: Mapped[int | None] = mapped_column(Integer)
    usage_measurement_status: Mapped[str | None] = mapped_column(String(32), index=True)
    output_quality_status: Mapped[str | None] = mapped_column(String(32), index=True)
    repair_applied: Mapped[bool | None] = mapped_column(Boolean, index=True)
    deterministic_fallback_used: Mapped[bool | None] = mapped_column(Boolean, index=True)
    degraded_section_count: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    input_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    run_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SocCorpusListProjectionRow(SocBase):
    """Disposable DEV list index; source runs and governance records remain authoritative."""

    __tablename__ = "soc_corpus_list_projections"
    __table_args__ = (Index("ix_soc_corpus_list_order", "catalog_id", "sequence_number"),)

    catalog_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    alert_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    input_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    source_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    search_text: Mapped[str] = mapped_column(Text, nullable=False)
    group_id: Mapped[str] = mapped_column(String(128), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    labeled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    projection_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocCorpusExperimentRow(SocBase):
    """Immutable dataset identity; raw logs remain in the original payload store."""

    __tablename__ = "soc_corpus_experiments"
    experiment_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    plan_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    manifest_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    record_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocCorpusExperimentMemberRow(SocBase):
    __tablename__ = "soc_corpus_experiment_members"
    __table_args__ = (
        UniqueConstraint("experiment_id", "sequence_number", name="uq_soc_corpus_member_sequence"),
        Index("ix_soc_corpus_member_batch", "experiment_id", "batch", "validation_tier", "sequence_number"),
        Index("ix_soc_corpus_member_group", "experiment_id", "group_id", "sequence_number"),
    )
    experiment_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    alert_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    group_id: Mapped[str] = mapped_column(String(512), nullable=False)
    batch: Mapped[str] = mapped_column(String(32), nullable=False)
    validation_tier: Mapped[str | None] = mapped_column(String(32))
    rule_code: Mapped[str | None] = mapped_column(String(256))
    record_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocCorpusRoundRow(SocBase):
    __tablename__ = "soc_corpus_rounds"
    __table_args__ = (Index("ix_soc_corpus_round_state", "state", "created_at"),)
    round_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    batch: Mapped[str] = mapped_column(String(32), nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    record_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocCorpusRoundItemRow(SocBase):
    """Fixed Run references are read through the durable job; no latest-alert lookup."""

    __tablename__ = "soc_corpus_round_items"
    __table_args__ = (
        UniqueConstraint("round_id", "sequence_number", name="uq_soc_corpus_round_sequence"),
        Index("ix_soc_corpus_round_group", "round_id", "group_id", "sequence_number"),
    )
    round_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    alert_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    group_id: Mapped[str] = mapped_column(String(512), nullable=False)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    job_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)


class SocDecisionAuditLogRow(SocBase):
    """Structured audit record for SOC run decisions and corrections."""

    __tablename__ = "soc_decision_audit_log"
    __table_args__ = (
        Index("ix_soc_decision_audit_run_action", "run_id", "action"),
        Index("ix_soc_decision_audit_alert_action", "alert_id", "action"),
    )

    audit_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    action: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    actor_id: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_surface: Mapped[str] = mapped_column(String(32), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    input_hash: Mapped[str | None] = mapped_column(String(128), index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(256), index=True)
    previous_verdict: Mapped[str | None] = mapped_column(String(32))
    final_verdict: Mapped[str | None] = mapped_column(String(32), index=True)
    confidence: Mapped[float | None]
    confidence_source: Mapped[str | None] = mapped_column(String(64), index=True)
    replay_of_run_id: Mapped[str | None] = mapped_column(String(64), index=True)
    correction_id: Mapped[str | None] = mapped_column(String(64), index=True)
    record_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocMutationAuditRow(SocBase):
    """Append-only audit record for one service-level state mutation."""

    __tablename__ = "soc_mutation_audit_log"
    __table_args__ = (
        UniqueConstraint("operation", "idempotency_key", name="uq_soc_mutation_audit_operation_idempotency"),
        Index("ix_soc_mutation_audit_target", "target_type", "target_id", "occurred_at"),
        Index("ix_soc_mutation_audit_run_operation", "run_id", "operation", "occurred_at"),
        Index("ix_soc_mutation_audit_queue_operation", "queue_id", "operation", "occurred_at"),
    )

    audit_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    operation: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    target_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    target_id: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    run_id: Mapped[str | None] = mapped_column(String(64), index=True)
    alert_id: Mapped[str | None] = mapped_column(String(128), index=True)
    queue_id: Mapped[str | None] = mapped_column(String(64), index=True)
    actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    actor_type: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_surface: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_auth_source: Mapped[str] = mapped_column(String(32), nullable=False)
    request_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(512), nullable=False)
    command_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    result_status: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    result_ref: Mapped[str | None] = mapped_column(String(256), index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    record_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocAlertSummaryRow(SocBase):
    """Queryable alert summary for queues, dedup, and review surfaces."""

    __tablename__ = "soc_alert_summaries"
    __table_args__ = (
        Index("ix_soc_alert_summaries_alert_status", "alert_id", "status"),
        Index("ix_soc_alert_summaries_review_updated", "needs_review", "updated_at"),
        Index("ix_soc_alert_summaries_detection_updated", "detection_key", "updated_at"),
        Index("ix_soc_alert_summaries_source_updated", "source_type", "updated_at"),
    )

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    tenant_id: Mapped[str | None] = mapped_column(String(128), index=True)
    source_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    source_system: Mapped[str | None] = mapped_column(String(128), index=True)
    detection_key: Mapped[str | None] = mapped_column(String(256), index=True)
    rule_code: Mapped[str | None] = mapped_column(String(128), index=True)
    rule_name: Mapped[str | None] = mapped_column(String(256), index=True)
    severity: Mapped[str | None] = mapped_column(String(32), index=True)
    category: Mapped[str | None] = mapped_column(String(128), index=True)
    entity_keys: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    verdict: Mapped[str | None] = mapped_column(String(32), index=True)
    confidence: Mapped[float | None] = mapped_column(Float)
    needs_review: Mapped[bool] = mapped_column(Boolean, index=True, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    recommended_action: Mapped[str | None] = mapped_column(Text)
    input_hash: Mapped[str | None] = mapped_column(String(128), index=True)
    replay_of_run_id: Mapped[str | None] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    summary_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocReviewQueueRow(SocBase):
    """Human review queue item derived from SOC alert summaries."""

    __tablename__ = "soc_review_queue"
    __table_args__ = (
        Index("ix_soc_review_queue_status_priority", "status", "priority", "updated_at"),
        Index("ix_soc_review_queue_alert_status", "alert_id", "status"),
    )

    queue_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    tenant_id: Mapped[str | None] = mapped_column(String(128), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    priority: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    reason: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    source_system: Mapped[str | None] = mapped_column(String(128), index=True)
    rule_code: Mapped[str | None] = mapped_column(String(128), index=True)
    rule_name: Mapped[str | None] = mapped_column(String(256), index=True)
    severity: Mapped[str | None] = mapped_column(String(32), index=True)
    category: Mapped[str | None] = mapped_column(String(128), index=True)
    verdict: Mapped[str | None] = mapped_column(String(32), index=True)
    confidence: Mapped[float | None] = mapped_column(Float)
    entity_keys: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    closed_by_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    close_reason: Mapped[str | None] = mapped_column(Text)
    item_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocApprovalGrantRow(SocBase):
    """Approved high-risk action grant and consume state."""

    __tablename__ = "soc_approval_grants"
    __table_args__ = (
        Index("ix_soc_approval_grants_status_expires", "status", "expires_at"),
        Index("ix_soc_approval_grants_action_status", "action", "status"),
        UniqueConstraint("approval_request_id", name="uq_soc_approval_grants_request"),
    )

    approval_grant_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_token_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    approval_request_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    permission_decision_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    route: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    approved_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    requested_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    approval_reason: Mapped[str] = mapped_column(Text, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), index=True)
    consume_idempotency_key: Mapped[str | None] = mapped_column(String(128), index=True)
    execution_result_id: Mapped[str | None] = mapped_column(String(64), index=True)
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    grant_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocApprovalRequestRow(SocBase):
    """High-risk action approval request and its terminal resolution."""

    __tablename__ = "soc_approval_requests"
    __table_args__ = (
        Index("ix_soc_approval_requests_status_created", "status", "created_at"),
        Index("ix_soc_approval_requests_action_status", "action", "status"),
    )

    approval_request_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    permission_decision_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    route: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    requested_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    resolved_by_actor_id: Mapped[str | None] = mapped_column(String(128), index=True)
    resolution_reason: Mapped[str | None] = mapped_column(Text)
    resolution_idempotency_key: Mapped[str | None] = mapped_column(String(128), index=True)
    approval_grant_id: Mapped[str | None] = mapped_column(String(64), index=True)
    request_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocInvestigationEvidenceRow(SocBase):
    """Investigation evidence produced by bounded read-only SOC actions."""

    __tablename__ = "soc_investigation_evidence"
    __table_args__ = (
        Index("ix_soc_investigation_evidence_queue_created", "queue_id", "created_at"),
        Index("ix_soc_investigation_evidence_run_created", "run_id", "created_at"),
        Index("ix_soc_investigation_evidence_alert_created", "alert_id", "created_at"),
        Index("ix_soc_investigation_evidence_action_created", "action", "created_at"),
    )

    evidence_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    route: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    queue_id: Mapped[str | None] = mapped_column(String(64), index=True)
    run_id: Mapped[str | None] = mapped_column(String(64), index=True)
    alert_id: Mapped[str | None] = mapped_column(String(128), index=True)
    thread_id: Mapped[str | None] = mapped_column(String(128), index=True)
    source_proposal_id: Mapped[str | None] = mapped_column(String(64), index=True)
    context_hash: Mapped[str | None] = mapped_column(String(128), index=True)
    actor_id: Mapped[str | None] = mapped_column(String(128), index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    evidence_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocEnrichmentExecutionRow(SocBase):
    """Persisted PI-01D3 plan and execution lifecycle."""

    __tablename__ = "soc_enrichment_executions"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_soc_enrichment_execution_idempotency"),
        Index("ix_soc_enrichment_execution_run_created", "run_id", "created_at"),
        Index("ix_soc_enrichment_execution_status_updated", "status", "updated_at"),
    )

    execution_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(512), nullable=False)
    trigger: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    thread_id: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    plan_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    retryable: Mapped[bool] = mapped_column(Boolean, index=True, nullable=False)
    replay_of_execution_id: Mapped[str | None] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    execution_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocEnrichmentActionAttemptRow(SocBase):
    """Persisted attempt metadata for one planned read-only action."""

    __tablename__ = "soc_enrichment_action_attempts"
    __table_args__ = (
        UniqueConstraint(
            "execution_id",
            "plan_action_id",
            "attempt_number",
            name="uq_soc_enrichment_attempt_identity",
        ),
        UniqueConstraint(
            "action_idempotency_key",
            name="uq_soc_enrichment_attempt_idempotency",
        ),
        Index(
            "ix_soc_enrichment_attempt_execution_action",
            "execution_id",
            "plan_action_id",
            "attempt_number",
        ),
        Index("ix_soc_enrichment_attempt_status_started", "status", "started_at"),
    )

    attempt_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    plan_action_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    action_idempotency_key: Mapped[str] = mapped_column(String(512), nullable=False)
    route: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    adapter_id: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    retryable: Mapped[bool] = mapped_column(Boolean, index=True, nullable=False)
    evidence_id: Mapped[str | None] = mapped_column(String(64), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    attempt_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocExternalDispositionRow(SocBase):
    """External ticket/case disposition feedback synchronized into SOC review context."""

    __tablename__ = "soc_external_dispositions"
    __table_args__ = (
        Index("ix_soc_external_dispositions_case_created", "external_system", "external_case_id", "created_at"),
        Index("ix_soc_external_dispositions_run_created", "target_run_id", "created_at"),
        Index("ix_soc_external_dispositions_alert_created", "target_alert_id", "created_at"),
        Index("ix_soc_external_dispositions_queue_created", "target_queue_id", "created_at"),
        Index("ix_soc_external_dispositions_apply_created", "apply_status", "created_at"),
    )

    disposition_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str | None] = mapped_column(String(128), index=True)
    external_system: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    external_case_id: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    source_event_id: Mapped[str | None] = mapped_column(String(256), index=True)
    source_version: Mapped[str | None] = mapped_column(String(256))
    external_status: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    canonical_status: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    apply_status: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    trust_level: Mapped[str | None] = mapped_column(String(16), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(512), unique=True, index=True, nullable=False)
    target_run_id: Mapped[str | None] = mapped_column(String(64), index=True)
    target_alert_id: Mapped[str | None] = mapped_column(String(128), index=True)
    target_queue_id: Mapped[str | None] = mapped_column(String(64), index=True)
    matched_by: Mapped[str | None] = mapped_column(String(64), index=True)
    audit_id: Mapped[str | None] = mapped_column(String(64), index=True)
    correction_id: Mapped[str | None] = mapped_column(String(64), index=True)
    memory_candidate_id: Mapped[str | None] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    disposition_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocMemoryCandidateRow(SocBase):
    """Reviewable SOC memory candidate that cannot affect runtime decisions."""

    __tablename__ = "soc_memory_candidates"
    __table_args__ = (
        Index("ix_soc_memory_candidates_status_created", "status", "created_at"),
        Index("ix_soc_memory_candidates_tenant_status", "tenant_scope", "tenant_id", "status"),
        Index("ix_soc_memory_candidates_run_created", "source_run_id", "created_at"),
        Index("ix_soc_memory_candidates_alert_created", "source_alert_id", "created_at"),
        Index("ix_soc_memory_candidates_queue_created", "source_queue_id", "created_at"),
        Index("ix_soc_memory_candidates_source_created", "source_type", "created_at"),
    )

    candidate_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    candidate_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    target_artifact: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    tenant_scope: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    tenant_id: Mapped[str | None] = mapped_column(String(128), index=True)
    source_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    source_surface: Mapped[str | None] = mapped_column(String(32), index=True)
    source_id: Mapped[str | None] = mapped_column(String(256), index=True)
    source_doc: Mapped[str | None] = mapped_column(String(256), index=True)
    source_section: Mapped[str | None] = mapped_column(String(256))
    capability_card_id: Mapped[str | None] = mapped_column(String(128), index=True)
    source_run_id: Mapped[str | None] = mapped_column(String(64), index=True)
    source_alert_id: Mapped[str | None] = mapped_column(String(128), index=True)
    source_queue_id: Mapped[str | None] = mapped_column(String(64), index=True)
    correction_id: Mapped[str | None] = mapped_column(String(64), index=True)
    eval_sample_id: Mapped[str | None] = mapped_column(String(128), index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(512), unique=True, index=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    decision_impact: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    runtime_decision_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    review_required: Mapped[bool] = mapped_column(Boolean, nullable=False)
    review_owner: Mapped[str | None] = mapped_column(String(128), index=True)
    reviewed_by_actor_id: Mapped[str | None] = mapped_column(String(128), index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    candidate_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocMemoryWorkingDraftRow(SocBase):
    """Shared work-in-progress; Memory retrieval never reads this table."""

    __tablename__ = "soc_memory_working_drafts"
    candidate_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    candidate_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_by: Mapped[str] = mapped_column(String(128), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    draft_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocMemoryRecordRow(SocBase):
    """Confirmed SOC memory record with versioned retrieval policy state."""

    __tablename__ = "soc_memory_records"
    __table_args__ = (
        Index("ix_soc_memory_records_status_updated", "status", "updated_at"),
        Index("ix_soc_memory_records_tenant_status", "tenant_scope", "tenant_id", "status"),
        Index("ix_soc_memory_records_type_status", "memory_type", "status"),
    )

    memory_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    memory_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    target_artifact: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    tenant_scope: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    tenant_id: Mapped[str | None] = mapped_column(String(128), index=True)
    source_candidate_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    source_run_id: Mapped[str | None] = mapped_column(String(64), index=True)
    source_alert_id: Mapped[str | None] = mapped_column(String(128), index=True)
    source_queue_id: Mapped[str | None] = mapped_column(String(64), index=True)
    content_hash: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    facets_hash: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    retrieval_enabled: Mapped[bool] = mapped_column(Boolean, index=True, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    created_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    deprecated_by_actor_id: Mapped[str | None] = mapped_column(String(128), index=True)
    deprecated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    record_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocMemoryRecordFacetRow(SocBase):
    """Normalized exact-match index for relevance-first memory retrieval."""

    __tablename__ = "soc_memory_record_facets"
    __table_args__ = (
        UniqueConstraint(
            "memory_id",
            "facet_key",
            "facet_value_hash",
            name="uq_soc_memory_record_facet",
        ),
        Index(
            "ix_soc_memory_record_facets_lookup",
            "facet_key",
            "facet_value_hash",
            "memory_id",
        ),
    )

    facet_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    memory_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    facet_key: Mapped[str] = mapped_column(String(128), nullable=False)
    facet_value: Mapped[str] = mapped_column(Text, nullable=False)
    facet_value_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class SocMemoryUseRow(SocBase):
    """Append-only record of one confirmed Memory projected into one run."""

    __tablename__ = "soc_memory_uses"
    __table_args__ = (
        Index("ix_soc_memory_uses_memory_created", "memory_id", "created_at"),
        Index("ix_soc_memory_uses_run_created", "run_id", "created_at"),
        Index("ix_soc_memory_uses_alert_created", "alert_id", "created_at"),
    )

    use_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(512), unique=True, index=True, nullable=False)
    memory_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    memory_version: Mapped[int] = mapped_column(Integer, nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    tenant_id: Mapped[str | None] = mapped_column(String(128), index=True)
    effect: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    directive_applied: Mapped[bool] = mapped_column(Boolean, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    use_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocMemoryFeedbackRow(SocBase):
    """Append-only final-outcome feedback for one Memory use."""

    __tablename__ = "soc_memory_feedback"
    __table_args__ = (
        Index("ix_soc_memory_feedback_memory_created", "memory_id", "created_at"),
        Index("ix_soc_memory_feedback_run_created", "run_id", "created_at"),
        Index("ix_soc_memory_feedback_alignment_created", "alignment", "created_at"),
    )

    feedback_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(512), unique=True, index=True, nullable=False)
    use_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    memory_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    memory_version: Mapped[int] = mapped_column(Integer, nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    trust: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    alignment: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    feedback_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocMemoryHealthRow(SocBase):
    """Versioned current health derived from append-only Memory feedback."""

    __tablename__ = "soc_memory_health"
    __table_args__ = (
        UniqueConstraint(
            "memory_id",
            "memory_version",
            name="uq_soc_memory_health_memory_version",
        ),
        Index("ix_soc_memory_health_status_updated", "status", "updated_at"),
    )

    health_key: Mapped[str] = mapped_column(String(160), primary_key=True)
    memory_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    memory_version: Mapped[int] = mapped_column(Integer, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    health_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocMemoryRevisionProposalRow(SocBase):
    """Reviewable response to material Memory feedback."""

    __tablename__ = "soc_memory_revision_proposals"
    __table_args__ = (
        Index(
            "ix_soc_memory_revision_memory_status",
            "memory_id",
            "status",
            "created_at",
        ),
    )

    proposal_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(512), unique=True, index=True, nullable=False)
    memory_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    memory_version: Mapped[int] = mapped_column(Integer, nullable=False)
    source_feedback_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    proposal_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocGovernedContextFactRow(SocBase):
    """One immutable version in a governed operational-context fact stream."""

    __tablename__ = "soc_governed_context_facts"
    __table_args__ = (
        UniqueConstraint("fact_id", "version", name="uq_soc_governed_context_fact_version"),
        Index(
            "ix_soc_governed_context_scope_status",
            "tenant_id",
            "environment",
            "fact_type",
            "status",
            "is_latest",
        ),
        Index(
            "ix_soc_governed_context_validity",
            "tenant_id",
            "environment",
            "valid_from",
            "valid_until",
        ),
    )

    fact_version_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    fact_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    current_key: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
    is_latest: Mapped[bool] = mapped_column(Boolean, index=True, nullable=False)
    fact_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    environment: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    source_ref: Mapped[str] = mapped_column(String(512), nullable=False)
    source_version: Mapped[str | None] = mapped_column(String(256))
    source_fresh_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    owner_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    changed_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    reviewed_by_actor_id: Mapped[str | None] = mapped_column(String(128), index=True)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    supersedes_version_id: Mapped[str | None] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    state_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    fact_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocAuthorizationEnrichmentRow(SocBase):
    """One immutable authorization match attached to an investigation run."""

    __tablename__ = "soc_authorization_enrichments"
    __table_args__ = (
        Index("ix_soc_authorization_enrichment_run_created", "run_id", "created_at"),
        Index("ix_soc_authorization_enrichment_alert_created", "alert_id", "created_at"),
        Index("ix_soc_authorization_enrichment_queue_created", "queue_id", "created_at"),
        Index("ix_soc_authorization_enrichment_replay_created", "replay_of_enrichment_id", "created_at"),
    )

    enrichment_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    queue_id: Mapped[str | None] = mapped_column(String(64), index=True)
    match_status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    query_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    matcher_policy_version: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    replay_of_enrichment_id: Mapped[str | None] = mapped_column(String(64), index=True)
    created_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    enrichment_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocDispositionProposalRow(SocBase):
    """One immutable shadow operational disposition proposal."""

    __tablename__ = "soc_disposition_proposals"
    __table_args__ = (
        Index("ix_soc_disposition_proposal_run_created", "run_id", "created_at"),
        Index("ix_soc_disposition_proposal_alert_created", "alert_id", "created_at"),
        Index("ix_soc_disposition_proposal_queue_created", "queue_id", "created_at"),
        Index("ix_soc_disposition_proposal_enrichment_created", "source_enrichment_id", "created_at"),
    )

    proposal_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    proposal_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    queue_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    source_enrichment_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    proposed_disposition: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    reason_code: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    detection_verdict: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    created_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    proposal_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocTenantPolicyDecisionRow(SocBase):
    """One immutable tenant policy evaluation."""

    __tablename__ = "soc_tenant_policy_decisions"
    __table_args__ = (
        Index("ix_soc_tenant_policy_run_created", "run_id", "created_at"),
        Index("ix_soc_tenant_policy_alert_created", "alert_id", "created_at"),
        Index("ix_soc_tenant_policy_scope_created", "tenant_id", "environment", "created_at"),
        Index("ix_soc_tenant_policy_identity_created", "policy_id", "policy_version", "created_at"),
    )

    decision_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    decision_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    environment: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    policy_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    policy_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    policy_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    evaluation_status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    selected_rule_id: Mapped[str | None] = mapped_column(String(128), index=True)
    detection_verdict: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    recommended_disposition: Mapped[str | None] = mapped_column(String(64), index=True)
    policy_mode: Mapped[str | None] = mapped_column(String(32), index=True)
    review_effect: Mapped[str | None] = mapped_column(String(32), index=True)
    auto_apply_allowed: Mapped[bool | None] = mapped_column(Boolean, index=True)
    disposition_impact: Mapped[str | None] = mapped_column(String(32), index=True)
    created_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    decision_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocDecisionTransitionRow(SocBase):
    """Append-only effective-decision before/after lineage."""

    __tablename__ = "soc_decision_transitions"
    __table_args__ = (
        Index("ix_soc_decision_transition_run_created", "run_id", "created_at"),
        Index("ix_soc_decision_transition_alert_created", "alert_id", "created_at"),
    )

    transition_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    transition_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    tenant_id: Mapped[str | None] = mapped_column(String(128), index=True)
    before_verdict: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    after_verdict: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    before_needs_review: Mapped[bool] = mapped_column(Boolean, nullable=False)
    after_needs_review: Mapped[bool] = mapped_column(Boolean, nullable=False)
    transition_kind: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    memory_stage_status: Mapped[str | None] = mapped_column(String(32), index=True)
    tenant_policy_stage_status: Mapped[str | None] = mapped_column(String(32), index=True)
    tenant_policy_decision_id: Mapped[str | None] = mapped_column(String(64), index=True)
    effective_disposition: Mapped[str | None] = mapped_column(String(64), index=True)
    policy_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    policy_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    created_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    transition_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocDispositionTransitionRow(SocBase):
    """Append-only operational-disposition transition lineage."""

    __tablename__ = "soc_disposition_transitions"
    __table_args__ = (
        Index("ix_soc_disposition_transition_run_created", "run_id", "created_at"),
        Index("ix_soc_disposition_transition_alert_created", "alert_id", "created_at"),
    )

    transition_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    transition_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    tenant_id: Mapped[str | None] = mapped_column(String(128), index=True)
    decision_transition_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    before_disposition: Mapped[str | None] = mapped_column(String(64), index=True)
    after_disposition: Mapped[str | None] = mapped_column(String(64), index=True)
    transition_kind: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    policy_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    selected_rule_id: Mapped[str | None] = mapped_column(String(128), index=True)
    created_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    transition_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocActionAuthorizationRow(SocBase):
    """Machine or human action authorization decision."""

    __tablename__ = "soc_action_authorizations"
    __table_args__ = (
        Index("ix_soc_action_authorization_run_created", "run_id", "created_at"),
        Index("ix_soc_action_authorization_alert_created", "alert_id", "created_at"),
        Index("ix_soc_action_authorization_decision_created", "decision", "created_at"),
    )

    authorization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    authorization_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    tenant_id: Mapped[str | None] = mapped_column(String(128), index=True)
    decision_transition_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    disposition_transition_id: Mapped[str | None] = mapped_column(String(64), index=True)
    mode: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    decision: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    route: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    adapter_id: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    target_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    target_value: Mapped[str] = mapped_column(Text, nullable=False)
    policy_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    selected_rule_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    authorized_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    authorization_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocActionExecutionRow(SocBase):
    """Append-only external action attempt and result."""

    __tablename__ = "soc_action_executions"
    __table_args__ = (
        Index("ix_soc_action_execution_run_started", "run_id", "started_at"),
        Index("ix_soc_action_execution_authorization_started", "authorization_id", "started_at"),
        Index("ix_soc_action_execution_status_started", "status", "started_at"),
    )

    execution_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    authorization_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    route: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    adapter_id: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(512), index=True, nullable=False)
    external_request_id: Mapped[str | None] = mapped_column(String(512), index=True)
    executed_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    execution_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocDispositionSampleManifestRow(SocBase):
    """One immutable deterministic quality-review sample manifest."""

    __tablename__ = "soc_disposition_sample_manifests"

    sample_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    sample_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    scope_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    population_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    population_count: Mapped[int] = mapped_column(Integer, nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    created_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    manifest_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocDispositionOutcomeRow(SocBase):
    """One append-only analyst or trusted-system proposal outcome."""

    __tablename__ = "soc_disposition_outcomes"
    __table_args__ = (
        Index("ix_soc_disposition_outcome_proposal_reviewed", "proposal_id", "review_kind", "observed_at"),
        Index("ix_soc_disposition_outcome_queue_reviewed", "queue_id", "observed_at"),
    )

    outcome_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    lineage_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    proposal_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    queue_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    review_kind: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    outcome_status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    observed_disposition: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    sample_id: Mapped[str | None] = mapped_column(String(64), index=True)
    supersedes_outcome_id: Mapped[str | None] = mapped_column(String(64), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    reviewed_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    outcome_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocNormalizationSchemaBaselineRow(SocBase):
    """Approved structural fingerprints for one normalization parser scope."""

    __tablename__ = "soc_normalization_schema_baselines"
    __table_args__ = (
        Index(
            "ix_soc_normalization_baseline_scope_status",
            "tenant_id",
            "source_system",
            "adapter",
            "parser_name",
            "parser_version",
            "status",
        ),
    )

    baseline_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    tenant_id: Mapped[str | None] = mapped_column(String(128), index=True)
    source_system: Mapped[str | None] = mapped_column(String(128), index=True)
    adapter: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    parser_name: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    parser_version: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    accepted_fingerprints: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    approved_by_actor_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    baseline_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocNormalizationMaintenanceIssueRow(SocBase):
    """Deduplicated source-parser maintenance issue."""

    __tablename__ = "soc_normalization_maintenance_issues"
    __table_args__ = (
        Index("ix_soc_normalization_issue_status_seen", "status", "last_seen_at"),
        Index("ix_soc_normalization_issue_scope_status", "tenant_id", "source_system", "status"),
    )

    issue_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dedupe_key: Mapped[str] = mapped_column(String(256), unique=True, index=True, nullable=False)
    issue_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    tenant_id: Mapped[str | None] = mapped_column(String(128), index=True)
    source_system: Mapped[str | None] = mapped_column(String(128), index=True)
    adapter: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    parser_name: Mapped[str | None] = mapped_column(String(128), index=True)
    parser_version: Mapped[str | None] = mapped_column(String(64), index=True)
    schema_fingerprint: Mapped[str | None] = mapped_column(String(128), index=True)
    source_path: Mapped[str | None] = mapped_column(String(512))
    expected_target: Mapped[str | None] = mapped_column(String(256), index=True)
    run_id: Mapped[str | None] = mapped_column(String(64), index=True)
    alert_id: Mapped[str | None] = mapped_column(String(128), index=True)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    acknowledged_by_actor_id: Mapped[str | None] = mapped_column(String(128), index=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    resolved_by_actor_id: Mapped[str | None] = mapped_column(String(128), index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    resolution_reason: Mapped[str | None] = mapped_column(Text)
    issue_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocSkillFeedbackObservationRow(SocBase):
    """Immutable typed feedback admitted to the PI-03C aggregation lane."""

    __tablename__ = "soc_skill_feedback_observations"
    __table_args__ = (
        UniqueConstraint(
            "aggregation_key",
            "source_id",
            name="uq_soc_skill_feedback_aggregation_source",
        ),
        Index(
            "ix_soc_skill_feedback_scope",
            "tenant_id",
            "data_class",
            "skill_name",
            "failure_facet",
        ),
    )

    observation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(512), unique=True, index=True, nullable=False)
    aggregation_key: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    data_class: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    source_id: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    skill_name: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    package_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    scenario_key: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    failure_facet: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    mocked: Mapped[bool] = mapped_column(Boolean, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    observation_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocMemoryPatternObservationRow(SocBase):
    """Immutable PI-03F3 source observation; it is not confirmed memory."""

    __tablename__ = "soc_memory_pattern_observations"
    __table_args__ = (
        Index(
            "uq_soc_memory_pattern_current_source",
            "aggregation_key",
            "source_id",
            unique=True,
            sqlite_where=text("is_current = 1"),
            postgresql_where=text("is_current = true"),
        ),
        Index(
            "uq_soc_memory_pattern_current_occurrence",
            "aggregation_key",
            "occurrence_key",
            unique=True,
            sqlite_where=text("is_current = 1"),
            postgresql_where=text("is_current = true"),
        ),
        Index(
            "ix_soc_memory_pattern_scope_window",
            "tenant_id",
            "environment",
            "data_class",
            "window_start",
        ),
        Index(
            "ix_soc_memory_pattern_lineage_window",
            "lineage_key",
            "window_start",
        ),
    )

    observation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"), nullable=False)
    superseded_by_observation_id: Mapped[str | None] = mapped_column(String(64), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(512), unique=True, index=True, nullable=False)
    aggregation_key: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    lineage_key: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    environment: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    data_class: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    profile_id: Mapped[str | None] = mapped_column(String(128), index=True)
    profile_version: Mapped[str | None] = mapped_column(String(128))
    feature_schema_version: Mapped[str | None] = mapped_column(String(128))
    occurrence_key: Mapped[str | None] = mapped_column(String(64), index=True)
    source_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    source_id: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    alert_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    pattern_dimension: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    pattern_value: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    mocked: Mapped[bool] = mapped_column(Boolean, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    observation_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocSkillImprovementCandidateRow(SocBase):
    """Current governed backlog state for one exact aggregation cohort."""

    __tablename__ = "soc_skill_improvement_candidates"
    __table_args__ = (
        Index(
            "ix_soc_skill_improvement_scope_status",
            "tenant_id",
            "data_class",
            "skill_name",
            "status",
        ),
        Index(
            "ix_soc_skill_improvement_facet_status",
            "failure_facet",
            "status",
            "updated_at",
        ),
    )

    candidate_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    aggregation_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    aggregation_policy_version: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    candidate_content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    data_class: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    skill_name: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    package_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    scenario_key: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    failure_facet: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False)
    mocked: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reviewed_by_actor_id: Mapped[str | None] = mapped_column(String(128), index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    candidate_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocProcessingJobRow(SocBase):
    """Durable vendor-neutral background work item."""

    __tablename__ = "soc_processing_jobs"
    __table_args__ = (
        Index(
            "uq_soc_processing_jobs_active_scope",
            "concurrency_key",
            unique=True,
            sqlite_where=text("concurrency_key IS NOT NULL AND status IN ('claimed', 'prechecking', 'analyzing', 'projecting')"),
            postgresql_where=text("concurrency_key IS NOT NULL AND status IN ('claimed', 'prechecking', 'analyzing', 'projecting')"),
        ),
        Index(
            "ix_soc_processing_jobs_claim",
            "queue_name",
            "status",
            "available_at",
            "priority",
            "created_at",
        ),
        Index(
            "ix_soc_processing_jobs_lease",
            "status",
            "lease_expires_at",
        ),
        Index(
            "ix_soc_processing_jobs_alert_created",
            "alert_id",
            "created_at",
        ),
    )

    job_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str | None] = mapped_column(String(128), index=True)
    workload_kind: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    queue_name: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    concurrency_key: Mapped[str | None] = mapped_column(String(256))
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(512), unique=True, index=True, nullable=False)
    submission_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_sha256: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    external_ref: Mapped[str | None] = mapped_column(String(256), index=True)
    alert_id: Mapped[str | None] = mapped_column(String(128), index=True)
    detection_key: Mapped[str | None] = mapped_column(String(256), index=True)
    execution_type: Mapped[str | None] = mapped_column(String(64), index=True)
    model_name: Mapped[str | None] = mapped_column(String(128), index=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    input_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    metadata_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    run_id: Mapped[str | None] = mapped_column(String(64), index=True)
    result_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    error_code: Mapped[str | None] = mapped_column(String(128), index=True)
    error_message: Mapped[str | None] = mapped_column(Text)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    lease_owner: Mapped[str | None] = mapped_column(String(128), index=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class SocProcessingJobEventRow(SocBase):
    """Append-only processing-job event used for recovery and audit."""

    __tablename__ = "soc_processing_job_events"
    __table_args__ = (
        UniqueConstraint(
            "job_id",
            "sequence",
            name="uq_soc_processing_job_event_sequence",
        ),
        Index(
            "ix_soc_processing_job_events_job_time",
            "job_id",
            "occurred_at",
        ),
    )

    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(32), index=True)
    to_status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    worker_id: Mapped[str | None] = mapped_column(String(128), index=True)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    details_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocCallbackOutboxRow(SocBase):
    """Transactional callback intent independent from analysis retries."""

    __tablename__ = "soc_callback_outbox"
    __table_args__ = (
        Index(
            "ix_soc_callback_outbox_claim",
            "destination",
            "status",
            "available_at",
            "created_at",
        ),
        Index(
            "ix_soc_callback_outbox_lease",
            "status",
            "lease_expires_at",
        ),
    )

    outbox_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    destination: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(512), unique=True, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    lease_owner: Mapped[str | None] = mapped_column(String(128), index=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    last_error_code: Mapped[str | None] = mapped_column(String(128), index=True)
    last_error_message: Mapped[str | None] = mapped_column(Text)
    response_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class SocCallbackAttemptRow(SocBase):
    """Append-only result of one external callback delivery attempt."""

    __tablename__ = "soc_callback_attempts"
    __table_args__ = (
        UniqueConstraint(
            "outbox_id",
            "attempt_number",
            name="uq_soc_callback_attempt_number",
        ),
        Index(
            "ix_soc_callback_attempts_outbox_time",
            "outbox_id",
            "completed_at",
        ),
    )

    attempt_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    outbox_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    job_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    destination: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    dispatcher_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(128), index=True)
    error_message: Mapped[str | None] = mapped_column(Text)
    response_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON)
