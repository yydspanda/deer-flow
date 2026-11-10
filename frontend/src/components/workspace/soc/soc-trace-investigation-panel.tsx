"use client";

import { FileSearchIcon, LoaderCircleIcon, RefreshCwIcon } from "lucide-react";

import { ClipboardSafeStreamdown } from "@/components/ai-elements/streamdown";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  SOC_TRACE_STATUS_LABELS,
  socTracePollingInterval,
} from "@/core/soc/trace";
import { useSocTraceInvestigation } from "@/core/soc/trace-hooks";

export function SocTraceInvestigationPanel({
  runId,
}: {
  runId?: string | null;
}) {
  return runId ? <TracePanel key={runId} runId={runId} /> : null;
}

function TracePanel({ runId }: { runId: string }) {
  const { query, mutation } = useSocTraceInvestigation(runId);
  const view = query.data;
  if (query.isPending || (!view && !query.error)) return null;
  if (!view)
    return (
      <section className="border p-5" aria-label="Trace 调查">
        <p role="alert" className="text-destructive text-sm">
          暂时无法读取 Trace 调查状态。
        </p>
        <Button
          variant="outline"
          size="sm"
          onClick={() => void query.refetch()}
        >
          重新读取
        </Button>
      </section>
    );
  const investigation = view.investigation;
  const active = !!socTracePollingInterval(investigation?.status);
  const mock = (investigation?.mode ?? view.mode) === "mock";
  const manual = view.enabled && view.can_manual;
  const busy = mutation.isPending;
  return (
    <section className="border" aria-label="Trace 调查">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b px-5 py-4">
        <div className="flex items-center gap-2">
          <FileSearchIcon className="size-4" />
          <h3 className="text-sm font-semibold">Trace 后续调查</h3>
          <Badge variant="outline">{mock ? "模拟调查" : "实际调查"}</Badge>
        </div>
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label="刷新调查状态"
          disabled={query.isFetching || busy}
          onClick={() => void query.refetch()}
        >
          <RefreshCwIcon className="size-4" />
        </Button>
      </div>
      <div className="space-y-4 p-5 text-sm">
        <p className="text-muted-foreground">
          {mock
            ? "当前使用模拟 Trace，仅供联调；调查结果不改写初判。"
            : "后续调查单独保存，不改写初判。"}
        </p>
        <div className="flex flex-wrap items-center gap-2" role="status">
          {active ? <LoaderCircleIcon className="size-4 animate-spin" /> : null}
          <span className="font-medium">
            {!view.enabled
              ? "Trace 调查未启用"
              : investigation
                ? SOC_TRACE_STATUS_LABELS[investigation.status]
                : "尚未登记调查"}
          </span>
        </div>
        {investigation?.reason &&
        investigation.reason !==
          SOC_TRACE_STATUS_LABELS[investigation.status] ? (
          <p className="leading-6 break-words">{investigation.reason}</p>
        ) : null}
        <p className="text-muted-foreground">
          今日已用 {view.daily_used} / {view.daily_limit}；自动抽样{" "}
          {Math.round(view.sampling_probability * 100)}%
          {view.automatic_enabled ? "" : "（自动调查关闭）"}
        </p>
        {investigation?.questions.length ? (
          <div>
            <h4 className="font-medium">本次调查问题</h4>
            <ul className="mt-2 list-disc space-y-1 pl-5 leading-6">
              {investigation.questions.map((question, index) => (
                <li key={`${index}-${question.source}`}>{question.text}</li>
              ))}
            </ul>
          </div>
        ) : null}
        {query.error ? (
          <p role="alert" className="text-destructive">
            状态更新失败，当前展示上次保存的结果。
          </p>
        ) : null}
        {mutation.error ? (
          <p role="alert" className="text-destructive">
            {mutation.error.message}
          </p>
        ) : null}
        <div className="flex flex-wrap items-center gap-2">
          {manual ? (
            <Button
              variant="secondary"
              size="sm"
              disabled={busy}
              onClick={() => mutation.mutate({ action: "manual" })}
            >
              手工验证调查
            </Button>
          ) : null}
          {view.enabled && investigation?.can_resume ? (
            <Button
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() =>
                mutation.mutate({
                  action: "resume",
                  investigationId: investigation.investigation_id,
                  expectedVersion: investigation.version,
                })
              }
            >
              恢复调查
            </Button>
          ) : null}
          {view.enabled && investigation?.can_cancel ? (
            <Button
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() =>
                mutation.mutate({
                  action: "cancel",
                  investigationId: investigation.investigation_id,
                  expectedVersion: investigation.version,
                })
              }
            >
              取消调查
            </Button>
          ) : null}
          {busy ? <span role="status">正在提交操作…</span> : null}
        </div>
        {manual ? (
          <p className="text-muted-foreground">
            手工验证仍按已有建议判断是否需要调查，并受每日上限约束。
          </p>
        ) : null}
        {investigation?.status === "success" && investigation.report ? (
          <details className="border-t pt-4">
            <summary className="cursor-pointer font-medium">
              查看调查报告
            </summary>
            <div className="mt-4 space-y-3">
              {investigation.verdict ? (
                <p className="font-medium">{investigation.verdict}</p>
              ) : null}
              {investigation.verdict_reason ? (
                <p className="leading-6">{investigation.verdict_reason}</p>
              ) : null}
              <div className="max-h-[36rem] overflow-y-auto break-words">
                <ClipboardSafeStreamdown mode="static">
                  {investigation.report}
                </ClipboardSafeStreamdown>
              </div>
            </div>
          </details>
        ) : null}
      </div>
    </section>
  );
}
