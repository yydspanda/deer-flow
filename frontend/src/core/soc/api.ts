import { fetch } from "@/core/api/fetcher";
import { getBackendBaseURL } from "@/core/config";

import type {
  SocCorpusBatchRetryCommand,
  SocCorpusBatchRetryResult,
  SocCorpusBatchState,
  SocCorpusQuickCommand,
  SocCorpusQuickState,
} from "./corpus-experiments";
import type {
  SocCorpusExperiment,
  SocCorpusExperimentConfiguration,
  SocCorpusConcurrency,
  SocCorpusRound,
  SocCorpusRoundBrief,
  SocCorpusRoundCommand,
  SocCorpusRoundProgress,
  SocCorpusRoundResults,
  SocCorpusRoundComparison,
} from "./corpus-experiments";
import type {
  SocMemoryDraftContent,
  SocMemoryWorkingDraft,
  SocMemoryWorkingDraftView,
} from "./memory-working-draft";
import type { SocTraceRunView } from "./trace";
import type {
  SocAgentActionResult,
  SocAgentApprovalGrant,
  SocAgentApprovalRequest,
  SocAgentApprovalRequestStatus,
  SocAgentApprovedActionCommand,
  SocAlertAttentionLevel,
  SocAlertInvestigationContext,
  SocAlertResult,
  SocAlertResultListResponse,
  SocAnalysisRun,
  SocCorpusBatch,
  SocCorpusWorkbenchActivity,
  SocCorpusGroupPage,
  SocAnalysisExecutionOptions,
  SocCorpusWorkbenchAuditBundle,
  SocCorpusWorkbenchExecution,
  SocCorpusWorkbenchQuery,
  SocCorpusWorkbenchStartResult,
  SocCorpusWorkbenchState,
  SocDispositionOutcomeApplyResult,
  SocDispositionOutcomeRecordRequest,
  SocDispositionSampleManifestListResponse,
  SocDispositionSampleReviewInbox,
  SocEffectivenessSnapshot,
  SocRuleEffectivenessDetail,
  SocApprovalGrantRequest,
  SocApprovalResolutionRequest,
  SocApprovalRequestListResponse,
  SocInvestigationContext,
  SocLeadAgentConclusionAcceptanceRequest,
  SocMemoryCandidate,
  SocMemoryBusinessLessonDraft,
  SocMemoryBusinessLessonDraftRequest,
  SocMemoryCandidateListResponse,
  SocMemoryCandidateReviewRequest,
  SocMemoryGovernancePreview,
  SocMemoryScopeOptions,
  SocMemoryScopeBoundaries,
  SocVerdict,
  SocMemoryCandidateReviewResult,
  SocMemoryCandidateStatus,
  SocMemoryCandidateReviewStage,
  SocMemoryCandidateSupersessionRequest,
  SocMemoryCandidateSupersessionResult,
  SocMemoryCenterOverview,
  SocMemoryCenterPatternDetail,
  SocMemoryFutureUseState,
  SocMemoryQuery,
  SocMemoryLineageReport,
  SocMemoryPatternStageFilter,
  SocMemoryRecord,
  SocMemoryRecordListResponse,
  SocMemoryRecordMatchTestRequest,
  SocMemoryRecordMatchTestResult,
  SocMemoryRecordStatus,
  SocMemoryRevisionCandidateCreateRequest,
  SocMemoryRevisionCandidateCreateResult,
  SocMemoryRetrievalActivationRequest,
  SocMemoryRetrievalActivationResult,
  SocMemoryRetrievalResult,
  SocMemoryRunPromotionRequest,
  SocMemoryRunPromotionResult,
  SocMemoryWorkbenchProcessResult,
  SocMemoryWorkbenchState,
  SocNormalizationBaselineListResponse,
  SocNormalizationIssueListResponse,
  SocNormalizationIssueStatus,
  SocNormalizationIssueUpdateRequest,
  SocNormalizationMaintenanceIssue,
  SocNormalizationOperationsMetrics,
  SocNormalizationSchemaBaseline,
  SocOperationsSnapshot,
  SocRequestContext,
  SocReviewCloseRequest,
  SocReviewCorrectionRequest,
  SocReviewQueueItem,
  SocReviewQueueListResponse,
  SocReviewNoteResult,
  SocReviewQueueStatus,
} from "./types";

export const SOC_API_VERSION = "1";

interface SocApiProblemDetails {
  schema_version?: string;
  code?: string;
  detail?: string;
  request_id?: string;
  trace_id?: string;
  retryable?: boolean;
}

export class SocApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly requestId: string | null,
    readonly traceId: string | null,
    readonly retryable: boolean,
  ) {
    super(message);
    this.name = "SocApiError";
  }
}

function createRequestId(prefix: string) {
  const randomId = globalThis.crypto?.randomUUID?.();
  if (randomId) return `${prefix}-${randomId}`;
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
}

export function createSocIdempotencyKey() {
  return createRequestId("soc-idem");
}

function buildSocHeaders(
  context: SocRequestContext | undefined,
  {
    json = false,
    stateChanging = false,
  }: {
    json?: boolean;
    stateChanging?: boolean;
  } = {},
) {
  const headers = new Headers();
  if (json) {
    headers.set("Content-Type", "application/json");
  }
  headers.set("X-Request-Id", context?.requestId ?? createRequestId("soc-req"));
  if (!context) {
    return headers;
  }
  if (context.actorId) {
    headers.set("x-soc-actor-id", context.actorId);
  }
  if (context.surface) {
    headers.set("x-soc-surface", context.surface);
  }
  headers.set("x-trace-id", context.traceId ?? createRequestId("soc-trace"));
  if (stateChanging) {
    headers.set(
      "idempotency-key",
      context.idempotencyKey ?? createSocIdempotencyKey(),
    );
  }
  return headers;
}

async function readJson<T>(response: Response, fallbackMessage: string) {
  const responseVersion = response.headers.get("X-SOC-API-Version");
  if (responseVersion && responseVersion !== SOC_API_VERSION) {
    throw new SocApiError(
      `Unsupported SOC API version: ${responseVersion}`,
      response.status,
      "soc.unsupported_api_version",
      response.headers.get("X-Request-Id"),
      response.headers.get("X-Trace-Id"),
      false,
    );
  }
  if (!response.ok) {
    const body = (await response
      .json()
      .catch(() => ({}))) as SocApiProblemDetails;
    const detail = typeof body.detail === "string" ? body.detail : null;
    throw new SocApiError(
      detail ?? `${fallbackMessage}: ${response.statusText}`,
      response.status,
      body.code ?? "soc.http_error",
      body.request_id ?? response.headers.get("X-Request-Id"),
      body.trace_id ?? response.headers.get("X-Trace-Id"),
      body.retryable ?? response.status >= 500,
    );
  }
  return response.json() as Promise<T>;
}

export async function getSocOperationsSnapshot(
  context?: SocRequestContext,
): Promise<SocOperationsSnapshot> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/operations/snapshot`,
    { headers: buildSocHeaders(context) },
  );
  return readJson<SocOperationsSnapshot>(
    response,
    "Failed to load SOC operations snapshot",
  );
}

async function corpusExperimentRequest<T>(
  path: string,
  body?: unknown,
  idempotencyKey?: string,
): Promise<T> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/dev/corpus-workbench/${path}`,
    {
      method: body === undefined ? "GET" : "POST",
      headers: buildSocHeaders(
        { surface: "web", idempotencyKey },
        { json: body !== undefined, stateChanging: body !== undefined },
      ),
      body: body === undefined ? undefined : JSON.stringify(body),
    },
  );
  return readJson<T>(response, "批次验证请求失败");
}

export const getSocCorpusExperiments = (offset = 0) =>
  corpusExperimentRequest<SocCorpusExperiment[]>(
    `experiments?limit=50&offset=${offset}`,
  );
export const getSocCorpusExperimentConfiguration = (
  batch?: "learning" | "validation",
) =>
  corpusExperimentRequest<SocCorpusExperimentConfiguration>(
    `experiments/configuration${batch ? `?batch=${batch}` : ""}`,
  );
export const updateSocCorpusConcurrency = (maxConcurrency: number) =>
  corpusExperimentRequest<SocCorpusConcurrency>("experiments/concurrency", {
    max_concurrency: maxConcurrency,
  });
export const prepareSocCorpusExperiment = (
  experimentId: string,
  name: string,
) =>
  corpusExperimentRequest<SocCorpusExperiment>("experiments", {
    experiment_id: experimentId,
    name,
  });
export const getSocCorpusRounds = (
  experimentId: string,
  batch: "learning" | "validation",
  offset = 0,
) =>
  corpusExperimentRequest<SocCorpusRoundBrief[]>(
    `experiments/${encodeURIComponent(experimentId)}/rounds?batch=${batch}&limit=50&offset=${offset}`,
  );
export const createSocCorpusRound = (
  command: SocCorpusRoundCommand,
  key: string,
) => corpusExperimentRequest<SocCorpusRound>("rounds", command, key);
export const getSocCorpusRound = (roundId: string) =>
  corpusExperimentRequest<SocCorpusRoundProgress>(
    `rounds/${encodeURIComponent(roundId)}`,
  );
export const getSocCorpusRoundResults = (roundId: string, offset = 0) =>
  corpusExperimentRequest<SocCorpusRoundResults>(
    `rounds/${encodeURIComponent(roundId)}/results?limit=20&offset=${offset}`,
  );
export const getSocCorpusRoundComparison = (roundId: string, offset = 0) =>
  corpusExperimentRequest<SocCorpusRoundComparison>(
    `rounds/${encodeURIComponent(roundId)}/comparison?limit=20&offset=${offset}`,
  );
export const startSocCorpusRound = (
  roundId: string,
  options: { execution_limit?: number; concurrency?: number } = {},
) =>
  corpusExperimentRequest<SocCorpusRound>(
    `rounds/${encodeURIComponent(roundId)}/start`,
    options,
  );
export const pauseSocCorpusRound = (roundId: string) =>
  corpusExperimentRequest<SocCorpusRound>(
    `rounds/${encodeURIComponent(roundId)}/pause`,
    {},
  );
export const retrySocCorpusRound = (roundId: string) =>
  corpusExperimentRequest<{ retried: number; not_retryable: number }>(
    `rounds/${encodeURIComponent(roundId)}/retry-failed`,
    {},
  );

export async function getSocEffectivenessSnapshot(
  options: {
    windowDays?: number;
    tenantId?: string | null;
    sourceType?: string | null;
  } = {},
  context?: SocRequestContext,
): Promise<SocEffectivenessSnapshot> {
  const params = new URLSearchParams();
  params.set("window_days", String(options.windowDays ?? 30));
  if (options.tenantId) params.set("tenant_id", options.tenantId);
  if (options.sourceType) params.set("source_type", options.sourceType);
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/effectiveness/snapshot?${params.toString()}`,
    { headers: buildSocHeaders(context) },
  );
  return readJson<SocEffectivenessSnapshot>(
    response,
    "Failed to load SOC effectiveness snapshot",
  );
}

export async function getSocRuleEffectivenessDetail(
  groupKey: string,
  options: {
    windowDays?: number;
    tenantId?: string | null;
    sourceType?: string | null;
  } = {},
  context?: SocRequestContext,
): Promise<SocRuleEffectivenessDetail> {
  const params = new URLSearchParams();
  params.set("window_days", String(options.windowDays ?? 30));
  if (options.tenantId) params.set("tenant_id", options.tenantId);
  if (options.sourceType) params.set("source_type", options.sourceType);
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/effectiveness/rules/${encodeURIComponent(groupKey)}?${params.toString()}`,
    { headers: buildSocHeaders(context) },
  );
  return readJson<SocRuleEffectivenessDetail>(
    response,
    "Failed to load SOC rule effectiveness detail",
  );
}

export async function getSocMemoryWorkbenchState(
  context?: SocRequestContext,
): Promise<SocMemoryWorkbenchState> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/dev/memory-workbench`,
    { headers: buildSocHeaders(context) },
  );
  return readJson<SocMemoryWorkbenchState>(
    response,
    "Failed to load SOC Memory DEV workbench",
  );
}

export async function processSocMemoryWorkbenchAlert(
  alertId: string,
  context?: SocRequestContext,
): Promise<SocMemoryWorkbenchProcessResult> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/dev/memory-workbench/alerts/${encodeURIComponent(alertId)}/process`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { stateChanging: true }),
    },
  );
  return readJson<SocMemoryWorkbenchProcessResult>(
    response,
    "Failed to process SOC Memory DEV alert",
  );
}

export async function getSocCorpusWorkbenchState(
  query: SocCorpusWorkbenchQuery = {},
  context?: SocRequestContext,
): Promise<SocCorpusWorkbenchState> {
  const params = new URLSearchParams();
  if (query.batch) params.set("batch", query.batch);
  if (query.validationTier) params.set("validation_tier", query.validationTier);
  if (query.search?.trim()) params.set("search", query.search.trim());
  if (query.readiness) params.set("readiness", query.readiness);
  if (query.sourceType) params.set("source_type", query.sourceType);
  if (query.groupId) params.set("group_id", query.groupId);
  if (query.comparison) params.set("comparison", query.comparison);
  if (query.runStatus) params.set("run_status", query.runStatus);
  params.set("unprocessed_only", String(query.unprocessedOnly ?? false));
  if (query.focusAlertId) {
    params.set("focus_alert_id", query.focusAlertId);
  }
  params.set("limit", String(query.limit ?? 20));
  params.set("offset", String(query.offset ?? 0));
  if (query.includeGroupCatalog !== undefined) {
    params.set("include_group_catalog", String(query.includeGroupCatalog));
  }
  if (query.includeRehearsal !== undefined) {
    params.set("include_rehearsal", String(query.includeRehearsal));
  }
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/dev/corpus-workbench?${params.toString()}`,
    { headers: buildSocHeaders(context) },
  );
  return readJson<SocCorpusWorkbenchState>(
    response,
    "Failed to load SOC Corpus DEV workbench",
  );
}

export async function getSocCorpusGroups(
  search: string,
  offset: number,
  context?: SocRequestContext,
  selection: Pick<SocCorpusWorkbenchQuery, "batch" | "validationTier"> = {},
): Promise<SocCorpusGroupPage> {
  const params = new URLSearchParams({
    search,
    offset: String(offset),
    limit: "50",
  });
  if (selection.batch) params.set("batch", selection.batch);
  if (selection.validationTier)
    params.set("validation_tier", selection.validationTier);
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/dev/corpus-workbench/groups?${params}`,
    {
      headers: buildSocHeaders(context),
    },
  );
  return readJson<SocCorpusGroupPage>(response, "无法加载行为模式组");
}

export async function getSocCorpusWorkbenchActivity(
  context?: SocRequestContext,
): Promise<SocCorpusWorkbenchActivity> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/dev/corpus-workbench/activity`,
    { headers: buildSocHeaders(context) },
  );
  return readJson<SocCorpusWorkbenchActivity>(
    response,
    "Failed to load SOC corpus activity",
  );
}

export async function processSocCorpusWorkbenchAlert(
  alertId: string,
  context?: SocRequestContext,
  settings?: SocAnalysisExecutionOptions,
): Promise<SocCorpusWorkbenchStartResult> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/dev/corpus-workbench/alerts/${encodeURIComponent(alertId)}/process`,
    {
      method: "POST",
      headers: buildSocHeaders(context, {
        stateChanging: true,
        json: settings !== undefined,
      }),
      body: settings ? JSON.stringify({ settings }) : undefined,
    },
  );
  return readJson<SocCorpusWorkbenchStartResult>(
    response,
    "Failed to process SOC Corpus DEV alert",
  );
}

export async function getSocCorpusWorkbenchExecution(
  alertId: string,
  context?: SocRequestContext,
): Promise<SocCorpusWorkbenchExecution> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/dev/corpus-workbench/alerts/${encodeURIComponent(alertId)}/execution`,
    { headers: buildSocHeaders(context) },
  );
  return readJson<SocCorpusWorkbenchExecution>(
    response,
    "Failed to load SOC corpus execution",
  );
}

export async function getSocCorpusWorkbenchAudit(
  alertId: string,
  context?: SocRequestContext,
  runId?: string | null,
): Promise<SocCorpusWorkbenchAuditBundle> {
  const suffix = runId ? `?run_id=${encodeURIComponent(runId)}` : "";
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/dev/corpus-workbench/alerts/${encodeURIComponent(alertId)}/audit${suffix}`,
    { headers: buildSocHeaders(context) },
  );
  return readJson<SocCorpusWorkbenchAuditBundle>(
    response,
    "Failed to load SOC corpus audit bundle",
  );
}

export async function promoteSocRunToMemory(
  runId: string,
  request: SocMemoryRunPromotionRequest,
  context?: SocRequestContext,
): Promise<SocMemoryRunPromotionResult> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/runs/${encodeURIComponent(runId)}/promote`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocMemoryRunPromotionResult>(
    response,
    "Failed to promote SOC run to memory review",
  );
}

export async function listSocAlertResults({
  attentionLevel = null,
  limit = 50,
  context,
}: {
  attentionLevel?: SocAlertAttentionLevel | null;
  limit?: number;
  context?: SocRequestContext;
} = {}): Promise<SocAlertResult[]> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (attentionLevel !== null) {
    params.set("attention_level", attentionLevel);
  }
  const url = `${getBackendBaseURL()}/api/soc/alerts?${params.toString()}`;
  const response = context
    ? await fetch(url, { headers: buildSocHeaders(context) })
    : await fetch(url);
  const data = await readJson<SocAlertResultListResponse>(
    response,
    "Failed to load SOC alert results",
  );
  return data.items;
}

export async function getSocAlertInvestigationContext(
  runId: string,
  context?: SocRequestContext,
): Promise<SocAlertInvestigationContext> {
  const url = `${getBackendBaseURL()}/api/soc/alerts/${encodeURIComponent(runId)}/context`;
  const response = context
    ? await fetch(url, { headers: buildSocHeaders(context) })
    : await fetch(url);
  return readJson<SocAlertInvestigationContext>(
    response,
    "Failed to load SOC alert investigation",
  );
}

export async function getSocTraceRun(
  runId: string,
  context?: SocRequestContext,
  signal?: AbortSignal,
): Promise<SocTraceRunView | null> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/trace/runs/${encodeURIComponent(runId)}`,
    { headers: buildSocHeaders(context), signal },
  );
  // The server owns DEV availability; the browser does not infer it from its URL.
  if (response.status === 404) return null;
  return readJson<SocTraceRunView>(response, "读取 Trace 调查失败");
}

export async function requestSocTraceInvestigation(
  runId: string,
  context: SocRequestContext,
): Promise<SocTraceRunView> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/trace/runs/${encodeURIComponent(runId)}/investigations`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify({ manual: true }),
    },
  );
  return readJson<SocTraceRunView>(response, "提交 Trace 调查失败");
}

export async function operateSocTraceInvestigation(
  investigationId: string,
  action: "cancel" | "resume",
  expectedVersion: number,
  context: SocRequestContext,
): Promise<SocTraceRunView> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/trace/investigations/${encodeURIComponent(investigationId)}/${action}`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify({ expected_version: expectedVersion }),
    },
  );
  return readJson<SocTraceRunView>(response, "更新 Trace 调查失败");
}

export async function listSocReviewItems({
  status = "open",
  limit = 50,
  humanInterventionOnly = false,
  context,
}: {
  status?: SocReviewQueueStatus | null;
  limit?: number;
  humanInterventionOnly?: boolean;
  context?: SocRequestContext;
} = {}): Promise<SocReviewQueueItem[]> {
  const params = new URLSearchParams();
  if (status !== null) {
    params.set("status", status);
  }
  params.set("limit", String(limit));
  if (humanInterventionOnly) {
    params.set("human_intervention_only", "true");
  }

  const url = `${getBackendBaseURL()}/api/soc/review/items?${params.toString()}`;
  const response = context
    ? await fetch(url, { headers: buildSocHeaders(context) })
    : await fetch(url);
  const data = await readJson<SocReviewQueueListResponse>(
    response,
    "Failed to load SOC review queue",
  );
  return data.items;
}

export async function getSocReviewContext(
  queueId: string,
  context?: SocRequestContext,
): Promise<SocInvestigationContext> {
  const url = `${getBackendBaseURL()}/api/soc/review/items/${encodeURIComponent(queueId)}/context`;
  const response = context
    ? await fetch(url, { headers: buildSocHeaders(context) })
    : await fetch(url);
  return readJson<SocInvestigationContext>(
    response,
    "Failed to load SOC review context",
  );
}

export async function listSocDispositionSampleCampaigns({
  limit = 50,
  context,
}: {
  limit?: number;
  context?: SocRequestContext;
} = {}): Promise<SocDispositionSampleManifestListResponse> {
  const params = new URLSearchParams({ limit: String(limit) });
  const url = `${getBackendBaseURL()}/api/soc/review/disposition-samples?${params.toString()}`;
  const response = context
    ? await fetch(url, { headers: buildSocHeaders(context) })
    : await fetch(url);
  return readJson<SocDispositionSampleManifestListResponse>(
    response,
    "Failed to load SOC disposition sample campaigns",
  );
}

export async function getSocDispositionSampleReviewInbox(
  sampleId: string,
  {
    offset = 0,
    limit = 100,
    context,
  }: {
    offset?: number;
    limit?: number;
    context?: SocRequestContext;
  } = {},
): Promise<SocDispositionSampleReviewInbox> {
  const params = new URLSearchParams({
    offset: String(offset),
    limit: String(limit),
  });
  const url = `${getBackendBaseURL()}/api/soc/review/disposition-samples/${encodeURIComponent(sampleId)}/inbox?${params.toString()}`;
  const response = context
    ? await fetch(url, { headers: buildSocHeaders(context) })
    : await fetch(url);
  return readJson<SocDispositionSampleReviewInbox>(
    response,
    "Failed to load SOC disposition sample review inbox",
  );
}

export async function closeSocReviewItem(
  queueId: string,
  request: SocReviewCloseRequest,
  context?: SocRequestContext,
): Promise<SocReviewQueueItem> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/review/items/${encodeURIComponent(queueId)}/close`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocReviewQueueItem>(
    response,
    "Failed to close SOC review item",
  );
}

export async function acceptSocLeadAgentConclusion(
  queueId: string,
  threadId: string,
  request: SocLeadAgentConclusionAcceptanceRequest,
  context?: SocRequestContext,
): Promise<SocReviewNoteResult> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/review/items/${encodeURIComponent(queueId)}/lead-agent-threads/${encodeURIComponent(threadId)}/accept`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocReviewNoteResult>(
    response,
    "Failed to accept SOC Lead Agent conclusion",
  );
}

export async function correctSocReviewRun(
  runId: string,
  request: SocReviewCorrectionRequest,
  context?: SocRequestContext,
): Promise<SocAnalysisRun> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/review/runs/${encodeURIComponent(runId)}/correct`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocAnalysisRun>(response, "Failed to correct SOC review run");
}

export async function recordSocDispositionOutcome(
  request: SocDispositionOutcomeRecordRequest,
  context?: SocRequestContext,
): Promise<SocDispositionOutcomeApplyResult> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/review/disposition-outcomes`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocDispositionOutcomeApplyResult>(
    response,
    "Failed to record SOC disposition outcome",
  );
}

export async function createSocApprovalGrant(
  request: SocApprovalGrantRequest,
  context?: SocRequestContext,
): Promise<SocAgentApprovalGrant> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/approvals/grants`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocAgentApprovalGrant>(
    response,
    "Failed to create SOC approval grant",
  );
}

export async function rejectSocApprovalRequest(
  approvalRequestId: string,
  request: SocApprovalResolutionRequest,
  context?: SocRequestContext,
): Promise<SocAgentApprovalRequest> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/approvals/requests/${encodeURIComponent(approvalRequestId)}/reject`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocAgentApprovalRequest>(
    response,
    "Failed to reject SOC approval request",
  );
}

export async function expireSocApprovalRequest(
  approvalRequestId: string,
  request: SocApprovalResolutionRequest,
  context?: SocRequestContext,
): Promise<SocAgentApprovalRequest> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/approvals/requests/${encodeURIComponent(approvalRequestId)}/expire`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocAgentApprovalRequest>(
    response,
    "Failed to expire SOC approval request",
  );
}

export async function listSocApprovalRequests({
  status = "pending",
  limit = 50,
  context,
}: {
  status?: SocAgentApprovalRequestStatus | null;
  limit?: number;
  context?: SocRequestContext;
} = {}): Promise<SocAgentApprovalRequest[]> {
  const params = new URLSearchParams();
  if (status !== null) {
    params.set("status", status);
  }
  params.set("limit", String(limit));

  const url = `${getBackendBaseURL()}/api/soc/approvals/requests?${params.toString()}`;
  const response = context
    ? await fetch(url, { headers: buildSocHeaders(context) })
    : await fetch(url);
  const data = await readJson<SocApprovalRequestListResponse>(
    response,
    "Failed to load SOC approval requests",
  );
  return data.items;
}

export async function getSocApprovalRequest(
  approvalRequestId: string,
  context?: SocRequestContext,
): Promise<SocAgentApprovalRequest> {
  const url = `${getBackendBaseURL()}/api/soc/approvals/requests/${encodeURIComponent(approvalRequestId)}`;
  const response = context
    ? await fetch(url, { headers: buildSocHeaders(context) })
    : await fetch(url);
  return readJson<SocAgentApprovalRequest>(
    response,
    "Failed to load SOC approval request",
  );
}

export async function dryRunSocApprovedAction(
  command: SocAgentApprovedActionCommand,
  context?: SocRequestContext,
): Promise<SocAgentActionResult> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/approvals/actions/dry-run`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify({ ...command, dry_run: true }),
    },
  );
  return readJson<SocAgentActionResult>(
    response,
    "Failed to dry-run SOC approved action",
  );
}

export async function executeSocApprovedAction(
  command: SocAgentApprovedActionCommand,
  context?: SocRequestContext,
): Promise<SocAgentActionResult> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/approvals/actions/execute`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify({ ...command, dry_run: false }),
    },
  );
  return readJson<SocAgentActionResult>(
    response,
    "Failed to execute SOC approved action",
  );
}

export async function listSocNormalizationIssues({
  status = "open",
  limit = 100,
  context,
}: {
  status?: SocNormalizationIssueStatus | null;
  limit?: number;
  context?: SocRequestContext;
} = {}): Promise<SocNormalizationMaintenanceIssue[]> {
  const params = new URLSearchParams();
  if (status !== null) params.set("status", status);
  params.set("limit", String(limit));
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/normalization/issues?${params.toString()}`,
    { headers: buildSocHeaders(context) },
  );
  const data = await readJson<SocNormalizationIssueListResponse>(
    response,
    "Failed to load SOC normalization issues",
  );
  return data.items;
}

export async function updateSocNormalizationIssue(
  issueId: string,
  request: SocNormalizationIssueUpdateRequest,
  context?: SocRequestContext,
): Promise<SocNormalizationMaintenanceIssue> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/normalization/issues/${encodeURIComponent(issueId)}`,
    {
      method: "PATCH",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocNormalizationMaintenanceIssue>(
    response,
    "Failed to update SOC normalization issue",
  );
}

export async function listSocNormalizationBaselines(
  context?: SocRequestContext,
): Promise<SocNormalizationSchemaBaseline[]> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/normalization/baselines?status=active&limit=200`,
    { headers: buildSocHeaders(context) },
  );
  const data = await readJson<SocNormalizationBaselineListResponse>(
    response,
    "Failed to load SOC normalization baselines",
  );
  return data.items;
}

export async function getSocNormalizationMetrics(
  context?: SocRequestContext,
): Promise<SocNormalizationOperationsMetrics> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/normalization/metrics`,
    { headers: buildSocHeaders(context) },
  );
  return readJson<SocNormalizationOperationsMetrics>(
    response,
    "Failed to load SOC normalization metrics",
  );
}

export async function listSocMemoryCandidates({
  status = "pending_review",
  reviewStage,
  tenantScope,
  tenantId,
  runId,
  alertId,
  queueId,
  revisionOfMemoryId,
  limit = 50,
  context,
}: {
  status?: SocMemoryCandidateStatus | null;
  reviewStage?: SocMemoryCandidateReviewStage;
  tenantScope?: string | null;
  tenantId?: string | null;
  runId?: string | null;
  alertId?: string | null;
  queueId?: string | null;
  revisionOfMemoryId?: string | null;
  limit?: number;
  context?: SocRequestContext;
} = {}): Promise<SocMemoryCandidate[]> {
  const params = new URLSearchParams();
  if (reviewStage !== undefined || status === null) {
    params.set("review_stage", reviewStage ?? "all");
  } else {
    params.set("status", status);
  }
  if (tenantScope) {
    params.set("tenant_scope", tenantScope);
  }
  if (tenantId) {
    params.set("tenant_id", tenantId);
  }
  if (runId) {
    params.set("run_id", runId);
  }
  if (alertId) {
    params.set("alert_id", alertId);
  }
  if (queueId) {
    params.set("queue_id", queueId);
  }
  if (revisionOfMemoryId) {
    params.set("revision_of_memory_id", revisionOfMemoryId);
  }
  params.set("limit", String(limit));

  const url = `${getBackendBaseURL()}/api/soc/memory/candidates?${params.toString()}`;
  const response = context
    ? await fetch(url, { headers: buildSocHeaders(context) })
    : await fetch(url);
  const data = await readJson<SocMemoryCandidateListResponse>(
    response,
    "Failed to load SOC memory candidates",
  );
  return data.items;
}

export async function getSocCorpusExperimentCandidates(
  experimentId: string,
  reviewStage: SocMemoryCandidateReviewStage,
  offset = 0,
  context?: SocRequestContext,
): Promise<{ total: number; items: SocMemoryCandidate[] }> {
  const params = new URLSearchParams({
    review_stage: reviewStage,
    offset: String(offset),
    limit: "20",
  });
  return readJson(
    await fetch(
      `${getBackendBaseURL()}/api/soc/dev/corpus-workbench/experiments/${encodeURIComponent(experimentId)}/candidates?${params}`,
      { headers: buildSocHeaders(context) },
    ),
    "未能读取本实验的经验候选",
  );
}

export async function getSocMemoryCenterOverview(
  {
    tenantId,
    environment,
    dataClass,
    profileId,
    search,
    includeTerminalHistory = false,
    stage,
    futureUse,
    limit = 50,
    offset = 0,
  }: {
    tenantId?: string | null;
    environment?: string | null;
    dataClass?: "simulation" | "operational" | null;
    profileId?: string | null;
    search?: string | null;
    includeTerminalHistory?: boolean;
    stage?: SocMemoryPatternStageFilter | null;
    futureUse?: SocMemoryFutureUseState | null;
    limit?: number;
    offset?: number;
  } = {},
  context?: SocRequestContext,
): Promise<SocMemoryCenterOverview> {
  const params = new URLSearchParams();
  if (tenantId) params.set("tenant_id", tenantId);
  if (environment) params.set("environment", environment);
  if (dataClass) params.set("data_class", dataClass);
  if (profileId) params.set("profile_id", profileId);
  if (search?.trim()) params.set("search", search.trim());
  params.set("include_terminal_history", String(includeTerminalHistory));
  if (stage) params.set("stage", stage);
  if (futureUse) params.set("future_use", futureUse);
  params.set("limit", String(limit));
  params.set("offset", String(offset));
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/center?${params.toString()}`,
    { headers: buildSocHeaders(context) },
  );
  return readJson<SocMemoryCenterOverview>(
    response,
    "Failed to load SOC Memory Center",
  );
}

export async function getSocMemoryCenterPattern(
  lineageKey: string,
  {
    includeObservations = false,
    observationLimit = 20,
    observationOffset = 0,
  }: {
    includeObservations?: boolean;
    observationLimit?: number;
    observationOffset?: number;
  } = {},
  context?: SocRequestContext,
): Promise<SocMemoryCenterPatternDetail> {
  const params = new URLSearchParams({
    include_observations: String(includeObservations),
    observation_limit: String(observationLimit),
    observation_offset: String(observationOffset),
  });
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/center/patterns/${encodeURIComponent(lineageKey)}?${params.toString()}`,
    { headers: buildSocHeaders(context) },
  );
  return readJson<SocMemoryCenterPatternDetail>(
    response,
    "Failed to load SOC Memory pattern",
  );
}

export async function getSocMemoryCandidate(
  candidateId: string,
  context?: SocRequestContext,
): Promise<SocMemoryCandidate> {
  const url = `${getBackendBaseURL()}/api/soc/memory/candidates/${encodeURIComponent(candidateId)}`;
  const response = context
    ? await fetch(url, { headers: buildSocHeaders(context) })
    : await fetch(url);
  return readJson<SocMemoryCandidate>(
    response,
    "Failed to load SOC memory candidate",
  );
}

export async function getSocMemoryScopeOptions(
  candidateId: string,
  params: {
    facet_key?: string;
    prefix?: string;
    search?: string;
    offset?: number;
  },
  context?: SocRequestContext,
): Promise<SocMemoryScopeOptions> {
  const query = new URLSearchParams({ limit: "10" });
  for (const [key, value] of Object.entries(params))
    if (value !== undefined) query.set(key, String(value));
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/candidates/${encodeURIComponent(candidateId)}/scope-options?${query}`,
    { headers: buildSocHeaders(context) },
  );
  return readJson<SocMemoryScopeOptions>(
    response,
    "无法加载来源样本中的可选限制",
  );
}

export async function getSocMemoryScopeBoundaries(
  memoryId: string,
  context?: SocRequestContext,
): Promise<SocMemoryScopeBoundaries> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/records/${encodeURIComponent(memoryId)}/scope-boundaries`,
    { headers: buildSocHeaders(context) },
  );
  return readJson<SocMemoryScopeBoundaries>(response, "无法读取细分范围");
}

export async function releaseSocMemoryScopeBoundary(
  request: {
    memory_id: string;
    expected_version: number;
    exception_memory_id: string;
    expected_exception_version: number;
    reason: string;
  },
  context?: SocRequestContext,
): Promise<SocMemoryRecord> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/records/${encodeURIComponent(request.memory_id)}/scope-boundaries/release`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocMemoryRecord>(response, "无法恢复适用范围");
}

export async function refineSocMemoryScope(
  request: {
    candidate_id: string;
    expected_updated_at: string;
    promoted_facet_values: Record<string, string[]>;
    selected_behavior_components?: string[] | null;
  },
  context?: SocRequestContext,
): Promise<SocMemoryCandidate> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/candidates/${encodeURIComponent(request.candidate_id)}/refinements`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocMemoryCandidate>(response, "无法创建细分经验");
}

export async function previewSocMemoryGovernance(
  candidateId: string,
  request: {
    reviewer_verdict: SocVerdict | null;
    promoted_facet_keys: string[];
    promoted_facet_values?: Record<string, string[]>;
    selected_behavior_components?: string[] | null;
  },
  context?: SocRequestContext,
): Promise<SocMemoryGovernancePreview> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/candidates/${encodeURIComponent(candidateId)}/governance-preview`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocMemoryGovernancePreview>(response, "无法比较已有经验");
}

export async function reviewSocMemoryCandidate(
  candidateId: string,
  request: SocMemoryCandidateReviewRequest,
  context?: SocRequestContext,
): Promise<SocMemoryCandidateReviewResult> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/candidates/${encodeURIComponent(candidateId)}/review`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocMemoryCandidateReviewResult>(
    response,
    "Failed to review SOC memory candidate",
  );
}

export async function supersedeSocMemoryCandidate(
  candidateId: string,
  request: SocMemoryCandidateSupersessionRequest,
  context?: SocRequestContext,
): Promise<SocMemoryCandidateSupersessionResult> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/candidates/${encodeURIComponent(candidateId)}/supersession`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocMemoryCandidateSupersessionResult>(
    response,
    "Failed to supersede SOC memory candidate",
  );
}

export async function getSocMemoryWorkingDraft(
  candidateId: string,
): Promise<SocMemoryWorkingDraftView> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/candidates/${encodeURIComponent(candidateId)}/working-draft`,
    { headers: buildSocHeaders(undefined) },
  );
  return readJson<SocMemoryWorkingDraftView>(response, "共享草稿读取失败");
}

export async function saveSocMemoryWorkingDraft(
  candidateId: string,
  request: {
    expected_version: number;
    candidate_revision: string;
    content: SocMemoryDraftContent;
  },
  context?: SocRequestContext,
): Promise<SocMemoryWorkingDraft> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/candidates/${encodeURIComponent(candidateId)}/working-draft`,
    {
      method: "PUT",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocMemoryWorkingDraft>(response, "共享草稿保存失败");
}

export async function draftSocMemoryBusinessLesson(
  candidateId: string,
  request: SocMemoryBusinessLessonDraftRequest,
  context?: SocRequestContext,
): Promise<SocMemoryBusinessLessonDraft> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/candidates/${encodeURIComponent(candidateId)}/lesson-draft`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocMemoryBusinessLessonDraft>(
    response,
    "Failed to draft SOC memory Business Lesson",
  );
}

export async function listSocMemoryRecordInventory({
  status = "confirmed",
  memoryType,
  tenantScope,
  tenantId,
  sourceCandidateId,
  sourceRunId,
  sourceAlertId,
  retrievalEnabled,
  search,
  limit = 50,
  offset = 0,
  context,
}: {
  status?: SocMemoryRecordStatus | null;
  memoryType?: SocMemoryRecord["memory_type"] | null;
  tenantScope?: string | null;
  tenantId?: string | null;
  sourceCandidateId?: string | null;
  sourceRunId?: string | null;
  sourceAlertId?: string | null;
  retrievalEnabled?: boolean | null;
  search?: string | null;
  limit?: number;
  offset?: number;
  context?: SocRequestContext;
} = {}): Promise<SocMemoryRecordListResponse> {
  const params = new URLSearchParams();
  if (status !== null) {
    params.set("status", status);
  }
  if (memoryType) {
    params.set("memory_type", memoryType);
  }
  if (tenantScope) {
    params.set("tenant_scope", tenantScope);
  }
  if (tenantId) {
    params.set("tenant_id", tenantId);
  }
  if (sourceCandidateId) {
    params.set("source_candidate_id", sourceCandidateId);
  }
  if (sourceRunId) {
    params.set("source_run_id", sourceRunId);
  }
  if (sourceAlertId) {
    params.set("source_alert_id", sourceAlertId);
  }
  if (retrievalEnabled !== undefined && retrievalEnabled !== null) {
    params.set("retrieval_enabled", String(retrievalEnabled));
  }
  if (search?.trim()) {
    params.set("search", search.trim());
  }
  params.set("limit", String(limit));
  params.set("offset", String(offset));

  const url = `${getBackendBaseURL()}/api/soc/memory/records?${params.toString()}`;
  const response = context
    ? await fetch(url, { headers: buildSocHeaders(context) })
    : await fetch(url);
  return readJson<SocMemoryRecordListResponse>(
    response,
    "Failed to load SOC memory records",
  );
}

export async function listSocMemoryRecords(
  options: Parameters<typeof listSocMemoryRecordInventory>[0] = {},
): Promise<SocMemoryRecord[]> {
  return (await listSocMemoryRecordInventory(options)).items;
}

export async function searchSocMemoryRecords(
  query: SocMemoryQuery,
  context?: SocRequestContext,
): Promise<SocMemoryRetrievalResult> {
  const response = await fetch(`${getBackendBaseURL()}/api/soc/memory/search`, {
    method: "POST",
    headers: buildSocHeaders(context, { json: true }),
    body: JSON.stringify(query),
  });
  return readJson<SocMemoryRetrievalResult>(
    response,
    "Failed to search SOC memory records",
  );
}

export async function getSocMemoryRecord(
  memoryId: string,
  context?: SocRequestContext,
): Promise<SocMemoryRecord> {
  const url = `${getBackendBaseURL()}/api/soc/memory/records/${encodeURIComponent(memoryId)}`;
  const response = context
    ? await fetch(url, { headers: buildSocHeaders(context) })
    : await fetch(url);
  return readJson<SocMemoryRecord>(
    response,
    "Failed to load SOC memory record",
  );
}

export async function getSocMemoryLineage(
  memoryId: string,
  context?: SocRequestContext,
): Promise<SocMemoryLineageReport> {
  const url = `${getBackendBaseURL()}/api/soc/memory/records/${encodeURIComponent(memoryId)}/lineage`;
  const response = context
    ? await fetch(url, { headers: buildSocHeaders(context) })
    : await fetch(url);
  return readJson<SocMemoryLineageReport>(
    response,
    "Failed to load SOC memory lineage",
  );
}

export async function testSocMemoryRecordMatch(
  memoryId: string,
  request: SocMemoryRecordMatchTestRequest,
  context?: SocRequestContext,
): Promise<SocMemoryRecordMatchTestResult> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/records/${encodeURIComponent(memoryId)}/match-test`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocMemoryRecordMatchTestResult>(
    response,
    "Failed to test SOC memory match",
  );
}

export async function createSocMemoryRevisionCandidate(
  memoryId: string,
  request: SocMemoryRevisionCandidateCreateRequest,
  context?: SocRequestContext,
): Promise<SocMemoryRevisionCandidateCreateResult> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/records/${encodeURIComponent(memoryId)}/revision-candidates`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocMemoryRevisionCandidateCreateResult>(
    response,
    "Failed to create SOC memory revision candidate",
  );
}

export async function updateSocMemoryRetrievalActivation(
  memoryId: string,
  request: SocMemoryRetrievalActivationRequest,
  context?: SocRequestContext,
): Promise<SocMemoryRetrievalActivationResult> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/soc/memory/records/${encodeURIComponent(memoryId)}/retrieval`,
    {
      method: "POST",
      headers: buildSocHeaders(context, { json: true, stateChanging: true }),
      body: JSON.stringify(request),
    },
  );
  return readJson<SocMemoryRetrievalActivationResult>(
    response,
    "Failed to update SOC memory retrieval activation",
  );
}

export const getSocCorpusQuickState = (
  batch: "learning" | "validation",
  scope: "all" | "reuse" | "explore",
  offset = 0,
  alertIds: string[] = [],
) =>
  corpusExperimentRequest<SocCorpusQuickState>(
    `quick-validation?batch=${batch}&scope=${scope}&offset=${offset}&alert_ids=${encodeURIComponent(alertIds.join(","))}`,
  );
export const getSocCorpusBatchState = (batch: SocCorpusBatch) =>
  corpusExperimentRequest<SocCorpusBatchState>(`batches/${batch}`);
export const retrySocCorpusBatch = (
  batch: SocCorpusBatch,
  body: SocCorpusBatchRetryCommand,
) =>
  corpusExperimentRequest<SocCorpusBatchRetryResult>(
    `batches/${batch}/retry`,
    body,
  );
export const runSocCorpusQuick = (body: SocCorpusQuickCommand, key?: string) =>
  corpusExperimentRequest<{ accepted: boolean }>(
    "quick-validation",
    body,
    body.action === "restart_validation" || body.action === "restart_learning"
      ? `restart-${body.batch}-${body.restart_token}`
      : key,
  );

export const getSocCorpusQuickHistory = (alertId: string, offset = 0) =>
  corpusExperimentRequest<SocCorpusQuickState["items"]>(
    `quick-validation/history/${encodeURIComponent(alertId)}?offset=${offset}`,
  );
