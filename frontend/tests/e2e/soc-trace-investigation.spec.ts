import { expect, test } from "@playwright/test";

import type { SocTraceRunView } from "../../src/core/soc/trace";

import { mockLangGraphAPI } from "./utils/mock-api";
import { mockSocAPI } from "./utils/mock-soc-api";

test("DEV Trace manual request displays a separate simulated report", async ({
  page,
}) => {
  mockLangGraphAPI(page, { threads: [] });
  await mockSocAPI(page);
  let state: SocTraceRunView = {
    enabled: true,
    automatic_enabled: true,
    mode: "mock",
    sampling_probability: 0.3,
    daily_limit: 100,
    daily_used: 0,
    max_in_flight: 2,
    can_manual: true,
    investigation: null,
  };
  let accepted = false;
  let polls = 0;
  const requests: { key: string | undefined; body: unknown }[] = [];
  await page.route("**/api/soc/trace/**", async (route) => {
    const request = route.request();
    if (request.method() === "POST") {
      requests.push({
        key: request.headers()["idempotency-key"],
        body: request.postDataJSON(),
      });
      accepted = true;
      state = {
        ...state,
        can_manual: false,
        daily_used: 1,
        investigation: {
          investigation_id: "TRACE-BROWSER-001",
          run_id: "RUN-ALPHA-001",
          task_id: "TASK-BROWSER-001",
          alert_id: "ALERT-ALPHA-001",
          status: "running",
          reason: "模拟工具正在查询",
          questions: [
            {
              source: "effective_gap",
              source_index: 0,
              text: "查询账号的后续登录记录",
            },
          ],
          sampled: true,
          manual: true,
          mode: "mock",
          remote_status: "RUNNING",
          report: null,
          verdict: null,
          verdict_reason: null,
          error_code: null,
          created_at: "2026-11-06T00:00:00Z",
          updated_at: "2026-11-06T00:00:00Z",
          version: 2,
          can_cancel: true,
          can_resume: false,
        },
      };
    } else if (accepted && ++polls >= 2) {
      state = {
        ...state,
        investigation: {
          ...state.investigation!,
          status: "success",
          remote_status: "SUCCESS",
          can_cancel: false,
          report: "# 模拟调查报告\n\n模拟查询已完成，没有连接业务系统。",
          verdict: "待核实",
          verdict_reason: "仍需人工确认授权",
          version: 3,
        },
      };
    }
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      headers: { "X-SOC-API-Version": "1" },
      body: JSON.stringify(state),
    });
  });
  await page.goto("/workspace/soc/alerts?run_id=RUN-ALPHA-001");
  const panel = page.getByRole("region", { name: "Trace 调查" });
  await expect(panel.getByText("模拟调查", { exact: true })).toBeVisible();
  await panel.getByRole("button", { name: "手工验证调查" }).click();
  await expect(panel.getByText("正在调查", { exact: true })).toBeVisible();
  await expect(panel.getByText("查询账号的后续登录记录")).toBeVisible();
  await expect(panel.getByText("调查已完成", { exact: true })).toBeVisible({
    timeout: 15_000,
  });
  await panel.getByText("查看调查报告").click();
  await expect(
    panel.getByRole("heading", { name: "模拟调查报告" }),
  ).toBeVisible();
  await expect(
    panel.getByText("模拟查询已完成，没有连接业务系统。"),
  ).toBeVisible();
  await expect(page.getByText("安全判断：可疑")).toBeVisible();
  expect(requests).toHaveLength(1);
  expect(requests[0]?.body).toEqual({ manual: true });
  expect(requests[0]?.key).toBeTruthy();
});
