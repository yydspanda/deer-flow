# SOC 与独立 TraceAgent 的对接边界

2026-11-10 用户决定 TraceAgent 在独立 `trace_agent` 项目开发部署，后续不再合入
DeerFlow。本页替代原来的同仓开发、共享 uv 和引擎迁入教程。

## 分工

| 项目 | 职责 |
| --- | --- |
| 独立 TraceAgent | 调查引擎、模型、MCP 日志查询、worker、任务和报告存储、服务鉴权与独立部署 |
| SOC | 后续调查的选择与预算、HTTP 提交和查询、SOC 任务跟踪、页面投影，以及以后向 ZEUS 回填 |

Trace 无需启动 SOC、Gateway 或前端即可独立开发。两个项目分别管理依赖、环境和发布。
Trace 不持有 ZEUS callback 凭证，也不直接修改 SOC 初判、人工结论、Memory 或执行处置。

## 本仓库的清理范围

`PI-01J` 已按原引入提交 `30d0721cb` 及后续工作区逐项清理以下内容：

- 内置 `backend/packages/trace-agent/` 服务端、Mock 引擎及其专属测试。
- backend 的 `soc-trace-agent` 依赖、workspace/source 声明及锁文件条目。
- `backend/scripts/soc_trace_agent.py`、`scripts/soc-trace.mk` 和对应 Makefile 入口。
- Host 内置 Trace sidecar、editable 安装项，以及 SOC 中导入并启动 Mock 服务的路径。

Host 通用健康检查、其他 sidecar、SOC 消费方及既有业务数据分别保留。具体状态和验收见
[开发任务 PI-01J](../.notes/ai_soc/delivery-roadmap.md)。这些清理不修改独立 Trace 项目。

## 保留的 SOC 消费方代码

| 位置 | 职责 |
| --- | --- |
| `backend/soc_agent/integrations/trace_agent/contracts.py` | SOC 自有 HTTP 响应模型、身份和问题校验，不依赖 Trace 服务端 Python 包 |
| `backend/soc_agent/integrations/trace_agent/client.py` | 显式配置的 HTTP 客户端；单次请求、鉴权、身份、版本及响应大小校验 |
| `backend/soc_agent/integrations/trace_agent/handoff.py` | 原始告警、已有有效建议、公共任务和告警身份绑定 |
| `backend/soc_agent/application/trace_investigations.py` | 可选 SOC 调度装配，通过 HTTP 连接独立服务，不启动调查引擎 |
| `backend/soc_agent/core/trace_investigations.py`、`db/trace_investigations.py` | SOC 侧登记、抽样、配额、短步骤调度及结果跟踪 |
| `backend/app/gateway/routers/soc_trace.py`、前端 Trace panel | 可选 DEV 管理和独立报告投影 |

后续调度和页面代码是保留的默认关闭开发工作，不能据此宣称已经完成生产接入。
迁移 `0034_trace_investigations` 属于 SOC 远程调查记录，不是 Trace 服务端数据库；
清理内置服务不删除它，也不操作现有数据库或历史结果。

## 当前协议限制

消费方当前仍保留先前约定的响应格式。独立项目的新约定已要求顶层固定数字 `type=2`，
并让创建、查询、恢复、取消全部返回 `taskId/type/status/result` 完整快照。
**本次仅移除内置实现，没有完成这次协议升级，不能直接开启新版服务联调。**

后续以独立 Trace 项目 `docs/ZEUS-AI研判-TraceAgent三方交互流程与接口约定.md`
第 8、11 节为准，同步更新消费方模型、版本比较、身份校验和契约测试。
本仓库 `validation/trace_agent/` 中的早期约定保留为历史资料，不能作为新版兼容证明。

## 开关与 HTTP 配置

默认保持以下两个 SOC 调度开关关闭：

```dotenv
SOC_TRACE_DISPATCH_ENABLED=false
SOC_TRACE_AUTOMATIC_ENABLED=false
```

以后接入外部服务时，客户端必须由部署者显式配置以下变量：

```dotenv
SOC_TRACE_AGENT_ENABLED=true
SOC_TRACE_AGENT_BASE_URL=https://trace.example.invalid
SOC_TRACE_AGENT_API_KEY=replace-with-private-secret
```

以上域名与密钥是占位符，不能作为实际部署配置。变量由部署环境提供，本页不是
可直接启用的生产操作步骤。先完成新版协议适配，再在批准的环境验证真实调查。
即便选择开发用 mock 模式，也必须显式提供外部 HTTP 服务；SOC 不生成本机模拟报告。

保留的 SOC 调度默认从已有有效后续建议中选择问题，默认抽样 30%、北京时间每天最多
100 次新调查、最多两个远端调查在途。这是 SOC 调度预算，和 Trace worker 并发分别管理。
手工验证只绕过抽样，不绕过资格与配额；初判不等待调查，调查报告单独保存和展示。

## 离线验证

从仓库根目录执行消费方专项：

```bash
cd backend
uv run --no-sync python -m pytest tests/test_soc_trace_*.py -q
```

测试使用合成告警和 HTTP 响应替身，不启动内置或外部 Trace，不调用模型、MCP 或 ZEUS。
离线通过只证明本地消费者行为；独立 Trace 的真实查询、报告质量、部署及 ZEUS 回填
仍须单独验收。故障不能退回本仓库的模拟引擎，也不能覆盖初判或人工结果。
