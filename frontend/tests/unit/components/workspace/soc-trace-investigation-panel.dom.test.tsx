import { afterEach, beforeEach, expect, rs, test } from "@rstest/core";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import type { ReactNode } from "react";

import { SocTraceInvestigationPanel } from "@/components/workspace/soc/soc-trace-investigation-panel";
import { fetch as fetcher } from "@/core/api/fetcher";
import type { SocTraceRunView } from "@/core/soc/trace";
import { socTraceRunKey } from "@/core/soc/trace-hooks";

rs.mock("@/core/api/fetcher", () => ({ fetch: rs.fn() }));
rs.mock("@/core/config", () => ({ getBackendBaseURL: () => "" }));
rs.mock("@/core/auth/AuthProvider", () => ({
  useAuth: () => ({ user: { id: "trace-reviewer" } }),
}));
rs.mock("@/components/ai-elements/streamdown", () => ({
  ClipboardSafeStreamdown: ({ children }: { children: ReactNode }) => (
    <div>{children}</div>
  ),
}));

const mock = rs.mocked(fetcher);
const clients: QueryClient[] = [];
const response = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status });

function view(overrides: Partial<SocTraceRunView> = {}): SocTraceRunView {
  return {
    enabled: true,
    automatic_enabled: true,
    mode: "mock",
    sampling_probability: 0.2,
    daily_limit: 10,
    daily_used: 2,
    max_in_flight: 2,
    can_manual: true,
    investigation: {
      investigation_id: "trace-one",
      run_id: "run-one",
      task_id: "task-one",
      alert_id: "alert-one",
      status: "not_sampled",
      reason: "本次未抽中",
      questions: [
        { source: "effective_gap", source_index: 0, text: "查询后续登录" },
      ],
      sampled: false,
      manual: false,
      mode: "mock",
      remote_status: null,
      report: null,
      verdict: null,
      verdict_reason: null,
      error_code: null,
      created_at: "2026-11-06T00:00:00Z",
      updated_at: "2026-11-06T00:00:00Z",
      version: 3,
      can_cancel: false,
      can_resume: false,
    },
    ...overrides,
  };
}

function setup(runId = "run-one") {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0 },
      mutations: { retry: false },
    },
  });
  clients.push(client);
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return {
    client,
    ...render(<SocTraceInvestigationPanel runId={runId} />, { wrapper }),
  };
}

beforeEach(() => {
  mock.mockReset();
});
afterEach(() => {
  cleanup();
  clients.splice(0).forEach((client) => client.clear());
});

test("non-DEV 404 hides Trace without presenting an error", async () => {
  mock.mockResolvedValue(response({}, 404));
  const result = setup();
  await waitFor(() => expect(mock).toHaveBeenCalledTimes(1));
  await waitFor(() => expect(result.container.textContent).toBe(""));
});

test("shows saved selection reason, quota and mock provenance", async () => {
  mock.mockResolvedValue(response(view()));
  setup();
  expect(await screen.findByText("本次未抽中")).toBeTruthy();
  expect(screen.getByText(/今日已用 2 \/ 10/)).toBeTruthy();
  expect(screen.getByText("查询后续登录")).toBeTruthy();
  expect(screen.getByText(/模拟调查/)).toBeTruthy();
});

test("uncertain manual request keeps its operation key for explicit retry", async () => {
  const posts: RequestInit[] = [];
  let current = view();
  mock.mockImplementation(async (_url, options) => {
    if (options?.method !== "POST") return response(current);
    posts.push(options);
    if (posts.length === 1) throw new Error("连接中断，未收到回执");
    current = view({
      can_manual: false,
      investigation: {
        ...view().investigation!,
        status: "queued",
        reason: "已登记",
        version: 4,
      },
    });
    return response(current);
  });
  setup();
  fireEvent.click(await screen.findByRole("button", { name: "手工验证调查" }));
  expect(await screen.findByRole("alert")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "手工验证调查" }));
  await screen.findByText("已登记");
  expect(posts).toHaveLength(2);
  expect(new Headers(posts[0]!.headers).get("Idempotency-Key")).toBe(
    new Headers(posts[1]!.headers).get("Idempotency-Key"),
  );
  expect(JSON.parse(posts[0]!.body as string)).toEqual({ manual: true });
});

test("completed mock report remains separate from SOC initial result", async () => {
  mock.mockResolvedValue(
    response(
      view({
        can_manual: false,
        investigation: {
          ...view().investigation!,
          status: "success",
          report: "# 模拟报告\n仅供联调",
          verdict: "待核实",
          verdict_reason: "模拟工具没有真实证据",
          version: 7,
        },
      }),
    ),
  );
  setup();
  fireEvent.click(await screen.findByText("查看调查报告"));
  expect(await screen.findByText(/^# 模拟报告/)).toBeTruthy();
  expect(screen.getByText("待核实")).toBeTruthy();
  expect(screen.getByText(/不改写初判/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: "恢复调查" })).toBeNull();
});

test("only server-projected operations are available and use current version", async () => {
  const saved = view({
    can_manual: false,
    investigation: {
      ...view().investigation!,
      status: "failed",
      reason: "远端调查失败",
      can_resume: true,
      version: 9,
    },
  });
  mock.mockResolvedValue(response(saved));
  setup();
  fireEvent.click(await screen.findByRole("button", { name: "恢复调查" }));
  await waitFor(() =>
    expect(
      mock.mock.calls.some(([, options]) => options?.method === "POST"),
    ).toBe(true),
  );
  const [url, options] = mock.mock.calls.find(
    ([, options]) => options?.method === "POST",
  )!;
  expect(url).toBe("/api/soc/trace/investigations/trace-one/resume");
  expect(JSON.parse(options?.body as string)).toEqual({ expected_version: 9 });
  expect(screen.queryByRole("button", { name: "取消调查" })).toBeNull();
});

test("selecting another run drops the old report and ignores its delayed read", async () => {
  let resolveOld!: (value: Response) => void;
  mock.mockImplementation(async (url) => {
    if (typeof url === "string" && url.endsWith("run-one"))
      return new Promise<Response>((resolve) => {
        resolveOld = resolve;
      });
    return response(view({ investigation: null }));
  });
  const result = setup();
  await waitFor(() => expect(mock).toHaveBeenCalledTimes(1));
  result.rerender(<SocTraceInvestigationPanel runId="run-two" />);
  await screen.findByText("尚未登记调查");
  resolveOld(
    response(
      view({
        investigation: {
          ...view().investigation!,
          status: "success",
          report: "不属于当前告警的报告",
        },
      }),
    ),
  );
  await waitFor(() =>
    expect(screen.queryByText("不属于当前告警的报告")).toBeNull(),
  );
});

test("an older in-flight status read cannot roll back an acknowledged result", async () => {
  const old = view({
    can_manual: false,
    investigation: {
      ...view().investigation!,
      status: "running",
      reason: null,
    },
  });
  let resolveRead!: (value: Response) => void;
  mock.mockResolvedValueOnce(response(old));
  mock.mockImplementation(
    () =>
      new Promise<Response>((resolve) => {
        resolveRead = resolve;
      }),
  );
  const { client } = setup();
  await screen.findByText("正在调查");
  fireEvent.click(screen.getByRole("button", { name: "刷新调查状态" }));
  await waitFor(() => expect(mock).toHaveBeenCalledTimes(2));
  const completed = view({
    can_manual: false,
    investigation: {
      ...old.investigation!,
      status: "success",
      version: 4,
      report: "已核验的调查结果",
    },
  });
  await act(async () => {
    client.setQueryData(socTraceRunKey("run-one", "trace-reviewer"), completed);
  });
  await screen.findByText("调查已完成");
  await act(async () => resolveRead(response(old)));
  await waitFor(() => expect(client.isFetching()).toBe(0));
  expect(screen.getByText("调查已完成")).toBeTruthy();
  expect(screen.queryByText("正在调查")).toBeNull();
});
