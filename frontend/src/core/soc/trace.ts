/** Server-owned Trace state, kept separate from the original SOC conclusion. */
export type SocTraceStatus =
  | "decision_pending"
  | "not_needed"
  | "not_sampled"
  | "quota_exhausted"
  | "queued"
  | "submitting"
  | "pending"
  | "running"
  | "retrying"
  | "success"
  | "failed"
  | "cancelled"
  | "submission_unknown"
  | "timed_out"
  | "decision_failed";

export interface SocTraceInvestigation {
  investigation_id: string;
  run_id: string;
  task_id: string;
  alert_id: string;
  status: SocTraceStatus;
  reason: string | null;
  questions: {
    source: "effective_gap" | "effective_next_step" | "operator_question";
    source_index: number | null;
    text: string;
  }[];
  sampled: boolean | null;
  manual: boolean;
  mode: "mock" | "live";
  remote_status: string | null;
  report: string | null;
  verdict: string | null;
  verdict_reason: string | null;
  error_code: string | null;
  created_at: string;
  updated_at: string;
  version: number;
  can_cancel: boolean;
  can_resume: boolean;
}

export interface SocTraceRunView {
  enabled: boolean;
  automatic_enabled: boolean;
  mode: "mock" | "live";
  sampling_probability: number;
  daily_limit: number;
  daily_used: number;
  max_in_flight: number;
  can_manual: boolean;
  investigation: SocTraceInvestigation | null;
}

export const SOC_TRACE_STATUS_LABELS: Record<SocTraceStatus, string> = {
  decision_pending: "正在判断是否需要调查",
  not_needed: "无需发起调查",
  not_sampled: "本次未抽中",
  quota_exhausted: "今日调查额度已用完",
  queued: "等待提交",
  submitting: "正在提交",
  pending: "已受理，等待调查",
  running: "正在调查",
  retrying: "正在恢复调查",
  success: "调查已完成",
  failed: "调查失败",
  cancelled: "调查已取消",
  submission_unknown: "提交结果待核实",
  timed_out: "等待调查结果超时",
  decision_failed: "调查判断未完成",
};

export function socTracePollingInterval(status?: SocTraceStatus): 5000 | false {
  return status &&
    [
      "decision_pending",
      "queued",
      "submitting",
      "pending",
      "running",
      "retrying",
      "submission_unknown",
    ].includes(status)
    ? 5000
    : false;
}

export function preferNewerTraceView(
  previous: SocTraceRunView | null | undefined,
  incoming: SocTraceRunView | null,
): SocTraceRunView | null {
  if (
    previous?.investigation &&
    previous.investigation.investigation_id ===
      incoming?.investigation?.investigation_id &&
    previous.investigation.version > incoming.investigation.version
  )
    return previous;
  return incoming;
}
