# SOC to Trace boundary

This module is opt-in client, bounded question selector and copy-only handoff code. Importing it must not read
environment/configuration, start processes, connect to Trace, request a model,
enqueue investigation, or send callbacks. Pass explicit settings or an environment
mapping; `SOC_TRACE_AGENT_ENABLED` defaults off and is not an automatic-dispatch flag.

Use SOC-owned consumer DTOs from `soc_agent.integrations.trace_agent.contracts`.
They retain the earlier wire shape; compatibility with the independent Trace API
must be reviewed before any real connection. Do not import a Trace server package,
engine, worker, or embedded mock. HTTP calls make
one attempt, never follow redirects, bound response bytes and validate response
identity/version. Errors expose only operation/code/status, never provider bodies,
credentials or raw headers. An operation ACK cannot verify alert identity; callers
must obtain a validated full GET snapshot before adopting a report. No poller,
durable task coordinator or ZEUS outbox belongs in this scaffold.

Handoff inputs come from authenticated shared services: explicit business task,
tenant/environment/Run binding, saved original input and current effective outcome.
Never infer public task identity from run_id or alert_id. Preserve old Base answers
for audit; do not revive superseded gaps or treat all manual_checks as Trace work.
Questions must be explicitly selected and retain current-advice/operator provenance.
The optional selector may make one bounded model call returning existing source/index
references only; it never generates new gaps or uses keyword routing. Initial-analysis
prompts stay unchanged. Durable selection, quota and dispatch belong in SOC Core,
not this HTTP adapter. The shared handoff can hold an empty list; the automatic
coordinator never submits an empty question list.

Tests under `backend/tests/test_soc_trace_*.py` use only synthetic data and
httpx MockTransport and local fixtures. Mock and live application modes both require
explicit enabled HTTP client settings, endpoint and API key; mock means an external
DEV/test service, never an automatically started server. Run those tests after edits;
live investigation and ZEUS acceptance are separate, explicitly authorized work.
