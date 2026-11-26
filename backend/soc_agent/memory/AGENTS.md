# SOC Memory Guide

This directory owns governed SOC experience Memory. Memory is not chat history, current
alert evidence, tenant policy, or an action grant. Read `backend/soc_agent/AGENTS.md` and
the Memory sections of `.notes/ai_soc/soc-agent-solution.md` before changing it.

## Lifecycle

- Read-only colleague exports use `scripts/soc_memory_share_export.py`; see
  `docs/soc-memory-sharing.md`. Scope must name the experiment/generation or source
  round, never a guessed ordinal. Exported behavior counts and cohort consistency are
  review aids, not calibrated correctness or new applicability/activation authority.
  Keep full business-lesson boundaries and distinguish confirmed from retrieval-active.
- A Runtime run may create an admitted candidate or Pattern observation, never a
  confirmed Memory automatically. Replays and duplicate source events must be
  idempotent; ordinary low-value alerts must not create one Memory each.
- `Pattern observation`, `lineage`, and `profile` remain internal contract terms. The
  analyst UI presents them as alert samples and same-behavior groups, using a
  deterministic canonical behavior label rather than a Candidate summary.
- Fixed-window duration is a versioned cohort semantic. The generic profile defaults
  to 24 hours; a tenant profile may declare another bounded default. An explicitly
  supplied operator/evaluation policy overrides the profile default and is frozen on
  every observation.
  Fresh PingAn Runtime requests freeze a 180-day ordinary accumulation window in
  `memory_aggregation_window_seconds`, separately from the three matching-identity
  fields. Keep the historical Profile identity/index window at 30 days: old Runs
  without the optional field retain their original policy and idempotency. This
  change does not bump the matching Profile, rewrite approved Memory, rebuild corpus
  groups, or convert fixed UTC windows to rolling lookbacks. Experiment learning still
  uses its frozen full event range and existing aggregation policy; the static corpus
  navigation index remains a separate 30-day view. Explicit policies retain priority.
  CLI ingestion without policy flags inherits the frozen Runtime/Profile default;
  explicit flags select an operator policy, with omitted fields taking generic policy
  defaults. Do not turn argparse defaults into an implicit window override.
  New repeated-pattern candidates default to 365-day validity and review after 180
  days. New confirmation starts 365-day validity at confirmation time and preserves
  an explicitly specified candidate review interval, otherwise using 180 days. Existing
  confirmed Memory dates remain unchanged until an explicit governed update.
- An explicit corpus first-batch restart carries a server-owned `learning_generation`
  in its accumulation scope. It starts fresh support even for unchanged settings and
  the same source alerts. Omit the optional field for legacy scopes so their serialized
  identity and observation idempotency remain unchanged. Generated automatic and manual
  candidates retain this identity in source metadata; learning coordination and automatic
  same-alert Profile supersession must not cross generations. This is an accumulation
  boundary, not a Memory applicability condition. Only records whose required environment
  is exactly `dev-corpus-eval` may isolate governance comparisons, publication conflicts
  and published-scope precedence by this experiment/generation pair. Same-generation
  disabled narrow scopes remain boundaries; production and ordinary Memory governance
  are unchanged. Historical candidates and approved records are not mutated by restart.
  Candidate creation and publication must validate this identity against the exact
  persisted source observation (tenant, run, alert, Profile and accumulation scope),
  or the validated predecessor of an explicit revision. Client metadata alone cannot
  grant a generation boundary. Scope refinements retain their generation and deduplicate
  within it while legacy refinement keys remain unchanged.
- Continuous corpus accumulation shares the full experiment range across batches/configurations
  within one learning generation; the matching Profile/signature remains unchanged. Failed
  semantic review defers new support. Memory-dependent samples carry no independent lesson.
  Migration `0033_pattern_revisions` adds current-observation status and successor identity;
  partial unique indexes constrain only current source/occurrence rows. Replacement is atomic,
  source/scope-bound and idempotent. Historical payloads and ID reads remain immutable, while
  support and current behavior-group statistics exclude superseded rows. A corrected source
  retires pending candidate evidence; confirmed Memory retains its content and authority with
  a review-needed audit hint. Never reopen retired source snapshots through ordinary review.
- `MemoryAdmissionService` is the gate for candidate value. Promotion from a note or
  correction is explicit. Pattern construction requires stable similarity anchors,
  bounded windows, distinct-source support, and an auditable quality gate.
- Profile-owned `candidate_review_ineligibility()` additionally gates new automatic
  Pattern candidates and explicit completed-run promotion. PingAn requires its existing
  decision-eligible applicability (a required behavior fingerprint); a detector name,
  protocol, or nonempty list of weak components is insufficient. Weak observations still
  accumulate and remain visible, but report `missing_reusable_core_behavior` instead of
  entering pending review. This is not a Runtime analysis failure. Recurrence/quality
  thresholds are unchanged. Preserve existing candidates, approved reference-only Memory,
  historical navigation and Generic Profile reference-learning behavior; do not rewrite
  matching identity, remove history or manufacture a core feature to satisfy the gate.
- An authenticated analyst may explicitly promote any completed `AnalysisRun` through
  `SocReviewService.promote_run_to_memory()`. This bypasses the automatic recurrence
  threshold, not governance: the authenticated explicit action plus exact run/alert
  lineage is the promotion signal; an analyst note is optional and never grants authority.
  It still requires a reusable facet, creates only a `manual_note` `pending_review`
  candidate, and must not alter the run, ReviewQueue, retrieval state, or action authority.
  Its candidate identity is stable per run/alert; a later optional note must reuse the
  existing review task rather than creating duplicate candidates. Candidate review asks
  for the final verdict and optional business fact once; the service generates audit prose
  from the reviewed outcome and future-use mode. A separate reason is required only for a
  later retrieval enable/disable mutation.
  Learning views follow superseded candidates or replaced Memory through the shared
  scope-aware resolver. If no covering successor exists, retain the original history
  link; navigation must not widen applicability or reactivate an old record.
- Explicit run promotion and correction must resolve the tenant `SocMemoryProfile`, project
  facets from the exact persisted run, and build applicability through that Profile. When a
  Pattern observation exists, its server-owned environment overrides caller metadata. Do not
  fall back to generic facets merely because the action was initiated manually.
- If that run already has a persisted `MemoryPatternObservation`, manual promotion must
  carry its exact Pattern lineage metadata and a frozen snapshot of the cohort visible
  at promotion time. Automatic and manual learning share `memory/learning.py` scope
  resolution under the existing governance transaction lock. Open work is reused; approved
  scope comes from the reviewed Record, not the original Candidate. A narrowed IP scope
  must not suppress uncovered observations or mere partial/context-only matches. An open
  revision is the preferred review destination. Paused/expired records link to governed
  review, never automatic reactivation. Rejected, expired or deprecated candidates suppress
  only their own aggregation window; a later independent window can qualify again.
  `SocMemoryLearningView` owns the action shown by Web surfaces. Normalize legacy manual
  and automatic data-class locations without rewriting history or changing the Profile.
  Never reopen the rejected snapshot automatically. Equivalent automatic lessons use the
  same boundary, preserving idempotency within each window. Workbench list, execution,
  and audit projections show the candidate actually resolved by Pattern replay, including
  manual and cross-window candidates. Compare frozen evidence integrity only within its
  origin window; a different window is reinforcement, not missing source evidence. Reopening, revision, or
  supersession remains an explicit human-governed transition. Memory Center may reconcile older manual
  candidates by exact `source.run_id` plus tenant/Profile/environment compatibility at
  read time. This projection must not rewrite storage, increase Pattern support, or use
  fuzzy alert similarity.
- Candidate governance is separate from the alert verdict. `confirm` persists reviewed
  Memory; `reject` means do not persist that candidate. Only the audited `reopen`
  transition may return an eligible rejected candidate to review.
- Candidate inventory review-stage grouping is read-only and does not change stored
  statuses. `SocMemoryService.list_candidates(review_stage=...)` merges bounded,
  independently filtered status lanes before the global limit. Pending includes
  `confirmed_candidate`; closed includes rejected/superseded/expired/deprecated.
  HTTP callers must explicitly request `review_stage=all`; no-filter callers retain
  the legacy pending-only default. Exact `status` and grouped `review_stage` are exclusive.
- New decision-bearing confirmation requires reviewer-owned
  `soc.memory_business_lesson.v2`: detection scenario, observed business event,
  conclusion, business rationale, exact applicability, allowed generalization,
  invalidation conditions, and handling guidance. V1 remains read-compatible. A generic
  review reason or alert caption cannot substitute for it.
- Confirmation creates a retrieval-disabled record. Retrieval activation is a separate
  audited mutation with validity/review windows and optimistic version checks.

## Retrieval And Decision Use

- Preserve legacy query/approved conditions. New learning excludes entity values over
  512 from features/options, retaining raw evidence and existing gates; no hash/truncation. See
  [contracts](../../../.notes/reference-index/soc-agent-engineering-contracts.md).

- Applicability policy v4 freezes both selected behaviors (required presence) and the
  complete reviewed behavior coverage. Unchecking a known behavior makes it optional;
  it does not authorize unreviewed new behaviors. Uncovered current behavior stays
  context-only with a concrete comparison for the model, never an automatic risk verdict.
  Query object bindings keep source/destination and process host/account conditions
  together; an unprovable multi-object match cannot directly reuse a whole-alert verdict.
- Scope precedence is determined before directive authority and budgets, using proven
  containment, not score or condition count. Full inventory reads share the governance
  lock only while loading the snapshot. Previously published narrower scopes remain
  boundaries after suspension/expiry/deprecation. Restoring a broad answer requires
  `release_scope_boundary`, both versions and an audited reason; generic metadata cannot
  grant restoration. No new relational table or unbounded parent-child editor is used.
- Frozen source observations provide a separate, paged optional-entity directory.
  The UI does not receive their entire union. Preview, draft and review validate chosen
  values server-side. Refinement preserves its parent, freezes only covered sources and
  creates a pending candidate. Lesson drafting must not borrow excluded source narratives.
- Direct Memory reuse persists v4 observations with `lesson=None` and
  `conclusion_origin=memory_reuse`: recurrence evidence, not independent verdicts.
  Tenant-policy-only results create none. Both DEV Workbenches forward direct Memory
  results to the shared Pattern service and expose observations in trace/audit;
  neither entrypoints nor readers may blanket-skip them. Historical gaps require
  explicit processing, never read-side backfill.

- Model-visible reviewed prose retains the full lesson, including tail boundaries and
  invalidation conditions. Compare complete facets before bounding comparison items;
  never compare truncated prefixes. Whole-record retrieval and Prompt budgets still apply.
  Lesson drafting retains full selected source values and rejects oversized catalogs.

- Exact approved override directives may resolve a run before the primary analyzer, after
  enterprise policy checks. `find_directive_records` evaluates enabled tenant-scoped
  inventory without prompt Top-K/token limits and reuses normal validity, applicability
  and selected-behavior gates. Opposite exact answers must survive downstream as a
  conflict, not disappear when the later model context is bounded. Similar/context-only
  and reinforce-only records cannot take this shortcut.
- Persist direct use as `direct_reused`, with `base_model_evaluated=false`, frozen record
  version/hash and matched conditions. It is usage, not a new independent model opinion,
  Pattern support, helpful-vs-Base measurement or human confirmation. Existing explicit
  correction/revision and manual promotion remain available; no automatic approval.

- `scope_view.py` is a read-only detail projection. Registered Profiles may explain
  stored scope ingredients; only verified same-version expansions can hide redundant
  optional controls. HTTP detail DTOs add the view without changing stored records,
  applicability, retrieval, activation, or Prompt input. Unknown/older profiles retain
  opaque fingerprints. Remove only redundant values, not entire mixed groups. Review may
  select a subset of an optional group's values via `promoted_facet_values`; drafting and
  governance preview share the narrowing helper, and confirmation validates the complete
  narrowed contract. New selections use applicability policy v2 `reuse_conditions`:
  AND between conditions, OR within values; split entity/role prefixes (source AND destination).
  These limits gate direct verdict reuse only; a missed limit must not block otherwise eligible
  context-only reference. Base scope, tenant/profile/exclusions and saved legacy v1 restrictions
  remain unchanged. Record scope identity, governance comparisons and model comparison metadata
  include the new limits. Core/strong/weak aliases are not separate editable controls. Never silently
  widen saved conditions or reinterpret old mixed-OR groups as AND.
  Policy v3 `selected_behavior_components` is an explicit reviewer-selected subset of
  Profile-verified fingerprint ingredients. All selected values must occur, independently
  of order or duplicates. The original required fingerprint remains lineage only for v3;
  directive keys, scope identity, overlap and model comparison use the selected behavior.
  Null preserves legacy full-hash matching. Drafting, governance preview and confirmation
  share the server validation; at least one verified behavior must remain. Fixed scope,
  versions and exclusions cannot change. Exact reviewed v3 scopes take precedence over
  Profile filters derived from now-unselected source behavior; reference-only retrieval
  keeps the existing filters. Never silently activate or widen an existing record.
  A `rule:<16-hex>` entity is the shared hash of the canonical detection key,
  not an independent vendor rule ID. PingAn omits that duplicate optional value
  when constructing a scope with one required detector; verified old scope views
  mark it covered. Keep extracted/query/indexed entities and existing required or
  excluded conditions intact. Multi-detector OR scopes and unknown hashes are not
  implicitly redundant; do not strip every `rule:` value.

- Persisted Runtime resolves Memory after Skill selection and before catalog
  finalization/provider journaling, only through `SocMemoryService`. Retrieval failure is
  non-blocking.
- Eligible records are confirmed, explicitly enabled, validity-current, review-current,
  and tenant/profile compatible. Alert/run IDs are lineage, not matching facets.
- Canonical transport/service-port pairs and public CVE IDs are vendor-neutral facets. A
  tenant Profile may combine them with a versioned behavior-family policy, but IPs and
  ephemeral source ports remain occurrence/entity context. Any component-policy change
  requires a feature-schema/Profile bump, fail-closed exact reuse, and a pattern-facet
  projection that stays within the 20-group signature contract.
  New PingAn normalization `apply` executions compare the canonical facets of internal
  Profile 9 / v7 and 10 / v8, excluding only the versioned fingerprint. Identical
  ingredients and projection gaps retain Profile 9 and its exact reviewed reuse path; changes
  use direction-aware Profile 10. `off/shadow` use Profile 7 / v5. Explicit execution review
  options govern both the reviewer and new-run Profile, ahead of deployment defaults.
  Direction-aware service projection uses only the bound object's own TCP/UDP transport
  and valid 1..65535 port: `to_client` takes the source port, `to_server` the destination.
  Unknown/in/out direction, zero/missing ports and cross-object protocol/port borrowing
  cannot produce a service. Distinct or unresolved connections under an aggregate
  subject require an explicit observation binding before producing a strong service
  anchor; otherwise retain a projection gap. No HTTP fallback guesses a service role.
  The PingAn-only service-identity helper may separately prove an observed application
  service from trusted same-source endpoint/port/protocol provenance, explicit Adapter session
  roles and a unique HTTP transaction. It neither guesses transport nor rewrites direction.
  Fresh requests with this proof consider internal Profile 12 / schema v10; complete facets
  (excluding only the fingerprint) and gaps may preserve an identical frozen 9/10/11 scope.
  Missing/conflicting/forwarded evidence cannot borrow another subject's service.
  Verified typed HTTP facts select internal Profile 11 / feature schema v9 (including when
  projection produces only a gap). `memory/http_behaviors.py` consumes the merger's verified
  descriptors, grouped by owned source and HTTP subject. One indivisible `http_observation:`
  component contains fixed request/response types and optional Server product family; never
  hash supplementary prose, addresses, IDs, timestamps, product versions or directory paths.
  Server banner alone is weak. An observed request/response behavior is a matching anchor,
  not proof of maliciousness or success. Multiple HTTP subjects under one source, unbound
  facts or conflicting products cannot silently become a global union or legacy exact reuse.
  Rejected/untyped facts stay ordinary evidence. Closed types intentionally leave other
  traffic unclassified; expanding the vocabulary requires contract, validation and replay tests.
  Verified HTTP additions use the existing selected/covered behavior review path. Preserve
  detector and service projection gaps; HTTP content does not cure unrelated uncertainty.
  The shared Memory kernel does not parse
  detector vendor labels or create semantic facts. Keep old records/indexes untouched;
  the offline corpus index remains an Adapter-only navigation index, not an authority for
  a completed run's Memory scope. Workbench readers restore the frozen `memory_profile`
  identity and actual signature to select observations, even when the run's semantic-review
  mode differs. Only historical runs without a saved identity use legacy review-mode
  inference (`apply` -> Profile 8 / v6, otherwise Profile 7 / v5). Invalid saved identities
  fail closed rather than selecting another profile; new apply candidates use the
  actual selected identity and facets frozen on their request.
  Restore unchanged Profile 7/8/9/10/11 projectors for read/replay without rewriting,
  reprojecting through the current rules or reactivating old Memory.
  Server-owned `for_request` selection applies only to requests without a saved
  identity. Memory Center classifies currently generated off/shadow/apply identities
  (7/9/10/11/12) as current through `is_current_identity`, regardless of process defaults;
  Profile 8 remains historical. This display predicate must never relax retrieval,
  scope governance or directive identity checks, or propose a replacement solely
  because another current-family candidate exists.
  Replaying the same alert/signature does not increase support. New semantic signatures
  must not be attached to old observations or silently widen reviewed Memory scopes.
  The mandatory PingAn pre-delivery gate loads the fixed Profile 7 / v5 release baseline
  to verify historical list/detail/audit reads, approved reuse and out-of-scope rejection.
  Keep its original serialized records and matching expectations fixed; normal tests must
  not regenerate old samples through current code. The gate uses temporary state and must
  not rewrite business records, change reviewed conditions or require internal reruns.
  Directional-service and reference-compatibility regressions additionally verify
  frozen Profile 7/8/9 feature hashes, explicit observation bindings and reference-only
  authority. Ship these tests and their shared fixture modules with the required sources.
- Retrieval policy v2 runs exact-facet and text lanes over the complete eligible corpus,
  merges bounded candidates, and requires a Memory-type-specific strong anchor.
  Source/environment/category alone cannot admit a detection lesson or benign Pattern;
  do not regress to latest-N retrieval.
- A tenant Profile may reject canonical semantic conflicts before either exact or
  context-only applicability is accepted. Compatibility readers may recognize older
  canonical component encodings, but they must not read tenant raw aliases or silently
  reinterpret an unrelated behavior under the same detection key.
- PingAn's detector-scope `reference_applicability` branch delegates to `reference_retrieval.py` for
  eligible reviewed `review_hint` records without a directive whose required keys are
  exactly `detection_key`, `detection_signature` and `environment`. A difference in
  optional service features or a known historical Profile identity may yield only
  `partial` with context-only permission, never direct reuse. Evaluate saved required
  values and explicit reuse/excluded conditions under their existing authority rules;
  do not waive tenant/environment, activation/validity, CVE or behavior-family gates.
  Unknown identities and untranslatable explicit restrictions fail closed. Keep the
  original record bytes and exact applicability unchanged; this is a reference
  comparison, not a migration or an alternate directive path.
  A separate selected/covered semantic-scope branch recognizes frozen PingAn 9–12 identities.
  It verifies saved fingerprint ingredients, a shared reviewed concrete strong behavior,
  all explicit required/reuse/excluded/object limits and absence of known conflicts. Only
  service conditions may be missing from the selected behavior. It may recall a direct-use
  record as partial/context-only, preserving gaps and missing/uncovered conditions; the
  model receives explicit comparison text and `decision_directive_applicable=false`.
  `find_directive_records` continues to disable all reference compatibility.
- `M-*` is historical reasoning context, not `E-*` current evidence. Free-form Memory
  never deterministically changes a decision.
- Before freezing the M-* catalog, `ConfirmedMemoryAnalysisRequestEnricher` applies
  `soc.memory_context_precedence.v1` to the bounded eligible results. An exactly
  applicable, fingerprint-scoped reviewed true/false-positive lesson excludes opposing
  partial lessons related through matched canonical detection/scenario anchors from
  model reasoning. Keep them in `LLMAnalysisRequest.memory_context_exclusions` with
  identity, hashes, comparison and preferred sources, never as citable M-* or MemoryUse
  records. This is run-local selection, not deactivation or a new matching rule.
  No exact answer, unknown/suspicious exact outcomes, unrelated scopes, or contradictory
  exact answers must not trigger that exclusion. Never pick a winner by score/recency.
  Audit-only comparisons are not model-visible gaps and must not degrade a decision.
- Only a human-reviewed `SocMemoryDecisionDirective` may alter the post-Runtime decision.
  The exact record version, content/facet hashes, activation, validity, review due,
  minimum score, and required facets must all match. Record Base, Memory, Tenant, and
  Effective decisions separately. A directive never directly authorizes an action.
- Pattern applicability and decision-directive eligibility are separate results. A
  context-only retrieval must never be shown or consumed as an applicable directive.
- Within one `AnalysisRun`, one immutable `(memory_id, memory_version)` has exactly one
  final use effect: `context_only`, `reinforced`, `overridden`, or `conflicted`. Duplicate
  `M-*` projections must collapse to that identity in both the Decision contributor list
  and the persisted use record; prefer the projection that actually contributed to the
  decision and never increment Memory health twice.

- PingAn Profile 13 / feature schema v11 consumes Adapter-bound process nodes and
  verified command targets in fresh requests, including when semantic review is off.
  Target IP/PID/source offsets stay occurrence context; the command's TCP target port
  is a distinct condition from an observed network service. Preserve every source's
  detector identity and independent new detections while coalescing exact duplicates.
  Unresolved binding, source conflict, missing declared node fields or unproven command
  targets produce projection gaps and cannot become full exact coverage. Historical
  Profile 7–12 projections and reviewed scopes stay frozen; 13 has no implicit older-scope
  reference translation. `projection_usage` reports actual canonical facts used, gaps
  and context-only values; retrieval freezes this read-only accounting in the request's
  optional `memory_projection_audit`, never in matching keys or model evidence.

## Lesson Draft Assistance

- Saved run comparisons, not model wording, own machine matching facts. `matching_facts.py`
  supplies a read-only explanation to results and manual/automatic candidate sources; lesson
  Prompt v10 distinguishes these from human business confirmation. Missing old comparisons
  never imply exact reuse. The additive `MemoryPatternLessonObservation.memory_matching_facts`
  defaults empty; empty explanations retain old command hashes. A retry against a saved empty
  explanation may omit only this field for compatibility, never changes the saved observation,
  and still checks every original command field. Non-empty saved explanations remain hash-checked.

- `SocMemoryLessonDraftService` is reviewer assistance, not authority. It runs only after
  candidate admission and after an authenticated reviewer selects the technical verdict.
- The prompt receives bounded server-owned `D-*` facts. Optional reviewer business
  context may explain tenant facts; prior model/candidate verdicts remain observations and
  cannot override the reviewer selection.
- Runtime restores applicability from the candidate contract. The model cannot widen
  scope, invent facet values, persist the draft, enable retrieval, or approve the
  candidate. Reviewers may select verified core behaviors and add known optional
  reuse-only limits; generated prose cannot edit these typed conditions.
- Human-facing applicability prose uses localized labels plus original facet keys/values;
  the typed applicability object remains authoritative. Legacy prose may be localized
  only at read time and must not be rewritten in storage.
- Validate strict JSON/references and permit at most one bounded output-repair call. The
  literal guard accepts a `label:literal` wrapper only for a facet/applicability catalog
  entry whose exact label and complete typed string value form that wrapper. Never
  strip arbitrary prefixes, match suffixes, combine source entries, or split URI paths.
  Draft Prompt v11 and its repair prompt prefer `key=value` / Chinese colon and separate
  process names with arrows rather than inventing slash-joined identifiers.
  The generated lesson opens with editable business fields and read-only applicability.
  The drafter itself never persists; the reviewed batch workflow may save a separate
  `soc_memory_working_drafts` version, never a retrieval record. Only the existing review
  command publishes a confirmed Memory. Incomplete manual drafts are allowed, but
  generation requires an explicit reviewer verdict. Preserve source revision and draft
  CAS, append-only versions, bounded retries, provider provenance and usage. Concurrent
  source/edit changes must not overwrite drafts or automatically approve model output.

## Reinforcement And Revision

- Before activation, compare the full eligible record inventory, not retrieval top-K.
  Same strong typed scopes must not publish duplicate answers; opposing same-scope
  lessons cannot both be enabled, including reference-only lessons. Opposing overlapping
  directives are rejected. Profiles may declare `exclusive_scope_facet_keys`; disjoint
  entity sets do not prove disjoint applicability. Unknown overlap is conservative.
- Candidate review exposes a read-only governance comparison and accepts an explicit
  predecessor ID/version for atomic replacement. Reuse revision lineage and supersession;
  preserve old runs and history. A model verdict or tenant-policy handoff is not authority
  to replace a reviewed lesson. Reject stale versions without any partial mutation.
- Pending strong-scope proposals coalesce independently of risk class. Preserve their
  original content/quality snapshot, bounded additional source references, and events.
  Legacy candidates are compared read-only without a Profile bump or database reset.
- Governance check-and-write must share the UoW lock: SQLite write transaction or
  PostgreSQL transaction advisory lock. In-memory repositories are test-only and cannot
  perform atomic predecessor replacement.

- New analyst outcomes may reinforce, contradict, or propose a revision to an existing
  Memory. Keep observations and proposals append-only; do not mutate an old lesson or
  silently re-enable a deprecated/expired record.
- `SocMemoryService.propose_revision_candidate()` is the inventory correction
  boundary; candidate review may explicitly attach the same lineage at confirmation.
  The inventory command supports two explicit provenance modes. `observed_use` carries an exact
  source run and must verify the persisted `SocMemoryUseRecord` plus content/facet
  hashes. `operator_direct` starts from the Memory inventory without inventing a use;
  it freezes the current predecessor version/hashes and retains the predecessor's
  source run/alert when available. Both modes require typed issue, substantive reason,
  authenticated actor, idempotency key, and expected record version, then atomically
  suspend retrieval and create one `memory_revision` candidate.
- An `applicability_too_broad` revision must reload the traceable source `AnalysisRun` and
  rebuild facets/applicability through the current resolved Profile. Copying the predecessor
  scope would preserve the bug and is forbidden. If the run or sufficient canonical scope is
  unavailable, fail closed and leave the predecessor unchanged.
- One Memory may have only one open revision. A second request against a predecessor
  carrying `revision_pending=true` must fail with a conflict rather than creating a
  parallel candidate.
- Pending revisions remain discoverable through the candidate list's server-side
  `revision_of_memory_id` filter over persisted predecessor lineage, before pagination.
  This read path must work for existing records without a metadata backfill or new write.
- A revision candidate reuses the normal Business Lesson and applicability review. On
  confirmation, create a new record and mark the predecessor record/candidate as
  superseded/deprecated without rewriting their content. Retrieval activation for the
  successor remains a separate governed choice. While the revision is open, the
  predecessor carries `revision_pending=true` and the normal retrieval service must
  reject attempts to re-enable it. Rejecting or expiring the revision closes that flag
  but leaves the predecessor disabled; an explicit activation mutation is required.
  Candidate review may explicitly combine `reject` with `restore_predecessor`, expected
  predecessor version, activation validity and review scheduling. Close and activation
  must share one audited transaction, preserving content, scope and directive. This also
  supports the latest already-rejected revision while its predecessor is unchanged;
  stale, replaced, expired or subsequently modified records cannot be restored this way.
  Ordinary rejection remains disable-only. Restoration retries must never undo a later pause.
  Rejected revision candidates cannot be reopened with stale lineage. Start a new
  revision through a later exact Memory use or a new authenticated inventory review.
- Final-outcome comparison uses the explicit reviewer verdict even when a Memory was used
  as context-only. Exact applicable matches can support or contradict the lesson; partial
  context-only matches are `not_applicable` and do not punish it. A high-trust risk outcome
  contradicting a retrievable benign lesson suspends retrieval even when no directive was
  applied in that Run.
- Contradiction opens governed review and may suspend retrieval according to policy.
  A revision creates explicit supersession/version lineage so later analysis can show
  which Memory changed what decision and why.
- Pattern windows, candidate snapshots, later reinforcement, and distinct-source counts
  are separate persisted concepts. UI aggregation is a projection, not the source of
  truth.
- Operator inventory search is not Runtime retrieval. The record list may search Memory,
  Alert, Run, Candidate, Business Lesson, and typed facet fields, while
  `SocMemoryService.find_relevant_records()` remains the only production retrieval
  policy. A record match test evaluates one persisted run through that same retrieval
  gate in an isolated read-only projection; it must not call the LLM or write state.

## Evaluation And DEV Surfaces

- Memory quality uses `soc eval memory prepare|run` with held-out query alerts,
  independent analyst truth, and pairwise record relevance labels. Source alerts used to
  construct a Memory must not overlap held-out queries.
- The default simulation fixture freezes Profile 7 / feature schema v5 on every request
  and record. Replay must resolve that saved identity independently of the active
  normalization mode and still reject version mismatches; historical fixtures stay frozen.
- Report retrieval, Pattern applicability, directive eligibility, decision change, and
  action authorization separately. Simulation labels cannot establish rollout quality.
- Browser workbenches are enabled only with `SOC_DEV_MEMORY_WORKBENCH_ENABLED=true`, an
  isolated SQLite database, dev environment, real LLM analyzer, authenticated admin,
  and disabled external actions. Tenant policy remains disabled by default; the local
  PingAn acceptance launcher may enable deterministic rules, the reviewed bounded policy
  advisor, and the software-path catalog only with
  `SOC_DEV_WORKBENCH_ALLOW_TENANT_POLICY=true` and an explicit `dev` policy environment.
  This exception never enables external action execution. Workbenches orchestrate
  official services; React must not construct Patterns, approve candidates, or calculate
  decision lineage.
