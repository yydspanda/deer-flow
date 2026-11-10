"""Authenticated DEV controls for the independent Trace investigation worker."""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager, contextmanager
from typing import Literal

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from app.gateway.persistent_writes import run_drained_write
from app.gateway.routers.soc_transport import create_soc_router
from app.gateway.soc_dependencies import get_or_create_soc_repository, get_soc_review_service, soc_service_context_from_request
from soc_agent.application.trace_investigations import TraceApplicationError, build_trace_investigation_application, load_trace_dispatch_settings
from soc_agent.contracts.trace_investigations import TraceInvestigationView
from soc_agent.core.access_control import require_actor_roles
from soc_agent.core.errors import SocServiceAuthorizationError, SocServiceNotFoundError
from soc_agent.db.trace_investigations import TraceConflictError

logger = logging.getLogger(__name__)


def _dev_actor(request: Request):
    if os.environ.get("SOC_AUTOMATION_ENVIRONMENT", "").strip().casefold() != "dev":
        raise HTTPException(status_code=404, detail="Trace管理接口仅在DEV开放")
    context = soc_service_context_from_request(request, include_soc_roles=True)
    try:
        require_actor_roles(context, {"soc_admin", "soc_analyst"}, operation="managing Trace investigation")
    except SocServiceAuthorizationError:
        raise HTTPException(status_code=403, detail="Trace操作需要已登录的SOC分析员") from None
    return context


def _settings(request: Request):
    application = getattr(request.app.state, "soc_trace_application", None)
    if application is not None:
        return application.settings
    try:
        return load_trace_dispatch_settings(os.environ)
    except ValueError:
        raise HTTPException(status_code=503, detail="Trace部署配置无效") from None


def get_trace_application(request: Request):
    application = getattr(request.app.state, "soc_trace_application", None)
    if application is not None:
        return application
    settings = _settings(request)
    if not settings.enabled:
        raise HTTPException(status_code=503, detail="Trace调查尚未启用")
    try:
        application = build_trace_investigation_application(get_or_create_soc_repository(request), settings=settings, review_service=get_soc_review_service(request))
    except (ValueError, OSError):
        raise HTTPException(status_code=503, detail="Trace调查服务尚未配置完成") from None
    request.app.state.soc_trace_application = application
    return application


@asynccontextmanager
async def trace_lifespan(app):
    try:
        settings = load_trace_dispatch_settings(os.environ)
        if settings.enabled:
            request = Request({"type": "http", "app": app, "headers": []})
            application = await asyncio.to_thread(get_trace_application, request)
            await application.dispatcher.start()
    except Exception as exc:
        logger.warning("Trace startup unavailable (%s); initial analysis unaffected", type(exc).__name__)
    try:
        yield
    finally:
        application = getattr(app.state, "soc_trace_application", None)
        if application is not None:
            await application.dispatcher.stop()


router = create_soc_router(prefix="/api/soc/trace", tags=["soc-trace-investigations"])
router.dependencies.append(Depends(_dev_actor))
router.lifespan_context = trace_lifespan


class ManualInvestigationCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    manual: Literal[True]


class TraceOperationCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1, strict=True)


def _request_key(request: Request):
    value = request.headers.get("Idempotency-Key", "")
    if not value or value != value.strip() or len(value) > 200 or not value.isascii() or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise HTTPException(status_code=400, detail="必须提供1到200字符的有效Idempotency-Key")
    return value


@contextmanager
def _errors():
    try:
        yield
    except SocServiceNotFoundError:
        raise HTTPException(status_code=404, detail="研判记录不存在") from None
    except (TraceConflictError, TraceApplicationError):
        raise HTTPException(status_code=409, detail="Trace状态或任务绑定已变化，请刷新后重试") from None
    except ValueError:
        raise HTTPException(status_code=400, detail="Trace请求无效") from None


@router.get("/runs/{run_id}", response_model=TraceInvestigationView)
async def get_trace_for_run(run_id: str, request: Request):
    settings = _settings(request)
    if not settings.enabled:
        return TraceInvestigationView(
            enabled=False, automatic_enabled=False, mode=settings.mode, sampling_probability=settings.sampling_probability, daily_limit=settings.daily_limit, daily_used=0, max_in_flight=settings.max_in_flight, can_manual=False
        )
    application = await asyncio.to_thread(get_trace_application, request)
    with _errors():
        return await asyncio.to_thread(application.snapshot, run_id)


@router.post("/runs/{run_id}/investigations", response_model=TraceInvestigationView, status_code=202)
async def create_trace_for_run(run_id: str, body: ManualInvestigationCommand, request: Request):
    _request_key(request)
    application = await asyncio.to_thread(get_trace_application, request)
    with _errors():
        await run_drained_write("Trace manual registration", application.register_run, (TraceConflictError, TraceApplicationError, SocServiceNotFoundError), run_id, manual=body.manual)
        await application.dispatcher.start()
        return await asyncio.to_thread(application.snapshot, run_id)


async def _operate(investigation_id: str, operation: str, body: TraceOperationCommand, request: Request):
    key = _request_key(request)
    application = await asyncio.to_thread(get_trace_application, request)
    with _errors():
        record = await run_drained_write("Trace operation", application.service.operate, (TraceConflictError,), investigation_id, operation, expected_version=body.expected_version, request_id=key)
        await application.dispatcher.start()
        if hasattr(record, "run_id"):
            return await asyncio.to_thread(application.snapshot, record.run_id)
        return record


@router.post("/investigations/{investigation_id}/cancel", status_code=202)
async def cancel_trace(investigation_id: str, body: TraceOperationCommand, request: Request):
    return await _operate(investigation_id, "cancel", body, request)


@router.post("/investigations/{investigation_id}/resume", status_code=202)
async def resume_trace(investigation_id: str, body: TraceOperationCommand, request: Request):
    return await _operate(investigation_id, "resume", body, request)
