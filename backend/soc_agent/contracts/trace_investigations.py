"""SOC-owned selection and durable tracking, separate from Trace HTTP types."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from soc_agent.integrations.trace_agent.handoff import TraceHandoffMaterial


class TraceQuestionChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["effective_gap", "effective_next_step"]
    source_index: int = Field(ge=0, strict=True)
    reason: str = Field(min_length=1, max_length=1000)


class TraceInvestigationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: str = "soc.trace_investigation.v1"
    investigation_id: str
    scope: str
    run_id: str
    task_id: str
    alert_id: str
    tenant_id: str
    environment: str
    mode: Literal["mock", "live"]
    status: str = "decision_pending"
    reason: str = "等待选择已有调查问题"
    manual: bool = False
    sampled: bool | None = None
    sample_value: float = Field(ge=0, lt=1)
    sampling_probability: float = Field(ge=0, le=1)
    policy_version: str = "effective-advice-sampling-v1"
    material: TraceHandoffMaterial
    questions: list[dict[str, Any]] = Field(default_factory=list)
    job_id: str | None = None
    admitted_day: str | None = None
    remote_active: bool = False
    remote_status: str | None = None
    remote_revision: int = 0
    snapshot_revision: int = 0
    remote_snapshot: dict[str, Any] | None = None
    late_snapshot: dict[str, Any] | None = None
    error_code: str | None = None
    request_id: str
    target_fingerprint: str = ""
    operation: dict[str, Any] | None = None
    operations: dict[str, dict[str, Any]] = Field(default_factory=dict)
    poll_attempt: int = 0
    version: int = 1
    created_at: datetime
    updated_at: datetime
    deadline: datetime | None = None


class TraceInvestigationView(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool
    automatic_enabled: bool
    mode: Literal["mock", "live"]
    sampling_probability: float
    daily_limit: int
    daily_used: int
    max_in_flight: int
    can_manual: bool = False
    investigation: dict[str, Any] | None = None
