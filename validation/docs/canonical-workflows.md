# Validation Canonical Workflow Contracts

These detailed contracts are the full, unchanged Canonical Workflows section moved
from `validation/AGENTS.md`. Read the applicable entries before working on their
validation tools or legacy deliveries; all requirements and historical boundaries
continue to apply. Later entries explicitly identify the earlier contracts they
supersede. Frozen earlier deliveries remain governed by their own recorded scope.

Paths beginning with `trace_agent/` or `compact_zeus/`, and standalone validation
script names, are relative to `validation/` unless an entry supplies a repository-root
path. The `trace_agent/` delivery tree is local-only, intentionally excluded from
Git; these contracts do not publish or authorize publishing its private artifacts.

## Canonical Workflows

- `trace_agent/implementation/step31_db_layout_correction/` supersedes Step30's
  release-directory assumptions for the already installed internal project.
  `zeus_soc_model` is the database instance directory: the sole new MySQL increment
  is `db/zeus_soc_model/SEC-MODEL-ALERT-TRACE1.0.0_0002_zeus_socdata.sql`.
  Preserve its SQL bytes and unrelated manifest entries; remove only exact known
  obsolete delivery files with backups. Restore the original custom wizard only
  when it still matches our replaced version; preserve other local customization.
  Keep wizard_before untouched. LOCAL SQLite setup is an explicit tools/sec_trace_dev
  command with a consistent backup and transaction, never a pipeline SQL file or
  an implicit installer action. Verify the original wizard with a Docker stub and
  the pasted correction against Step30, including deletion, repeat and exact restore.

- `trace_agent/implementation/step30_db_release_registration/` corrects Step29
  release wiring to the user's fixed STG/PRD incremental SQL at
  `db/zeus_soc/SEC-MODEL-ALERT-TRACE1.0.0_0002_zeus_socdata.sql`.
  Register it directly in project deploy_desc/deploy.json sqls.mysql; preserve
  unrelated manifest content and first-create SQL bytes, remove known already
  executed first-create references from this existing-DB upgrade. Package SQL
  from the manifest, retaining its relative path; the fixed SQL version is
  independent of application artifact versions. LOCAL SQLite is operator-managed
  local setup and does not enter the remote DB review process. The history-release
  command now checks registered files read-only; no separate NAS review directory.
  Source installers and builders never execute target SQL. Preserve frozen Step29
  evidence, exact backups, source-drift checks, and offline three-baseline rollback.
  Installer self-tests must run on Python 3.10/3.11/3.12 and with a symlinked
  temporary-directory ancestor, matching macOS /var to /private/var behavior.
  Do not pin hashes of ast.dump across Python versions: pin baseline source bytes
  and compare both parsed trees under the current interpreter. Fault-injection
  paths compare resolved locations and assert the injection actually happened.
  The user-authorized README override is limited to tools/sec_trace_dev/README.md;
  back it up exactly and retain conflict checks for all other business sources.
  Merge root Git ignore rules for the exact released DB files, preserving local
  rules and private-file exclusions. Do not stage files or commit on installation.
  Verify visibility with real Git in isolated synthetic repositories, plus repeat
  installation, partial-write rollback and standalone restore of local bytes.

- `trace_agent/implementation/step29_history_closure/` supersedes Step28's
  supplied-related-alert proposal design for enabled legacy sec assessments.
  Recall completed historical workflow tasks from the source table, using first
  hitLog topic/ruleCode and bounded scalar queries before fetching JSON. Extract
  seven existing JSON fields as nullable columns; all target DDL must use the
  existing DB approval/release process before the new ORM runs. Installers and
  CLI never execute target DDL. Backfill is explicit, paginated DML preserving
  JSON, status and timestamps. Reuse the current model request; cross-host/IP/UM
  homogeneous behavior is eligible, but rule labels alone are not evidence.
  Preserve ordinary prompts/disposition first, then validate a displayed DB
  candidate and follow older closed children to a transfer root. Close only the
  new transfer result before initial persistence, clear new-ticket follow-up,
  and retain its classification and executed safety actions. Do not inspect
  root Trace state or ZEUS acceptance. No new tables or grouping framework.
  Capture Celery request identity before async_to_sync using a ContextVar; never
  trust input task IDs. Invalid/ambiguous lineage keeps the normal assessment.
  Initial JSON and columns stay initial; latest composed/ACKed conclusions
  remain distinct outbox projections. Keep real-time callbacks and existing
  Trace admission; closed new alerts publish NOT_REQUESTED. Offline source-only
  install/rollback accepts pinned Step27/28 hashes; isolated MySQL test evidence
  is not PRD execution or live matching-quality evidence.

- `trace_agent/implementation/step28_same_event_association/` completes the legacy
  sec producer for the existing same_event pair. Pass supplied related-alert context
  through the five active assessment paths and reuse the current model request.
  Bound raw-log projection; preserve field roles and full values, reject ambiguous
  candidate identity, cross-log evidence and explicit conflicts. Model references
  are eligibility evidence, not proof of event identity or authority to suppress
  handoff. Preserve old assessment prompts/actions, disposition, sampling and bypass
  paths. Invalid optional proposals only clear the association. Type2 preserves
  initial association; ZEUS owns tenant/existence/master/cycle checks and atomic,
  idempotent duplicate handoff prevention. No new table or provider call. Keep Step27
  source and archives frozen; the ten-path update adds one pure module and includes
  offline install/rollback tests. Source completion is not live ZEUS acceptance.

- `trace_agent/implementation/step27_action_verdict/` follows the user's later
  instruction that legacy assessment prompts and final initial actions are authoritative.
  Constrain only the added initial classification: transfer permits risk/unknown;
  ignore permits benign/false-positive. Incompatible or missing classification falls
  back to unknown for transfer and the explicit legacy business false-positive scope
  for ignore, retaining the original grounds without inventing verified authorization.
  Apply after the legacy adapter and at final serialization/initial projection; preserve
  action merge, disposition calls, special actions and classification-disabled behavior.
  Successful Trace preserves all six investigation fields and aligns the new callback's
  ordinary recommendation both ways; changed recommendations use Trace rationale.
  Do not rerun disposition or rewrite initial history, warning flags, frozen messages or
  raw Trace evidence. Non-success only normalizes the new copy of initial classification.
  Keep the four-file offline source update hash fenced and reversible; old deliveries,
  prompts and the source ZIP stay frozen. Use stdlib unittest in the pasted installer
  so all bundled cases run without pytest. Offline mocks are not live model/ZEUS proof.

- `trace_agent/implementation/step26_dev_force_trace/` adds the legacy sec
  Mac DEV verification command under `tools/sec_trace_dev/`. Register the
  exact LOCAL submission before HTTP, bind it to its session, input and task,
  and preserve the normal initial result, Trace worker and callbacks. Keep
  retry receipts and ordinary sampling independent of the DEV override.
  The Mac operator menu, file picker and task diagnostics live in the same
  toolkit. The operational update includes the reviewed Step25 callback migration
  so freshly completed LOCAL tasks can publish without a NAS cutover marker.
  Stage that migration against the operator's exact source before committing the
  combined changes. Task diagnosis reads one SQLite snapshot. Single-task initial
  publication recovery previews by default, requires explicit send, and reuses
  the normal publisher only after verifying the saved result and absence of an
  existing initial publication or outbox entry.

- `trace_agent/implementation/step25_zeus_delivery/` sends new completions
  regardless of workflow age. Historical delivery is operator initiated,
  reads only message keys during pagination, and reserves each version before
  HTTP. Preserve ACK order, count uncertain outcomes, and require evidence
  before reconstructing a missing initial registration.

- `trace_agent/implementation/step24_zeus_fresh_delivery/` implements direct
  initial and Trace delivery for new workflows in legacy sec. Use the original
  workflow arrival time and the persistent per-environment NAS cutover. Reserve
  each message once and commit before HTTP. Send from the result hook, and on
  initial ACK release ready Trace versions for that task in order. Keep delivery
  outcomes for audit. Cover duplicate events, unknown ACKs, restart, concurrent
  initial and Trace results, and historical workflows. The Mac installer edits
  the return marker inside `ZeusAlertCallbackClient._callback` on the target
  copy. Preserve unrelated local source and its exact bytes through rollback.

- `trace_agent/implementation/step23_zeus_sender_throughput/` updates the
  scheduled ZEUS sender in the legacy sec application. Run maintenance once per
  tick, claim one eligible message at a time and record its delivery outcome
  before the next claim. Check the monotonic time budget between deliveries so
  the shared worker can return to Trace polling. Test the scheduled entry point
  and the original single-message invocation independently.

- `trace_agent/implementation/step22_zeus_sender_recovery/` updates the legacy
  sec callback sender. Select ordered workflow task IDs before reading results.
  On a recoverable MySQL backfill read error, record the stage and errno and
  keep dispatching committed messages. Select the next message ID, load its
  frozen body and record its lease under the existing coordinator transaction.
  Cover empty and nonempty batches, type/version ordering, lease fencing and ACK
  handling. MySQL stores the logical workflow `status` in `record_status`.
  Preserve the ORM key and test both business writes and backfill reads.

- `trace_agent/implementation/step21_sender_diagnostics/` changes only legacy-sec
  callback tasks.py logging. Preserve the caught-error return and five-second
  schedule; expose DBAPI original error text/code and associated traceback frames.
  Do not stringify SQLAlchemy wrappers or append statement/params/locals to logs.
  JSON-escape diagnostic messages. The original database error may itself include
  object names or problem values; do not promise full content redaction. Keep the
  offline Mac source installer hash-fenced and reversible, freeze older deliveries,
  and require worker reload after deployment. This collects evidence, not a DB fix
  or proof of delivery; do not force ticks, replay tasks or mutate outbox state.

- `trace_agent/implementation/step20_zeus_ack_codes/` updates only legacy-sec
  ZEUS transport: HTTP 2xx plus integer code 0 or 200, exact message `成功`,
  processed=true and matching alert identity are all required for success.
  Preserve the legacy ack_path/code-zero configuration selector, original signing,
  bounded strict JSON parsing and existing HTTP/business retry classification.
  Keep outbox bodies, versions and delivery ordering unchanged; existing blocked
  messages require explicit retry-delivery after the worker loads the update.
  Use an offline, hash-fenced, reversible single-file Mac DEV copy script. Freeze
  earlier deliveries and the source ZIP. Mock acceptance is not STG callback proof.

- `trace_agent/implementation/step19_stg_sampling/` changes only legacy-sec
  `config/sec_trace_deployment.json`'s STG sampling percentage to 100 for a
  user-authorized test, then restores the actual prior percentage. Preserve PRD,
  credentials, limits, activation cutoffs and later unrelated configuration edits.
  Store only the prior value and project identity outside the source tree;
  repeated application must not overwrite the recovery value. Keep scripts offline,
  reject ambiguous JSON and file/restore conflicts, and require the existing
  deployment process for STG to load changes. Do not bypass the remote CLI guard,
  reset quotas, replay prior sampling decisions or cancel already selected jobs.
  The executeType and initial-result admission rules still apply at 100%.

- `trace_agent/implementation/step18_stg_alert_model/` unifies legacy-sec initial
  alert routing: STG uses Qwen38_27B; PRD/LOCAL use Pub_DeepSeek_V4_Flash.
  Every priority must respect allowed models and circuit breakers. Normalize old
  STG task aliases before acquiring a worker lease; Qwen shares the existing
  DeepSeek_V32 queue and semaphore with capacity six. Do not add duplicate queue
  config entries or rewrite queued kwargs, historical results, or private config.
  Clear original and effective pending entries after admission. Update all API
  and initial-worker instances together; retain old queue consumers to drain work.
  Keep the four-file Mac DEV copy script offline, hash fenced, reversible, and
  tolerant only of the documented exact one-line manual default-model variants.
  Earlier deliveries and the uploaded ZIP stay frozen. Offline tests cannot
  establish live model availability.

- `trace_agent/implementation/step17_execute_type_gate/` restricts new legacy-sec
  Trace admissions to raw executeType zero (integer 0 or trimmed string "0").
  Check the source alert, not model output or Pydantic/int coercion; booleans,
  floats, missing and malformed values fail closed. Wrapped input cannot fall
  back to an outer zero; conflicting outer values also reject. Apply one helper
  to both automatic and manual registration, including their backfills, before
  selection quota or manual-slot consumption. Preserve initial_failed precedence
  and successful initial callback content; rejected new tasks have no Trace job
  and naturally publish NOT_REQUESTED. Zero remains subject to existing selection
  policy. Existing decisions, jobs (including pending), initial snapshots and outbox
  bodies remain authoritative; this update does not retroactively cancel or rewrite
  history. Keep the three-file installer offline, baseline/hash fenced and reversible;
  default the self-contained copy command to Mac DEV's `$HOME/sec_know_model`,
  retain an explicit project-path override, and freeze earlier deliveries and the
  uploaded ZIP. SQLite/mock checks are not intranet
  MySQL, Trace or ZEUS acceptance.

- `trace_agent/implementation/step16_startup_check/` replaces legacy sec's obsolete
  startup distribution self-test with static queue-config and bounded loopback HTTP
  readiness checks. Keep the old script path and replace only its launch command;
  preserve all other launcher commands, including the preexisting cleanup. Never
  POST tasks, mutate Redis counters or delete work in this checker. Use consecutive
  healthy rounds, explicit request/overall timeouts and flushed value-safe diagnostics.
  Do not import private application config during validation or installation. Resource
  snapshots do not establish a Pod termination cause; readiness success is not DB,
  Celery, Trace or callback acceptance. Back up only the two changed sources, support
  a commented old launch command, preserve unrelated edits and fence rollback conflicts.
  Earlier deliveries and the uploaded private ZIP remain unchanged.

- `trace_agent/implementation/step15_normal_action/` extends Step11's final callback
  action mapping under the user's explicit authorization: validated Trace SUCCESS
  with verdict 正常行为 or 检测误报 changes an initial 转交 to final 忽略. Other
  verdicts, states and initial actions remain unchanged. Preserve the six Trace
  fields, initial rationale/nested history, compatibility signature and internal
  checklist behavior; do not execute or undo dispositions. Only replace wire.py
  with bounded backup/rollback and offline tests. Earlier deliveries stay frozen;
  old outbox bodies and duplicate versions never get rewritten. Install after
  Step12; its old installer separately fences the Step11 wire hash, even though
  its database manifest does not own wire.py. Verify new callback generation and
  keep historical results clearly distinct from patch acceptance.

- `trace_agent/implementation/step14_dev_toolkit/` installs the existing legacy-sec
  DEV workflow once under the intranet project's `tools/sec_trace_dev/`. Keep the
  toolkit additive: no service/config/database/credential changes during install.
  Resolve the project from the installed entry point and force LOCAL; Trace starts
  through its own dev.py. Startup shortcuts retain the existing worker/Beat split.
  Use explicit sampling commands and a required batch label, never auto-generate
  a new submission purpose after timeout. Bundle Step05's frozen Python entry and
  Step03/13 readers unchanged; do not fork admission or callback logic. Default
  help is inert; task views require an explicit taskId and unselected tasks remain
  exportable. Preserve modified existing tools, support idempotent install despite
  Python caches, and test shortcut routing plus actual installation/usage offline.

- `trace_agent/implementation/step13_local_result_export/` is a standalone LOCAL
  result reader for legacy sec tasks, including `initial_ignore` / `not_sampled`.
  A source task is sufficient; missing Trace rows must not become task-not-found.
  Read the existing SQLite file with mode=ro, query_only and a single read snapshot,
  then close before writing a private new result directory. Guard LOCAL before
  loading business configuration; do not import the ORM, application engine or
  repositories, call HTTP, initialize tables, change sampling or dispatch tasks.
  Export agent_response and stored callback bodies verbatim, with current task and
  LOCAL filters; absent results stay absent, never synthesize a Trace or callback.
  Keep Step03/05 copy commands frozen; the new copy command is not an installer.
  Test temporary databases, missing results/tables, scope, byte preservation,
  permissions and repeated exports; update the existing DEV walkthrough.

- `trace_agent/implementation/step12_mysql_release/` supersedes Step10 for the
  user's new MySQL 8.0.41 database `zeus_soc_model`. Provision all 11 legacy ORM
  tables and 11 adapter tables for new tasks; historical data stays in the old
  database. The exact first-release SQL is
  `db/zeus_soc_model/SEC-MODEL2.1.1_0001_zeus_soc_modeldata.sql` and the common
  descriptor uses `sqls.mysql`. Follow Trace's platform-DDL-before-app process
  and the user's simple wizard format; retain `deploy_desc/deploy.json`, root
  `deployflow.properties`, `deploy_desc_pks/Dockerfile` and sec's image identity.
  Preserve existing private config bytes and Step11's callback contract. MySQL
  tables have internal bigint auto-increment IDs, business unique keys, four
  audit columns, Chinese comments, idx_/uk_ names, InnoDB/utf8mb4_bin and no SQL
  foreign keys. Keep ORM business attributes, explicit relationship joins and
  labelled Core projections so numeric IDs never replace external taskIds.
  LOCAL SQLite retains its schema. Remote startup only checks platform-created
  tables; it must not create, alter, seed or repair the schema. Use incremental
  source patches, isolated tests and file-only rollback; do not import credentials
  from root_config during preparation or copy them into this delivery. Preserve
  older deliveries and historical PostgreSQL SQL outside the new execution list.
  Preserve `with_variant(LONGTEXT(), "mysql")` when cloning scalar column types:
  SQLAlchemy 2.0.22's `TypeEngine.copy()` loses this mapping. Use a standard shallow
  copy for these basic types in both runtime projections and physical metadata;
  do not shrink the SQL or weaken capacity validation. Run the isolated installer
  and large-payload/readiness regressions with 2.0.22 as well as the current local
  SQLAlchemy before rebuilding the copy command.
  Treat root `deployflow.properties` as operator-owned configuration: validate
  the existing required release values with the release checker and retain its
  bytes/mode, including removed optional Java/Maven/Tomcat settings. Record the
  retained bytes in the new manifest; do not exempt other managed source files
  from their hash checks. Test edited properties across v4/v5 upgrades, repeat
  runs and rollback, plus invalid/duplicate required settings before any write.

- `trace_agent/implementation/step11_callback_contract/` restores the agreed
  legacy-sec ZEUS callback scope per the user's 2026-11-19 correction. Only replace
  `sec_zeus_callback/wire.py`; freeze earlier deliveries and preserve database,
  configuration, raw initial results, submitted questions and stored outbox bodies.
  Strip `analysis_result.verification_items` and `verification_items_status` from
  newly built type=1/type=2 copies, including type=2 built from old initial snapshots.
  Keep internal short-question generation/selection and one investigation per task.
  For validated Trace SUCCESS + verdict=检测误报 + original alert_action=转交,
  output 忽略 without the Step05 checklist gate. Preserve initial alert_rationale
  and nested execution/history objects; copy the six Trace fields exactly. Do not
  recursively scrub model trace text or rewrite existing messages at old versions.
  Keep submitted_questions as a compatible build_trace keyword for installed Stores.
  Test public payloads, internal selection, frozen snapshots, duplicate receipts and
  source-only installation offline; no business calls or automatic historical repair.
  This supersedes Step05's extra public checklist fields and action gate below.

- `trace_agent/implementation/step10_database_release/` adds the legacy sec's
  static PostgreSQL release through its wizard scripts. The user's later explicit
  company layout overrides the earlier preserve-old-paths reference: formal JSON
  is deploy_desc/deploy.json and properties is root deployflow.properties. The user
  explicitly requires sec's Dockerfile to stay at deploy_desc_pks/Dockerfile;
  do not adopt Trace's Dockerfile path. Follow the supplied simple
  shell demo: clear rel, mkdir rel/db/piseccore, copy db/piseccore/*.sql and the
  two descriptors, then docker build with sec's image prefix and the platform's
  vt2_unique_suffix. wizard_before only copies the version JSON. No added build
  wrappers, environment branches, preflight orchestration or reordered stages.
  The user confirmed release `SEC-MODEL2.1.1`, database `piseccore`, data account
  `piseccoredata`, runtime account `piseccoreopr`, and `sqls.postgresql`. Maintain
  one first-creation SQL for 11 adapter-owned tables and one formal deploy JSON;
  preserve WorkflowTaskModel, history, credentials, enabled flags and fixed cutoffs.
  Platform execution precedes application deployment; no runtime DDL outside
  explicit LOCAL. Remote initialization checks structure even when the NAS flag
  exists and stops startup on failure. Selection policy bootstrap uses ordinary
  DML under the existing coordinator lock, never schema creation. Preserve the
  existing Dockerfile, image identity and pure-Shell wizard entry points; artifact
  checks are read-only, not another release generator. Upgrade the Step09 runtime
  manifest to version3 so frozen older installers cannot overwrite the new helper.
  Revised first-creation SQL follows the shared DB review: bigint sequence-backed
  internal id, nonnull audit timestamps/actors and business unique keys, Chinese
  comments, idx_/uk_ names, no foreign keys. PG audit triggers own update stamps;
  explicit per-repository column projections preserve external identifiers and
  LOCAL SQLite metadata/history. Do not switch shared globals based on environment.
  Install manifest v4 accepts frozen Step10 v1/v2/v3 sources, backs up and relocates
  only the two descriptors. Restore the v3 Dockerfile move and its optional
  deploy_sfe.sh path edit, preserving actual Dockerfile bytes and mode; leave
  original-layout Dockerfiles in place. Never migrate a live DB during installation.
  Scope backups to changed source; never execute SQL during installation. Target
  schema/permissions remain deployment checks. The user's compatible PostgreSQL
  product version1.5.1 is not a known upstream kernel version; isolated PG16.11
  acceptance does not prove that target or ZEUS. Platform supplies opr sequence
  USAGE in addition to table DML; do not add GRANT to the release SQL.
  After database release, pure application versions use explicit
  `sqls: {}`; retaining historical SQL in artifacts does not authorize execution.
  SQL glob copying into an explicit rel/db/piseccore directory follows the demo
  and avoids directory-trailing-slash differences. Keep prior fixtures frozen.

- `trace_agent/implementation/step09_fixed_release_config/` supersedes Step08
  under the user's explicit intranet release authorization: copy existing Trace
  STG/PRD API keys and callback tokens into sec's fixed, Git-trackable configuration
  on the intranet Mac. Generated credentials belong only to the user's intranet
  private repository; do not embed real values in this external delivery, tests,
  diagnostics or review output. Set both environments' Trace, ZEUS callback and
  automatic selection flags to true, with 30% sampling, 100/day and max_active=3.
  Containers read sec's own configuration without Trace checkout or secret env
  injection. Keep LOCAL behavior and existing worker/Beat topology. Synchronize
  fixed remote selection policy with the existing DB row under its coordinator
  transaction; equality does not bump versions or refresh activation. No DDL in
  installation or ordinary runtime; preserve explicit init-db paths and historical
  decisions, inputs and outbox messages. Prepare fixed cutoffs once and retain them
  on repeats; finalize the actual common cutover boundary in the separately deferred
  database/release step after old ingress is drained, since a preparation timestamp
  alone cannot prevent replay of tasks delivered through the old callback during
  the build gap. Preserve narrow backups/rollback, Git-only deployment and Mac root
  alias tests; Docker sets the tracked secret configuration to mode0600. Earlier
  Step08 and older payloads remain frozen. Offline preparation is not DB readiness
  or true ZEUS-originated end-to-end acceptance.

- `trace_agent/implementation/step08_git_deployment/` supersedes step07's private
  JSON build-context requirement for the user's Git-only sec deployment pipeline.
  STG/PRD load one tracked, credential-free policy and container-injected
  `SEC_TRACE_API_KEY` / `SEC_TRACE_CALLBACK_TOKEN`; reuse existing ZEUS origin and
  signing credentials. Keep LOCAL file behavior and existing worker/Beat topology.
  Do not generate activation times at build/startup, turn on features during an
  upgrade, invent CyberArk objects, or fall back to another environment/old file
  override. Migrate only existing enable flags and stable cutoff into the public
  policy; preserve an existing public policy verbatim. Retain old secret files on
  disk and ignored, remove their mandatory Docker permission block, and explicitly
  include public policy/upgrade manifest in Git. Remote configure commands must
  not create private JSON; remote activation changes require policy publication.
  Isolated checks must not import business configuration or query services/DBs.
  Test Git-visible-only staging, missing credentials, LOCAL compatibility, stable
  cutoff, CLI fencing, scoped backups/rollback and idempotence. Packaging/config
  success does not close the separately pending database and real STG gates.

- `trace_agent/implementation/step07_direct_environment_config/` supersedes step06
  configuration placement at the user's request. Copy only connection fields from
  existing Trace STG/PRD profiles into four fixed private JSON files in the legacy
  sec `config/` directory. Select them through the existing lowercase `env_profile`;
  keep LOCAL defaults and explicit path overrides compatible, with environment and
  destination validation. Extend only the adapter's PRD guards/health diagnostics,
  append one communication worker to each existing Supervisor configuration, reuse
  Beat, and preserve unrelated launch behavior. Docker adds only configuration mode
  enforcement. Never print credentials or silently overwrite differing files;
  repeat preparation preserves existing activation state. Private files stay out
  of Git and must enter the actual build context through the existing private
  delivery process; a Git-only build does not carry them. Run isolated tests before
  preparation writes, keep scoped backups and rollback failed writes. No alternate
  storage, schema operation, activation, service start or live acceptance is implied.
  Earlier step02–06 installer payloads remain frozen.

- `trace_agent/implementation/step06_stg_worker_config/` prepares only the existing
  legacy-sec STG communication worker and private connection files. Preserve prior
  deliveries and all unrelated launcher behavior: append one Supervisor program to
  the already-copied `config/celery_task.conf`, add its STG-only launcher, and leave
  `run.sh`, Dockerfile, existing workers/Beat, and PRD configuration unchanged.
  Read the existing Trace STG profile as data; reuse its API key and agreed callback
  token without generating/rotating credentials or editing Trace. Export disabled
  sec JSON files outside the source tree with restrictive permissions. Container-wide
  path variables must reach the API, all workers and Beat. No schema operation,
  alternate storage implementation, activation, live request, or model run belongs
  to this preparation. Configuration validity and a running idle worker do not prove
  service connectivity or full STG acceptance. Protect operator changes, keep scoped
  private backups, and test offline before preparation writes.

- `trace_agent/implementation/step05_verification_items/` extends the installed
  step04 adapter with a checklist generated in the same shared initial LLM call.
  Keep earlier deliveries frozen. Usually emit 1–2 items, at most 3; each question
  is at most 120 characters and its reason at most 80. Program-assigned IDs and
  null results are authoritative; missing/invalid lists never fall back to generic
  questions or another LLM call. Automatic admission requires a normal transfer
  result and valid Trace questions before existing sampling/quotas. Bundle all
  Trace questions into one frozen task; never investigate each item separately or
  automatically follow up report gaps. Non-Trace items retain null handler/result,
  with no operator task or new database schema. Callback report references must
  correspond to the actual frozen questions sent, including manual ARM mode;
  a report reference is not proof a question is resolved. Outstanding unassigned
  or unsent questions prevent automatic transfer-to-ignore changes. Old frozen
  tasks without checklist fields retain their previous behavior. Preserve private
  settings, source results, job inputs, and existing outbox snapshots. Checklists
  are additive callback fields; offline tests do not prove ZEUS UI/STG acceptance.
  The step05 source patcher permits operator changes inside the two legacy targets:
  retain exact-version compatibility, then locate required classification hooks
  structurally for incremental insertion. Preserve existing source bytes rather
  than unparsing or replacing whole functions/classes. Missing/ambiguous hooks or
  partial checklist installations stop before writing either file, with a named
  location; backups and rollback retain the operator's actual original sources.
  The explicit same-JSON checklist retest uses a separate fixed-purpose receipt
  scope to create one authorized new initial task without changing alert evidence,
  identity, settings, or old receipts. Check currently unfinished source/Trace work
  before the first POST. Once this purpose has a receipt, retries only reconcile
  that session, including uncertain outcomes; never generate a fresh scope on each
  invocation. Historical uncertain receipts do not block this explicitly authorized
  new operation. Keep this test utility separate from the installed runtime payload.
  A separate DEV flow retest accepts an explicit bounded batch label and reuses
  the frozen submitter with a distinct receipt purpose. Repeat the same label to
  reconcile, never rotate it automatically after a timeout. Preserve the old three
  copy commands byte-for-byte. The LOCAL walkthrough uses the actual new taskId
  for checklist/status/JSON export; default manual task IDs may refer to older work.

- `trace_agent/implementation/step04_auto_selection/` adds automatic selection to
  the installed legacy step02/03 adapter; keep both earlier deliveries frozen.
  Only newly created ZEUS tasks with a normal transfer initial result are automatic
  candidates. Persist all evaluated decisions, including exclusions, before initial
  callback publication. Stable sampling defaults to 30%; Shanghai-day selection and
  first-dispatch budgets default to 100, and active sec-owned investigations to 3,
  matching the current legacy-sec integration's Trace investigation capacity.
  Count uncertain/blocked submitted jobs as active; callback/reconcile terminal
  evidence releases capacity, not HTTP timeouts. Use the existing DB coordinator
  lock for admission and claim, preserve task/input identities, and keep network
  calls outside transactions. Disable pauses unsubmitted automatic work while
  already-submitted communication continues. Explicit ARM and auto mode are mutually
  exclusive. Do not retroactively investigate published NOT_REQUESTED results.
  Independent auxiliary tables belong to sec, not the proposed Trace reporting
  database (that proposal was cancelled). No second LLM selection call, new-behavior
  detector, Trace engine change, or live STG/MySQL acceptance is implied. Installer
  checks and source-only rollback must preserve legacy code and original task tables.
  The standalone auto-mode JSON test submitter uses the ordinary local initial-task
  HTTP endpoint and durable private submission receipts. It never arms a forced
  investigation or alters sampling/action/quotas; uncertain submissions reconcile
  the original session and never auto-resend. Local-created task IDs do not prove
  ZEUS registration or end-to-end callback acceptance.

- `trace_agent/implementation/step03_zeus_callbacks/` is the incremental legacy
  sec-to-ZEUS protocol upgrade; keep the frozen step02 payload and copy installer
  unchanged. Classification is added to the existing shared assessment request,
  not a second model call or action-to-verdict heuristic. Preserve the complete
  initial result and all extension fields when projecting investigation messages.
  Callback outbox/version writes share the Trace receipt transaction; sender HTTP
  runs outside transactions on the existing communication queue. Require the
  persisted type1 ACK before type2, retain exact message/version on retries, pin
  each message's destination, and never rerun disposition from a callback. ZEUS
  ACK requires integer code 0, processed true and matching alert identity; business
  code 500 is retryable. Keep LOCAL/STG opt-in, source-only backups and existing DB;
  activation admits only new tasks, and reenabling does not replay legacy messages
  from the disabled interval. Explicit test selection remains in step02; automatic
  sampling/quotas are not part of this delivery. No production/Trace engine changes,
  live model/ZEUS acceptance, or real MySQL proof follows from offline tests.

- `trace_agent/implementation/step02_sec_integration/` prepares the legacy
  sec_know_model adapter, not DeerFlow Runtime or the independent Trace server.
  The user owns Trace dev implementation; its callback contract and review handoff
  live in `TRACE-IMPLEMENTATION.md`. Copy commands install only reviewed hooks and
  an independent package, run isolated regressions before writes, preserve unrelated
  intranet edits, and never execute legacy launchers or import private configuration
  while preparing the release. First-stage selection is explicitly armed for one
  new completed initial task; old task IDs are excluded. Reuse the existing business
  task ID, SQLAlchemy database and Celery/Beat. Keep initial results, investigation
  state and transport errors separate. Durable revision receipts fence duplicates
  and stale delivery. Only a persisted terminal callback proves push delivery;
  reconciliation GET is separate evidence. Default unconfigured operation is inert.
  Do not send ZEUS type=2, activate sampling, migrate the Trace engine here, or claim
  real intranet integration from offline tests. Configuration is private mode 0600,
  source-only backups are scoped, and rollback preserves investigation records.
  The same-Mac configuration command reads the existing Trace DEV profile as data,
  verifies its callback against sec's configured port, and imports only connection
  fields without printing secrets or changing Trace. Existing matching sec settings
  are reusable; differing settings stop without replacement. Configuration-command
  refreshes preserve the frozen installer and payload/source manifest.
  The single-test submit commands use the armed alert identity and preserve original
  evidence. PKL uses the restricted loader; raw JSON is UTF-8, identity-checked and
  wrapped into the existing task request without rewriting logs or inferring related
  alerts. Both inputs invoke the existing local sec HTTP task endpoint once and share
  the same activation receipt. Keep a private operator receipt before submission;
  an uncertain HTTP result is reconciled by the existing source session, never
  automatically resubmitted. No historical model-answer reuse or bypass of handled
  alert guards. Operator commands do not replace the installed adapter payload.

- `compact_zeus/audits/memory_scope_coverage.py` reads frozen successful apply runs
  through SQLite `mode=ro` and compares the historical/current PingAn projections.
  Its reference scope is synthetic, not an approved Memory. It never submits alerts,
  invokes models, or changes operational records; matching structure is not accuracy.
  Keep the generated report in ignored validation storage with source-request hashes.

- `normalization_workbench_review.py` submits up to ten explicitly approved alerts to
  the loopback DEV Workbench in shadow mode. These are real operational DEV runs;
  the frozen supplements are applied only in a separate offline consumer comparison.
  Read complete persisted requests for hash checks, not the null-pruned Web DTO. Wait
  for the new run ID and released execution lease, not a previous completed trace.
  `--collect-only` never resubmits. Distinguish Profile-only changes from model additions,
  use the complete model projection for field visibility, and do not claim apply-mode
  decision accuracy or silently migrate Memory/index groups.

- `normalization_runtime_review.py` exercises the production semantic-review node on one
  explicitly selected real alert. `--confirm-live` permits one review call, not automatic
  output-budget escalation. Downstream analysis is deliberately stubbed to verify wiring;
  its verdict is not quality evidence. Save request/result/timing and source hashes in a new
  protected directory, with no operational Memory/index writes. Provider `length` remains
  a failed review even when the existing Runtime path can finish.
  Export the current review output JSON Schema beside the prompt. Record opt-in PingAn
  feature facets separately; structural presence is not fingerprint quality or evidence
  that an operational Memory was retrieved. Include merger/contract/consumer hashes.

- Build the corpus with
  `backend/.venv/bin/python validation/compact_zeus/corpus/build_alert_validation_corpus.py`.
  Generated data is grouped under gitignored `validation/compact_zeus/data/` by corpus,
  audit, review, compaction, and exploration purpose.
- The full labeled DAMS corpus uses `corpus/build_dams_labeled_dataset.py` under
  `validation/compact_zeus/`. It discovers all extracted batches under
  `datas/source/dams_exports/` by CSV header; unknown schemas fail explicitly.
  Stage expanded PKL/index/payload-store outputs separately, verify old-row retention
  and chronology, then replace the complete artifact set without resetting SOC Memory.
  Include `--supplement-pickle` with the curated 212-case corpus to retain special-test
  alerts in the Web. `--existing-dataset` supports append-only supplementation without
  re-reading CSVs; existing IDs win and new special cases receive no operational labels.
- `./scripts/soc-runtime-validation.sh checkpoint-d` covers deterministic D0-D6.
  D7/D10 are explicit-cost live boundaries; D8 Grounding and D9 Decision are
  deterministic; D11 is full-corpus deterministic compatibility/reexecution stability.
  D6-D11 are evaluation/maintenance stages, not extra Runtime nodes.
- `validation/compact_zeus/e2e/run_ten_alert_e2e.py` is the canonical one-directory
  ten-alert journey. It uses production services with isolated SQLite and explicit model
  confirmation. Its knowledge-review output is inert and is never auto-promoted.
- Internal PKL scale validation uses
  `validation/compact_zeus/internal_batch/run_pingan_runtime_batch.py`, the production
  `SocAnalysisService`, restricted loading, explicit live confirmation, protected output
  modes, source/payload/model/config hash resume keys, and staged expansion `5 -> 50 -> all`.
  It must not silently invoke MCP enrichment.
- `./scripts/soc-alpha-acceptance.sh all` is local/test Alpha evidence only.
  `./scripts/soc-alpha-readiness.sh all` packages the technical gate but keeps release
  decision and production readiness pending owner review.
