import { beforeEach, expect, rs, test } from "@rstest/core";

import { fetch as fetcher } from "@/core/api/fetcher";
import {
  getSocTraceRun,
  requestSocTraceInvestigation,
  operateSocTraceInvestigation,
} from "@/core/soc/api";
import { socTracePollingInterval } from "@/core/soc/trace";

rs.mock("@/core/api/fetcher", () => ({ fetch: rs.fn() }));
rs.mock("@/core/config", () => ({ getBackendBaseURL: () => "" }));

const mock = rs.mocked(fetcher);
beforeEach(() => {
  mock.mockReset();
});

test("Trace detail encodes run identity and propagates cancellation", async () => {
  mock.mockResolvedValue(new Response(JSON.stringify({ enabled: false })));
  const signal = new AbortController().signal;
  await getSocTraceRun("run/one", { surface: "web" }, signal);
  const [url, options] = mock.mock.calls[0]!;
  expect(url).toBe("/api/soc/trace/runs/run%2Fone");
  expect(options?.signal).toBe(signal);
});

test("Trace endpoint absent outside DEV becomes an unavailable panel", async () => {
  mock.mockResolvedValue(new Response("{}", { status: 404 }));
  expect(await getSocTraceRun("run-one")).toBeNull();
});

test("manual request sends only manual intent and stable caller key", async () => {
  mock.mockResolvedValue(new Response(JSON.stringify({ enabled: true })));
  await requestSocTraceInvestigation("run/one", {
    surface: "web",
    idempotencyKey: "stable-operation",
  });
  const [url, options] = mock.mock.calls[0]!;
  expect(url).toBe("/api/soc/trace/runs/run%2Fone/investigations");
  expect(options?.method).toBe("POST");
  expect(JSON.parse(options?.body as string)).toEqual({ manual: true });
  expect(new Headers(options?.headers).get("Idempotency-Key")).toBe(
    "stable-operation",
  );
  expect(new Headers(options?.headers).get("Content-Type")).toBe(
    "application/json",
  );
});

test.each(["cancel", "resume"] as const)(
  "%s sends the saved version without client-owned report or identity",
  async (action) => {
    mock.mockResolvedValue(new Response(JSON.stringify({ enabled: true })));
    await operateSocTraceInvestigation("trace/one", action, 7, {
      surface: "web",
      idempotencyKey: "stable-operation",
    });
    const [url, options] = mock.mock.calls[0]!;
    expect(url).toBe(`/api/soc/trace/investigations/trace%2Fone/${action}`);
    expect(JSON.parse(options?.body as string)).toEqual({
      expected_version: 7,
    });
  },
);

test("Trace polling follows pending work and stops at settled results", () => {
  for (const status of [
    "running",
    "decision_pending",
    "submission_unknown",
  ] as const)
    expect(socTracePollingInterval(status)).toBe(5000);
  for (const status of [
    "success",
    "failed",
    "timed_out",
    "not_sampled",
    "decision_failed",
  ] as const)
    expect(socTracePollingInterval(status)).toBe(false);
  expect(socTracePollingInterval(undefined)).toBe(false);
});
