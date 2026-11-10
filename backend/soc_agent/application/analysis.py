"""Shared composition root for the persisted SOC analysis service."""

from __future__ import annotations

import os
from dataclasses import asdict

from deerflow.config import get_app_config
from soc_agent.application.memory import build_soc_memory_profile_registry
from soc_agent.automation import load_soc_automation_policy
from soc_agent.contracts import LLMAnalysisRequest, MemoryPatternDataClass
from soc_agent.contracts.analysis_options import SocAnalysisExecutionOptions
from soc_agent.core import (
    DeterministicAnalysisRuntime,
    SocAnalysisService,
    SocAuthorizedActivityService,
    SocAutomationService,
    SocMemoryEvolutionService,
    SocMemoryPatternPostAnalysisObserver,
    SocMemoryPatternService,
    SocMemoryService,
    SocNormalizationMaintenanceService,
    SocTenantPolicyEvaluationService,
)
from soc_agent.core.direct_resolution import SocDirectResolutionService
from soc_agent.db import SqlAlchemyAlertRepository
from soc_agent.integrations.pingan.knowledge import load_pingan_tenant_knowledge_profiles
from soc_agent.knowledge import (
    CompositeAnalysisRequestEnricher,
    TenantKnowledgeAnalysisRequestEnricher,
)
from soc_agent.llm import (
    SocLLMSettings,
    build_configured_analysis_nodes,
    build_configured_chat_client,
)
from soc_agent.llm.normalization import JsonLLMNormalizationReviewer
from soc_agent.memory import ConfirmedMemoryAnalysisRequestEnricher
from soc_agent.memory.projection_audit import bind_memory_profile
from soc_agent.protocols import (
    AnalysisRequestEnricher,
    PostAnalysisObserver,
    SocActionAdapterRegistryPort,
    TenantPolicySignalProvider,
)
from soc_agent.tenant_policy import (
    LLMTenantPolicyAdvisor,
    StaticTenantPolicyResolver,
    load_tenant_disposition_policies,
)
from soc_agent.utils.hashing import stable_hash


def build_soc_analysis_service(
    repository: SqlAlchemyAlertRepository | None = None,
    *,
    settings: SocLLMSettings | None = None,
    action_adapter_registry: SocActionAdapterRegistryPort | None = None,
    memory_environment: str | None = None,
    runtime_environment: str | None = None,
    pattern_observation_enabled: bool | None = None,
    execute_authorized_actions: bool | None = None,
    execution_options: SocAnalysisExecutionOptions | None = None,
    memory_record_ids: frozenset[str] | None = None,
    facts_only: bool = False,
) -> SocAnalysisService:
    """Build the one analysis service shared by CLI and offline batch entry points."""

    resolved_settings = settings or SocLLMSettings.from_env()
    resolved_environment = _resolve_runtime_environment(
        memory_environment=memory_environment,
        runtime_environment=runtime_environment,
    )
    assist_mode = execution_options.normalization_review_mode if execution_options is not None else os.environ.get("SOC_NORMALIZATION_ASSIST_MODE", "off").strip().lower()
    if assist_mode not in {"off", "shadow", "apply"}:
        raise ValueError("SOC_NORMALIZATION_ASSIST_MODE must be off, shadow or apply")
    maintenance = (
        SocNormalizationMaintenanceService(
            baseline_repository=repository,
            issue_repository=repository,
        )
        if repository is not None and not facts_only
        else None
    )
    post_analysis_observers = (
        ()
        if facts_only
        else _build_post_analysis_observers(
            repository,
            settings=resolved_settings,
            action_adapter_registry=action_adapter_registry,
            runtime_environment=resolved_environment,
            pattern_observation_enabled=pattern_observation_enabled,
            execute_authorized_actions=execute_authorized_actions,
            execution_options=execution_options,
        )
    )
    analysis_request_enricher = (
        _build_fact_request_enricher(environment=resolved_environment, normalization_review_mode=assist_mode)
        if facts_only
        else _build_analysis_request_enricher(
            repository,
            memory_environment=resolved_environment,
            memory_record_ids=memory_record_ids,
            normalization_review_mode=assist_mode,
        )
    )
    reviewer = None
    analyzer = role_verifier = None
    if assist_mode != "off":
        if resolved_settings.mode != "llm":
            raise ValueError("SOC_NORMALIZATION_ASSIST_MODE requires SOC_ANALYZER_MODE=llm")
        config = get_app_config()
        client, model_name = build_configured_chat_client(settings=resolved_settings, app_config=config)
        if not facts_only:
            analyzer, role_verifier = build_configured_analysis_nodes(settings=resolved_settings, app_config=config, client=client)
        reviewer = JsonLLMNormalizationReviewer(
            client=client,
            model_name=model_name,
            mode=assist_mode,
            configuration_hash=stable_hash({"config": config.model_dump(mode="json"), "settings": asdict(resolved_settings)}),
            sensitive_evidence_mode=resolved_settings.sensitive_evidence_mode,
            reference_validation_enabled=_strict_env_bool("SOC_NORMALIZATION_REFERENCE_VALIDATION_ENABLED", default=False),
        )
    elif not facts_only:
        analyzer, role_verifier = build_configured_analysis_nodes(settings=resolved_settings)
    direct_resolution = None
    if not facts_only and _strict_env_bool("SOC_DIRECT_RESOLUTION_ENABLED", default=True):
        profiles = build_soc_memory_profile_registry(normalization_review_mode=assist_mode)
        direct_resolution = SocDirectResolutionService(
            tenant_policy_service=next((observer for observer in post_analysis_observers if isinstance(observer, SocTenantPolicyEvaluationService)), None),
            memory_service=SocMemoryService(record_repository=repository, profile_registry=profiles, retrieval_record_ids=memory_record_ids) if repository is not None else None,
            profile_registry=profiles,
            environment=resolved_environment,
        )
    return SocAnalysisService(
        runtime=DeterministicAnalysisRuntime(
            analyzer=analyzer,
            role_verifier=role_verifier,
            normalization_reviewer=reviewer,
            direct_resolution=direct_resolution,
            execution_options=execution_options,
            analysis_request_enricher=analysis_request_enricher,
            sensitive_evidence_mode=resolved_settings.sensitive_evidence_mode,
            facts_only=facts_only,
        ),
        repository=repository,
        summary_repository=repository,
        audit_repository=repository,
        review_queue_repository=repository,
        analysis_persistence=repository,
        normalization_maintenance_monitor=maintenance,
        post_analysis_observers=post_analysis_observers,
    )


def _build_fact_request_enricher(*, environment: str | None, normalization_review_mode: str) -> AnalysisRequestEnricher:
    """Bind deterministic matching features without retrieving approved answers."""

    profiles = build_soc_memory_profile_registry(normalization_review_mode=normalization_review_mode)

    def enrich(request: LLMAnalysisRequest) -> LLMAnalysisRequest:
        if environment is not None:
            request = request.model_copy(update={"environment": environment})
        return bind_memory_profile(request, profiles.resolve_request(request))

    return enrich


def _build_analysis_request_enricher(
    repository: SqlAlchemyAlertRepository | None,
    *,
    memory_environment: str | None,
    memory_record_ids: frozenset[str] | None = None,
    normalization_review_mode: str | None = None,
) -> CompositeAnalysisRequestEnricher:
    enrichers = [
        TenantKnowledgeAnalysisRequestEnricher(
            load_pingan_tenant_knowledge_profiles(),
        )
    ]
    if repository is not None:
        profile_registry = build_soc_memory_profile_registry(normalization_review_mode=normalization_review_mode)
        enrichers.append(
            ConfirmedMemoryAnalysisRequestEnricher(
                SocMemoryService(
                    record_repository=repository,
                    profile_registry=profile_registry,
                    retrieval_record_ids=memory_record_ids,
                ),
                profile_registry=profile_registry,
                environment=memory_environment,
            )
        )
    return CompositeAnalysisRequestEnricher(enrichers)


def _resolve_memory_environment(explicit: str | None) -> str | None:
    candidates = {
        value.strip().casefold()
        for value in (
            explicit,
            os.environ.get("SOC_MEMORY_ENVIRONMENT"),
            os.environ.get("SOC_TENANT_POLICY_ENVIRONMENT"),
            os.environ.get("SOC_AUTOMATION_ENVIRONMENT"),
        )
        if value is not None and value.strip()
    }
    if len(candidates) > 1:
        raise ValueError("SOC memory, tenant-policy and automation environments must match")
    return next(iter(candidates), None)


def _resolve_runtime_environment(
    *,
    memory_environment: str | None,
    runtime_environment: str | None,
) -> str | None:
    """Resolve one environment for every scoped component in a service instance."""

    if runtime_environment is None:
        return _resolve_memory_environment(memory_environment)
    resolved = runtime_environment.strip().casefold()
    if not resolved:
        raise ValueError("runtime_environment must not be blank")
    if memory_environment is not None and memory_environment.strip().casefold() != resolved:
        raise ValueError("memory_environment and runtime_environment must match")
    return resolved


def _build_post_analysis_observers(
    repository: SqlAlchemyAlertRepository | None,
    *,
    settings: SocLLMSettings,
    action_adapter_registry: SocActionAdapterRegistryPort | None = None,
    runtime_environment: str | None = None,
    pattern_observation_enabled: bool | None = None,
    execute_authorized_actions: bool | None = None,
    execution_options: SocAnalysisExecutionOptions | None = None,
) -> tuple[PostAnalysisObserver, ...]:
    observers: list[PostAnalysisObserver] = []
    tenant_policy_enabled = (
        execution_options.tenant_policy_enabled
        if execution_options is not None
        else _strict_env_bool(
            "SOC_TENANT_POLICY_ENABLED",
            default=False,
        )
    )
    policy_path = os.environ.get("SOC_TENANT_DISPOSITION_POLICY_PATH", "").strip()
    tenant_environment = (
        runtime_environment
        or os.environ.get(
            "SOC_TENANT_POLICY_ENVIRONMENT",
            "",
        ).strip()
    )
    advisor_mode = (
        os.environ.get(
            "SOC_TENANT_POLICY_ADVISOR_MODE",
            "off",
        )
        .strip()
        .casefold()
    )
    if advisor_mode not in {"off", "llm"}:
        raise ValueError("SOC_TENANT_POLICY_ADVISOR_MODE must be 'off' or 'llm'")
    advisor_skill_path = os.environ.get(
        "SOC_TENANT_POLICY_SKILL_PATH",
        "",
    ).strip()
    if execution_options is not None:
        advisor_mode = "llm" if execution_options.tenant_policy_advisor_enabled else "off"
    if execution_options is None and advisor_mode == "off" and advisor_skill_path:
        raise ValueError("SOC_TENANT_POLICY_SKILL_PATH requires SOC_TENANT_POLICY_ADVISOR_MODE=llm")
    if advisor_mode == "llm" and not tenant_policy_enabled:
        raise ValueError("SOC_TENANT_POLICY_ADVISOR_MODE=llm requires SOC_TENANT_POLICY_ENABLED=true")
    if execution_options is None and policy_path and not tenant_policy_enabled:
        raise ValueError("SOC_TENANT_DISPOSITION_POLICY_PATH is configured but SOC_TENANT_POLICY_ENABLED is false")
    if tenant_policy_enabled:
        if repository is None:
            raise ValueError("SOC tenant policy evaluation requires persisted analysis repository")
        if not policy_path:
            raise ValueError("SOC_TENANT_DISPOSITION_POLICY_PATH is required when SOC_TENANT_POLICY_ENABLED=true")
        if not tenant_environment:
            raise ValueError("SOC_TENANT_POLICY_ENVIRONMENT is required when SOC_TENANT_DISPOSITION_POLICY_PATH is configured")
        advisor = None
        if advisor_mode == "llm":
            if not advisor_skill_path:
                raise ValueError("SOC_TENANT_POLICY_SKILL_PATH is required when SOC_TENANT_POLICY_ADVISOR_MODE=llm")
            advisor_settings = settings.with_overrides(
                mode="llm",
                model_name=(os.environ.get("SOC_TENANT_POLICY_MODEL", "").strip() or settings.model_name),
            )
            advisor_client, advisor_model_name = build_configured_chat_client(
                settings=advisor_settings,
            )
            advisor = LLMTenantPolicyAdvisor(
                client=advisor_client,
                model_name=advisor_model_name,
                skill_path=advisor_skill_path,
            )
        policies = load_tenant_disposition_policies(policy_path)
        signal_providers = build_configured_tenant_policy_signal_providers(enabled=execution_options.tenant_policy_signal_providers_enabled) if execution_options is not None else build_configured_tenant_policy_signal_providers()
        observers.append(
            SocTenantPolicyEvaluationService(
                policy_resolver=StaticTenantPolicyResolver(policies),
                repository=repository,
                environment=tenant_environment,
                authorized_activity_service=SocAuthorizedActivityService(repository=repository),
                event_timezone=os.environ.get("SOC_TENANT_POLICY_EVENT_TIMEZONE") or None,
                advisor=advisor,
                signal_providers=signal_providers,
            )
        )
    elif execution_options is None and _strict_env_bool(
        "SOC_PINGAN_SOFTWARE_PATH_FAST_POLICY_ENABLED",
        default=False,
    ):
        raise ValueError("SOC_PINGAN_SOFTWARE_PATH_FAST_POLICY_ENABLED requires SOC_TENANT_POLICY_ENABLED=true")

    automation_path = os.environ.get("SOC_AUTOMATION_POLICY_PATH", "").strip()
    if repository is not None:
        automation_environment = (
            runtime_environment
            or os.environ.get(
                "SOC_AUTOMATION_ENVIRONMENT",
                "",
            ).strip()
        )
        if automation_path and not automation_environment:
            raise ValueError("SOC_AUTOMATION_ENVIRONMENT is required when SOC_AUTOMATION_POLICY_PATH is configured")
        if automation_environment and tenant_environment and automation_environment.casefold() != tenant_environment.casefold():
            raise ValueError("SOC automation and tenant policy environments must match")
        environment = automation_environment or tenant_environment or "default"
        execute_actions = (
            execute_authorized_actions
            if execute_authorized_actions is not None
            else _strict_env_bool(
                "SOC_AUTOMATION_EXECUTE_AUTHORIZED_ACTIONS",
                default=False,
            )
        )
        if execute_actions and not automation_path:
            raise ValueError("SOC_AUTOMATION_EXECUTE_AUTHORIZED_ACTIONS requires SOC_AUTOMATION_POLICY_PATH")
        observers.append(
            SocAutomationService(
                repository=repository,
                policy=(load_soc_automation_policy(automation_path) if automation_path else None),
                environment=environment,
                memory_repository=repository,
                tenant_policy_repository=repository,
                tenant_policy_application_enabled=tenant_policy_enabled,
                action_adapter_registry=action_adapter_registry,
                execute_authorized_actions=execute_actions,
            )
        )
        observers.append(
            SocMemoryEvolutionService(
                repository=repository,
                memory_record_repository=repository,
                automation_repository=repository,
                mutation_audit_repository=repository,
                mutation_uow=repository,
            )
        )
    elif automation_path or tenant_policy_enabled:
        raise ValueError("SOC automation and Memory evolution require persisted analysis repository")

    observe_patterns = (
        pattern_observation_enabled
        if pattern_observation_enabled is not None
        else _strict_env_bool(
            "SOC_MEMORY_PATTERN_OBSERVATION_ENABLED",
            default=False,
        )
    )
    if observe_patterns:
        if repository is None:
            raise ValueError("SOC Memory pattern observation requires persisted analysis repository")
        if not runtime_environment:
            raise ValueError("SOC Memory pattern observation requires an explicit runtime environment")
        data_class_value = os.environ.get("SOC_MEMORY_PATTERN_DATA_CLASS", "").strip().casefold()
        if not data_class_value:
            raise ValueError("SOC_MEMORY_PATTERN_DATA_CLASS is required when pattern observation is enabled")
        try:
            data_class = MemoryPatternDataClass(data_class_value)
        except ValueError as exc:
            raise ValueError("SOC_MEMORY_PATTERN_DATA_CLASS must be 'simulation' or 'operational'") from exc
        observers.append(
            SocMemoryPatternPostAnalysisObserver(
                service=SocMemoryPatternService(
                    repository=repository,
                    candidate_repository=repository,
                    profile_registry=build_soc_memory_profile_registry(normalization_review_mode=execution_options.normalization_review_mode if execution_options is not None else None),
                ),
                environment=runtime_environment,
                data_class=data_class,
            )
        )
    # Register an optional persisted follow-up after existing effective decisions.
    # This observer never waits for its selector, HTTP request, or report.
    from soc_agent.application.trace_investigations import build_trace_post_analysis_observer

    trace_observer = build_trace_post_analysis_observer(repository, environment=runtime_environment)
    if trace_observer is not None:
        observers.append(trace_observer)
    return tuple(observers)


def _strict_env_bool(name: str, *, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    normalized = raw.strip().casefold()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be a strict boolean")


def build_configured_tenant_policy_signal_providers(*, enabled: bool | None = None) -> tuple[TenantPolicySignalProvider, ...]:
    """Build optional tenant integration providers without changing Runtime."""

    use_providers = (
        enabled
        if enabled is not None
        else _strict_env_bool(
            "SOC_PINGAN_SOFTWARE_PATH_FAST_POLICY_ENABLED",
            default=False,
        )
    )
    if not use_providers:
        return ()
    from soc_agent.integrations.pingan.software_path_policy import (
        PingAnSoftwarePathPolicySignalProvider,
    )

    return (PingAnSoftwarePathPolicySignalProvider.from_env(),)


__all__ = [
    "build_configured_tenant_policy_signal_providers",
    "build_soc_analysis_service",
]
