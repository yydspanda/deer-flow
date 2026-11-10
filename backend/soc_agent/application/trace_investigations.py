"""SOC composition for optional, durable, post-analysis Trace investigation."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from collections.abc import Mapping
from dataclasses import replace
from threading import Event, Lock, Thread
from uuid import uuid4

from soc_agent.integrations.trace_agent.config import TraceClientSettings, TraceDispatchSettings
from soc_agent.integrations.trace_agent.handoff import TraceTaskBinding

logger = logging.getLogger(__name__)
_BUILD_LOCK = Lock()


class TraceApplicationError(ValueError):
    pass


def load_trace_dispatch_settings(env: Mapping[str, str]) -> TraceDispatchSettings:
    """Only the deployment caller chooses the environment mapping."""

    def boolean(name, default=False):
        raw = env.get(name, str(default)).strip().lower()
        if raw not in {"true", "false", "1", "0"}:
            raise ValueError(f"{name} must be a boolean")
        return raw in {"true", "1"}

    try:
        capabilities = json.loads(env.get("SOC_TRACE_CAPABILITIES_JSON", "[]"))
        return TraceDispatchSettings(
            enabled=boolean("SOC_TRACE_DISPATCH_ENABLED"),
            automatic_enabled=boolean("SOC_TRACE_AUTOMATIC_ENABLED"),
            mode=env.get("SOC_TRACE_MODE", "mock"),
            environment=env.get("SOC_TRACE_ENVIRONMENT") or env.get("SOC_AUTOMATION_ENVIRONMENT", "dev"),
            scope=env.get("SOC_TRACE_SCOPE", "default"),
            sampling_probability=float(env.get("SOC_TRACE_SAMPLING_PROBABILITY", ".3")),
            daily_limit=int(env.get("SOC_TRACE_DAILY_LIMIT", "100")),
            max_in_flight=int(env.get("SOC_TRACE_MAX_IN_FLIGHT", "2")),
            wait_timeout_seconds=int(env.get("SOC_TRACE_WAIT_TIMEOUT_SECONDS", "3600")),
            tick_seconds=float(env.get("SOC_TRACE_TICK_SECONDS", "2")),
            selector_model_name=env.get("SOC_TRACE_SELECTOR_MODEL") or None,
            capabilities=capabilities,
        )
    except (ValueError, TypeError):
        raise ValueError("Invalid SOC Trace deployment settings") from None


class _ConfiguredSelector:
    """Defer model composition until a worker actually needs semantic selection."""

    def __init__(self, settings):
        self.settings = settings
        self._selector = None
        self._lock = Lock()

    def select(self, outcome, capabilities):
        if not capabilities or not (outcome.evidence_gaps or outcome.next_steps):
            return []
        with self._lock:
            if self._selector is None:
                from deerflow.config import get_app_config
                from soc_agent.integrations.trace_agent.selector import JsonLLMTraceQuestionSelector
                from soc_agent.llm import SocLLMSettings, build_configured_chat_client

                configured = SocLLMSettings.from_env()
                if self.settings.selector_model_name:
                    configured = configured.with_overrides(model_name=self.settings.selector_model_name)
                configured = replace(configured, call_timeout_seconds=min(configured.call_timeout_seconds, 120), output_retry_attempts=0, output_fallback_model_name=None)
                current_config = get_app_config()
                # Normal validation rebuilds model-name indexes for this local copy.
                selector_config = type(current_config).model_validate(
                    {**current_config.model_dump(round_trip=True), "models": [model.model_copy(update={"max_retries": 0, "timeout": configured.call_timeout_seconds}) for model in current_config.models]}
                )
                client, name = build_configured_chat_client(settings=configured, app_config=selector_config, run_name="soc_trace_question_selection", trace_tags=("soc-agent", "trace-question-selection"))
                self._selector = JsonLLMTraceQuestionSelector(client=client, model_name=name)
        return self._selector.select(outcome, capabilities)


class TraceInvestigationDispatcher:
    """One owned asynchronous worker; headless composition can host its own loop."""

    def __init__(self, service, *, interval_seconds=2.0, close=None):
        self.service = service
        self.interval_seconds = interval_seconds
        self._close = close
        self._task = None
        self._thread = None
        self._loop = None
        self._stop = None
        self._stop_requested = Event()
        self._start_lock = Lock()

    @property
    def is_running(self):
        return bool((self._thread and self._thread.is_alive()) or (self._task and not self._task.done()))

    async def start(self):
        with self._start_lock:
            if self.is_running:
                return
            self._stop_requested.clear()
            self._loop = asyncio.get_running_loop()
            self._stop = asyncio.Event()
            self._task = self._loop.create_task(self._run(), name="soc-trace-dispatcher")

    def start_background(self):
        with self._start_lock:
            if self.is_running:
                return
            self._stop_requested.clear()

            def run():
                async def host():
                    self._loop = asyncio.get_running_loop()
                    self._stop = asyncio.Event()
                    await self._run()

                asyncio.run(host())

            self._thread = Thread(target=run, name="soc-trace-dispatcher", daemon=True)
            self._thread.start()

    async def _run(self):
        try:
            while not self._stop_requested.is_set() and not self._stop.is_set():
                try:
                    await self.service.tick()
                except Exception as exc:
                    logger.warning("Trace dispatcher tick failed (%s); durable work retained", type(exc).__name__)
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=self.interval_seconds)
                except TimeoutError:
                    pass
        finally:
            if self._close is not None:
                await self._close()

    async def stop(self):
        self._stop_requested.set()
        if self._loop is not None and not self._loop.is_closed() and self._stop is not None:
            self._loop.call_soon_threadsafe(self._stop.set)
        if self._thread is not None:
            await asyncio.to_thread(self._thread.join)
            self._thread = None
        elif self._task is not None:
            from deerflow.utils.file_io import await_drained

            await await_drained(self._task)
        self._task = None


class TraceInvestigationApplication:
    def __init__(self, *, repository, review_service, service, settings: TraceDispatchSettings, dispatcher=None):
        self.repository = repository
        self.review_service = review_service
        self.service = service
        self.settings = settings
        self.dispatcher = dispatcher or TraceInvestigationDispatcher(service, interval_seconds=settings.tick_seconds)

    def register_run(self, run_id: str, *, manual=False):
        context = self.review_service.get_alert_investigation_context(run_id)
        if not _complete_initial_run(context.run):
            raise TraceApplicationError("initial_analysis_not_complete")
        if context.operator_outcome is None:
            raise TraceApplicationError("missing_effective_outcome")
        binding = self.binding_for_run(context.run)
        return self.service.register(context.run, context.operator_outcome, binding, manual=manual)

    def binding_for_run(self, run):
        existing = self.service.get_for_run(run.run_id)
        task_id = existing.task_id if existing is not None else None
        if task_id is None:
            store = self.repository.trace_investigations()
            resolver = getattr(store, "resolve_business_task", None)
            task_id = resolver(run.run_id) if resolver else None
        if task_id is None:
            if self.settings.environment.casefold() != "dev":
                raise TraceApplicationError("missing_business_task")
            task_id = str(uuid4())  # An explicitly registered public task, not a Run alias.
        tenant = run.llm_analysis_request.tenant_id if run.llm_analysis_request else None
        tenant = tenant or (run.normalized_alert.tenant_id if run.normalized_alert else None)
        if not tenant:
            raise TraceApplicationError("missing_tenant_binding")
        return TraceTaskBinding(task_id=task_id, run_id=run.run_id, alert_id=run.alert_id, tenant_id=tenant, environment=self.settings.environment)

    def snapshot(self, run_id):
        result = self.service.snapshot(run_id)
        try:
            context = self.review_service.get_alert_investigation_context(run_id)
            if not _complete_initial_run(context.run):
                raise TraceApplicationError("initial_analysis_not_complete")
            self.binding_for_run(context.run)
            can_manual = self.settings.enabled and (result.can_manual if hasattr(result, "can_manual") else result.get("can_manual", False))
        except TraceApplicationError:
            can_manual = False
        if hasattr(result, "model_copy"):
            return result.model_copy(update={"can_manual": can_manual})
        return {**result, "can_manual": can_manual}


class TracePostAnalysisObserver:
    """The persisted initial answer never waits for selection or HTTP."""

    def __init__(self, application):
        self.application = application

    def observe(self, run, *, context):
        if self.application.settings.automatic_enabled and _complete_initial_run(run):
            self.application.register_run(run.run_id, manual=False)


def _complete_initial_run(run):
    return run.status in {"success", "needs_review", "replayed"} and (run.analysis is not None or run.direct_resolution is not None)


def _trace_client(settings, env):
    """Both modes consume an explicitly configured external HTTP service."""

    from soc_agent.integrations.trace_agent.client import TraceClient

    configured = TraceClientSettings.from_env(env)
    if not configured.enabled:
        raise ValueError(f"{settings.mode.title()} Trace dispatch requires SOC_TRACE_AGENT_ENABLED=true")
    return TraceClient(configured)


def build_trace_investigation_application(repository, *, settings=None, review_service=None, env=None, selector=None, client=None):
    environment = dict(os.environ if env is None else env)
    settings = settings or load_trace_dispatch_settings(environment)
    from soc_agent.core import SocReviewService
    from soc_agent.core.trace_investigations import TraceInvestigationService

    with _BUILD_LOCK:
        existing = getattr(repository, "_soc_trace_application", None)
        if existing is not None:
            return existing
        review_service = review_service or SocReviewService(
            repository=repository,
            summary_repository=repository,
            audit_repository=repository,
            review_queue_repository=repository,
            automation_repository=repository,
            external_disposition_repository=repository,
        )
        client = client or (_trace_client(settings, environment) if settings.enabled else None)
        service = TraceInvestigationService(repository=repository, settings=settings, selector=selector or _ConfiguredSelector(settings), client=client)
        dispatcher = TraceInvestigationDispatcher(service, interval_seconds=settings.tick_seconds, close=client.aclose if client is not None else None)
        application = TraceInvestigationApplication(repository=repository, review_service=review_service, service=service, settings=settings, dispatcher=dispatcher)
        repository._soc_trace_application = application
        return application


def build_trace_post_analysis_observer(repository, *, environment=None):
    if repository is None:
        return None
    try:
        settings = load_trace_dispatch_settings(os.environ)
        if not settings.enabled or not settings.automatic_enabled:
            return None
        if environment and settings.environment.casefold() != environment.casefold():
            raise ValueError("Trace environment must match the initial-analysis environment")
        application = build_trace_investigation_application(repository, settings=settings)
        application.dispatcher.start_background()
        return TracePostAnalysisObserver(application)
    except Exception as exc:
        logger.warning("Trace registration unavailable (%s); initial analysis unaffected", type(exc).__name__)
        return None
