---
name: plan-marshall-phase-6-finalize
description: Complete plan execution with git workflow and PR management
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: plan-marshall
  skill: phase-6-finalize
---

# Phase Finalize Skill

**Role**: Finalize phase skill. Handles shipping workflow (assert clean tree, push, PR) and plan completion. Under the unconditional per-deliverable commit model, every deliverable was already committed on the feature branch during phase-5-execute, so finalize produces NO plan-level commit — it asserts a clean tree and ships (push + PR). Verification tasks have already been executed within phase-5-execute.

**Key Pattern**: Shipping-focused execution. No verification steps—all quality checks run as verification tasks within phase-5-execute before reaching this phase. Per-deliverable commits live on the feature branch; `main` receives the squash at merge — the squash-merge convention is unchanged.

**Required steps declaration**: This skill opts in to the `phase_steps_complete` handshake invariant. The canonical list of steps that MUST be marked done on `status.metadata.phase_steps["6-finalize"]` before the phase transitions is maintained in [standards/required-steps.md](standards/required-steps.md). Each built-in step's standards document terminates with a `manage-status mark-step-done` call whose `--step` value matches an entry in that file.

## Enforcement

> **Shared lifecycle patterns**: See [phase-lifecycle.md](../ref-workflow-architecture/standards/phase-lifecycle.md) for entry protocol, completion protocol, and error handling convention.

**Execution mode**: Follow workflow steps sequentially, respecting config gates. Each config-gated step dispatches to a standards/ document.

**Required skill load** (before any operation):
```text
Call the `view_file` tool on `plan-marshall-persona-plan-marshall-agent/SKILL.md` before continuing.
Call the `view_file` tool on `plan-marshall-workflow-integration-git/SKILL.md` before continuing.
Call the `view_file` tool on `plan-marshall-tools-integration-ci/SKILL.md` before continuing.
```

**Prohibited actions:**
- Never access `.plan/` files directly — all access must go through `python3 .plan/execute-script.py` manage-* scripts
- Never execute a step that is NOT listed in `manifest.phase_6.steps`. The manifest is the single authority — there is no fallback to a default step set, no inference from `marshal.json` config booleans, no per-step skip logic.
- Never skip phase transitions — use `manage-status transition`, never set status directly
- Never improvise script subcommands — use only those documented in this skill's workflow steps
- Never skip a step in the manifest list based on PR state, CI state, or earlier step outcomes. The ONLY valid skip condition is the resumable re-entry check (skip if already marked `done` from a previous invocation). Standards documents handle their own runtime state decisions inside their dispatched bodies.
- Never issue a raw `git` Bash call without `git -C {worktree_path}` (pre-worktree-removal) or `git -C {main_checkout}` (post-worktree-removal). No `cd` chaining, no implicit cwd. `{worktree_path}` and `{main_checkout}` MUST be resolved by the Step 0 entry step before any standards document runs.
- Never invoke a CI, Sonar, or GitHub/GitLab script (`ci`, `sonar`, `workflow-integration-*`) without an explicit routing flag. Forward `--plan-id {plan_id}` (preferred — auto-resolves the worktree via `manage-status get-worktree-path`) or `--project-dir {worktree_path}` / `--project-dir {main_checkout}` (escape hatch / explicit override after worktree removal). The two flags are mutually exclusive. The executor is cwd-pass-through; routing must be explicit at every call site.
- A **build** invocation is governed differently and is deliberately NOT in the rule above: resolve it via `architecture resolve` and run the returned `executable` **verbatim**, per the canonical-command contract (`extension-api/standards/canonical-commands.md` § "Build Commands", the rule owner; the agent-instructions file merely persists the resolved commands). `architecture resolve` returns no routing flag, so a rule demanding one at every build call site would contradict the canonical form every gate arm uses. Routing for a build is the caller's pinned cwd (ADR-002 pins it to the worktree for phases 5-6), not a flag.

**Constraints:**
- Strictly comply with all rules from persona-plan-marshall-agent, especially tool usage and workflow step discipline

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## When to Activate This Skill

Activate when:
- Execute phase has completed (all implementation and verification tasks passed)
- Ready to commit and potentially create PR
- Plan is in `6-finalize` phase

---

## Phase Position in 6-Phase Model

See [references/workflow-overview.md](references/workflow-overview.md) for the visual phase flow diagram.

**Iteration limit**: each step that requests a loop-back may spend `max_iterations` rounds of its own (default 3), and `max_wait_iterations` (default 10) rounds of waiting on an external quota — see Step 3 item 7b. The wait default matches the operator's standing review-quota policy of ten waits, so a quota refusal the policy would wait out is not halted a round short.

---

## Input Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `plan_id` | string | Yes | Plan identifier |
| `session_id` | string | No (optional) | The NEWEST host-platform session id — the identity forwarded to the external steps on the `--session-id` whitelist. It is not the token-enrichment population: `default:record-metrics` reads the plan's whole `status.metadata.session_ids` list so `manage-metrics enrich` measures every session the plan captured. Absent when the target's session identity could not be resolved (the identity-gated resolver in `plan-marshall/workflow/execution.md` dispatches finalize without it); there `record-metrics` skips `enrich` carrying the population-carrying gap flag. When the target could resolve an identity, the value is required and an absent identity keeps the hard block. |

### How to obtain session_id

**session_id**: the platform-runtime `session capture` operation APPENDS the session id to the plan's `status.metadata.session_ids` list at plan-init time, and again on any later capture. It is a LIST because a plan legitimately spans several sessions: each resume contributes an additional identity rather than replacing one, so a capture appends and never overwrites. Read it back via:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
  --plan-id {plan_id} --get --field session_ids
```

Parse `value` from the TOON output. Its **newest** (last) entry is the `session_id` this run resolves and forwards to the external steps on the `--session-id` whitelist. It is NOT the token-enrichment population: `default:record-metrics` reads this same list and forwards **every** entry to `manage-metrics enrich` — one `--session-id` occurrence per captured session — because a plan that resumed holds usage in each earlier session too, and passing only the newest entry dropped that usage while `enrich` still reported a successful run. A plan whose `status.json` predates the list carries the retired scalar `session_id` instead; fall back to that field only when `session_ids` is absent — and then it is the whole population, because it is the only identity recorded. On `status: error` or empty `value`, the orchestrator's identity-gated `session_id` resolver (in `plan-marshall/workflow/execution.md`) first attempts exactly one `platform-runtime session capture --plan-id {plan_id}` retry and re-reads the metadata field; when that single late capture also fails it asks the live runtime target whether an identity can be resolved this run — proceeding unenriched WITHOUT a `session_id` when it cannot (each unavailable ground carrying its named reason), aborting finalize with a clear message when it can — do **not** invent a filler value.

**token enrichment**: `manage-metrics enrich` never parses a session transcript itself — it forwards each `--session-id` it is given (and the plan's phase windows) to the platform-runtime `metrics normalized-tokens` op, which owns the entire transcript engine for the active target, and sums the per-phase buckets the op returns into one view. On Claude the op walks the session transcript and returns the normalized per-phase token categories. On OpenCode it reads the session database through the shared read-only session reader and returns measured per-phase buckets, the sub-agent totals and the run counters, reporting the root it measured so two ids inside one tree are not summed twice; it declines with a NAMED reason (`db_not_found`, `db_unreadable`, `schema_unsupported`, `session_not_found`) when that store cannot answer, instead of a blanket `transcript_not_found`. `enrich` degrades gracefully on any such `no-op` — a session that produced no measurement contributes nothing and is named in the result's `sessions_unmeasured` population with its reason, so a partially measured plan never reads as a fully measured one. When no `session_id` reaches `enrich` because the identity could not be resolved, the skip carries the population-carrying gap flag so the unenriched total is never read as measured; when the target could resolve an identity, an absent `session_id` keeps the missing-identity error.

## Phase-Entry Worktree Assertion

The Phase Entry Protocol's `phase_handshake verify --phase 5-execute --strict` call (see [`ref-workflow-architecture/standards/phase-lifecycle.md`](../ref-workflow-architecture/standards/phase-lifecycle.md#phase-handshake-verify-phases-2-6)) asserts the worktree-resolution contract before any phase-6-finalize work begins: when `metadata.use_worktree==true`, `metadata.worktree_path` MUST be non-empty AND filesystem-resolvable (the directory exists AND `git -C {path} rev-parse --show-toplevel` returns the same canonical path). When the assertion fails, the script returns `status: error, error: worktree_unresolved` and (under `--strict`) exits 1 — phase entry refuses to advance until the persisted metadata is repaired. Plans with `metadata.use_worktree==false` skip the assertion (main-checkout flow). The assertion is particularly load-bearing here: phase-6-finalize's branch-cleanup step removes the worktree, so a stale `worktree_path` at entry would point at a directory cleanup is about to delete or has already deleted on a re-entry. The assertion fires uniformly at every phase boundary; see deliverable 8 in the originating lesson plan for the full contract.

## Configuration Sources

The phase-6-finalize step list lives in the **per-plan execution manifest**, not in `marshal.json`. The manifest is composed at outline time by `plan-marshall:manage-execution-manifest:compose` and is the single source of truth for which steps fire on this plan.

**Manifest** (read in Step 2):

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  read --plan-id {plan_id}
```

| Field | Type | Description |
|-------|------|-------------|
| `phase_6.steps` | list | Ordered list of bare step IDs to execute (e.g., `push`, `create-pr`, …). Authoritative. |

**Cross-phase config from `marshal.json`** (read in Step 2 alongside the manifest):

| Field | Type | Description |
|-------|------|-------------|
| `phase-6-finalize.max_iterations` | integer | Number of loop-back rounds each requesting step may spend (default: 3). The count is per requesting source AND per cause, not shared — see Step 3 item 7b |
| `phase-6-finalize.max_wait_iterations` | integer | Number of WAIT rounds each requesting step may spend on an external quota (default: 10) — the `await` cause's own ceiling, separate from `max_iterations`. A wait round costs no fix round, and a wait exhaustion halts on its own count with its own grant remedy — see Step 3 item 7b |
| `phase-6-finalize.loop_back_without_asking` | bool | Symmetric counterpart to `phase-6-finalize.finalize_without_asking`. When `true` (default), a `loop_back` outcome from any phase-6-finalize step (FIX disposition, `pr-comment-overflow`, sonar-roundtrip FIX) continues inline along that step's recorded `loop_back_target` — `5-execute` dispatches the execute pipeline against the freshly-allocated fix tasks and then re-enters the finalize loop, whereas `6-finalize` re-enters the finalize loop directly and dispatches no execute pipeline at all — each requesting step capped by its own `max_iterations` rounds. When `false`, the dispatcher halts and returns control to the user. Read at runtime via `manage-config plan phase-6-finalize get --field loop_back_without_asking`. See Step 3 § "Loop-back continuation" for the dispatch shape. |
| `phase-5-execute.commit_and_push` | bool | When `true` (default), the unconditional per-deliverable commits made in phase-5 are pushed and a PR is created. When `false`, the run is local-only — the manifest's `commit_push_disabled` pre-filter strips `push`, `pre-push-quality-gate`, `functional-review` and `code-review` so no push happens. |
| `phase-6-finalize.finalize_without_asking` | bool | Forward-direction auto-continuation: when `true`, after `5-execute → 6-finalize` transition the orchestrator dispatches `phase-6-finalize` inline rather than halting and prompting the user. Read at runtime via `manage-config plan phase-6-finalize get --field finalize_without_asking`. The reverse-direction symmetric counterpart is `phase-6-finalize.loop_back_without_asking`. |
| `phase-1-init.branch_strategy` | string | feature / direct |

**Per-step params from the plan-local manifest snapshot.** Step-owned params (`review_bot_buffer_seconds` under `plan-marshall:automatic-review`; `touched_file_cleanup` / `do_transition` / `ce_wait_timeout_seconds` under `default:sonar-roundtrip`; `pr_merge_strategy` / `final_merge_without_asking` / `auto_rebase_threshold` under `default:branch-cleanup`) are NOT flat `marshal.json` fields. The dispatcher resolves each step's params via a single one-stop `manage-execution-manifest step-params get --plan-id {plan_id} --phase 6-finalize --step-id {step_id}` call keyed by step id, reading the param object snapshotted into the plan-local manifest body at compose time (with per-plan overrides via `step-params set`). The owning step's standards/workflow doc performs that read at the point it needs the param; this skill does NOT read step params from `marshal.json`.

A step is active if and only if it appears in `manifest.phase_6.steps`. Absent steps are NEVER executed. The order of steps in the manifest list is the execution order. The `plan.phase-6-finalize.steps` field in `marshal.json` is the *candidate set* — the input list `phase-4-plan` Step 8b passes to `manage-execution-manifest compose --phase-6-steps`. The manifest's `phase_6.steps` is the *resolved per-plan instance* of that candidate set and is the only authority this skill consults at dispatch time. The candidate set drives dispatch transitively; this skill itself never reads `marshal.json` for step selection.

---

## Dispatched workflows vs inline steps

Every default + project finalize step registered in `plan.phase-6-finalize.steps` is classified as either **dispatched** (run under `Task: execution-context-{level}`) or **inline** (pure scripts / trivial orchestration that earn no envelope) — exactly one classification per step, with no count claim to drift against a growing registry. Every dispatched step resolves under the phase-scoped registry `manage-config effort resolve-target --phase phase-6-finalize [--role <subkey>]`. `ci-verify` is a deterministic inline classifier whose green pass-through marks the step done with ZERO dispatch and whose red path files one taxonomy finding per failing check and returns the single `ci-verify` producer so the dispatcher runs exactly ONE `verification-feedback` invocation; CI completion itself is a dispatcher-resolved precondition (`requires: [ci-complete]`), not a sibling step (see Step 3 § "Precondition resolution"). The full per-step dispatched/inline classification, the step→role map, and the rationale live in [`standards/dispatch-inline-split.md`](standards/dispatch-inline-split.md) — the single source of truth the Execute Step Pipeline dispatch branch consumes.

**Record-before-return binds every dispatched step body — built-in included.** A dispatched step's body MUST land its terminal `manage-status mark-step-done` call BEFORE it composes its return TOON, never as a trailing action after the payload is assembled; a `status: done` return is not a substitute for the record, because the item-5d completion guard reads `status.metadata.phase_steps`, not the return. The governing invariant is [`../ref-workflow-architecture/standards/agents.md`](../ref-workflow-architecture/standards/agents.md) § the record-before-return corollary, which binds every dispatched leaf. This paragraph is the reach-point for **built-in** (`default:`) dispatched steps, whose bodies live in `standards/{name}.md` / `workflow/{name}.md` and have no shared authoring contract of their own; **external** (`project:` / `bundle:skill`) dispatched steps reach the same invariant through [`standards/external-step-contract.md`](standards/external-step-contract.md) § "Required termination". Both partitions of the dispatched roster are therefore bound, and neither reach-point restates the invariant it points at. The `plan-marshall:plan-retrospective` roster entry carries this guard explicitly (see `standards/dispatch-inline-split.md` § Dispatched steps).

## Step Types

Four step types are supported, distinguished by prefix notation:

| Type | Notation | Resolution |
|------|----------|------------|
| **built-in** | `default:` prefix (e.g., `default:push`) | Strip prefix, read `standards/{name}.md` and follow all steps |
| **project (dispatched)** | `project:` prefix classified DISPATCHED (e.g., `project:finalize-step-plugin-doctor`) | `Task: execution-context-{level}` with `workflow: {step's own SKILL.md notation}` — see the Execute Step Pipeline step's DISPATCHED-step dispatch branch |
| **project (inline)** | `project:` prefix classified INLINE (e.g., `project:finalize-step-deploy-target`) | `Skill: {notation}` with interface contract parameters |
| **skill** | fully-qualified `bundle:skill` (e.g., `pm-dev-java:java-post-pr`) | DISPATCHED → `Task: execution-context-{level}`; INLINE → `Skill: {notation}` with interface contract parameters, per the same classification |

**Type detection logic**:
- Starts with `default:` -> built-in type (strip prefix, validate against dispatch table)
- Starts with `project:` -> project type; further classified DISPATCHED vs INLINE per the "Dispatched workflows vs inline steps" section
- Contains `:` (other) -> fully-qualified skill type; classified DISPATCHED vs INLINE the same way

The dispatched-vs-inline classification (which project/skill steps dispatch under `Task: execution-context-{level}` vs load inline via `Skill:`) is owned by the "Dispatched workflows vs inline steps" section above — it is the single source of truth, and the "Interface Contract for External Steps" section's `Skill:` template applies only to INLINE external steps.

Each step declares an `order: <int>` value in its authoritative source — frontmatter on built-in standards docs (`standards/{name}.md`), frontmatter on project-local `SKILL.md` for `project:` steps, and the return-dict `order` field for extension-contributed skills. `marshall-steward` sorts the `steps` list by this value when writing it to `marshal.json`. This skill iterates the list as written and does NOT re-sort or validate `order` at runtime — the persisted order is the runtime order.

The materialized keyed-map step roster, each step's explicit `lane` (exclusion = `lane: off`; core / derived-state classes are immune to a weakening `off`), and the frontmatter-`order`-governed sequence — resolved through the single choke-point `_manifest_validation._sort_steps_by_frontmatter_order`, consumed by both the plan-local manifest composer and `manage-config steps-sort` — are the CURRENT model. The central lane / order / preset contract is [`extension-api/standards/ext-point-finalize-step.md`](../extension-api/standards/ext-point-finalize-step.md); this skill documents the roster and consumes the resolved order, it does not re-specify the lane/order authority. There is no compose-layer `order` field and no `run_at_all` boolean — a step is present iff it is in the manifest, and its position is its `order:` frontmatter.

### Built-in Step Dispatch Table

**This table is a restatement, not a source.** The authoritative built-in step set is each step doc's own frontmatter, discovered via `find_implementors('plan-marshall:extension-api/standards/ext-point-finalize-step')` and filtered to `source: built-in`; the table below routes exactly that set and must name each step's real doc path. Because the table is hand-maintained, the alignment is **pinned by a test rather than trusted**: `test/plan-marshall/phase-6-finalize/test_finalize_orchestration_routing.py` § `TestBuiltInStepDispatchTableMatchesDiscovery` asserts the row SET equals the discovered built-in set (both directions) and that every row's document path IS the discovered doc — so a row naming a doc that MOVED fails at quality-gate instead of silently at dispatch. Its sibling `TestDefaultPhase6StepsMatchesDiscovery` pins the same source's other restatement, `_manifest_core.DEFAULT_PHASE_6_STEPS`. When a built-in step is added, removed, or its doc relocated, update this table in the SAME change.

The compose-time step-resolution gate is the complementary guard, not a substitute: it fails loud with `unresolvable_step` for a built-in whose standards doc is MISSING, so a deleted doc can never reach dispatch. It says nothing about a row that points at a real but wrong document, which is precisely what the test above covers.

| Step Name | Standards Document | Description |
|-----------|-------------------|-------------|
| `default:finalize-step-sync-baseline` | `standards/finalize-step-sync-baseline.md` | Early baseline rebase — rebase the worktree feature branch onto `origin/{base_branch}` at the start of finalize so the downstream local gates and CI validate the actual to-be-landed tree (no force-push, no `ci wait` at this order) |
| `default:pre-push-quality-gate` | `standards/pre-push-quality-gate.md` | Inline last gate before push — `quality-gate` once per unique bundle derived from the live footprint by the `derive_gate_bundles` seam, then a whole-tree module-tests gate that escalates only on scoped-vs-whole-tree divergence risk |
| `default:finalize-step-simplify` | `standards/finalize-step-simplify.md` | Holistic post-implementation simplification sweep — collapse accidental complexity introduced across the plan's diff (dispatches under `--phase phase-6-finalize`, no `--role`) |
| `default:finalize-step-security-audit` | `standards/finalize-step-security-audit.md` | Proactive security-audit sweep — runs the shared five-stage engine over the plan footprint with each affected domain's `skills_by_profile.security` skills layered on; hardening edits are applied to the worktree and committed by the dispatcher's commit instrumentation after `done` (`persona: persona-security-expert`) |
| `default:functional-review` | `workflow/functional-review.md` | Functional review — grades every outline deliverable and success criterion against evidence, audits unrequested changes and the plan's own self-reports, and has a second dispatched party verify the grading before the round may close. Orchestrator-owned: the author runs dispatched or inline, the verifier is always dispatched from the inline context, and the inline context records the outcome. Grading and loop-back targets are [`standards/review-rubric.md`](standards/review-rubric.md)'s |
| `default:code-review` | `workflow/code-review.md` | Code review — reads every changed file whole and judges it against the review rules of the domains the change touches, the code-review spine and the project's conventions; every finding cites a rule, a location and a failure scenario, and a second dispatched party verifies the findings before the round may close. Orchestrator-owned, with the same author/verifier split as the functional review. Grading, citation forms and loop-back targets are [`standards/review-rubric.md`](standards/review-rubric.md)'s |
| `default:push` | `standards/push.md` | Push the converged branch (pure barrier; the dispatcher's commit instrumentation owns all commits) |
| `default:create-pr` | `workflow/create-pr.md` | Create pull request |
| `default:ci-verify` | `standards/ci-verify.md` | Inline deterministic executor (`scripts/ci_verify.py`) — green CI that passes the truthful-green gate marks the step done with zero dispatch; red CI classifies failures into the multi-failure-mode taxonomy, files one structured triage finding per failing check, and returns the single `ci-verify` producer as its needs-triage signal (`requires: [ci-complete]` in consume-failures mode) |
| `default:architecture-refresh` | `standards/architecture-refresh.md` | Refresh architecture descriptors (tier-0 deterministic discover + diff, tier-1 LLM re-enrichment) |
| `plan-marshall:automatic-review` | `../automatic-review/SKILL.md` | CI automated review — **FIND-only**: files PR comments via `github_pr fetch_findings`, then marks done; dispatches no triage of its own. Once both wait-region producers have filed, the dispatcher runs ONE unified triage over the union (see Step 3 item 7c below, `verification-feedback` `producer=finalize-feedback`; see [`findings-pipeline.md`](../ref-workflow-architecture/standards/findings-pipeline.md) for the architectural flow) |
| `default:sonar-roundtrip` | `workflow/sonar-roundtrip.md` | Sonar analysis roundtrip — **FIND-only**: files new-code issues via `sonar fetch_findings`, then marks done; dispatches no triage of its own. Triage runs via the same dispatcher-owned unified pass (Step 3 item 7c, `producer=finalize-feedback`) |
| `default:lessons-capture` | `workflow/lessons-capture.md` | Record lessons learned |
| `default:adr-propose` | `workflow/adr-propose.md` | Propose ADRs from the plan's architectural decisions — advisory, dispatcher-gated on a decision-shape Signal Gate (see Step 3 § "Adr-propose Signal Gate") |
| `default:branch-cleanup` | `standards/branch-cleanup.md` | Branch cleanup — adapts to PR mode or local-only based on create-pr step presence |
| `default:finalize-step-preference-emitter` | `standards/finalize-step-preference-emitter.md` | Inline per-plan preference-learning sweep — aggregates recurring `(module, finding-class, disposition)` patterns in the just-finished plan and files the threshold-passing ones as owed durable architecture hints (post-merge-ordered, so it names the owed `architecture enrich` calls rather than writing them) |
| `default:record-metrics` | `standards/record-metrics.md` | Record final plan metrics before archive |
| `default:finalize-step-print-phase-breakdown` | `standards/finalize-step-print-phase-breakdown.md` | Optional override mode: capture the Phase Breakdown table from metrics.md so the renderer emits it in place of the per-step [OK] block |
| `default:emit-landing` | `standards/emit-landing.md` | Terminal machine-readable emission — assembles the run's facts into one `kind: landing` inbox message for the epic to drain (inline; composed OUT of a non-orchestrated plan at compose time) |
| `default:archive-plan` | `standards/archive-plan.md` | Archive the completed plan |

### Interface Contract for External Steps

External steps split by the dispatched-vs-inline classification in the
"Dispatched workflows vs inline steps" section.

**INLINE external steps** (e.g., `project:finalize-step-deploy-target`,
`project:finalize-step-sync-plugin-cache`) load in the main context and receive
these parameters:

```text
Skill: {step_reference}
  Arguments: --plan-id {plan_id} --iteration {iteration} [--session-id {session_id}]
```

**DISPATCHED external steps** (e.g., `project:finalize-step-plugin-doctor`) do NOT use the `Skill:` template above —
they dispatch under `Task: execution-context-{level}` with the step's own SKILL.md
as the `workflow` prompt-body field. Their input contract is the **exempt set** —
the 5-field prompt-body shape (`name`, `plan_id`, `skills[]`, exactly one of
`workflow`/`instructions`, `WORKTREE`), the optional 6th-field extension `caller_phase`, and the
dispatcher-supplied runtime inputs `iteration`, `producer` and whitelisted
`session_id` — plus any step-specific fields the step declares in its
`requires_prompt_fields` frontmatter. Every one of those declared fields is
carried by the generic template's declared-field slot unless the step keeps a
dispatch body of its own. The exempt set is defined once, in
[`../extension-api/standards/ext-point-finalize-step.md`](../extension-api/standards/ext-point-finalize-step.md)
§ "Step-specific prompt-body fields"; do not restate its membership here. See the
Execute Step Pipeline step § "DISPATCHED project/skill step" for the dispatch shape.

In both cases the step body can access the plan's context via manage-* scripts (references, status, config).

#### Session-id forwarding and required termination

`--session-id {session_id}` is forwarded ONLY to external steps on a per-step opt-in whitelist (currently just `plan-marshall:plan-retrospective`), and every external step MUST terminate with a `manage-status mark-step-done --phase 6-finalize --step {step_name} --outcome {done|skipped|failed} --display-detail "{≤80-char, no-trailing-period, ASCII, single-line summary}"` call — a missing `display_detail` surfaces the `<missing display_detail>` placeholder and forces a `[FAILED]` headline. The whitelist, the how-to-apply steps, the full mark-step-done template with per-argument MANDATORY annotations, and the `display_detail` constraint list live in [`standards/external-step-contract.md`](standards/external-step-contract.md). The orchestrator resolves `session_id` (see "How to obtain session_id" earlier in this file) and forwards it verbatim to whitelisted steps.

---

## Mutation-settling stage (settle → push once → wait)

The finalize pipeline is a **mutation-settling stage**: every LOCAL, HEAD-changing step settles BEFORE the single push, and the wait region runs AFTER it off one settled HEAD. The stages, by `order:`:

- **SETTLE (local HEAD-changing, `order < 11`)** — `finalize-step-sync-baseline` (1, rebase→HEAD), `finalize-step-simplify` (3, edits→HEAD) / `project:finalize-step-plugin-doctor` (4, lint gate) / `finalize-step-security-audit` (5, hardening→HEAD), `functional-review` (6, the functional review of the settled tree — did the plan deliver what it was asked; ordered after the mutating steps so it examines the tree the push ships rather than a pre-simplification diff), `code-review` (7, the code review of the settled tree — is the change well made; directly after the functional review so both read the same settled tree), `architecture-refresh` (9, derived-state — refreshes the descriptors after the code-mutating settle edits, including security-audit's hardening, so the descriptors describe the settled tree), and `pre-push-quality-gate` (10, gate — sorts LAST in the settle band so its `head_at_completion` anchors the exact tree the push barrier ships; every `mutates_source: true` step ordered below it commits before the ledger row its builds write, so those commits are covered by it and produce no re-stale). Each mutating step's edits are committed on the feature branch by the dispatcher's commit instrumentation (Step 3 item 5f) before the barrier runs.
- **PUSH (`order: 11`)** — the single `default:push` barrier ships the fully-settled HEAD. There is exactly ONE push.
- **WAIT (post-push, `order > 11`)** — `create-pr`, `ci-verify`, `automatic-review`, `sonar-roundtrip` are the D4 **concurrent WAIT barrier** off that one settled HEAD (see § the wait-region narrative for the barrier mechanics — this section does not restate it). Post-push HEAD mutations that structurally REQUIRE the remote PR (sonar/review fix application) are NOT pulled before the push — they are absorbed by the D4 bounded re-settle mutation-fixpoint. `adr-propose` (62) then runs before `branch-cleanup` (70) merges, and **the merge gate itself enforces that ordering**: before it dispatches a merge, `branch-cleanup`'s pre-merge gate enumerates `phase_6.steps` up to its own entry and refuses with `merge_earlier_step_unrecorded` while any step in that prefix holds no terminal record, so a step skipped late is caught BEFORE the merge rather than by the end-of-phase `phase_steps_complete` handshake after it. The refusal names the steps and carries a `remedy` the two dispositions branch on: `dispatcher` (a step re-entry can run) releases the mutex, records `branch-cleanup` as a loop-back, and returns control here so the resumable re-entry check runs those steps in the declared order; `stop` (the sequence or a step state could not be read) releases the mutex and stops with the read fault surfaced, never a loop-back. See [`standards/branch-cleanup.md`](standards/branch-cleanup.md) § "Pre-merge step-sequence gate".
- **POST-RUN REVIEW (post-merge, `order > 70`)** — every step declaring `post_run_review: true` runs after the merge gate, because at least one input it reads is only determined at or after that gate (the merge outcome, the post-merge base-branch state, or the re-review barrier's bot comments and triage dispositions). Membership is the declared fact, never a list here — see [`../extension-api/standards/ext-point-finalize-step.md`](../extension-api/standards/ext-point-finalize-step.md) § "Implementor Frontmatter" for the P1 ∧ P2 discriminator. Such a step writes no tracked source (`mutates_source: false` is mandatory for it, and the mutual exclusion falls out of P2), so the post-merge band mutates nothing and needs no push.

**Ordering authority.** The settle-before-push-before-wait sequence is NOT a compose-layer `order` field and NOT a `run_at_all` boolean — it is governed entirely by each step doc's `order:` frontmatter, resolved through the single choke-point `_manifest_validation._sort_steps_by_frontmatter_order` (consumed by BOTH the plan-local manifest composer AND `manage-config steps-sort`). To move a step between the settle stage and the wait region, edit its `order:` frontmatter (settle `< 11`, wait `> 11`); the composer and `steps-sort` re-materialize the roster and the ascending-order validator asserts the barrier holds. See the roster block above and [`extension-api/standards/ext-point-finalize-step.md`](../extension-api/standards/ext-point-finalize-step.md) for the lane/order contract.

## Wait-region: the concurrent barrier off one settled HEAD

The post-push wait region awaits three EXTERNAL-latency signals — CI checks, review-bot comments, and the Sonar compute-engine — that all run against the single HEAD the settle stage pushed. They were historically awaited **serially**: `ci-verify` blocked for green CI, THEN `automatic-review` blocked for the review buffer + comments, THEN `sonar-roundtrip` blocked for the CE. Because the three processes run **concurrently on the remote** the moment the push lands, serial awaiting paid `sum(signal)` wall-clock for work that completes in `max(signal)`.

The wait region is now **one concurrent barrier**: all three signals are polled off the one settled HEAD at once, and the barrier **proceeds per-signal** — as each signal reaches a terminal state, the pipeline advances past it independently, rather than blocking the other two behind the slowest. The three signals remain **three distinct materialized steps** — `default:ci-verify` (`lane: minimal`), `plan-marshall:automatic-review` (`lane: minimal`), and `default:sonar-roundtrip` (`lane: full`) — each keeping its own `lane` and `order:` frontmatter. The barrier is a *concurrency pattern over how those three steps' waits are awaited*; it does NOT merge, drop, or re-lane any step, and it adds no compose-layer grouping (see deliverable-4 § "Section partition").

**Per-signal ratchets are reused, not replaced.** Each arm awaits through its own existing ratchet: the CI arm through the p50-seeded terminal-state `ci wait` (the #849 ratchet `ci_complete_precondition` drives), the review arm through the completion-aware bot-comment poll (plan-17 #884 D2), and the Sonar arm through the CE wait. The barrier layers **coordination** over those independent waits; it introduces no competing wait subsystem.

**Coordinator verb.** The provider-agnostic per-signal-proceed / re-settle decision is computed by the router-level `ci barrier` verb (implemented in `tools-integration-ci/scripts/_ci_barrier.py`; canonical surface in [`tools-integration-ci/SKILL.md`](../tools-integration-ci/SKILL.md) § Canonical invocations). Given the one `--settled-head` and one `--signal NAME:STATE[:HEAD]` per barrier signal, it returns `barrier_status` ∈ `{complete, waiting, failed, re_settle}` plus the per-bucket signal lists (`proceed` / `pending` / `failed` / `affected`). `waiting` means keep awaiting the `pending` arms; `complete` means all three settled at the settled HEAD; `failed` means a signal terminally failed at that HEAD (route it through the existing per-step triage); `re_settle` means HEAD advanced past where a settled signal was observed and the `affected` arms must be re-entered.

**Bounded re-settle (mutation-fixpoint).** A finding can post AFTER the barrier is entered (a bot comments, or Sonar surfaces a new-code issue) — a check-then-act window. The mitigation is a **bounded re-settle**: apply the fix → commit + push (advancing HEAD) → re-enter the barrier for the **affected signals only** (the `ci barrier` `affected` set), NOT a full finalize replay (the settle-stage gates — quality-gate, plugin-doctor, simplify, security-audit — are NOT re-run). Because a push re-runs every arm that validates against HEAD, the affected set is the barrier's own signals, and a clean re-entry (no new finding lands) settles them all at the new HEAD. The common case therefore **converges in ≤1–2 iterations**: iteration 1 applies-and-pushes the fix, iteration 2 observes all arms settled at the new HEAD → `complete`. This is the check-then-act / TOCTOU mitigation menu applied to the wait region — see [`ref-code-quality/standards/code-organization.md`](../ref-code-quality/standards/code-organization.md).

The barrier poll runs off resident context via the `await-long-running` detach seam so the large orchestrator context is not held during the wall-clock wait — that routing is documented in § "Barrier-detach routing" immediately below, and does not change any step's `lane` or `order:`.

### Barrier-detach routing (off resident context)

The wait-region barrier is a long-running orchestrator-tier wait, so it is **detached** through the shared [`await-long-running`](../plan-marshall/workflow/await-long-running.md) seam (as the `finalize-barrier` consumer) rather than blocked on synchronously. Detaching keeps the poll **off resident context**: the large orchestrator context is not held resident across the CI/review/Sonar wall-clock wait — the seam backgrounds the per-signal arms and the orchestrator wakes only on a notification, reading the compact `ci barrier` decision TOON, never the raw poll flood.

**Wake-on-transition contract.** The seam wakes the orchestrator on ANY barrier signal's **state transition** — a signal reaching a terminal state — so the pipeline proceeds past that arm the moment it settles (per-signal-proceed), NOT only when all three settle. It also wakes on **budget exhaustion**. On each wake the orchestrator reads the `ci barrier` decision (`barrier_status` + the `proceed` / `pending` / `affected` buckets) and advances the settled arms while continuing to await the `pending` ones. A `re_settle` decision re-detaches only the `affected` arms against the new settled HEAD (the D4 bounded re-settle), never a full finalize replay.

**Synchronous fallback preserved.** When the background primitive is unavailable (a non-Claude runtime, or `run_in_background` not honoured), the seam degrades to `await-long-running` step (g): the barrier awaits each arm's wait **inline** at its resolved timeout — the pre-detach serial blocking behaviour — still correct, only resident. The Claude-specific wake primitive stays contained behind the seam.

This is a **routing/narrative change only**: the three WAIT steps (`default:ci-verify`, `plan-marshall:automatic-review`, `default:sonar-roundtrip`) keep their own `lane` and `order:` frontmatter, and no materialized step is added or removed. Detaching governs *where the poll runs* (off resident context), never *which steps run or how they are laned*.

## Operation: finalize

**Input**: `plan_id`

### Step 0: Resolve Worktree and Main Checkout Paths

**This step runs before any other finalize step** and makes `{worktree_path}` and `{main_checkout}` available to every subsequent step and standards document. All git Bash calls and all build/CI/sonar/github/gitlab script invocations in the finalize workflow depend on these two values — no standards document may resolve them independently.

Read the plan status and extract the worktree path from metadata:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read \
  --plan-id {plan_id}
```

Extract `metadata.worktree_path`:

- **If present**: the plan ran in an isolated worktree. Capture the value as `{worktree_path}`. The main checkout is the parent of `.plan/local/worktrees/{plan_id}/` — derive `{main_checkout}` by stripping the trailing `/.plan/local/worktrees/{plan_id}` segment from `{worktree_path}`, or resolve it explicitly:

```bash
git -C {worktree_path} rev-parse --path-format=absolute --git-common-dir
```

The `git-common-dir` output ends with `/.git` inside the main checkout — `{main_checkout}` is its parent directory.

- **If absent** (pre-worktree plan or `use_worktree == false`): there is no worktree. Set `{worktree_path}` equal to `{main_checkout}`, where `{main_checkout}` is the repository root resolved via:

```bash
git rev-parse --show-toplevel
```

Log the resolved paths so they remain visible in model context for every subsequent Edit/Write/Read/Bash call:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-6-finalize) Finalize cwd context: worktree_path={worktree_path} main_checkout={main_checkout} — all git calls MUST use 'git -C' with one of these paths, all Bucket B script calls MUST pass '--plan-id {plan_id}' or '--project-dir <path>' (mutually exclusive)"
```

From this point on, every standards document loaded by the finalize pipeline inherits `{worktree_path}` and `{main_checkout}` from this step. Standards documents MUST NOT re-resolve these values.

#### Return-to-main ordering

Per ADR-002, the orchestrator enters finalize still cwd-pinned to the worktree (the pin established at phase-5 entry by `prepare_execute.py` — see `plan-marshall/workflow/execution.md` § "Orchestrator cwd-pinning (phase-5+)"). The finalize phase ends that pin, but the move-back and the worktree removal are SEQUENCED, not simultaneous:

1. **Move-back while the worktree is still present.** The atomic move-back script (deliverable 5) folds the plan's own global logs into the plan directory, moves the plan directory back to main, and runs under the merge lock — all while the worktree still exists:

   ```bash
   python3 .plan/execute-script.py plan-marshall:workflow-integration-git:integrate_into_main integrate \
     --plan-id {plan_id}
   ```

   `integrate_into_main.py` resolves its SOURCE (the worktree-resident plan dir, via `manage-status get-worktree-path`) and its DESTINATION (main's plan dir, via the sanctioned main-anchored resolver) **cwd-independently**, so it is correct whether invoked before or after the cwd return — it does NOT require any particular working directory. It also does NOT change the caller's working directory, does NOT remove the worktree, and does NOT regenerate the executor. On-main executor regeneration is performed later by the project-level `project:finalize-step-sync-plugin-cache` step (meta-project-only) after the harness sync — the executor stays a per-tree derived artifact (ADR-002), never file-moved onto main.

2. **Return cwd to main.** After the move-back returns, the orchestrator returns its own working directory to `{main_checkout}`. The plan directory and executor now live on main again, so the uniform cwd rule resolves them on main from this point. Because `integrate_into_main` is cwd-independent, the cwd return is not a precondition of the move-back — the only hard ordering constraint is the worktree-removal sequencing in step 3. The return is a convention rather than an enforced precondition — no script asserts it, and none can establish it either, since a subprocess cannot change its parent's working directory — so the `worktree-remove` call in step 3 does not depend on it happening: that verb resolves both its `git -C` target (through `marketplace_paths.main_checkout_root()`) and its move-back probe (through `marketplace_paths.resolve_main_anchored_path`, the same resolver the move-back writes through) without consulting the caller's cwd, and refuses with `error: cwd_inside_removal_target` (not overridable by `--force`) when the caller is still standing inside the worktree, instead of trusting that the return took place.

3. **Resume the remaining finalize steps, then remove the worktree.** With cwd back on main, the orchestrator resumes the remaining finalize pipeline; the worktree is removed last, by the `branch-cleanup` step. Removing the worktree before the move-back completes would strand the authoritative plan-state copy, so the move-back MUST precede worktree removal. That sequencing — move-back → resume → worktree removal — is the load-bearing constraint; the cwd return is independent of it.

The worktree-lifecycle and dispatch contract is the central standard at `marketplace/bundles/plan-marshall/skills/workflow-integration-git/standards/worktree-handling.md`; this section documents only the finalize-side return-to-main ordering and does not re-inline that contract.

### Step 1: Check Q-Gate Findings and Log Start

#### Log Phase Start

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-6-finalize) Starting finalize phase"
```

#### Query Unresolved Findings

```bash
python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings \
  qgate list --plan-id {plan_id} --phase 6-finalize --resolution pending
```

If unresolved findings exist from a previous iteration (filtered_count > 0):

For each pending finding:
1. Check if it was addressed by the fix tasks that just ran
2. Resolve:
```bash
python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings \
  qgate resolve --plan-id {plan_id} --hash-id {hash_id} --resolution fixed --phase 6-finalize \
  --detail "{fix task reference or description}"
```
3. Log:
```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize:qgate) Finding {hash_id} [qgate]: fixed — {resolution_detail}"
```

#### Fail-closed finalize entry on unrecorded execute commits

The `5-execute → 6-finalize` transition refuses committed-but-unrecorded
deliverable work (`manage-status` § "5-execute end-marker post-condition":
`phase_end_markers_missing` / `execute_commits_unrecorded` /
`branch_range_unresolvable`), but finalize
must not trust that gate alone — a transition recorded before the guard
existed, or a loop-back fix commit landed without its Step 10a settlement
row, reaches this entry holding the same silent skip. Before entering Step 3,
re-derive the identical condition (worktree-branch commits since the
divergence base vs `kind=change` ledger rows, via
`manage-change-ledger query --kind change`): when named branch commits carry
no row, **fail closed** — do NOT enter the dispatch loop. Either loop back to
`5-execute` (allocate the settlement bookkeeping as fix tasks and drive them
through the standard execute pipeline, then re-enter here) or refuse entry
with the unrecorded commit list. An unreadable marker store fails closed the
same way: entry without proven recording is the skip, not the gate. An
unestablishable commit range fails closed under `branch_range_unresolvable`:
when neither `origin/{base_branch}` nor the local base ref resolves (or `git
merge-base` / `git rev-list` fails), there is no comparison to run, so entry
without the range is refused rather than passed through.

#### Re-fire row pairing

Every finalize re-fire pairs its rows: a re-fired step's terminal
`mark-step-done` record never stands without its `record-step`
execution-log row (item 5e) and its `record-dispatch-boundary` row
(item 5c). The item-1 re-entry check detects a missing terminal record via
`assert-step-recorded --require-terminal` before dispatching, and items
5c/5e fire on every step return — dispatched or inline, `done` or
`loop_back` — so a terminal mark with no execution-log row is a contract
bug, not a degraded run. See items 5c/5e for the authoritative row shapes;
this paragraph states only the pairing invariant they jointly uphold.

### Step 2: Read Manifest and Cross-Phase Configuration

The phase-6-finalize step list is read from the **per-plan execution manifest** (`execution.toon`), not from `marshal.json`. The manifest is composed at outline time by `plan-marshall:manage-execution-manifest:compose` and is the single source of truth for which Phase 6 steps fire for this plan. This skill reads the manifest verbatim and dispatches — it carries NO per-step skip logic of its own.

**One bounded exception, immediately below:** Step 1.5's `reconcile` call is the single point at which live `marshal.json` is consulted, and it may amend the persisted list before the dispatch loop reads it. It heals a provably-stale entry; it never re-runs the decision matrix and never re-derives the selection. Past that one call the "reads the manifest verbatim" rule holds for the whole phase.

#### Read the execution manifest

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  read --plan-id {plan_id}
```

Extract `phase_6.steps` — the ordered list of step IDs (e.g., `push`, `create-pr`, `plan-marshall:automatic-review`, …) to execute. Step IDs in the manifest are **bare names** (no `default:` prefix). The dispatcher in Step 3 prepends `default:` when looking up built-in steps, but otherwise iterates the list verbatim.

**If the manifest is missing** (`status: error, error: file_not_found`): abort finalize with an explicit error — the manifest is REQUIRED. Re-run `plan-marshall:manage-execution-manifest:compose` from outline phase to repair.

#### Step 1.5: Manifest Reconciliation and Loadability Check

After reading `phase_6.steps` from the manifest but BEFORE dispatching any step in Step 3, reconcile the frozen list against live configuration, then verify each surviving step's standards file is loadable.

**Reconcile first.** The manifest is a write-time snapshot composed at outline time (see [`manage-execution-manifest/SKILL.md`](../manage-execution-manifest/SKILL.md) § "Manifest-on-Write Semantics"), so a plan that edits finalize configuration during its own run reaches this point holding a view its own edits have invalidated. Reconciling before the loadability check is what makes that case survivable:

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  reconcile --plan-id {plan_id} --apply
```

Parse the returned TOON and branch on `status`:

- **`status: success`** — the frozen list now agrees with live configuration. When `reconciled: true`, **re-read the manifest** (the step list changed under you) and use the reconciled `phase_6.steps` for the loadability check and the Step 3 dispatch loop. The `stale[]` and `backfill[]` lists name what moved; both are already decision-logged by the verb.
- **`status: error, error: unreconcilable_step`** — a frozen step's standards doc is missing AND live `marshal.json` still schedules it. That is the genuine defect (the plan deleted the file without sweeping `marshal.json`), not a stale snapshot. ABORT finalize with the returned `message` — do NOT enter Step 3, and do NOT reconcile it away.

The reconcile verb is the single authority on that distinction; this skill does not re-derive it. See [`manage-execution-manifest/SKILL.md`](../manage-execution-manifest/SKILL.md) § `reconcile` for the fail-direction table and why backfill is deliberately narrow.

**Then check loadability.** This is the manifest fail-fast guard: it converts a confusing mid-dispatch failure (a built-in step pointing at a deleted standards file) into an immediate, actionable error at phase entry. After a successful reconcile it is a cheap confirmation rather than the primary gate — it stays because it is the check that runs even when reconcile could not read live config at all.

For each `step_id` in the (reconciled) `manifest.phase_6.steps`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  validate-loadable --plan-id {plan_id} --step-id {step_id}
```

The script returns a structured TOON payload of the form `{status, step_id, standards_path, loadable, message?}`. Aggregate the per-step results across the loop. The caller MAY use the bulk form `--all` instead to validate every step in `manifest.phase_6.steps` in one invocation:

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  validate-loadable --plan-id {plan_id} --all
```

The bulk form returns `{status, results[N]{step_id, standards_path, loadable, message?}, unloadable_count}` and is the preferred shape when validating a non-trivial step list.

**On any unloadable step** (`loadable: false` for at least one entry): abort finalize with the canonical actionable message. Log the error and return a `status: error` payload — do NOT enter Step 3:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Manifest loadability check failed — step `{step_id}` is missing standards file `{standards_path}` — the plan likely deleted the file without sweeping `marshal.json`"
```

The actionable message is fixed by [`standards/required-steps.md`](standards/required-steps.md) § "Loadability Contract" — the wording above is the canonical phrasing the contract guarantees. Self-modifying plans that delete a `phase-6-finalize/standards/{name}.md` without also pruning `marshal.json::plan.phase-6-finalize.steps` are the motivating failure mode — and after the reconcile above, that is the ONLY failure this abort can now represent. A step whose doc is gone *and* which live config has also dropped was reconciled away rather than aborting here; one that survives to this point is still scheduled by live `marshal.json` and genuinely cannot run.

**Scope**: the loadability check applies to **built-in** steps only (bare names that resolve to `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/{name}.md`). External steps (`project:` / `bundle:skill`) are not validated here — their loadability is the responsibility of the host plugin cache, and a missing project/skill step surfaces as a `Skill: {ref}` resolution error during dispatch, not as a missing standards file. The `validate-loadable` subcommand returns `loadable: true` with no further check for external step IDs so the bulk-form caller does not have to filter.

#### Read cross-phase configuration

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-6-finalize get --audit-plan-id {plan_id}
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-5-execute get --audit-plan-id {plan_id}
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-1-init get --audit-plan-id {plan_id}
```

Read the flat config blocks for `max_iterations`, `max_wait_iterations`, `commit_and_push`, and `branch_strategy` from `marshal.json`. The `review_bot_buffer_seconds` param is NOT flat — it is a step-owned param of `plan-marshall:automatic-review`, resolved at the point of use via the one-stop `manage-execution-manifest step-params get --phase 6-finalize --step-id plan-marshall:automatic-review` call (see the per-step-params convention above and `../automatic-review/SKILL.md`). **Do not** read the `steps` field from `marshal.json` here — that field is the candidate set consumed by `phase-4-plan` Step 8b, not by this skill. The manifest's `phase_6.steps` list is the only valid source for runtime dispatch.

Also read references context for branch and issue information:

```bash
python3 .plan/execute-script.py plan-marshall:manage-references:manage-references get-context \
  --plan-id {plan_id}
```

**After reading configuration**, log the finalize strategy decision:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Finalize strategy: commit_and_push={commit_and_push}, manifest_steps={steps_count}, branch={branch_strategy}"
```

### Step 3: Execute Step Pipeline (Manifest-Driven, Resumable, Timeout-Wrapped)

Iterate over `manifest.phase_6.steps` (read in Step 2). The list is the manifest's authoritative ordering — neither this skill nor any standards document re-orders, filters, or skip-conditional any step.

#### Harness install freshness

In meta-projects that own marketplace bundles (notably the
plan-marshall repo itself), the project-local Phase 6 ordering pairs
`project:finalize-step-deploy-target` (order 81) with
`project:finalize-step-sync-plugin-cache` (order 85), placing both
**after** `default:branch-cleanup`, against the main checkout
post-merge. The first regenerates all three harness target trees
(`target/claude/`, `target/opencode/`, `target/antigravity/`) from the
merged source tree; the second mirrors each tree into its harness
install (the Claude plugin cache, the OpenCode install, the Antigravity
install), so the next session-boot re-derivation reads the same
authoritative tree the dispatcher just wrote to. The id
`finalize-step-sync-plugin-cache` names the Claude cache; the step syncs
every harness. On-main executor regeneration is performed by the
project-level `project:finalize-step-sync-plugin-cache` step (order 85)
immediately after the sync, once the Claude target has synced, in both
worktree and no-worktree finalize flows; `integrate_into_main` performs
the move-back only and does NOT regenerate the executor.

Meta-project finalize agents dispatched between `create-pr` and
`branch-cleanup` see pre-plan skill bodies in the host cache (the harness
sync now runs later, post-merge). This is acceptable — see the
`what_this_gives_up` analysis in the originating lesson for the
deliberate-trade-off rationale: tool calls resolve against worktree
absolute paths and the executor reads notation paths fresh per
subprocess, so only `Skill:` dispatches consume the in-process
registry, and the meta-project case is explicitly accepted.

Consumer projects do not own bundle sources, so they do not register
either step. Their finalize dispatches load whatever the host plugin
cache holds, which is exactly the published bundle definitions.

**Resumable re-entry semantics**: Before dispatching each step, read the current step record from `status.metadata.phase_steps["6-finalize"]`. If the step is already marked `done`, skip dispatch entirely (no re-run, no log noise — the previous run completed it). If the step is marked `failed`, retry it from scratch — the retry is a NAMED continuation and is checked as one before the re-dispatch: `halt_continuation check --continuation retry --attempt {n}` (§ "Halt continuation roster"), whose refusal (`retry_bound_exhausted`, `retry_bound_not_documented`, `escalation_unanswered`, `halt_unreadable`) stops the re-entry and is surfaced instead of retried. If the step has no record, read its halt state BEFORE dispatching it as a fresh run: `manage-status halt read --phase 6-finalize --step {step_id}`, and branch on the four outcomes it distinguishes:

- `recorded: false` — the one state that positively says the step holds no halt at all. Dispatch as a fresh run.
- `unreadable: true` — the stored halt cannot be parsed. STOP with `halt_unreadable` rather than dispatching: a record nobody can read is a failed read, not the absence of a halt.
- `escalation_unanswered: true` — the previous entry stopped on an operator question and recorded no phase-steps outcome, so re-running the leaf would ask again while the operator's decision is still open. The ONLY admitted continuation is `operator_question`: fire that question, record the answer, and let it settle before the step runs.
- any other recorded halt — a non-escalating `failed` or `halted` record. Its own continuation applies and this read does not block it: a `failed` halt is retried by the branch above (bounded), while a `halted` halt names a stop with no step outcome to resume, so a fresh dispatch is the continuation — which is exactly the `rate_window_await` case, whose halt is recorded without an escalation and whose step is re-dispatched after the wait (§ item 7a).

This makes finalize safe to re-enter after a partial run, a crash, or an explicit retry — completed steps stay completed, failed steps get exactly one retry per invocation, and an unanswered escalation is read instead of being run past.

**Precondition resolution**: before dispatching any step in the FOR loop, parse the step's frontmatter `requires:` list (if present) and resolve each entry against its mapped resolver. The only precondition currently defined is `ci-complete`, mapped to the dispatcher-internal helper `scripts/ci_complete_precondition.py` (notation `plan-marshall:phase-6-finalize:ci_complete_precondition`). The resolver is invoked inline through the executor proxy (no Task agent dispatch — the helper clamps its inner `ci wait --timeout` against the target's foreground window so the outer wait subprocess call stays strictly below it (and the host platform's per-call Bash ceiling) — only that `ci wait` subprocess is bounded; configuration reads/writes and HEAD resolution around it lie outside the subprocess budget — and past that bound returns a structured `deadline_exceeded` envelope for the dispatcher to re-poll on re-entry rather than being killed mid-call).

The resolver's **resolution mode** is selected per consumer step. Two dimensions govern it: the `--signal-arm` (which barrier arm the FIND gates on) and, for the `ci` arm only, the `--mode` flag (`strict` | `consume-failures`). The dispatcher MUST pass the resolution below per consumer step — it depends on which consumer the precondition is being resolved for, NOT on the resolver itself:

| Consumer step | Resolution | Why |
|---------------|------------|------|
| `default:ci-verify` | `--signal-arm ci --mode consume-failures` (global `ci-complete`) | The step's whole purpose is to classify CI failures into the multi-failure-mode taxonomy and emit one structured finding per failing check. `consume-failures` threads `wait_failed` through to the body rather than short-circuiting, so the classify → file-findings → verification-feedback → loop_back machinery stays reachable on red CI. Unchanged. |
| `plan-marshall:automatic-review` | `--signal-arm review` (per-signal FIND gate) | Gate the comment FIND on the **review arm's own terminal state**, not global CI colour. A terminal (`settled`\|`failed`) arm proceeds to FIND; a red CI unrelated to the review signal no longer skips the comment fetch. |
| `default:sonar-roundtrip` | `--signal-arm sonar` (per-signal FIND gate) | Gate the Sonar FIND on the **sonar arm's own terminal state**. A `failed` sonar arm STILL proceeds to FIND — a red Sonar gate is exactly when its new-code findings exist (the TokenSheriff-572 deadlock fix). |
| _Future consumers_ | Default to `--signal-arm ci --mode strict` unless the consumer's body explicitly handles a per-signal (`arm_proceed`/`arm_pending`) or `consume-failures` envelope. |

The dispatcher resolves the value by mapping the consumer step id (`step.name` from frontmatter) to the table above. When a step declares `requires: [ci-complete]` but does not appear in the table, the default is `--signal-arm ci --mode strict`.

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:ci_complete_precondition \
  resolve --plan-id {plan_id} --worktree-path {worktree_path} --pr-number {pr_number} \
  [--signal-arm {ci|review|sonar}] [--mode {strict|consume-failures}] [--timeout TIMEOUT]
```

The helper returns a TOON envelope whose shape depends on the resolution mode. For the **`ci` arm** (`--signal-arm ci` / absent) it returns `status` (`satisfied`\|`wait_succeeded`\|`wait_failed`\|`wait_pending`), `head_sha`, `ci_final_status`, and (on `wait_failed`) `failing_checks`, `wait_outcome`, and `mode` (the value passed in). `wait_pending` is returned in `consume-failures` mode only, when the wait ended on its deadline and no check carries a definitive failing conclusion; it carries `ci_final_status: null`, `running_checks` (the checks still running at the deadline), `rewait_number`, `rewait_bound`, `wait_outcome`, and `mode`. For a **per-signal producer arm** (`--signal-arm review|sonar`) it returns `status` (`arm_proceed`\|`arm_pending`), `signal_arm`, `arm_state` (`settled`\|`failed`\|`pending`), `head_sha`, and `ci_final_status`. The underlying `ci wait` envelope partitions GitHub check conclusions per the canonical table (`success | skipped | neutral` → non-failing; `failure | timed_out | cancelled | action_required | stale` → failing; `null | in_progress | queued` → wait); the previous `mixed` outcome is no longer returned by any github_ops function.

**Ci-arm outcome mapping** (`--signal-arm ci`, consumed by `default:ci-verify`):

| Resolver `status` | `ci_final_status` | `--mode` | Dispatcher action |
|-------------------|--------------------|----------|--------------------|
| `satisfied` | `success` | _any_ | Cache hit — proceed to dispatch the consumer step normally. |
| `wait_succeeded` | `success` | _any_ | Cache miss → fresh `ci wait` returned success — proceed to dispatch. |
| `wait_failed` | `failure` | `strict` | CI ran to completion and at least one check is in the failing partition. SKIP the consumer step's body and mark the step's outcome `failed` via `manage-status mark-step-done … --outcome failed --display-detail "ci_failure (precondition): {failing_check_names}"`. The `failing_checks[]` list is forwarded into the `display_detail` so the work-log line names the specific checks that drove the verdict rather than the opaque "mixed" phrasing the pre-fix code emitted. |
| `wait_failed` | `timeout` | `strict` | `ci wait` exhausted its `--timeout` budget; `wait_outcome: deadline_exceeded` and `failing_checks[]` enumerates the still-running checks at the deadline. Same skip-and-mark action as `failure`; downstream consumers classify them under the `ci_timeout` subtype. |
| `wait_failed` | `no_checks` | `strict` | CI never produced any checks (`final_status: none` from `ci wait`). Distinct from real failure so the dispatcher can surface "no CI configured for this branch" rather than "CI ran red". Same skip-and-mark action; downstream consumers file the `ci_no_checks` subtype. |
| `wait_failed` | `failure` \| `timeout` \| `no_checks` | `consume-failures` | Do NOT skip the consumer step. Thread `failing_checks[]`, `wait_outcome`, and `ci_final_status` into the consumer step's runtime inputs and run it normally; the consumer (currently only `default:ci-verify`, an inline deterministic script) classifies the failures into structured findings and returns the single `ci-verify` producer needs-triage signal. The structured-finding emission below STILL fires so the precondition decision remains audit-traceable; the difference vs `strict` is purely "skip step" → "run the deterministic classifier with the envelope". |
| `wait_pending` | `null` | `consume-failures` | The wait ended on its deadline and CI is still running; nothing has failed. Do NOT run the consumer step. Do NOT mark it. Do NOT emit the structured `triage` finding below. Re-issue the resolver with the same arguments. The bound on re-waits is enforced by the resolver, not by the dispatcher: it counts the lapses per HEAD and, past `rewait_bound`, returns `wait_failed` / `timeout` on its own, which is the row above. |

**Parse the failed-record result** (the three `strict` skip-and-mark rows above). After the `manage-status mark-step-done … --outcome failed --display-detail "ci_failure (precondition): {failing_check_names}"` call, read the returned `status`. On anything other than `success`, log the returned `error` and `message` at ERROR and STOP — do NOT continue as though the failure had been recorded:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Failed record for step {step_ref} was refused: {error} — {message}"
```

The STOP returns control to the orchestrator: the structured finding emission below and the rest of the FOR loop are reached only on `status: success`.

**Per-signal arm outcome mapping** (`--signal-arm review|sonar`, consumed by `plan-marshall:automatic-review` / `default:sonar-roundtrip`):

| Resolver `status` | `arm_state` | Dispatcher action |
|-------------------|-------------|-------------------|
| `arm_proceed` | `settled` | The arm settled cleanly (CI green) — dispatch the consumer step's FIND body normally. |
| `arm_proceed` | `failed` | The arm reached a terminal-but-red state — STILL dispatch the FIND body. A red gate is exactly when that producer's findings exist; the step FINDs and files them for the unified triage. Do NOT skip and do NOT mark the step `failed`. |
| `arm_pending` | `pending` | The underlying `ci wait` did not reach a terminal state within the budget (`ci_final_status: timeout`) — the arm has not settled. SKIP the consumer step this round WITHOUT marking it `failed` and WITHOUT emitting a finding; leave the step record absent so the resumable re-entry check re-fires it on the next finalize entry (the arm re-polls against the same HEAD). |

The per-signal path emits NO structured `triage` finding — a red arm PROCEEDS to FIND (its findings are filed by the FIND body, not lost), and a pending arm simply re-polls on re-entry, so there is no skip-verdict to audit. The structured finding emission below is therefore ci-arm-only.

**Structured finding emission on `wait_failed`** (ci arm only): in addition to the `mark-step-done … --outcome failed --display-detail "ci_failure (precondition): {failing_check_names}"` call above, the dispatcher MUST also persist a structured `triage` finding so the precondition decision survives outside the work-log. Emit exactly one finding per `wait_failed` resolution (NOT one per failing check — the failing-check enumeration lives in the message body). A `wait_pending` resolution emits none: it is not a failure. Invoke immediately after the `mark-step-done … --outcome failed` call:

```bash
python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings add \
  --plan-id {plan_id} --type triage --severity warning \
  --title "CI failure (precondition) at HEAD {head_sha}" \
  --component "plan-marshall:phase-6-finalize" \
  --detail "ci_failure (precondition) at HEAD {head_sha}: failing=[{comma-joined failing check names}] / reason={failure|timeout|no_checks}" \
  --file-path "marketplace/bundles/plan-marshall/skills/workflow-integration-{github|gitlab}/scripts/{github|gitlab}_ops.py"
```

Field-by-field:

- `--type triage` — the precondition decision is a triage event (the operator decides between retry / suppress / accept / taken_into_account between finalize boundaries). Re-using the existing `triage` finding-type keeps the 14-type taxonomy stable; no new type is introduced.
- `--title "..."` — a one-line summary anchored to the failing HEAD; `add` requires it. Substitute `{head_sha}` from the resolver's return envelope.
- `--severity warning` — a CI failure that blocks the dispatcher is not itself a code defect; the underlying failing checks are the defect. `warning` matches the `[WARNING]` work-log convention this finding complements.
- `--component "plan-marshall:phase-6-finalize"` — the precondition resolver belongs to phase-6-finalize even though it consults `workflow-integration-{github,gitlab}`.
- `--detail "..."` — substitute `{head_sha}` from the resolver's return envelope, `{comma-joined failing check names}` from `failing_checks[].name` (use the empty string when `failing_checks` is empty; this occurs, for example, when `ci_final_status` is `no_checks`), and `{failure|timeout|no_checks}` from the `ci_final_status` value. The detail body carries enough context for `manage-findings list --type triage` to reproduce the verdict without re-fetching CI.
- `--file-path` — resolve to the provider script that produced the verdict: `github_ops.py` when the active CI integration is GitHub, `gitlab_ops.py` when GitLab. The dispatcher already knows the active provider via the `tools-integration-ci` abstraction.

The finding is filed as `triage`, which is **not** in the hardcoded ACTIONABLE blocking set (`build-error`, `test-failure`, `lint-issue`, `sonar-issue`, `qgate`, `pr-comment`), so it does not gate the phase boundary. The ci_failure precondition already blocks the consumer step (the step records `failed` outcome and the dispatcher honours `failed_outcome_strategy`); having the finding also block the transition would double-block it and prevent the operator from explicitly resolving the finding as `accepted` between runs. The finding surfaces in retrospectives via `manage-findings list --type triage`; the blocking invariant does not need to know about it.

This step fires ONLY on `wait_failed`. `satisfied` and `wait_succeeded` resolutions emit no finding (CI passed — nothing to triage).

**Cache lifecycle**: The helper persists successful outcomes to `.plan/local/plans/{plan_id}/work/ci-precondition-cache.toon`, keyed by the current `git -C {worktree_path} rev-parse HEAD` SHA. The cache is alive for one dispatcher iteration; a loop-back commit that advances HEAD invalidates the entry implicitly (the next resolve sees a fresh SHA, the stored SHA no longer matches, and the resolver re-polls CI against the new tree). Failed outcomes are NOT cached — re-entry always re-polls so a transient CI failure resolves on the next attempt. Multiple consumer steps in the same dispatcher pass share the cache: the first `requires: [ci-complete]` lookup runs the wait, and subsequent lookups at the same HEAD return `satisfied` without re-polling.

The precondition resolver is dispatcher-internal — it produces no `phase_steps["6-finalize"]` record of its own (the precondition is not itself a finalize step). The dispatcher bears responsibility for the `wait_failed → ci_failure (precondition)` outcome mapping on the consumer step. Consumer step bodies (under `workflow/`) MUST declare `requires: [ci-complete]` in their YAML frontmatter to opt into the precondition; absent the declaration, the dispatcher proceeds directly to the step body and does not invoke the resolver.

**Commit instrumentation contract**: the dispatcher owns every commit a finalize step's edits produce. A step states whether it mutates source via the `mutates_source: true|false` frontmatter fact on its authoritative doc (the `standards/{name}.md` or `workflow/{name}.md` that declares the step's `order:`). After a `mutates_source: true` step records its terminal `done`/`skipped` outcome, the dispatcher runs `git -C {worktree_path} status --porcelain`; if non-empty, it commits the changes on the feature branch via `Skill: workflow-integration-git` Commit Changes (`push: false`), using the step's returned `commit_message` field, falling back to `chore(finalize): apply {step_id} changes`. Read-only (`mutates_source: false`) steps are never instrumented. The per-step instrumentation runs at item 5f of the FOR loop (see below). Every mutating step's output is committed before the dispatcher advances, so a mutating step can never leave uncommitted edits that a later step silently drops; the correct ordering — push only once the mutating quality steps have converged — falls out of plain `order:` values with no special placement invariant.

**Post-rebase step-doc re-resolution contract**: a step states whether a successful run advances `main` via the `advances_main_via_rebase: true|false` frontmatter fact on its authoritative doc (a sibling of `mutates_source`, declared by `finalize-step-sync-baseline` at `order: 1` and `branch-cleanup` at `order: 70` — the two steps that rebase the feature branch onto the freshly-fetched `origin/{base_branch}` tip). After a step whose authoritative doc declares `advances_main_via_rebase: true` records a terminal outcome AND actually advanced `main` (a **non-noop rebase** — the step's own return distinguishes a real replay from an `action: noop`; a noop advanced nothing and arms nothing), the dispatcher MUST, for every **subsequent** step in the FOR loop, re-read that step's authoritative `standards/{name}.md` / `workflow/{name}.md` doc **from the just-rebased `{worktree_path}` at the point of dispatch** rather than trusting the copy loaded into context at session start. The session-start context copy predates the rebase; the worktree now holds the post-rebase tree, and the two can disagree.

The dispatcher MUST additionally treat a subsequent `workflow_not_found` (or a missing dispatch target / unresolved standards path) as the **FIRST-hypothesis signal of post-rebase version skew**, not as proof the doc is genuinely absent: before concluding the step is unrunnable, re-resolve the target from the just-rebased `{worktree_path}` (re-read the standards/workflow doc at its worktree path, re-derive the dispatch target) and only surface a genuine "missing" error when the worktree copy is also absent.

The version-skew failure mode this contract closes is behavioural: between session start and the rebase, a PR that landed on `origin/{base_branch}` can have converted a step's dispatched `workflow/` doc into an inline executor (removing the `workflow` target the session-start copy still names), or moved/renamed the step's authoritative doc. After the rebase folds that upstream change into the worktree, a dispatcher that trusted the stale session-start copy would dispatch a `workflow` that no longer exists (→ `workflow_not_found`) or execute a superseded step body; re-reading from the just-rebased worktree at dispatch time resolves the current shape instead.

**Special case — HEAD-dependent steps**: a step is **head-dependent** iff its authoritative doc declares `head_dependent: true` in frontmatter — a sibling of `mutates_source`, governed by the discriminator *"would this verdict change if HEAD changed?"*. The contract, the discriminator's exact scoping, and the per-step vs whole-set consumption rule live in [`../extension-api/standards/ext-point-finalize-step.md`](../extension-api/standards/ext-point-finalize-step.md) § "Implementor Frontmatter". **This sentence is the single authoritative statement of head-dependence in this document — every other site below cross-references it, and none restates the membership or its size.** Two shapes qualify: a step that records a pass/fail verdict over the live worktree tree or over the remote state of that tree (local quality gates, structural-lint gates, diff reviews, and PR-comment / Sonar / CI verdicts), and a settle-stage step whose edits land directly in the worktree (the dispatcher's commit instrumentation — not a self-commit — commits those edits, advancing HEAD). A step matching **neither** shape — one that records *an action performed* and leaves no edits of its own in the worktree — has no verdict to go stale and is not head-dependent. The exclusion applies only to steps outside both shapes: a settle-stage editing step matches shape 2 and IS head-dependent even though its record describes an action, because a later HEAD advance means its edits were computed against a superseded tree. The general rule above is augmented for a head-dependent step with a worktree-HEAD comparison so a loop-back commit (produced when the dispatcher-owned unified triage — Step 3 item 7c, `producer=finalize-feedback` — opens a fix task off `plan-marshall:automatic-review`'s or `sonar-roundtrip`'s filed findings) re-fires each gate against the newer code instead of skipping it on a stale `done` record:

| Persisted state | Live worktree HEAD | Action |
|-----------------|--------------------|--------|
| `outcome == done` AND `head_at_completion == HEAD` | matches | SKIP (steady-state — gate already validated this exact tree) |
| `outcome == done` AND `head_at_completion != HEAD` AND `refire_waiver.head == HEAD` | differs, re-fire waived at this HEAD | SKIP on the **operator's re-fire waiver** (below). Log the skip at INFO with the waiver's `basis`, record the `skipped` execution-log row for it, and leave the record `done` at its original `head_at_completion`. The classifier is not consulted |
| `outcome == done` AND `head_at_completion != HEAD`, with no `refire_waiver` for this HEAD | differs | **Consult the verdict-currency classifier** (below). `verdict: invalidated` → RE-FIRE (treat as no record — continue at item 2, whose `Executing step` line is logged). `verdict: preserved` → SKIP, leaving `head_at_completion` at its original SHA |
| `outcome == done` AND `head_at_completion` absent | n/a | RE-FIRE **and report the prior verdict UNVERIFIED** (see below) — a record with no SHA was never anchored to a tree. The re-fire continues at item 2, whose `Executing step` line is logged |
| `outcome == failed` | n/a | RETRY (same as the general rule — continue at item 2, whose `Executing step` line is logged, then dispatch as a fresh run) |
| `outcome == loop_back` | n/a | RE-FIRE (treat as no record — continue at item 2, whose `Executing step` line is logged, then dispatch as a fresh run) |
| no record OR any other value | n/a | continue to item 2 (normal dispatch) |

**A head-dependent verdict is never left standing as green for a HEAD it was not computed against.** That is the governing rule the table encodes — the operator's re-fire waiver row is its one recorded exception — and the two RE-FIRE rows are its two halves: a superseded SHA re-fires, and an absent SHA re-fires AND is reported UNVERIFIED. On the absent-SHA row the dispatcher MUST log the prior verdict as unverified rather than discarding it silently, so a `done` record that was never anchored to a SHA stays visibly distinguishable from one that was genuinely validated and later superseded — the two are different facts, and collapsing them hides which gate never ran at all.

**The operator's re-fire waiver — one row ahead of the classifier, and only at the HEAD it names.** A `done` record may carry a `refire_waiver = {head, basis}` sibling key, stamped by `manage-status loop-back close` when the operator closed a step and named this one as a step not to re-fire (see `manage-status` § "Re-fire waiver (`refire_waiver`)"). On the differing-SHA row, read it BEFORE consulting the classifier:

- **`refire_waiver.head` equals the live HEAD** → SKIP. The operator decided this step is not re-run at this HEAD, and that decision is the record; the classifier is not asked a question the operator has already answered. Log the skip with the waiver's `basis`, so the skip is attributable to a stated reason rather than appearing as an unexplained non-run:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level INFO \
    --message "(plan-marshall:phase-6-finalize) Re-fire of {step_id} waived at head {live_head} — verdict stands from {head_at_completion}; basis: {basis}"
  ```

  Then record the `skipped` execution-log row every SKIP branch records (item 1 below), and continue to the next step. The execution log has no free-text column, so the row says THAT the step was skipped and the decision line directly above says WHY — the two are written together, by the same branch, and neither is written without the other.
- **`refire_waiver.head` is any other SHA, or the key is absent or malformed** → the waiver is **void**. Ignore it and consult the classifier exactly as if no waiver existed. A waiver is the operator's answer for one tree; HEAD moving again is a tree the operator never saw, and a waiver honoured across that move would be the standing-green-for-an-unexamined-HEAD this whole section exists to prevent.

⛔ **The record stays `done` at its original `head_at_completion`. Do NOT overwrite it — not with `skipped`, and not with a re-stamped SHA.** `skipped` on a required step is counted as incomplete by the `phase_steps_complete` handshake, so recording the waived step `skipped` would deadlock the very phase transition the operator closed the loop to reach. A re-stamped SHA would claim the step validated a tree it never ran against. The waiver is what carries the operator's decision; the record underneath it keeps saying only what actually happened.

**The verdict-currency classifier — a HEAD advance that cannot change a verdict does not re-run the gate that produced it.** A bare SHA inequality treats EVERY advance as invalidating, which is safe and maximally expensive: one finalize advances HEAD many times (settle-band commits, a replaying rebase, loop-back fixes), and each advance re-stales every verdict recorded before it, mostly to re-confirm the identical answer. On the differing-SHA row above, resolve the question instead of assuming it:

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:verdict_currency classify \
  --step {step_id} --worktree-path {worktree_path} --head-at-completion {recorded_sha}
```

Branch on the returned `verdict`:

- **`invalidated`** → RE-FIRE exactly as the table's differing-SHA row has always done. This is the answer on every uncertainty as well as on every genuine invalidation. The classifier returns `preserved` on exactly two paths, each of which *proves* the recorded tree is still in force: the two SHAs are equal (byte-identical trees — decided FIRST, before any resolution, so it holds even when discovery cannot run), or the step is head-dependent, declares a `verdict_inputs` surface, and the tree difference touches none of it. Everything else returns `invalidated` with a `reason` naming which. A step that declares no surface therefore keeps the unconditional re-fire on every real advance, so adoption is opt-in per step and silence never buys a skip.
- **`preserved`** → SKIP, and **do NOT re-stamp `head_at_completion`**. The record keeps the SHA the verdict was genuinely computed against; re-stamping it to the live HEAD would make the record claim a currency it does not have, which is the false-green signal this whole mechanism exists to prevent. Keeping the original anchor also makes the decision monotone — the diff range only grows, so the first advance that touches the surface invalidates the verdict however many preserved advances preceded it. Log the `reason` and `detail` at INFO alongside the skip decision so the preservation is auditable rather than silent.

The classifier compares TREES (`git diff --name-only {recorded} {live}`), not the commits between them, which is what makes one call correct under all three supersession mechanisms below. The model — the trigger set, the per-step cost, the declaration's discriminator, and the coverage boundary of the re-fire count — is owned by [`standards/verdict-currency.md`](standards/verdict-currency.md); this section states only where the dispatcher consults it.

The `!= HEAD` comparison covers **all three supersession mechanisms in scope**: a loop-back commit, a force-push, and a rebase. Each one replaces the SHA the verdict was computed against, so a plain SHA inequality is sufficient to detect all three — no separate force-push detector and no rebase detector is introduced. (A rebase additionally arms the post-rebase step-doc re-resolution contract above; that is a different obligation on the same event, not a second membership test.)

The comparison consults HEAD-advance only — there is no dirty-tree re-fire branch. The dispatcher's commit instrumentation (item 5f) commits every `mutates_source: true` step's output before the dispatcher advances, so no head-dependent step can leave an uncommitted tree at re-entry. A dirty tree at any re-entry indicates an upstream contract violation rather than a re-fire trigger; every head-dependent step follows the HEAD-only table.

Membership is **declared, never listed** — see the authoritative statement above. Each head-dependent step MUST persist `head_at_completion` on its terminal `--outcome done` `mark-step-done` call so the comparison above is meaningful, and each step's own authoritative doc carries the per-step instruction for capturing `git rev-parse HEAD` immediately before the `mark-step-done` invocation and forwarding it via `--head-at-completion {sha}`. Branches that mark `loop_back` or `failed` do not need to persist the SHA — the dispatcher's general resumability handling for those outcomes does not consult it. CI completion is a separate dispatcher-resolved precondition (`requires: [ci-complete]`) — its cache key is the same `git rev-parse HEAD` SHA, so the same HEAD-advance signal that invalidates a stale `done` record also invalidates the precondition cache.

The `push` step is a pure push barrier and is deliberately NOT head-dependent (its doc declares no `head_dependent` fact): its skip/re-fire decision at re-entry is **parity-driven, not done-record-driven** — the item-1 re-entry check consults `branch-sync-state` and branches on the `barrier_action` the verb publishes (so a merged-and-deleted branch is never re-pushed) instead of trusting a recorded `done`. The state→action mapping is not restated here: it is owned by `push_barrier_action` in `workflow-integration-git`, documented in that skill's § `branch-sync-state`. The dispatcher additionally re-invokes it explicitly after a post-PR `mutates_source` step commits (item 5f § "Post-PR re-push") as the fast path. The freshness precondition that establishes *whether a build was actually performed against this version of the code — or whether none was owed for this footprint at all* (`pre-commit-verify-freshness`, see `manage-tasks/SKILL.md` § "Pre-Commit Verify Freshness" for the four-member status contract, which distinguishes the two) is retained on the `push` step itself — see `standards/push.md` § "Freshness precondition".

Resolve the comparison HEAD inside the dispatcher block at the moment of the per-step check:

```bash
git -C {worktree_path} rev-parse HEAD
```

Do NOT cache the live HEAD across loop iterations — read it fresh per step so a step that advances HEAD mid-loop (e.g., a commit the dispatcher's instrumentation produced for a loop-back fix) is observed correctly by every later step's check. All other finalize steps keep the general rule above verbatim; this special case applies only to steps declaring `head_dependent: true`.

**Per-agent timeout wrapper**: Every Task agent dispatch in this loop runs under a per-agent timeout budget. If the dispatch does not return inside the budget, the wrapper logs an ERROR, marks the step `failed` via `manage-status mark-step-done`, and continues with the next step in the list (no abort, no re-throw). Inline-only steps are not timeout-wrapped because they execute in the main context where the host platform already manages call timeouts. Budgets:

| Step | Budget | Rationale |
|------|--------|-----------|
| `default:sonar-roundtrip` | 15 min (900s) | Full Sonar gate roundtrip plus optional fix-task creation |
| `plan-marshall:automatic-review` | 15 min (900s) | CI wait + review-bot buffer + comment triage |
| `default:lessons-capture` | 5 min (300s) | Bounded `manage-lessons add` + Write workflow |
| `default:adr-propose` | 5 min (300s) | Bounded `manage-adr create` + Write workflow; advisory, never blocks |
| All other steps | no explicit budget | Fall under the host platform's default per-call ceiling |

For each step reference:

**Agent-suitable built-in steps** (self-contained, no user interaction) — each dispatches to `plan-marshall:execution-context-{level}` with the role-resolved workflow doc:

| Step reference | Resolver lookup | Workflow doc |
|----------------|-----------------|--------------|
| `default:create-pr` | `--phase phase-6-finalize` (no `--role`; tracks `phase-6-finalize.default`) | `plan-marshall:phase-6-finalize/workflow/create-pr.md` |
| `default:lessons-capture` | `--phase phase-6-finalize --role post-run-review` (derived — declares `post_run_review: true`) | `plan-marshall:phase-6-finalize/workflow/lessons-capture.md` |
| `default:adr-propose` | `--phase phase-6-finalize` (no `--role`; tracks `phase-6-finalize.default`) | `plan-marshall:phase-6-finalize/workflow/adr-propose.md` |
| `plan-marshall:automatic-review` | `--phase phase-6-finalize` (FIND-only; tracks `phase-6-finalize.default`) | `plan-marshall:automatic-review/SKILL.md` |
| `default:sonar-roundtrip` | `--phase phase-6-finalize` (FIND-only; tracks `phase-6-finalize.default`) | `plan-marshall:phase-6-finalize/workflow/sonar-roundtrip.md` |

**The `post-run-review` sub-key is DERIVED, not listed.** A dispatched step resolves under `--role post-run-review` **iff** its own authoritative doc declares `post_run_review: true`; every other dispatched step resolves under `phase-6-finalize.default`. Read the ONE step's fact at the point of dispatch — a per-step membership test, never a whole-set materialisation (see [`../extension-api/standards/ext-point-finalize-step.md`](../extension-api/standards/ext-point-finalize-step.md) § "Implementor Frontmatter"). Deriving the sub-key is what keeps the role key and the post-merge ordering obligation on ONE source: a step cannot be ordered as a post-run review and dispatched as something else, or vice versa. `default:adr-propose` is the discriminator's one near-miss and is recorded here so its lookup is not read as an oversight — it looks back at the plan's history (P1) but the decisions it records are settled at outline/execute time, not at or after the merge gate (P2 fails), so it is NOT a `post_run_review` member and tracks `phase-6-finalize.default`.

`plan-marshall:automatic-review` and `sonar-roundtrip` are the two wait-region producers, each **FIND-only**: gated on its own `_ci_barrier` arm (the per-signal precondition — `review` / `sonar` arm respectively), the step fetches its provider's feedback and files `pr-comment` / `sonar-issue` findings to the store, then marks done. Neither step dispatches its own triage any more. The per-finding LLM triage runs ONCE at the dispatcher level as the **Wait-region unified triage** (§ item 7c below), a single `verification-feedback` dispatch with `producer=finalize-feedback` over the union of both producers' pending findings. The outer FIND wrappers resolve under `phase-6-finalize.default` since each body is now pure script execution (fetch + file), no sub-dispatch.

**Dispatch pattern** — resolve the target via the role resolver, passing the dispatch context so the **resolve seam** emits the standardized `[DISPATCH]` work-log line and its paired decision-log resolution record itself (see [`../ref-workflow-architecture/standards/dispatch-logging.md`](../ref-workflow-architecture/standards/dispatch-logging.md) § Emission contract). Pass `--phase phase-6-finalize` for every dispatched step; add `--role <subkey>` only when the step has its own sub-key in the table above; and pass `--workflow {workflow-doc-from-table}`, `--plan-id {plan_id}`, and `--caller plan-marshall:phase-6-finalize` so the seam emits the record under the finalize caller, per firing:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  effort resolve-target --phase phase-6-finalize [--role <subkey>] \
  --workflow {workflow-doc-from-table} --plan-id {plan_id} \
  --caller plan-marshall:phase-6-finalize
```

Extract the `target` field from the TOON output. Use that value as `{target}` in the dispatch below; the same seam call has already written the `[DISPATCH]` work-log line — its `role=` field carries the resolved role-key, or `phase-6-finalize` when no `--role` was passed — and its paired decision-log resolution record.

**The resolve-with-context and the spawn are ONE indivisible pair.** The seam emission rides the resolve above; the dispatch block below is its other half. Do NOT hand-write a separate `[DISPATCH]` line (that reintroduces the per-role blind spot the seam closes and double-emits), and never spawn under a `target` resolved by a bare query that carried no `--workflow` — the work-log would then carry no record that the dispatch happened, so the dispatch-audit chain could not attribute the step's cost, its target, or its role. Every firing re-resolves, so every firing re-emits; there is no separate logging step for a re-dispatch to skip.

Dispatch:

```text
Call the `invoke_subagent` tool with `subagent_type: "{target}"` and this prompt body:
  prompt: |
    name: <step-name>
    plan_id: {plan_id}
    skills[N]:
    - <step-specific skills>
    workflow: <workflow-doc-from-table>      # or `instructions:` — exactly one of the two
    <plus every step-specific field the step declares in requires_prompt_fields>
    WORKTREE: {worktree_path}
```

The 5-field prompt-body contract (`name`, `plan_id`, `skills[]`, exactly one of `workflow`/`instructions`, `WORKTREE`) is documented in [`plan-marshall:extension-api/standards/ext-point-execution-context-workflow`](../extension-api/standards/ext-point-execution-context-workflow.md); those five are a **floor, not a ceiling**. A step that declares step-specific required prompt-body fields in its `requires_prompt_fields` frontmatter (see [`../extension-api/standards/ext-point-finalize-step.md`](../extension-api/standards/ext-point-finalize-step.md) § "Step-specific prompt-body fields") carries each of them in the `<…>` slot above, and the dispatcher MUST forward every declared field. Do NOT hard-code any one step's field into this generic template — that leaves the class open; the slot is generic and is filled from whatever the dispatched step declares. The declaration is enforced against three surfaces — the step's own dispatch body where it has one, and its input table for every step — by `test/plan-marshall/phase-6-finalize/test_step_prompt_fields_contract.py`. The variant resolution (canonical no-suffix for `inherit`/empty level; `execution-context-{level}` otherwise) lives in [`plan-marshall:plan-marshall/standards/effort-variants.md`](../plan-marshall/standards/effort-variants.md).

**Inline-only built-in steps** — membership is every step classified under [`standards/dispatch-inline-split.md`](standards/dispatch-inline-split.md) § "Inline steps", the single source of truth; that roster also carries each step's own inline rationale (user interaction, sequential dependency, or a bounded polling primitive that fits comfortably under the host platform's per-call Bash ceiling). Do NOT re-list the membership here. The notes below add only the dispatcher-local sequencing detail the roster does not carry:
- `record-metrics` is the last token-accounting step — it runs after all token-consuming steps and before the read-only `print-phase-breakdown`/`archive-plan` tail, on the still-live plan directory.
- `archive-plan` must be last — it moves plan files.
- `push` is a pure push barrier and is NOT HEAD-dependent; its re-entry skip/re-fire decision is parity-driven via `branch-sync-state`, and the dispatcher also re-invokes it explicitly after a post-PR `mutates_source` step commits.
- `architecture-refresh` reads `origin/main`'s committed `.plan/project-architecture/` tree by ref (`--pre-ref origin/main`) as the pre-baseline.

Per-step agent `<usage>` totals are persisted on disk by `manage-metrics accumulate-agent-usage` (called from step 5b below). The on-disk file `.plan/local/plans/{plan_id}/work/metrics-accumulator-6-finalize.toon` survives context compaction and is read by `default:record-metrics` at `end-phase` time. Do NOT maintain a parallel tally in model context — the on-disk file is authoritative.

#### a0. Resolve orchestration context (Step 3 entry)

**This block runs ONCE per finalize entry, here at Step 3 entry — BEFORE the `FOR each step_id` loop below and independent of every step's resumable skip.** Run it on the first finalize entry and on every re-entry alike, whatever item 1's resumable check will later decide for any individual step. The position is load-bearing: item 1 SKIPs an already-`done` step before any of that step's per-step blocks run, and a manifest that omits `lessons-capture` never reaches that step's gate at all, so a verdict resolved inside one step's gate is absent on exactly the re-entries that need it — including the `loop_back` re-entry `default:emit-landing`'s own failure branches trigger. Resolved here, the verdict is held for the rest of that entry and reaches every consumer on every entry.

An orchestrated plan — one launched from an epic's staged plan spec — routes its epic-bound output to the epic's `inbox/` OUTBOX instead of the global lessons store. The held verdict is consumed by EVERY step whose body writes to the epic inbox, and all of them receive it on every finalize entry, re-entries included. That set is currently **four** steps: `default:lessons-capture`, `plan-marshall:plan-retrospective` (Step 5b), and `default:finalize-step-preference-emitter` (Step 4) route lesson-shaped output as `kind: candidate-lesson`; `default:emit-landing` (the terminal step at `order: 1000`) writes the run's one `kind: landing` message. A future step that gains a `manage-lessons add` call site OR writes to the epic inbox MUST be added to this list and receive the same two runtime inputs.

The dispatched consumers receive the held verdict as prompt-body runtime inputs (item 4b.c below, and the `plan-marshall:plan-retrospective` dispatch it names); the inline consumers — `default:finalize-step-preference-emitter` and `default:emit-landing` — read the values the dispatcher already holds and MUST NOT re-issue either resolution call. Because this block precedes the loop, the verdict is in hand before any consumer is reached, whatever its `order:`.

**`orchestrator inbox detect` is the sole classifier for the held verdict.** The `manage-status transition` mailbox probe's `probe:` classification is never an input to it — the two are known to disagree on orchestrator spec-pointer `source_id` values, so a verdict read off the probe, alone or combined with the seam's, is not the verdict this block resolved and MUST NOT reach any consumer.

Read the plan's spec pointer through its canonical owner:

```bash
python3 .plan/execute-script.py plan-marshall:manage-plan-documents:manage-plan-documents \
  request read --plan-id {plan_id} --section source_id
```

Classify it through the single detection seam (no second detector, no new persisted metadata field):

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator inbox detect \
  --source-id "{source_id}"
```

Parse `orchestrated`, `epic`, and `detection` from the TOON output. `detection` names WHY the verdict came out the way it did, over the seam's closed four-token vocabulary (`orchestrated`, `not_orchestrator_pointer`, `unrecognised_id`, `unsafe_slug`). Log the verdict:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO \
  --message "(plan-marshall:phase-6-finalize) Orchestration context: orchestrated={orchestrated} epic={epic} detection={detection}"
```

When `detection == unrecognised_id`, ALSO emit one work-log WARNING naming the pointer. That token means the `source_id` IS an orchestrator plan-spec path but its id segment matched none of the accepted forms — the plan looks orchestrated, yet no inbox message will be written for it:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level WARNING \
  --message "[VERIFY] (plan-marshall:phase-6-finalize) Unrecognised orchestrator pointer {source_id} - the plan looks orchestrated but its id segment was not recognised, so no inbox message will be written"
```

The WARNING changes the SILENCE, not the branch: the verdict stays `orchestrated: false` and the run proceeds down the non-orchestrated path exactly as before. The three lesson-emitting consumers (`default:lessons-capture`, `plan-marshall:plan-retrospective` Step 5b, and `default:finalize-step-preference-emitter` Step 4) keep receiving `orchestrated` and `epic` unchanged — `detection` is read here and is not added to their runtime inputs. The fourth consumer, `default:emit-landing`, is not among them on this path: an `orchestrated: false` verdict means the compose gate dropped it, so it is absent from a non-orchestrated plan and receives nothing. Emit the WARNING for `unrecognised_id` only: `orchestrated` and `not_orchestrator_pointer` are the ordinary paths and stay quiet.

**The `{iteration}` value forwarded to a step is that step's OWN next round.** Wherever this loop forwards `{iteration}` to a dispatched or inline step, the value is `loop_back_budgets[budget_key].spent + 1`, read from `status.metadata.loop_back_budgets` in the `manage-status read` payload the item-1 re-entry check already fetches. ⛔ **The cause is read BEFORE the key, and the key is never chosen ahead of it.** `budget_key` is derived from the step's most recently RECORDED `loop_back_cause` — `{step_ref}` for `fix`, `{step_ref}#await` for `await` — because the step has not recorded THIS round's cause yet when the number is forwarded. When the step holds no recorded `loop_back` cause at all (its first round), the forwarded value is `1`, which is correct for either key; from the SECOND round on the just-recorded cause selects the key, so a wait-only step reads its wait count rather than forwarding round 1 forever. The forwarded number is a display hint; the binding count is the `loop-back admit` call (item 7b for a step, item 7c for the unified triage), which the step makes with its own cause and which is the only place a round is counted and spent. An absent entry reads as round 1. It is the requesting step's own round number, not a plan-wide count, so it has no fixed upper bound of its own. No count is read before the loop, and none is carried in model context.

```text
FOR each step_id in manifest.phase_6.steps:
  # Resolve full step reference. Manifest entries may be:
  #   - bare names (e.g. `push`) — built-in, prepend `default:`
  #   - already-prefixed (`default:foo`, `project:bar`, `bundle:skill`) — use verbatim
  # The composer preserves `project:` / `bundle:skill` prefixes from marshal.json;
  # only `default:` may be stripped. So presence of `:` in step_id => external step.
  IF step_id contains ':':
      step_ref = step_id                 # external step (`project:` / `bundle:skill`) — preserve verbatim
  ELSE:
      step_ref = "default:" + step_id    # built-in step — prepend `default:` prefix

  1. Resumable re-entry check:
     Read status.metadata.phase_steps["6-finalize"][step_id]:
       - IF the step's authoritative doc declares head_dependent: true (resolve this ONE step's
         own fact — a membership test, not a whole-set materialisation; see "HEAD-dependent step set"
         note below):
           Resolve the live worktree HEAD via `git -C {worktree_path} rev-parse HEAD`.
           Read this fresh per iteration; do NOT cache across the loop.
             - IF outcome == "done" AND head_at_completion == live HEAD: SKIP this step
             - IF outcome == "done" AND head_at_completion != live HEAD
               AND refire_waiver.head == live HEAD (the operator's re-fire waiver — see
               "Special case — HEAD-dependent steps"):
                 SKIP this step. Log at INFO with the waiver's basis. Leave the record done at its
                 recorded head_at_completion — never overwrite it with skipped, never re-stamp it.
                 A refire_waiver whose head is any other SHA is void: fall through to the next branch.
             - IF outcome == "done" AND head_at_completion != live HEAD (no waiver for this HEAD):
                 Consult the verdict-currency classifier (see "Special case — HEAD-dependent steps"):
                   verdict_currency classify --step {step_id} --worktree-path {worktree_path}
                     --head-at-completion {head_at_completion}
                 - IF verdict == "invalidated": RE-FIRE (treat as no record — continue at item 2, whose
                   `Executing step` line is logged, then dispatch as a fresh run)
                 - IF verdict == "preserved": SKIP this step, log the returned reason/detail at INFO,
                   and leave head_at_completion at its recorded SHA (never re-stamp it to live HEAD)
             - IF outcome == "done" AND head_at_completion is absent: RE-FIRE and report the prior
               verdict UNVERIFIED (a record with no SHA was never anchored to a tree; continue at
               item 2, whose `Executing step` line is logged, then dispatch as a fresh run)
             - IF outcome == "failed": RETRY (continue at item 2, whose `Executing step` line is
               logged, then proceed to dispatch as a fresh run)
             - IF outcome == "loop_back": RE-FIRE (treat as no record — continue at item 2, whose
               `Executing step` line is logged, then dispatch as a fresh run)
             - IF no record OR any other value: continue to item 2 (normal dispatch)
       - ELSE IF step_id == "push" (parity-driven barrier re-entry):
           - IF outcome == "done": invoke the remote-parity probe
             `git-workflow branch-sync-state --plan-id {plan_id}`
             (see `workflow-integration-git` Canonical invocations → `branch-sync-state`) and branch on
             the payload's `barrier_action` field — the verb computes the state→action mapping itself
             (`push_barrier_action`), so this consumer does NOT re-derive it from the `state` token:
               - `barrier_action == "re-fire"`: RE-FIRE (continue at item 2, whose `Executing step`
                 line is logged, then dispatch the push step as a fresh run)
               - `barrier_action == "skip"`: SKIP this step
               - `status: error`: RE-FIRE (continue at item 2, whose `Executing step` line is
                 logged, then fail toward pushing — the push step's own freshness
                 precondition still guards the actual push). An error payload carries no
                 `barrier_action`, because an unresolvable state is not a verdict to map.

             The `state` token remains in the payload for logging and diagnosis. What each state means,
             and why only `ahead` re-fires, is documented on `push_barrier_action` — in short: re-firing
             is a PUSH, so an over-broad re-fire resurrects a landed branch (`remote_absent_landed`) or
             acts on an under-determined verdict (`remote_absent_unverified`), while an over-broad skip
             leaves a genuinely-unpushed branch for the operator to notice. Log the resolved `state`
             alongside the action so an ambiguity-driven skip stays visible.
           - IF outcome == "failed": RETRY (continue at item 2, whose `Executing step` line is
             logged, then proceed to dispatch as a fresh run)
           - IF outcome == "loop_back": RE-FIRE (treat as no record — continue at item 2, whose
             `Executing step` line is logged, then dispatch as a fresh run)
           - IF no record OR any other value: continue to item 2 (normal dispatch)
       - ELSE (every other step keeps the general rule):
           - IF outcome == "done": SKIP this step (continue to next iteration)
           - IF outcome == "failed": RETRY (continue at item 2, whose `Executing step` line is
             logged, then proceed to dispatch as a fresh run)
           - IF outcome == "loop_back": RE-FIRE (treat as no record — continue at item 2, whose
             `Executing step` line is logged, then dispatch as a fresh run)
           - IF no record OR any other value: continue to item 2 (normal dispatch)
     Log skip/retry/re-fire decisions at INFO level so the work.log reflects the re-entry path.

     **Every RE-FIRE and RETRY continues at item 2; item 1 never dispatches a step itself.**
     Item 1 only DECIDES whether the step runs; every branch that dispatches — a first-time run
     included — continues at item 2, whose `Executing step` line is emitted for every dispatch:
     first-time, retried and re-fired alike. Only a SKIP branch omits that line, because a SKIP
     performs no dispatch (it pays with its own `record-step` row instead). That asymmetry is
     what makes a step closed without executing distinguishable in the log: a step with a
     `[STEP] … Completed step:` line and no preceding `Executing step` line for the same firing
     was closed by a path that did not run it.

     **Every SKIP branch above ALSO records its item-5e `record-step` row** with
     `--outcome skipped` and a zero token triple, then continues to the next iteration
     without running items 2-7. Item 5e's contract already names this case ("the
     resumable re-entry check skipped an already-`done` step or a HEAD-comparison decided
     no re-run was needed"); this sentence is where the SKIP branch discharges it, so the
     obligation is not left to be inferred from a `continue`. The row is load-bearing for
     the `verdict: preserved` skip in particular: without it the saving that skip creates
     would appear only as one FEWER `executed` row, which is indistinguishable from a step
     that was never in the manifest — see [`standards/verdict-currency.md`](standards/verdict-currency.md)
     § "Obtaining the re-fire count". Note that this row is NOT a `mark-step-done` write and so
     does not disturb the completion-line property below: `record-step` appends to the manifest's
     execution log, while the completion line rides the `phase_steps` handshake write.

     **A re-entry SKIP emits NO completion line — structurally.** Every SKIP branch above (the
     HEAD-dependent `head_at_completion == live HEAD` skip, the HEAD-dependent re-fire-waiver
     skip, the HEAD-dependent `verdict: preserved` skip, the `push` parity-driven
     `state == "synced"` skip, and the general `outcome == "done"` skip) calls NO `mark-step-done`
     — it reads a terminal record already on `status.metadata.phase_steps`, whose `mark-step-done`
     write already emitted the step's `[STEP] … Completed step:` line (the fused emission — see
     item 7). Because the completion line rides the handshake write and a SKIP performs no write, a
     SKIP produces no line by construction: it cannot double-count the step
     once per re-entry, and there is no adjacent emit step to suppress. The INFO skip-decision line
     above is the audit record for this path.

     **HEAD-dependent step set**: membership is the derived `head_dependent: true` frontmatter fact — see § "Special case — HEAD-dependent steps" above for the single authoritative statement and the governing discriminator; do NOT re-list or count the members here. A loop-back commit (typically produced by `plan-marshall:automatic-review` or `sonar-roundtrip` opening a fix task that produces a new commit) advances HEAD past the previously-validated SHA, and a stale `done` record on any head-dependent step would produce a false-clean result on re-entry. The same `head_at_completion` comparison applies to every member. The `push` step is NOT head-dependent — it is a pure push barrier whose re-entry skip/re-fire decision is parity-driven, not done-record-driven: the item-1 push-specific branch consults `branch-sync-state` and branches on the `barrier_action` it publishes instead of on a HEAD-comparison, and the dispatcher additionally re-invokes it explicitly after a post-PR `mutates_source` step commits (item 5f § "Post-PR re-push") as the fast path. Every other step whose authoritative doc declares no `head_dependent` fact is likewise not head-dependent — their effect is captured by side-effect (a created PR, recorded lessons, regenerated `target/` harness trees from the post-merge source tree) and is idempotent against HEAD advances; the general rule above applies to them. Note that head-dependence is **orthogonal to the dispatched/inline split** — do NOT infer non-head-dependence from a step's presence on the [`standards/dispatch-inline-split.md`](standards/dispatch-inline-split.md) § "Inline steps" roster. Some steps on that roster declare `head_dependent: true` and some do not, so resolve each step's own frontmatter fact rather than inferring from its roster placement. CI completion is resolved as a separate dispatcher-side precondition (`requires: [ci-complete]`) — its cache key is the same `git rev-parse HEAD` SHA, so a HEAD advance also invalidates the precondition cache.

  2. Log step start:
     python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
       work --plan-id {plan_id} --level INFO --message "[STEP] (plan-marshall:phase-6-finalize) Executing step: {step_ref}"

  3. Determine step type:
     - IF step_ref starts with "default:" -> BUILT-IN type (use step_id for dispatch table lookup)
     - ELSE IF step_ref starts with "project:" -> PROJECT type (manifest may someday include extension steps)
     - ELSE IF step_ref contains ":" -> SKILL type

  4. Pre-archive snapshot hook (run BEFORE dispatching the step if step_id == "archive-plan"):
     See "Pre-Archive Snapshot Hook" subsection below. Capture the snapshot into model context, then proceed to step 5 to dispatch archive-plan normally.

  4b. Lessons-capture Signal Gate (B4 — run BEFORE dispatching the step if step_id == "lessons-capture"):

      The deterministic three-signal Signal Gate is evaluated at dispatcher level so the envelope spawn cost is avoided when all three signals are zero. The dispatcher computes the precondition; the LLM workflow body is the recording loop only. When all three signals are zero, short-circuit and record `outcome=skipped` — **regardless of orchestration**. This step no longer carries an orchestration carve-out: the one `kind: landing` message an orchestrated run owes its epic is the dedicated `default:emit-landing` terminal step's (`order: 1000`), not lessons-capture's, so an orchestrated run at zero signals has nothing for lessons-capture to emit and skips exactly as a non-orchestrated one does (item 4b.b below).

      This gate issues no resolution call of its own. It reads the orchestration verdict the Step 3 entry block (the `a0` block above the FOR loop) already holds, and that resolution runs BEFORE the three-zero short-circuit — before this gate is reached at all — so the verdict item c forwards is in hand whether the short-circuit below fires or not.

      a. Compute three signal counts:

         **Signal 1 — Q-Gate findings, pending OR resolved-in-run (sum across five phases)**:
         For each phase in `{2-refine, 3-outline, 4-plan, 5-execute, 6-finalize}`, invoke the pending query:

            python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings \
              qgate list --plan-id {plan_id} --phase {phase} --resolution pending

         Parse `filtered_count` from each TOON output — this is the per-phase pending count. (`total_count` is the unfiltered cardinality of the entire findings store and MUST NOT be used as the pending-count signal — the call filters by `--resolution pending`, so the matching count lives in `filtered_count`.) Sum the five `filtered_count` values into `pending_subtotal`.

         Then, for each of the same five phases, count the Q-Gate findings the run RESOLVED. The Q-Gate facet shares the same resolved-in-run blind spot as Signals 2 and 3: a finding that was raised AND resolved (`fixed` / `suppressed` / `accepted` / `taken_into_account`) within the run is a slipped-then-caught defect — the highest-value lesson class — yet a pending-only count contributes zero for it. For each phase, invoke the four non-pending resolution filters and sum their `filtered_count` values:

            python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings \
              qgate list --plan-id {plan_id} --phase {phase} --resolution fixed
            python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings \
              qgate list --plan-id {plan_id} --phase {phase} --resolution suppressed
            python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings \
              qgate list --plan-id {plan_id} --phase {phase} --resolution accepted
            python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings \
              qgate list --plan-id {plan_id} --phase {phase} --resolution taken_into_account

         Parse `filtered_count` from each (NOT `total_count`) and sum all twenty values (five phases × four non-pending resolutions) into `resolved_subtotal`. `signal_1_count = pending_subtotal + resolved_subtotal`, so Signal 1 fires on EITHER pending OR resolved-in-run Q-Gate findings — symmetric with the remediated-in-run triggers added to Signals 2 and 3.

         **Signal 2 — plan-marshall:automatic-review outcome (outstanding OR remediated-in-run)**:

            python3 .plan/execute-script.py plan-marshall:manage-status:manage-status \
              read --plan-id {plan_id}

         Locate the `plan-marshall:automatic-review` step under `metadata.phase_steps["6-finalize"]`. Then query the count of review-bot findings the run REMEDIATED:

            python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings \
              list --plan-id {plan_id} --type pr-comment --resolution fixed

         Parse `filtered_count` from that TOON output (the `--resolution fixed` filter narrows the `artifacts/findings/pr-comment.jsonl` store to the in-run-fixed entries). `signal_2_count = 1` when ANY of the following holds; `0` otherwise: (a) `outcome` is anything other than `done`, (b) `display_detail` reports a non-zero promoted-comment count (e.g. `"3 comments promoted"`), (c) the `manage-findings list --type pr-comment --resolution fixed` query returns one or more findings (`filtered_count >= 1`). Trigger (c) is the remediated-in-run facet: a review-bot finding caught-and-fixed within the same run resolves to zero outstanding comments and leaves the step `outcome=done`, so triggers (a) and (b) both report zero — yet the run carried a lesson-bearing slipped-then-caught defect (the originating `hash_id=d9c3c7` case). Counting `resolution=fixed` pr-comment findings fires the signal for exactly that class. Triggers (a) and (b) are preserved unchanged.

         **Signal 3 — script-failure clusters (three marker classes)**:

            python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
              signal-scan --plan-id {plan_id}

         The verb is the DETERMINISTIC scanner for this signal — read `signal_3_count` from its result rather than re-deriving the count. It buckets three marker classes by the distinct failing script notation (the `bundle:skill:script` token in the line):

         - **`[FAILED]`** lines — explicit failure markers, from the WORK log.
         - **`[ERROR] ... script_failure`** lines — the canonical per-call non-zero-exit marker emitted by the phase Error Handling sections (argparse rejections, internal errors, "Unknown notation" failures). These never carry a `[FAILED]` token. Also from the WORK log.
         - **B7 no-progress reclassifications** — the DISPATCH-BOUNDARY no-progress reclassification, scanned in the DECISION log, which is where the orchestrator writes it. The marker string is stated once, in `manage-logging/scripts/_signal_scan.py` (`NO_PROGRESS_MARKER`), and the writer in [`plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "B7 — voluntary_checkpoint no-progress reclassification" emits that same string. The scanner reads it from the DECISION log because that is the log the B7 writer writes to; the WORK log carries no copy of it.

         `signal_3_count` is the number of distinct notations across the UNION of all three marker classes (a notation that fails under more than one class counts once); a marker line with no parseable notation is reported as `unattributable_count` and never counted, because a count cannot name a notation it could not read. The motivating case: a long build lost across the dispatch boundary, logged as `[ERROR] script_failure` plus a `voluntary_checkpoint → error` reclassification but never a `[FAILED]` line.

         ⛔ **A prescribed build hand-back is NOT lesson-bearing and never enters the count.** A phase-5 return carrying `termination_cause: verification_handback` (the leaf handed an orchestrator-tier build back exactly as the workflow prescribes) is not a failure of any kind; `signal-scan` reports its row count as `verification_handback_rows` and excludes every one from `signal_3_count`, including a re-attach that writes two consecutive hand-back rows for the same task. The B7 marker is owned by `manage-logging/scripts/_signal_scan.py` and has no second copy: the retrospective's script-failure analysis reads the plan's `script-execution.log` AND `work.log`, so it neither restates the marker nor competes for the same rows.

      b. Three-zero short-circuit:

         The short-circuit fires on zero signals **regardless of orchestration** — this step no longer carries an orchestration carve-out. lessons-capture no longer owes its epic a landing at zero signals: the one `kind: landing` message an orchestrated run owes is the dedicated `default:emit-landing` terminal step's (`order: 1000`), emitted unconditionally there and composed OUT of a non-orchestrated plan at compose time. So an orchestrated run at zero signals has nothing for lessons-capture to emit and skips exactly as a non-orchestrated one does. The orchestration verdict is resolved at Step 3 entry, before this short-circuit and independent of it, because the LATER consumers — `plan-retrospective`, `finalize-step-preference-emitter`, and `emit-landing` — need it whether or not lessons-capture itself skips, and whether or not lessons-capture is reached at all.

         When `signal_1_count == 0 AND signal_2_count == 0 AND signal_3_count == 0`:
            - Mark the step done with `outcome=skipped` directly from the dispatcher (do NOT dispatch the envelope):

              python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
                --plan-id {plan_id} --phase 6-finalize --step lessons-capture --outcome skipped \
                --display-detail "no lesson-bearing signals"

            - Log the skip decision:

              python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
                decision --plan-id {plan_id} --level INFO \
                --message "(plan-marshall:phase-6-finalize:lessons-capture) Signal Gate skip — all three signals zero (qgate=0, plan-marshall:automatic-review=0, script-failures=0)"

            - CONTINUE the FOR loop (skip item 5 dispatch entirely for this step). The
              `outcome=skipped` recording above already emitted this step's
              `[STEP] … Completed step:` line: `mark-step-done` fuses that line to the
              handshake write (see item 7), so no separate emit step is owed here.

      c. Forward gate counts and orchestration context on dispatch (reached only when at least one signal is non-zero — item b skipped the step otherwise):

         The envelope no longer re-computes the three signals — the dispatcher forwards them as runtime inputs so the body skips its (now-removed) Signal Gate step. It likewise forwards the orchestration verdict held since Step 3 entry so no body re-issues the detection. Add all five fields verbatim into the prompt body's runtime-inputs block alongside `plan_id` (see item 5 below):

            signal_qgate_pending_count: {signal_1_count}
            signal_automated_review_count: {signal_2_count}
            signal_script_failure_clusters_count: {signal_3_count}
            orchestrated: {true|false}
            epic: {slug|""}

         The same two orchestration fields are ALSO forwarded on the `plan-marshall:plan-retrospective` dispatch (the DISPATCHED roster entry under `--phase phase-6-finalize --role post-run-review`, and the sole whitelisted `--session-id` recipient), so every lesson-emitting write-site sees one verdict resolved once per finalize entry:

            orchestrated: {true|false}
            epic: {slug|""}

         `default:finalize-step-preference-emitter` (Step 4) is the third write-site and is INLINE, so it takes no prompt body — carry the same two values into it directly when the FOR loop reaches it at `order: 992`. `default:emit-landing` (the terminal step at `order: 1000`) is the fourth write-site and is likewise INLINE — carry the same two values into it directly when the FOR loop reaches it. Neither inline step may re-issue `request read --section source_id` or `orchestrator inbox detect`.

         Continue to item 5 (Dispatch with timeout wrapper).

  4c. Adr-propose Signal Gate (run BEFORE dispatching the step if step_id == "adr-propose"):

      The deterministic decision-shape Signal Gate is evaluated at dispatcher level so the envelope spawn cost is avoided when the plan carries no decision-shape signal. The dispatcher computes a coarse decision-shape precondition; the LLM workflow body applies the fine-grained decision-shape criteria and authors the proposals. When no decision-shape signal is present, short-circuit and record `outcome=skipped`. The decision-shape signal taxonomy is owned by `standards/adr-integration.md` § "Decision-shape signals" — do NOT inline-copy the pre-filter decision table; the deterministic precondition below is the coarse gate, not the full taxonomy.

      a. Compute the coarse decision-shape signal. A plan that settled an architectural decision leaves at least one of the following deterministic markers:

         **Marker 1 — a compatibility decision in the solution outline**:

            python3 .plan/execute-script.py plan-marshall:manage-files:manage-files read \
              --plan-id {plan_id} --file solution_outline.md

         The `compatibility:` line (e.g. `breaking`, `deprecation`, `smart_and_ask`) is a chosen-approach-with-rationale marker — a rejected-alternative signal. `marker_1 = 1` when the outline carries a non-empty `compatibility` value; `0` otherwise.

         **Marker 2 — decision-log entries**:

            python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
              read --plan-id {plan_id} --type decision

         `marker_2 = 1` when the decision log carries at least one entry (a recorded fork-with-rationale during the plan); `0` otherwise.

         `signal_decision_shape_count = marker_1 + marker_2`.

      b. Zero short-circuit:

         When `signal_decision_shape_count == 0`:
            - Mark the step done with `outcome=skipped` directly from the dispatcher (do NOT dispatch the envelope):

              python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
                --plan-id {plan_id} --phase 6-finalize --step adr-propose --outcome skipped \
                --display-detail "no decision-shape signals"

            - Log the skip decision:

              python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
                decision --plan-id {plan_id} --level INFO \
                --message "(plan-marshall:phase-6-finalize:adr-propose) Signal Gate skip — no decision-shape signal (compatibility=0, decision-log=0)"

            - CONTINUE the FOR loop (skip item 5 dispatch entirely for this step). The
              `outcome=skipped` recording above already emitted this step's
              `[STEP] … Completed step:` line: `mark-step-done` fuses that line to the
              handshake write (see item 7), so no separate emit step is owed here.

      c. Forward gate count on dispatch (when the signal is non-zero):

         When `signal_decision_shape_count >= 1`, dispatch the `adr-propose.md` workflow body. Reaching the body PROVES at least one decision-shape signal was present, so the body proceeds straight into ADR proposal without re-evaluating the gate (see `workflow/adr-propose.md` § "Dispatch contract"). Add the count field verbatim into the prompt body's runtime-inputs block alongside `plan_id`:

            signal_decision_shape_count: {signal_decision_shape_count}

         Continue to item 5 (Dispatch with timeout wrapper).

  5. Dispatch with timeout wrapper:
     Resolve the per-agent timeout budget from the table above (15 min for sonar/plan-marshall:automatic-review, 5 min for knowledge/lessons; no explicit budget for other steps).

     - BUILT-IN (agent-suitable) — route each step_ref to the generic `execution-context-{level}` dispatcher via the Task tool, passing the step's workflow doc and role key through the prompt body, wrapped with the resolved timeout. The workflow-doc-bearing dispatch carries the step's enforcement envelope (input contract, required skill loads, prohibited actions) inside the subagent context via the loaded skills + workflow; a generic unscoped dispatch with no workflow doc is NOT valid.

       **Role-aware dispatch** (applies to all five built-in agent-suitable steps):

       (1) Resolve the level-bound target via the resolver, passing the dispatch
           context so the resolve seam emits the `[DISPATCH]` work-log line and its
           paired decision-log resolution record per firing (see
           [`../ref-workflow-architecture/standards/dispatch-logging.md`](../ref-workflow-architecture/standards/dispatch-logging.md)
           § Emission contract) — do NOT hand-write a separate `[DISPATCH]` line:
           ```
           target = python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
             effort resolve-target --phase phase-6-finalize [--role <subkey>] \
             --workflow plan-marshall:phase-6-finalize/workflow/{name}.md \
             --plan-id {plan_id} --caller plan-marshall:phase-6-finalize
           ```text
           Returns `execution-context-{level}` (variant), or canonical `execution-context` for `inherit`/empty; the same call has already emitted the finalize `[DISPATCH]` record.
       (2) Dispatch via `Task(subagent_type: plan-marshall:<target>, …)` with prompt body `name`, `plan_id`, `skills[]`, `workflow: plan-marshall:phase-6-finalize/workflow/{name}.md`, `WORKTREE`.

       Per-step workflow docs and resolver lookups:
         * default:create-pr        -> workflow: workflow/create-pr.md        | --phase phase-6-finalize                              (no --role)
         * plan-marshall:automatic-review -> workflow: ../automatic-review/SKILL.md | --phase phase-6-finalize                              (FIND-only producer; triage is the dispatcher-owned unified pass — item 7c) | timeout: 900s
         * default:sonar-roundtrip  -> workflow: workflow/sonar-roundtrip.md  | --phase phase-6-finalize                              (FIND-only producer; triage is the dispatcher-owned unified pass — item 7c) | timeout: 900s
         * default:lessons-capture  -> workflow: workflow/lessons-capture.md  | --phase phase-6-finalize --role post-run-review       | timeout: 300s
         * default:adr-propose      -> workflow: workflow/adr-propose.md      | --phase phase-6-finalize                              (no --role; P2 fails — not a post_run_review member) | timeout: 300s

       The `--role post-run-review` values above are NOT a hand-maintained list: each is the
       derived consequence of that step's own `post_run_review` frontmatter fact (see the
       "The `post-run-review` sub-key is DERIVED, not listed" note under the resolver table
       above). Resolve the fact for the step being dispatched rather than reading the sub-key
       off this table.

       The subagent's body loads `persona-plan-marshall-agent` + the prompt's `skills[]`, then `Read`s the workflow doc and executes its steps inside the dispatch envelope. Pass `--plan-id {plan_id}` and, when an `{iteration}` counter applies, `--iteration {iteration}` as workflow-specific runtime inputs in the prompt body. The Worktree Header is conveyed via the always-required `WORKTREE` prompt-body field; the subagent resolves the worktree path internally and propagates it into any further dispatches it issues.

       **On timeout** (the dispatch does not return within the budget):
         a. Log ERROR:
            python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
              work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Step {step_ref} timed out after {budget}s — marking failed and continuing"
         b. Mark step failed:
            python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
              --plan-id {plan_id} --phase 6-finalize --step {step_id} --outcome failed \
              --display-detail "timed out after {budget}s"

            **Parse the failed-record result.** Read the returned `status`. On anything
            other than `success`, log the returned `error` and `message` at ERROR and STOP —
            do NOT continue as though the failure had been recorded:
            python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
              work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Failed record for step {step_ref} was refused: {error} — {message}"
            The STOP returns control to the orchestrator; item c is reached only on
            `status: success`.
         c. Continue to the next step in the loop — DO NOT abort the pipeline. The (b)
            `outcome=failed` recording already emitted this step's `[STEP] … Completed step:`
            line (`mark-step-done` fuses the line to the handshake write — see item 7), so a
            timed-out step leaves a completion trace even though it never reaches item 7.

     - BUILT-IN (inline-only — every `default:` step classified under
       [`standards/dispatch-inline-split.md`](standards/dispatch-inline-split.md) § "Inline steps",
       the single source of truth for inline membership; do NOT re-list it here):
       Read the standards document from dispatch table and follow all steps in main context. Inline steps are not wrapped by the per-agent timeout block above — they execute under the host platform's standard per-call ceiling. `ci-verify` runs the deterministic `scripts/ci_verify.py` executor: the dispatcher threads the `consume-failures` precondition envelope (`ci_final_status` → `--final-status`, `wait_outcome` → `--wait-outcome`, `head_sha` → `--head-sha`) into the script, which marks the step done on green (zero dispatch) once the truthful-green gate admits the population or, on red CI, files one finding per failing check and returns the single `ci-verify` producer so the dispatcher runs exactly ONE `verification-feedback` invocation with `producer=ci-verify` — see `standards/ci-verify.md`.

     - PROJECT/SKILL: Branch on the dispatched-vs-inline classification from the
       "Dispatched workflows vs inline steps" section, which points at
       [`standards/dispatch-inline-split.md`](standards/dispatch-inline-split.md)
       as the single source of truth. A `project:` / `bundle:skill` step is
       DISPATCHED when it appears under that document's `## Dispatched steps`
       roster; every step under `## Inline steps` is INLINE. Look the step up in
       the roster — do NOT infer the class from any example named in this branch,
       and do NOT assume the dispatched class is a single member: the roster
       carries multiple external dispatched steps and grows as steps are added.

       **DISPATCHED project/skill step** — route through the generic
       `execution-context-{level}` dispatcher exactly like an agent-suitable
       built-in, wrapped with the resolved per-agent timeout:

       (1) Resolve the level-bound target via the resolver, passing the dispatch
           context so the **resolve seam** emits the standardized `[DISPATCH]`
           work-log line and its paired decision-log resolution record itself — see
           [`../ref-workflow-architecture/standards/dispatch-logging.md`](../ref-workflow-architecture/standards/dispatch-logging.md)
           § Emission contract. Do NOT hand-write a separate `[DISPATCH]` line; each
           re-fire re-runs the resolve, so the record is re-emitted per firing (the
           per-role blind spot the hand-written line left is exactly what the seam
           closes):
           ```
           target = python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
             effort resolve-target --phase phase-6-finalize [--role <subkey>] \
             --workflow {step's own SKILL.md notation} --plan-id {plan_id} \
             --caller plan-marshall:phase-6-finalize
           ```text
           Use the step's own resolver lookup as declared on its row in
           [`standards/dispatch-inline-split.md`](standards/dispatch-inline-split.md)
           § "Dispatched steps" — that roster's resolver-lookup column is the
           authoritative per-step source for the `--phase` value, the `--role`
           sub-key (or its documented absence), and any `producer` runtime input.
           Read the lookup off the step's row; do not generalise one step's role to
           the rest of the dispatched class. The same seam call writes the
           `[DISPATCH]` work-log line — its `role=` field carries the resolved
           role-key, or `phase-6-finalize` when no `--role` was passed — and its
           paired decision-log resolution record, so no separate emit step follows.
       (2) Dispatch via the Task tool. The workflow doc for a dispatched project/skill
           step is the project skill's own SKILL.md (e.g.
           `project:finalize-step-plugin-doctor/SKILL.md`):
           ```text
           Call the `invoke_subagent` tool with `subagent_type: "{target}"` and this prompt body:
             prompt: |
               name: {step_name}
               plan_id: {plan_id}
               skills[N]:
               - <step-specific skills>
               workflow: {step's own SKILL.md notation}
               <plus every step-specific field the step declares in requires_prompt_fields>
               WORKTREE: {worktree_path}
           ```
           Forward `--plan-id {plan_id}`, `--iteration {iteration}`, and any
           `producer` runtime input as workflow-specific prompt-body inputs, plus
           every field the step declares in its `requires_prompt_fields`
           frontmatter — the `<…>` slot above (see
           [`../extension-api/standards/ext-point-finalize-step.md`](../extension-api/standards/ext-point-finalize-step.md)
           § "Step-specific prompt-body fields"; the three-surface guard
           `test/plan-marshall/phase-6-finalize/test_step_prompt_fields_contract.py`
           fails the build when a step's input table and its declaration disagree,
           when a step carries an undeclared field, or when a step that keeps its
           OWN dispatch body declares a field that body does not carry. A step
           dispatched through this generic template has no own body, so leaving
           the carriage to the `<…>` slot above is correct and is not a failure). The
           `[--session-id {session_id}]` runtime input follows the same whitelist
           rule documented under "Interface Contract for External Steps".

       The DISPATCHED branch obeys the same "On timeout" handling as the
       agent-suitable built-in branch (item 5 above): log ERROR, mark the step
       `failed`, continue to the next step.

     - INLINE project/skill step — load the skill with interface contract in the
       main context:
       Skill: {step_ref}
         Arguments: --plan-id {plan_id} --iteration {iteration} [--session-id {session_id}]

       The INLINE branch is reserved for genuinely-inline external steps
       (`project:finalize-step-deploy-target`, `project:finalize-step-sync-plugin-cache`).
       Append `--session-id {session_id}` ONLY when `step_ref` is on the
       Session-id forwarding whitelist documented under "Interface Contract
       for External Steps" above (the table at that section is the single
       source of truth — do not re-list its entries here). Off-whitelist
       external steps receive `--plan-id` and `--iteration` only —
       appending `--session-id` to a step that does not declare it risks a
       "rejected unknown flag" failure.

  5b. Accumulate agent usage (only when the dispatched step ran as a Task agent and did NOT time out):
      Extract total_tokens, tool_uses, duration_ms from the agent's <usage> tag, then persist them on disk via:

         python3 .plan/execute-script.py plan-marshall:manage-metrics:manage-metrics accumulate-agent-usage \
           --plan-id {plan_id} --phase 6-finalize \
           --total-tokens {total_tokens} --tool-uses {tool_uses} --duration-ms {duration_ms}

      The script reads `.plan/local/plans/{plan_id}/work/metrics-accumulator-6-finalize.toon` (initialising it on first call), sums in the supplied values, increments the `samples` counter, and writes the file back. Inline steps and timed-out steps skip this call — the timeout path's cost is captured by the `manage-metrics enrich` transcript sweep inside `default:record-metrics`. Step 5b runs at most once per dispatched agent return; do NOT also append the totals to a model-context variable.

      **Retrospective-tokens forwarding (producer side)**: when — and ONLY when — the just-returned dispatched step is the opt-in **retrospective** step (`plan-marshall:plan-retrospective`, dispatched under `phase-6-finalize --role post-run-review`), ALSO pass `--retrospective-tokens {total_tokens}` on the SAME `accumulate-agent-usage` call. The retrospective dispatches inside the `6-finalize` phase window, so its `<usage>` `total_tokens` IS the full retrospective spend; forwarding it here is the producer side of the `retrospective_tokens` attribution that `default:record-metrics`'s `end-phase` reads back from the accumulator (no `--retrospective-tokens` flag is added at the `end-phase` call site — it picks the value up from this accumulator). For the retrospective step the combined call is:

         python3 .plan/execute-script.py plan-marshall:manage-metrics:manage-metrics accumulate-agent-usage \
           --plan-id {plan_id} --phase 6-finalize \
           --total-tokens {total_tokens} --tool-uses {tool_uses} --duration-ms {duration_ms} \
           --retrospective-tokens {total_tokens}

      No other finalize step forwards `--retrospective-tokens` — every non-retrospective dispatched step omits it so the accumulator's `retrospective_tokens` total stays equal to the retrospective spend alone.

  5c. Record dispatch-boundary row for the just-returned step (per-step, only when 5b also ran):
      Apply the SAME gate as 5b — fire only when the step ran as a Task agent and did NOT time out. Every step classified under [`standards/dispatch-inline-split.md`](standards/dispatch-inline-split.md) § "Inline steps" — the single source of truth for inline membership, not re-listed here — skips this call uniformly, mirroring the 5b gate. The call fires per-step — once for each dispatched finalize step return — NOT once per phase entry.

      Classify the step's return into exactly one of the five phase-6-finalize termination causes:

      | Cause | Detection rule |
      |-------|----------------|
      | `step_complete` | The dispatched step returned cleanly (its `mark-step-done` call recorded `outcome: done`). |
      | `returned_with_findings` | The dispatched step returned findings and signalled a loop-back (its `mark-step-done` call recorded `outcome: loop_back`, carrying a `loop_back_target`). This is a PRODUCTIVE non-completion, NOT an error: the step examined its surface and filed findings, and those findings send control back to an upstream phase (admitted at item 7b). Stamp this cause — never `error` — so a findings-bearing loop-back stays distinguishable from a fatal failure in the ledger. |
      | `blocked_user_review` | The dispatched step raised an `ask_question` review gate that halted dispatch (e.g., branch-cleanup confirmation, or a `plan-marshall:automatic-review` `escalate_ask{reason: re_review_timeout}` return whose `ask` policy made the dispatcher fire the re-review-timeout `ask_question` — see item 7a). |
      | `blocked_session_restart` | The dispatch was cut short by a session restart, harness cancellation, or the per-agent timeout budget firing (timeout block at item 5 above). |
      | `error` | The dispatched step's `mark-step-done` call recorded `outcome: failed`. |

      **Ordering note for the `escalate_ask` path** — classification at 5c reads the return TOON; it does NOT itself fire the `ask_question`. When the just-returned step carries `status: escalate_ask{reason: re_review_timeout}`, the three subsequent items run in a fixed order: **5c classifies** the return (this `blocked_user_review` row applies only once item 7a actually fires the `ask`-policy prompt) → **5d skips** the completion guard for the `escalate_ask` return (its dedicated carve-out — terminality is NOT asserted, see 5d) → **7a consumes** the escalation envelope (reads `re_review_on_timeout`, branches on `action`/`reason`, and fires the `ask_question` for the `ask` policy). 5d does NOT assert terminality on the `escalate_ask` path; the `step_record_missing` halt the guard would otherwise raise is precisely the bug the 5d carve-out removes, which is what keeps item 7a reachable.

      Forward the `<usage>` totals captured by 5b (total_tokens, tool_uses, duration_ms):

         python3 .plan/execute-script.py plan-marshall:manage-metrics:manage-metrics record-dispatch-boundary \
           --plan-id {plan_id} --phase 6-finalize --termination-cause {step_complete|returned_with_findings|blocked_user_review|blocked_session_restart|error} \
           --total-tokens {total_tokens} --tool-uses {tool_uses} --duration-ms {duration_ms}

      The accumulating artifact at `work/metrics-dispatch-boundaries-6-finalize.toon` is the per-step audit trail that `plan-retrospective` correlates with finalize-step `[STEP]` log coverage; the same shape as the phase-5-execute boundary artifact, generalised to per-phase keying.

  5d. Post-dispatch completion guard (only when the dispatched step ran as a Task agent, did NOT time out, and did NOT return `status: escalate_ask`):
      Apply the SAME gate as 5b/5c, extended with a third carve-out. The guard fires ONLY when the step ran as a Task agent AND did NOT time out AND its return TOON does NOT carry `status: escalate_ask`. Three classes of step SKIP this guard uniformly:

      - **Inline-only steps** — every step classified under [`standards/dispatch-inline-split.md`](standards/dispatch-inline-split.md) § "Inline steps" (the single source of truth for inline membership; do NOT re-list it here) — they record their own mark synchronously in the main context.
      - **Timed-out steps** — the timeout path at item 5 already recorded `outcome=failed` before continuing.
      - **`escalate_ask`-returning steps** — a `plan-marshall:automatic-review` step that returns `status: escalate_ask` legitimately left NO terminal `mark-step-done` record, because the continuation is owned by item 7a (the escalate-ask continuation hook), NOT by the leaf. The carve-out keys on `status: escalate_ask` alone and therefore generalizes over the `reason` field — it covers **every** escalation reason uniformly, and deliberately names none of them, because an enumeration here would go stale each time a reason is added (it already had, twice: written for two reasons, stale at four, stale again at five). Item 7a owns the current list; this carve-out needs only the status. A dispatched leaf cannot fire the `ask_question` and cannot mark the step terminal — it returns the escalation envelope and item 7a consumes it. Asserting terminality for such a step is a FALSE POSITIVE that would halt the pipeline with `step_record_missing` BEFORE item 7a can run, leaving 7a unreachable. The dispatcher already has the return TOON in context (it read the same TOON to classify the termination cause under item 5c), so detecting `status: escalate_ask` adds no new read. This carve-out is the symmetric dispatcher-side counterpart of the leaf's no-mark contract documented in [`../automatic-review/SKILL.md`](../automatic-review/SKILL.md) § "`escalate_ask` return (timeout escalations)".

      See the "Post-dispatch completion guard" subsection below for the placement contract.

      When the guard fires (the step is not in any of the three skip classes above), assert that the just-returned step actually recorded a terminal outcome on `status.metadata.phase_steps["6-finalize"][step_id]`. A dispatched step is contractually required to terminate with a `manage-status mark-step-done` call; an agent that returns `status: success` but omits that side-effect leaves NO record, which silently deadlocks the `phase_steps_complete` handshake at the phase transition with no per-step attribution. The guard converts that silent gap into an attributed failure at per-step granularity.

      **Missing-record taxonomy — two independent causes.** The recurrences this guard detects resolve into exactly two causes, not one: **cause A, key-form split** (the step authored `--step` in a different key form than the composed manifest key) — absorbed for bare and `default:`-prefixed keys by the canonical step-key seam that normalises them on write, and still live for `bundle:skill` ids whose prefix that seam preserves verbatim by design; and **cause B, omitted call** (the step did its work and returned `status: success` without ever calling `mark-step-done`) — addressed by the record-before-return ordering invariant on the authoring side. Key normalisation cannot fix a write that never happens, so the two causes need different remedies: cause A surfaces here as `step_record_mismatched_key`, cause B as `step_record_missing`. This guard is the **detector** for both, and the backstop rather than the fix — the authoring-side rules for both causes live in [`standards/external-step-contract.md`](standards/external-step-contract.md) § "Required termination" (the `--step` catalog-key contract and the record-before-return ordering invariant). No behavioural change to the guard itself.

      Call the read-only verb with `--require-terminal` so a missing terminal record is escalated to a branchable error:

         python3 .plan/execute-script.py plan-marshall:manage-status:manage-status assert-step-recorded \
           --plan-id {plan_id} --phase 6-finalize --step {step_id} --require-terminal

      Branch on the returned TOON:

      - `status: success` (`recorded: true`) — the dispatched step recorded a terminal outcome (`done` / `skipped` / `loop_back` / `failed`). Continue normally to item 6/7.
      - `status: error, error: step_record_missing` (`recorded: false`) — the agent returned but left no terminal record: a contract violation. The dispatcher records the violation itself (the leaf cannot, having already returned), logs an attributed `[ERROR]` line, and halts the pipeline. Do NOT abort silently and do NOT advance to the next step — the resumable re-entry check (item 1) retries the `failed` step on the next finalize entry.

        a. Record the violation as a `failed` outcome attributed to the offending step:
           python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
             --plan-id {plan_id} --phase 6-finalize --step {step_id} --outcome failed \
             --display-detail "step-record-missing: agent returned no outcome"

           **Parse the failed-record result.** Read the returned `status`. On anything
           other than `success`, log the returned `error` and `message` at ERROR and STOP —
           do NOT continue as though the failure had been recorded:
           python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
             work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Failed record for step {step_ref} was refused: {error} — {message}"
           The STOP returns control to the orchestrator; items b and c are reached only on
           `status: success`, so the (b) line never claims a `failed` record that was not
           written. On that same `status: success`, record the halt itself
           (§ "Halt continuation roster") — the persisted halt is what makes the stop a fact
           the continuation check can read, rather than a line in the log:

           python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt record \
             --plan-id {plan_id} --phase 6-finalize --step {step_id} --outcome failed \
             --reason "post-dispatch guard: step returned without a terminal record"

           Then check the continuation this halt admits. Here the dispatcher STOPS —
           and a stop is not a continuation, so no check is issued: the halt is
           recorded, the pipeline halts, and the next finalize entry takes its
           continuation through item 1's check. If this call is refused because the
           step already carries an unanswered escalation (`error: escalation_open`),
           leave that escalation standing and stop — it is the operator's to resolve.
        b. Log the attributed error:
           python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
             work --plan-id {plan_id} --level ERROR \
             --message "[ERROR] (plan-marshall:phase-6-finalize) Step {step_ref} returned without recording a terminal outcome — post-dispatch guard recorded failed and halted; resumable re-entry will retry the step"
        c. HALT the FOR loop (return control to the orchestrator). Do NOT proceed to item 6/7
           for this step. The (a) `outcome=failed` recording already emitted this step's
           `[STEP] … Completed step:` line — `mark-step-done` fuses the line to the handshake
           write (see item 7) — so even though the halt bypasses item 7, a failed step that
           never reached item 7 still appears in per-step completion coverage.

  5e. Record per-step execution outcome to the manifest (mirror of the phase-5-execute Step 8c record-step call):
      Append one execution-log row to the manifest so per-step finalize execution metadata is loggable per-plan deterministically — this is the consuming side of the `record-step` contract published by `manage-execution-manifest` (its Producers table names `phase-6-finalize` as a `record-step` producer). The call fires per dispatched finalize step return, mirroring the 5b accumulate-agent-usage call so the per-step execution log and the per-phase token accumulator stay aligned. Unlike 5b/5c/5d, this row is recorded for EVERY finalize step — dispatched OR inline — so a skipped or inline step still lands an `execution_log` row (an inline step that carries no `<usage>` tag OMITS the three token flags, so its columns record as `unmeasured` rather than as a fabricated zero):

         python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest record-step \
           --plan-id {plan_id} --step-id {step_id} --phase 6-finalize --outcome {executed|skipped|loop_back|failed|error} \
           [--total-tokens {total_tokens}] [--tool-uses {tool_uses}] [--duration-ms {duration_ms}]

      The three token flags are bracketed because omission is a REAL branch, not a
      formatting nicety: a dispatched step forwards its measured `<usage>` integers,
      an item-1 SKIP passes an explicit `0` triple (it genuinely consumed nothing),
      and an inline step passes none of the three.

      See `manage-execution-manifest` Canonical invocations → `record-step` for the authoritative argument surface. Contract:

      - `--phase` is always `6-finalize` in this phase; `--step-id` is the finalize step ID / notation (e.g. `push`, `create-pr`, `record-metrics`, or an external step's `project:` / `bundle:skill` notation).
      - `--outcome` names WHICH SITUATION the row records, and the five values do not overlap:
        - `executed` — the step ran and completed.
        - `skipped` — the resumable re-entry check (item 1) skipped an already-`done` step, or a HEAD-comparison decided no re-run was needed.
        - `loop_back` — the step's `mark-step-done` recorded `outcome: loop_back`: a **productive non-completion**, where the step examined its surface, filed real findings and handed control back. This is the SAME event item 5c stamps `returned_with_findings` for, so the two ledgers now agree by construction rather than by coincidence.
        - `failed` — the step's `mark-step-done` recorded `outcome: failed`: it ran cleanly and self-assessed not-clean (a red gate). The dispatch did not raise.
        - `error` — the DISPATCH raised, timed out (item 5's timeout path), or was cut short, including the 5d post-dispatch-guard violation at item 5d.b — record the `error` row BEFORE halting the FOR loop so the failed attempt is on the execution log.

        ⚠ `loop_back` and `failed` were both recorded as `error` before this partition. Any archive-wide analysis counting `error` then mis-graded every multi-round review as a defect, so *the more thoroughly a gate worked, the worse its plan looked* — silently, cumulatively, and in the archive. See [`../manage-execution-manifest/standards/manifest-schema.md`](../manage-execution-manifest/standards/manifest-schema.md) § "Which situation each `outcome` value means".
      - The token-attribution triple is the SAME triple captured by 5b, and it is **three-state, not defaulted**. Forward the `<usage>` integers for a dispatched step. **OMIT the three flags entirely for an inline step that carries no `<usage>` tag** — nothing was measured there, and `record-step` records the omission as the `unmeasured` token rather than as a fabricated `0`. Pass an explicit `0` only where zero is what was actually measured: a step the item-1 re-entry check SKIPPED genuinely consumed nothing, so its `--outcome skipped` row carries `--total-tokens 0 --tool-uses 0 --duration-ms 0`. Passing `0` for an unmeasured column is prohibited — it is byte-identical to a measured zero and no reader can recover the difference, which is exactly the fabricated total the token exists to prevent. See [`../manage-execution-manifest/standards/manifest-schema.md`](../manage-execution-manifest/standards/manifest-schema.md) § "`execution_log[]` — the per-step execution log". 5b sums the measured integers into the per-phase accumulator that fills the `total_tokens` column; 5e records the per-step breakdown. The two are complementary, not redundant.
      - The manifest MUST already exist (composed by `phase-4-plan` Step 8b); `record-step` returns `file_not_found` otherwise. The append is atomic and one decision-log line is emitted per record.

      **Exec-blind contract (finalize side)**: the `6-finalize` row in `metrics.toon` is kept non-zero by `default:record-metrics`'s `end-phase` write, which reads the `metrics-accumulator-6-finalize.toon` accumulator that 5b fills on every dispatched step return — see § Phase-boundary metric bookkeeping below. 5e's per-step `execution_log[]` rows are the auditable per-step breakdown behind that aggregate, mirroring phase-5-execute Step 8c so neither phase has an exec-blind (`total_tokens==0`) path.

  5f. Commit instrumentation (after the step has recorded a terminal `done`/`skipped` outcome — see "Commit instrumentation contract" below):
      The dispatcher owns EVERY commit a finalize step's edits produce. Read the step's declared `mutates_source` AND `post_run_review` frontmatter facts from its authoritative doc (the `standards/{name}.md` or `workflow/{name}.md` that declares the step's `order:`) — one frontmatter read, two facts. When `mutates_source` is `false` (or absent — read-only is the safe default), run the post-run-band tracked-source guard at (0) below and then proceed to item 6. When `mutates_source` is `true`, skip (0) — a declared mutator's edits are exactly what (a)-(d) commit — and instrument the commit:

      (0) **Post-run-band tracked-source guard** (fires ONLY when `post_run_review` is `true`; the two facts are mutually exclusive, so this arm is reached only on the `mutates_source: false` path): the `mutates_source: false` declaration is the ONLY thing standing between a post-run-review step and an unpushable source edit, and a declaration cannot detect a branch that violates it. A post-run-review step runs AFTER the merge gate, so a tracked-source write one of its branches makes lands as an uncommitted diff with no remaining push path. Observe the main checkout once per such step return:

          ```bash
          python3 .plan/execute-script.py plan-marshall:phase-6-finalize:post_run_source_guard check \
            --step-id {step_id} --project-dir {main_checkout}
          ```

          **The tree to observe is `{main_checkout}`, never `{worktree_path}`.** Every
          `post_run_review: true` step is ordered after `default:branch-cleanup` (70), which
          merges and then REMOVES the worktree — so by the time this guard runs, `{worktree_path}`
          no longer exists on disk and a `git -C` against it fails outright, returning
          `status: error` with `clean: true`. Since (0)'s error branch records nothing, pointing
          the guard at the worktree would make its entire `clean: false` arm structurally
          unreachable: a guard that can never fire. `{main_checkout}` is also the correct tree on
          the merits — a post-run step's stray tracked write lands there, on the merged base
          branch, which is exactly the unpushable edit this guard exists to surface.

          The guard's three settled design decisions — do NOT re-derive them:

          - **Scope is the post-run band, not every step.** Before the merge gate an uncommitted tracked edit is still pushable, so the defect is reachable only after it. The guard is therefore consulted only for a step declaring `post_run_review: true`; every other `mutates_source: false` step proceeds to item 6 with no observation.
          - **The path predicate is dirty AND tracked; `.plan/` is exempt ONLY when untracked.** Every finalize step legitimately writes plan STATE under `.plan/` (status, logs, findings) and those writes are untracked — but a number of files under `.plan/` ARE git-tracked (`marshal.json`, every `project-architecture/**/enriched.json` descriptor). `--untracked-files=no` drops the untracked plan state (git excludes it), and the shared exemption predicate (`_plan_state_exemption.partition_plan_state_exemption`, used by BOTH this guard and the layer-D main-checkout drift capture in `plan-marshall/scripts/_invariants.py`) is keyed on git TRACKEDNESS, not on the `.plan/` prefix: a *tracked* `.plan/` file left dirty is reported like any other tracked source, and only an untracked `.plan/` write is exempt. A bare `.plan/`-prefix exemption would hide a dirty tracked `.plan/` write (an architecture-enrich write is the case that matters), so trackedness is the discriminator. The TOON payload publishes the examined population — `considered_paths` (every dirty tracked path observed), `exempted_paths` (the untracked `.plan/` subset dropped), and `offending_paths` (what is reported) — so a `clean: true` that names what it examined is distinguishable from a looked-at-nothing pass.
          - **The failure action is loud and legible, but NEVER blocking.** The post-run band is advisory by design — its members are ordered after `default:branch-cleanup`, so the merge has already happened and there is nothing left for a hard failure to protect; blocking there would strand a merged branch rather than prevent a bad merge. A hard failure would therefore contradict the band's placement. The script exits `0` on every path, including `clean: false` and its own `status: error`.

          Branch on the returned TOON. On `clean: true` (the expected outcome) do nothing and proceed to item 6. On `clean: false`, take BOTH non-blocking actions, then proceed to item 6 anyway:

          a. Log an attributed WARNING naming the writing step and the offending tracked paths:

             ```bash
             python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
               work --plan-id {plan_id} --level WARNING \
               --message "[STATUS] (plan-marshall:phase-6-finalize) Post-run-review step {step_id} declares mutates_source: false but left dirty TRACKED paths (source, or tracked .plan/ config/descriptors): {offending_paths} — the edit ran after the merge gate and has no push path; it is NOT committed and NOT blocking"
             ```

          b. Record the observation as a finding so it survives the run:

             ```bash
             python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings qgate add \
               --plan-id {plan_id} --phase 6-finalize --source qgate --type anti-pattern --severity warning \
               --component "plan-marshall:phase-6-finalize" \
               --title "post_run_review step left a dirty tracked path after the merge gate" \
               --detail "{step_id} declares mutates_source: false yet left these dirty tracked paths: {offending_paths}. A post-run-review step runs after the merge gate, so the edit is unpushable. A path OUTSIDE .plan/ is a source write the step must stop making (or it does not belong in the post-run band). A tracked path UNDER .plan/ (marshal.json, a project-architecture descriptor) is the architecture-enrich case in the disposition below."
             ```

          **Disposition for a dirty tracked `.plan/` path (the architecture-enrich case).** A tracked `.plan/` descriptor / `marshal.json` that the guard reports is not a stray source write — it is an architecture-enrich write the run legitimately owed. The owed enrich is normally flushed in the PRE-merge band: `default:architecture-refresh` (order 9) writes and COMMITS the descriptors on the feature branch (`chore(architecture)`) before `default:branch-cleanup` (70) merges, so those writes are pushable and the main checkout is clean by the time the post-run band runs. `default:finalize-step-preference-emitter` (order 992, post-merge) deliberately NAMES the enrich calls it discovers rather than writing them, precisely because a post-merge write would be unpushable. A tracked `.plan/` path reported HERE therefore means an owed enrich write ESCAPED the pre-merge commit — a genuine gap worth surfacing, handled by (a)/(b) above (non-blocking, so a merged plan is never stranded). The durable remedy — giving a legitimately-owed post-merge enrich write a push path, versus flushing all owed hints in the pre-merge `architecture-refresh` band, versus classifying the descriptor finding as informational — is a finalize-lifecycle decision that changes when/where architecture-enrich writes, which is out of scope for the guard fix; it is recorded as an open proposal in the plan report for `doc/plans/truthful-signals/330-post-run-guard-exempts-every-tracked-plan-file`.

          On `status: error` (the observation itself failed — not a git repository, git unavailable) the guard returns `clean: true` with an `error` field so an unusable observation never manufactures an offender. Log the `error` value at WARNING and proceed to item 6; do NOT record a finding, and do NOT treat it as a blocking failure.

      (a) Check the worktree for uncommitted changes the step produced:

          git -C {worktree_path} status --porcelain

      (b) IF the porcelain output is non-empty, commit the changes on the feature branch (no push — the `push` barrier owns the push). Use the step's returned `commit_message` field when the step supplied one in its return TOON; otherwise derive the conventional-commit fallback `chore(finalize): apply {step_id} changes`:

          Skill: plan-marshall:workflow-integration-git
          Parameters:
            - message: {step's returned commit_message, else "chore(finalize): apply {step_id} changes"}
            - push: false
            - create-pr: false
            - step: {step_id}

          The Commit Changes flow commits through the gate-bearing `git-workflow commit`
          verb and relays `step: {step_id}` as its `--step`; that step identity is what
          sanctions a phase-6 settle-band source commit. The same verb records the commit
          in the change-ledger — a `6-finalize` commit leaves its own `kind=change` row —
          so the next `5-execute` boundary admits it; the one statement of who writes the
          row is [`workflow-integration-git` SKILL.md](../workflow-integration-git/SKILL.md)
          § Commit Changes. A raw `git commit` here would be refused by the enforcement
          guard in `6-finalize` on both harnesses — and would leave no row.

          **Read the row's outcome — no boundary will surface it here.** The `5-execute`
          boundary ran before this commit existed, so nothing downstream reports a row
          that failed to write; it reads that row only if a loop-back re-enters
          `5-execute` and the boundary runs again over the branch. Read `ledger_recorded`
          on the commit result: when it is `false`, log a WARNING decision naming the
          result's `ledger_error` and the ready-to-run `append --kind change` invocation
          for that commit, and do not report the step as cleanly done while the row is
          missing.

          **Re-stamp `head_at_completion` (mandatory for a head-dependent step)**: the instrumentation commit advances the feature-branch HEAD past the SHA the step recorded on its terminal `mark-step-done` call (the step captured `git rev-parse HEAD` BEFORE its edits were committed, because the dispatcher — not the step — owns the commit). For a `mutates_source: true` step that is ALSO head-dependent (resolve the step's own `head_dependent` fact — see § "Special case — HEAD-dependent steps"; do not consult an inline list), leaving the stale pre-commit SHA on the record makes the item-1 re-entry check observe `head_at_completion != live HEAD` and RE-FIRE the step on every resume — defeating the SKIP optimization. After the commit succeeds, resolve the new HEAD (`{new_commit_sha}`) and re-stamp the step's record so a converged-tree re-entry SKIPs correctly:

          ```bash
          git -C {worktree_path} rev-parse HEAD
          ```

          ```bash
          python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
            --plan-id {plan_id} --phase 6-finalize --step {step_id} --outcome done \
            --head-at-completion {new_commit_sha} \
            --display-detail "{the step's own display_detail, preserved}" \
            --no-completion-log
          ```

          `--no-completion-log` is REQUIRED on this re-stamp: the step's leaf already
          recorded its terminal `done` (with the pre-commit SHA), and that recording
          emitted the step's `[STEP] … Completed step:` line — the fused emission
          `mark-step-done` now owns (see item 7). This call only REVISES
          `head_at_completion`, so re-emitting the line would double-count the step as
          completed; the flag suppresses the second emit while still persisting the
          corrected SHA. It is the ONE re-stamp path in this document, and the only
          finalize `mark-step-done` call that carries the flag.

          This re-stamp is a no-op for a `mutates_source: true` step that is NOT head-dependent — skip it whenever the step's own `head_dependent` fact is absent or false. Resolve that fact per step rather than inferring it from any example: `mutates_source` and `head_dependent` are independent facts, and the pairing that makes the re-stamp load-bearing is a step declaring BOTH.

          The re-stamp can be REFUSED. The build-verdict tie reads the change-ledger
          before it moves the anchor, and every refusal writes NOTHING — the record keeps
          its pre-commit SHA. The anchor move itself is admitted only over a green own
          build history; which gate evidence rows the tie reads, and the rule that
          decides them — its supersession rule and its row identity included — is
          stated once in [`../manage-status/SKILL.md`](../manage-status/SKILL.md) §
          "Build-verdict tie (build-gated phase-6 steps)". The re-anchor refusals are
          `build_verdict_restamp_not_success`, `build_verdict_restamp_unreadable` and
          `build_verdict_newest_row_unhashed`; the same read can refuse before any row is
          judged with `build_ledger_unreadable`, `build_verdict_absent`,
          `build_verdict_no_gate_arm`, `build_worktree_sha_unresolvable`,
          `build_verdict_no_whole_tree_gate_row`, `build_verdict_no_own_gate_row` and
          `build_gate_set_unreadable`; and the tree-scoped verdict adds
          `build_verdict_unreadable` and `build_verdict_not_success`. Do not swallow a
          refusal: re-run the step's build gate and record its row, then re-stamp, or hand
          the decision to the operator (record an escalated halt with
          `halt record --escalate-ask`, answer it with `halt answer --selected`, then pass
          `--build-verdict-override` with the stated reason). The tie and its codes are
          owned by [`../manage-status/SKILL.md`](../manage-status/SKILL.md) § "Build-verdict
          tie (build-gated phase-6 steps)".

      (c) IF the porcelain output is empty, the mutating step produced no net change — record nothing and proceed to item 6. The step's pre-commit `head_at_completion` already equals the live HEAD (no commit was made), so no re-stamp is needed.

      (d) **Freshness reconciliation record** (emit ONLY after a non-empty commit was made at (b); skip on the (c) empty-porcelain path): the instrumentation commit is a finalize-internal `mutates_source` commit that advances the working-tree `worktree_sha` past the last `kind=build` ledger entry, which will make the downstream `push` step's freshness precondition report `stale` even though the source a `verify` already observed is unchanged (see `standards/push.md` § "Finalize-internal re-stale reconciliation"). Emit a legible reconciliation record so `push` reconciles the gate for a documented reason instead of a silent `--force`. Resolve the prior successful-build `worktree_sha` from the ledger:

          ```bash
          python3 .plan/execute-script.py plan-marshall:manage-change-ledger:manage-change-ledger query \
            --kind build
          ```

          Filter the returned entries to those whose `status` field is `success` (NOT `--exit-code 0` — the build wrapper exits 0 even on a `killed` / `timeout` / `error` outcome, so an exit-code filter can select a non-successful build and record an invalid `prior_build_worktree_sha` the push flow would then trust). Take the most-recent `status: success` entry's `worktree_sha` as `{prior_build_worktree_sha}`. When NO `status: success` entry exists, **fail closed**: skip emitting the reconciliation record entirely so the downstream push freshness gate stays `stale` rather than reconciling against an unverified build. `{new_commit_sha}` is the HEAD resolved at (b). Record the reconciliation decision naming the finalize-internal commit, the producing step, and the prior build sha:

          ```bash
          python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
            decision --plan-id {plan_id} --level INFO \
            --message "(plan-marshall:phase-6-finalize:freshness-reconcile) commit_sha={new_commit_sha} step_id={step_id} prior_build_worktree_sha={prior_build_worktree_sha} — finalize-internal mutates_source commit advanced worktree_sha past the last successful build; the downstream push freshness gate is reconciled for this documented reason, not force-overridden."
          ```

          The `push` step's freshness precondition reads this record — matching `commit_sha` against the live HEAD — to distinguish the known-safe finalize-internal re-stale from genuine un-built source drift, which stays fail-closed. Genuine drift never produces this record (no finalize-internal commit authored it), so the fail-closed path is preserved.

      **Post-PR re-push**: when a `mutates_source: true` step that runs AFTER `push` and BEFORE the merge gate commits via this instrumentation, the dispatcher re-invokes the `push` step so the PR HEAD advances (and, for review-bearing steps, re-review fires) inside the normal settle band instead of at the merge gate. The two wait-region producers (`plan-marshall:automatic-review`, `sonar-roundtrip`) are FIND-only and leave no edit for this instrumentation to commit: a fix the unified triage decides is committed by phase-5-execute when it is a fix task, and by the item 7c hook when it is an inline edit, and that hook re-invokes `push` the same way. A step ordered between `push` and `create-pr` is covered the same way: its re-push lands before the PR exists, and `create-pr` opens the PR on the advanced HEAD. The `push` step is a pure barrier (it carries no commit logic and is not head-dependent); the dispatcher re-invokes it explicitly here rather than relying on a HEAD-comparison re-fire. This explicit re-invocation is the **fast path**; the item-1 `branch-sync-state` parity check is the **structural backstop** — even if this re-invocation is missed (crash, session loss), the next re-entry observes `state: ahead` and re-fires the push rather than trusting the stale `done` record. Read-only (`mutates_source: false`) steps never reach item 5f's instrumentation and never trigger a re-push.

      ⚠ **The re-invoked push refuses when the commit it just made invalidated the pre-push gate.** `pre-push-quality-gate` sorts LAST in the settle band, so a `mutates_source` step that commits after it advances HEAD past the gate's `head_at_completion`; the gated `push` verb then answers `head_not_validated_by_gate`. That refusal is the barrier working, not a broken fast path: treat it exactly as the rebase path does — record the `push` step's loop-back to `6-finalize`, let the re-entry table re-fire `pre-push-quality-gate` on the newer tree, and push on the next pass. Never retry the push and never fall back to a bare `git push`.

  6. Capture archive result (only when step_id == "archive-plan"):
     Record the returned `archive_path` into model context alongside the pre-archive snapshot — it is consumed by Step 4 (Render Final Output Template).

  7. Step completion is recorded by the handshake — no separate log step:
     There is no hand-written `[STEP] … Completed step:` emit in this loop. **The completion line is
     FUSED to the handshake: `manage-status mark-step-done` emits it as a side effect of every
     terminal write for a `6-finalize` step** (`_cmd_mark_step.py::_emit_completion_marker`), so
     recording a step's terminal outcome and emitting its completion line are ONE action. The line
     it emits is `[STEP] (plan-marshall:phase-6-finalize) Completed step: {step}
     (outcome={done|skipped|loop_back|failed})` — it carries the outcome because the write already
     holds it, so the log says not just that a step finished but how. That shape is owned by the
     shared `_step_completion_marker` module the producer formats from and the `plan-retrospective`
     dispatch audit reads with; the elided `[STEP] … Completed step:` form used elsewhere in this
     document is a reference to the same line by its stable prefix, not a second statement of its
     shape. The
     step-completion invariant (the handshake) and the operational-log line cannot diverge: a single
     write produces both, so a step cannot satisfy the invariant while leaving no trace in the
     operational log.

     **Because the emission rides the write, the pairing holds on EVERY path a step's outcome is
     recorded on — structurally, not by convention.** The item-4b.b / item-4c.b Signal-Gate skips
     (`outcome=skipped`), the item-5 dispatch-timeout path (`outcome=failed`), the item-5d.c
     post-dispatch-guard halt (`outcome=failed`), the item-7c record of a failed triage commit,
     push or pending-task read (`outcome=failed`), and a dispatched leaf's own terminal
     `mark-step-done` each emit the completion line from the write itself, with no adjacent emit
     step to forget. Two paths deliberately produce NO line, and both are correct by construction:
     the item-1 re-entry SKIP records nothing (the step is already terminal on
     `status.metadata.phase_steps`, its completion line emitted when that record was written), and
     the item-7a `defer` branch records nothing (the step did not settle, so it owes no
     completion). The ONLY call carrying `--no-completion-log` is the item-5f `head_at_completion`
     re-stamp, which revises an already-emitted `done` and must not emit twice.

  7a. Escalate-ask continuation hook (consult the dispatched step's return status):

      **Completion emission on this hook is fully structural — no exemption needed.**
      A `plan-marshall:automatic-review` step that returns `status: escalate_ask` recorded NO
      terminal outcome in its leaf (the item-5d `escalate_ask` carve-out), so nothing has emitted
      a completion line for this iteration yet. Whichever RECORDING branch fires below —
      the temporal reasons' "Merge anyway", or the structural reason's "Accept the coverage
      gap" — its `mark-step-done --outcome done` is therefore the step's FIRST and ONLY
      terminal recording, and the fused emission (item 7) writes its `[STEP] … Completed
      step:` line exactly once — do NOT pass `--no-completion-log` there. The NON-recording
      branches record nothing at all by design, so they emit nothing — correct, because a
      step that deferred, split, or was re-dispatched did not settle and owes no completion.
      The two classes are exhaustive over every branch below: each one either stamps a
      terminal `done` or deliberately leaves the record absent for re-entry.

      When the dispatched `plan-marshall:automatic-review` step returns `status: escalate_ask`, the leaf has returned an escalation envelope rather than firing an `ask_question` itself (a dispatched leaf cannot own the prompt — see the leaf/dispatch-topology contract in `ref-workflow-architecture/standards/agents.md`). The dispatcher owns the consumption. Six escalation reasons are handled in this hook, discriminated by the `reason` field. **Four of them are handled identically at the AskUserQuestion layer; `refusal_structural` is not, and must not be** — see its carve-out below — **and `rate_window_await` never reaches that layer at all: it asks the operator nothing**, and the hook answers it by waiting and re-dispatching:

      - **`reason: re_review_timeout`** — the "On re-review timeout (trigger B)" sub-block fired at trigger B (see `../automatic-review/SKILL.md` § "On re-review timeout (trigger B)"). ⛔ **This reason covers TWO distinct entry paths, and the envelope's `outcome` field — never `reason` — is what says which one fired.** `outcome: timed_out` is a genuine budget expiry: `timeout_seconds` elapsed with no fresh bot review. It does NOT say that nothing declined: trigger B asks every listed bot before it escalates, so a pass on which one bot timed out and another declined reports `outcome: timed_out` with a non-empty `declined_bots` — read that field on this path too. `outcome: declined` is an incremental-review DECLINE: the bot answered the trigger with a comment that does not reference the awaited HEAD — naming no reviewed commit at all, or naming a different one (`matched: true` / `head_sha_verified: false`) — so no budget expired and `declined_bots` names the bot(s) that declined. The envelope's `timed_out` field states the observed fact rather than a constant, so it is `false` on the decline path. **Read `outcome` on every branch below and render a decline AS a decline** — reporting one as a timeout asserts a budget expiry that never happened, which is the false signal this discriminator exists to prevent. The `re_review_on_timeout` policy knob selects `action: defer` vs `action: ask` (or `proceed`, which never returns `escalate_ask`) identically on both paths, so the discrimination is about what is REPORTED, not about which branch runs.
      - **`reason: rate_window_await`** — ⛔ **the one NON-ASKING reason: no `ask_question` fires for it.** The step claimed a review bot's rate window and returned instead of waiting for it, because a dispatched step cannot hold a wait that runs to an hour. The envelope carries `bot_kind`, `pr_number`, the claim's `expires_at`, `seconds_remaining`, `timeout_seconds` and the `rate_window_arming[]` row, and no `action` and no `prompt_options[]`. This hook holds the wait and then dispatches the step again — see the `rate_window_await` branch below.
      - **`reason: rate_window_timeout`** — the claimed window does not fit `review_rate_window_timeout_seconds`: either the claim's `seconds_remaining` already exceeds that budget before any wait, or the wait spent the budget while the window was still open. This reason is not returned by the step: it arises HERE, on those two paths (item 4 of the `rate_window_await` branch below), and is then handled exactly as the other temporal reasons are.
      - **`reason: rate_window_not_awaitable`** — the refusing bot's `rate_limit_class` is `hard_quota` or `unknown`, so neither awaiting nor generating an event is productive; or the refusal is ACCOUNT-scoped, so the only event-bearing recovery (close-and-reopen) cannot reset the limit. The envelope does not publish the selector's inner sub-reason, so tell the two apart from what it DOES publish: a not-awaitable escalation whose `refusal_class` is `awaitable_window` is the account-scoped case (that class's window reopens, so the wait is productive and the leaf released its elapsed claim first); `hard_quota` / `unknown` is the class case.
      - **`reason: rate_window_exhausted`** — the recovery recursion cap for that bot and this plan is spent; the leaf escalated rather than re-triggering a bot it has already re-triggered `attempt_cap` times.
      - **`reason: refusal_structural`** — ⛔ **the one asking reason whose option set is DISJOINT from that of the four temporal ones.** The refusing bot's refusal cause is a diff-SIZE ceiling, so it classified `refused_structural` and the limit is on the diff rather than on a window. Its `prompt_options[]` are *split the diff / accept the gap under a recorded merge authorization*, it carries `cap` and `measured_diff_size` instead of `timeout_seconds`, and **it must NEVER be offered a wait** — waiting is an action the operator can take that is guaranteed not to work, because the diff is the same size an hour later. See `../automatic-review/SKILL.md` § "Rate-limit refusal recovery" Branch 0.

      The three asking rate-window reasons (`rate_window_timeout`, `rate_window_not_awaitable`, `rate_window_exhausted`) and `refusal_structural` (see `../automatic-review/SKILL.md` § "Rate-limit refusal recovery") always carry `action: ask` and consult NO policy knob — they always fire the AskUserQuestion. `rate_window_await` consults no policy knob either, and fires none.

      **Every `escalate_ask` return is a recorded halt.** Before firing the prompt this hook records the halt (`halt record --outcome halted --escalate-ask --reason "escalate_ask{reason: {reason}}"`, with one `--option "{label}"` per label in the envelope's `prompt_options[]`), and after the operator selects an option it records that answer (`halt answer --selected "{option label}"`). `rate_window_await` asks nothing, so its halt is recorded WITHOUT `--escalate-ask` (and therefore with no options); the `defer` branch asks nothing either, so it records a non-escalating halt and owes no answer. Both calls are stated once, with their full verb spellings, in § "Halt continuation roster" — and because `mark-step-done` refuses a `done`/`skipped` resolution over an unanswered escalation, a missed `halt answer` blocks the completion instead of being silently skipped. **If the `halt record` call is refused with `error: escalation_open`**, the step already carries an unanswered escalation: do NOT fire this reason's prompt over it, and do not pass `--replace-escalation` yourself — surface the refusal and stop, because the pending decision is the operator's and re-recording the halt would erase it.

      The full field set of the `escalate_ask` return TOON (all six `reason` variants) is defined in [`../automatic-review/SKILL.md`](../automatic-review/SKILL.md) § "`escalate_ask` return (timeout escalations)" — read it there; do NOT restate the field set here.

      **`reason: rate_window_await` — hold the wait here, ask nothing, then dispatch the step again.** Evaluate this branch FIRST: it is the only reason that produces no prompt and reads no policy, and a hook that fell through to the `action` branches below would find no `action` on the envelope to branch on.

      *Termination cause.* Item 5c stamps this return **`blocked_session_restart`** — the existing cause for a dispatch that ended before its step settled and that a fresh dispatch recovers. It is NOT `blocked_user_review`: no review gate is raised and nobody is asked, and stamping that cause would report an operator prompt that never happened. It is not `step_complete` or `returned_with_findings` either, because the step recorded no outcome at all, and it is not `error`, because nothing failed.

      *The wait.* The claim's own expiry is the observable; the stated ETA is not waited out blind. The hook waits until the claim's `expires_at` plus the wake margin `rate-window wait` applies by default has passed, and then dispatches the step again. The margin keeps the re-dispatch from racing the claim's own expiry; the call publishes it as `grace_seconds`. The window is bounded by the envelope's `timeout_seconds` — `review_rate_window_timeout_seconds` — and the margin is accounted OUTSIDE that budget: it is waited past the window, not inside it. A window that expires within the budget is therefore never reported as a timeout — including a claim made on the default window, whose length equals the default budget — and `rate_window_timeout` (item 4) arises only for a window longer than the budget: one the pre-wait comparison below already shows to be longer, or one still open when the budget is spent.

      **Before the first wait call, compare the window with the budget.** When the envelope's `seconds_remaining` exceeds its `timeout_seconds`, the claimed window is longer than the budget, and waiting the budget out could only end in `rate_window_timeout` an hour later. Do not wait: go straight to item 4, on its over-budget entry path. Otherwise continue with item 1.

      The wait is driven across tool calls — there is no shell loop and no pause of its own anywhere in it, because `merge_lock rate-window wait` holds each bounded wait itself. The verb clamps every call below the host's per-call ceiling whatever `--wait-seconds` asks for, so the budget is spent one bounded call at a time:

      1. Show the waiting state before the first wait call. Name the bot and the expiry time in the work log, and put the plan's terminal title into the existing `lock-waiting` state through the title-token surface — the `manage-status title-token` verbs and the `platform-runtime` repaint seam, which already render that state as the waiting glyph. No new title state is introduced for this wait, and the `cli` owner keeps the token apart from a merge-lock or build token another surface holds:

            python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
              work --plan-id {plan_id} --level INFO \
              --message "[STATUS] (plan-marshall:phase-6-finalize) Waiting for the {bot_kind} review rate window on pr {pr_number} — window expires at {expires_at} ({seconds_remaining}s from the claim); the wait is bounded by {timeout_seconds}s. No operator action is needed; plan-marshall:automatic-review is dispatched again when the window has elapsed"

            python3 .plan/execute-script.py plan-marshall:manage-status:manage-status title-token set \
              --plan-id {plan_id} --state lock-waiting --owner cli

            python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime session push-title-token \
              --plan-id {plan_id}

      2. **Wait for the window.** Start with `{remaining_budget}` = the envelope's `timeout_seconds`, rounded up to a whole number of seconds, and issue ONE bounded wait for the claim's `expires_at` (see `manage-locks` Canonical invocations → `merge_lock — rate-window wait`). Issue the Bash call with the host's maximum per-call timeout, so the script's own clamped bound is always the one that ends it:

            python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock rate-window wait \
              --plan-id {plan_id} --bot-kind {bot_kind} --pr-number {pr_number} \
              --wait-seconds {remaining_budget}

         Read `status` first, then `timed_out`:

         | `rate-window wait` return | Action |
         |---------------------------|--------|
         | `status: error` | The call failed; it carries no `timed_out` to read. Go to item 5. |
         | `timed_out: false` | The window has expired — or no window is recorded any more (`wake_at` is null: the claim was released). Go to item 3. |
         | `timed_out: true`, `{remaining_budget}` still positive after subtracting `waited_seconds` | The call's own per-call bound lapsed first. Re-issue the SAME call with the reduced `{remaining_budget}`. |
         | `timed_out: true`, `{remaining_budget}` zero or below after subtracting `waited_seconds`, `expired: true` | The window expired within the budget; only the wake margin is left. The margin is outside the budget, so this is not a timeout: issue the SAME call once more with `--wait-seconds {grace_seconds}`, the margin the return published, and route its return through this table. |
         | `timed_out: true`, `{remaining_budget}` zero or below after subtracting `waited_seconds`, `expired: false` | The budget is spent with the window still open. Go to item 4. |

         The re-issue ends. `{remaining_budget}` is a whole number and a timed-out call reports a `waited_seconds` no smaller than the bound it ran under, so every re-issue lowers the budget by at least 1 and the last one spends it. The one call issued for the margin is bounded by the margin itself, and the window has already expired when it is issued, so it reaches the wake instant.

         A call whose bound and whose wake instant lapse together reports `timed_out: false`: the verb reads the expiry before it reads its own bound, so a reached wake instant is never reported as a spent budget.

         The answer of the wait is a signal and nothing more: it writes nothing and decides nothing. The re-dispatched step re-reads the claim itself and acts on that read, so a claim another plan makes in between is seen there.

      3. **Window expired.** Clear the waiting state, log, and dispatch `plan-marshall:automatic-review` again from scratch — re-enter the Step 3 dispatch with the SAME role/level resolution, exactly as the "wait again" branch below does. Leave the step record ABSENT across the re-dispatch: the leaf recorded nothing, this branch records nothing, and the terminal record is written by the pass that settles. Do NOT release the claim — the re-dispatched step recognises its own elapsed claim by reading it, and releases it itself once the review request is re-delivered:

            python3 .plan/execute-script.py plan-marshall:manage-status:manage-status title-token clear \
              --plan-id {plan_id} --owner cli

            python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime session push-title-token \
              --plan-id {plan_id}

            python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
              work --plan-id {plan_id} --level INFO \
              --message "[STATUS] (plan-marshall:phase-6-finalize) {bot_kind} review rate window on pr {pr_number} has elapsed after {total_waited_seconds}s — dispatching plan-marshall:automatic-review again"

      4. **Window longer than the budget.** The only place `rate_window_timeout` arises, reached on two entry paths: the **over-budget** path from the pre-wait comparison above, before any wait call, and the **budget-spent** path from the budget-spent row of item 2. Clear the waiting state as item 3 does (on the over-budget path none was set, and the owner-scoped clear changes nothing), release the claim, decision-log with the line for the entry path taken, and then proceed exactly as the `rate_window_timeout` reason does — the temporal `ask` branch below, with its three options. The envelope that branch consumes is the `rate_window_await` envelope this hook was handling, re-labelled: `reason: rate_window_timeout`, `action: ask`, `timed_out: true`, the same `bot_kind` / `refusal_class` / `pr_number` / `timeout_seconds` / `rate_window_arming[]`, and the rate-window `prompt_options[]` defined in [`../automatic-review/SKILL.md`](../automatic-review/SKILL.md) § "`escalate_ask` return (timeout escalations)":

            python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock rate-window release \
              --plan-id {plan_id} --bot-kind {bot_kind}

         On the over-budget path — the window is longer than the budget, so nothing was waited:

            python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
              decision --plan-id {plan_id} --level INFO \
              --message "(plan-marshall:phase-6-finalize) rate-window wait for {bot_kind} on pr {pr_number}: the claimed window ({seconds_remaining}s remaining) is longer than review_rate_window_timeout_seconds={timeout_seconds} — not waited; released the claim; handling as rate_window_timeout"

         On the budget-spent path:

            python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
              decision --plan-id {plan_id} --level INFO \
              --message "(plan-marshall:phase-6-finalize) rate-window wait for {bot_kind} on pr {pr_number}: review_rate_window_timeout_seconds={timeout_seconds} spent with the window still open — released the claim; handling as rate_window_timeout"

         The release matters for the operator's "Wait another" choice: the fresh dispatch finds no claim of its own, claims again — spending one recovery attempt — and returns a new `rate_window_await`.

      5. **Wait call failed.** Reached only from the `status: error` row of item 2. A failed call is not a timeout: no budget was spent, so no `rate_window_timeout` is raised and nothing is asked. Clear the waiting state as item 3 does, log the returned `error_code` and `error` at ERROR, tell the operator, and STOP — halt the FOR loop and return control. Record nothing for `plan-marshall:automatic-review` and do NOT release the claim:

            python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
              work --plan-id {plan_id} --level ERROR \
              --message "[ERROR] (plan-marshall:phase-6-finalize) The wait for the {bot_kind} review rate window on pr {pr_number} failed ({error_code}): {error} — no budget was spent and the claim is left in place; plan-marshall:automatic-review is dispatched again on the next finalize entry"

            Display: "The wait for the {bot_kind} review window could not be carried out: {error}. Nothing timed out and nothing was merged. Run '/plan-marshall-plan-marshall action=finalize plan={plan_id}' to resume."

         The next finalize entry finds no record for the step, so the item-1 re-entry check dispatches it. That pass reads the claim itself (`../automatic-review/SKILL.md` § "Rate-limit refusal recovery" Branch 2): a claim still running hands the wait back to this branch without a second claim, so no recovery attempt is spent, and an elapsed claim continues to the review request. The claim is not leaked. It expires on its own at `expires_at`, and the step releases it on the pass that delivers the review request or on the first pass that sees no refusal from the bot.

      For `reason: re_review_timeout`, read the timeout policy from the `plan-marshall:automatic-review` step-params snapshot (the other five variants skip this read — they have no policy knob):

         python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
           step-params get --plan-id {plan_id} --phase 6-finalize --step-id plan-marshall:automatic-review

      Read `re_review_on_timeout` off the returned `params` object, then branch on the returned envelope's `action`/`reason`.

      **Resolve `{outcome_detail}` ONCE here.** Every branch below that names this escalation in a decision-log line or an operator prompt renders `{outcome_detail}` rather than the bare `{reason}`, because `reason` alone cannot tell a decline from a timeout:

      | Envelope | `{outcome_detail}` renders as |
      |----------|-------------------------------|
      | `reason: re_review_timeout`, `outcome: timed_out`, `declined_bots` empty | `re-review timed out after {timeout_seconds}s with no fresh review` |
      | `reason: re_review_timeout`, `outcome: timed_out`, `declined_bots` non-empty | `re-review timed out after {timeout_seconds}s with no fresh review; {declined_bots} additionally DECLINED — answered without referencing this HEAD` |
      | `reason: re_review_timeout`, `outcome: declined` | `re-review DECLINED by {declined_bots} — the bot answered without referencing this HEAD; no budget expired` |
      | `reason: re_review_timeout`, `outcome` absent or any other value | `re-review outcome UNKNOWN (envelope carried no readable outcome)` |
      | any of the other four asking reasons | the bare `{reason}` — each has a single entry path, so there is nothing to discriminate |

      ⛔ **An absent or unrecognised `outcome` is UNKNOWN, never a timeout.** Defaulting it to `timed_out` re-creates exactly the false budget-expiry claim the discriminator was added to stop, this time silently. Render it as unknown and let the operator see that the envelope did not say.

      - **`action: defer`** (policy `defer`): skip the merge for this run — do NOT advance to `branch-cleanup`'s merge. Decision-log the deferral, leave the `plan-marshall:automatic-review` step record ABSENT (do NOT call `mark-step-done` — the absent record is what makes the resumable re-entry check re-issue the step on the next finalize entry), and HALT the FOR loop returning control for re-entry. This is the deliberate inverse of the "Merge anyway" branch below: merge-anyway records a terminal `done` because the operator resolved the step, whereas defer intentionally records nothing so the step re-runs:

           python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
             decision --plan-id {plan_id} --level INFO \
             --message "(plan-marshall:phase-6-finalize) plan-marshall:automatic-review returned escalate_ask{action: defer} — {outcome_detail}; skipping merge for unreviewed head_sha={head_sha}; re-enter finalize later"

      - **policy `proceed`** (the leaf already fell through to "Wait for review-bot comments" and the run terminated normally): the leaf does NOT return `escalate_ask` for `proceed` — no orchestrator branch is needed. This is the documented explicit non-escalating case; the unreviewed-HEAD WARNING was logged by the leaf.

      - **policy `ask`**: fire an `ask_question` using the options encoded in the returned `prompt_options[]`. ⛔ **Render `prompt_options[]` as returned — never a hard-coded option list.** The envelope is the authority on what the operator may choose, precisely because the option sets differ by reason; a hook that renders its own fixed three would offer the wrong ones the moment a reason's remedies diverge, which is exactly what `refusal_structural` does. Classify the halt under the existing `blocked_user_review` termination cause (item 5c) when it fires AskUserQuestion.

        ⛔ **Order the envelope's `recommended` option FIRST and mark it.** `prompt_options[]` carries a `recommended` field; when it names one, that option leads the list and its label ends in ` (recommended)` — obligation 3 of [`pm-plugin-development:plugin-architecture` askuserquestion-patterns.md](../../../pm-plugin-development/skills/plugin-architecture/references/askuserquestion-patterns.md). Rendering the options in envelope order with the recommendation unmarked makes the operator re-derive a judgement the producing step already made, at the one point in the run where they have least context. When `recommended` is absent the producing step is declaring it has no view — leave every option unmarked and say so in the question rather than inventing a default; a marked recommendation that no one actually made is worse than none. Marking never removes an option: the operator still chooses.

        ⛔ **Every rendered option states what happens when it is chosen, in the operator's own terms** — obligations 1 and 2 of that same document. The envelope supplies the option text; when a returned description names only the mechanism (a step id, a config key, a wait budget) rather than the consequence, render the consequence alongside it. The operator is deciding whether their change ships unreviewed, not administering the review machinery.

        **The four TEMPORAL reasons** (`re_review_timeout`, `rate_window_timeout`, `rate_window_not_awaitable`, `rate_window_exhausted`) share one option set and one terminal-record contract, differing only in how the "merge anyway" branch resolves the SHA it stamps (the three rate-window envelopes carry no `head_sha`; see the sub-branch note below).

        ⛔ **Alongside the question, name `{outcome_detail}`** — resolved from the table above — exactly as the `refusal_structural` branch below names the two figures its envelope carries. This is the prompt the UNKNOWN row exists for: an operator choosing between *wait / merge anyway / defer* is choosing on the strength of what the envelope reported, and the three rows read differently — a timeout says a budget expired, a decline says the bot answered without reviewing, and UNKNOWN says the envelope did not state which. Rendering the bare `{reason}` here collapses all three into "re-review timeout" and hands the operator a claim the envelope never made. Branch on the operator's selection:
        - **"Wait another {timeout_seconds}s"** → re-dispatch `plan-marshall:automatic-review` from scratch with a fresh budget (re-enter the Step 3 dispatch with the SAME role/level resolution — NOT a SendMessage resume; the harness cannot resume a spawned agent, see the harness-no-resume contract). For `reason: re_review_timeout` the fresh dispatch re-runs the re-review await against a new budget; for the three rate-window reasons it re-runs the refusal-recovery sequence against a fresh `review_rate_window_timeout_seconds` budget. ⚠ On `outcome: declined` this option is still OFFERED — the envelope returns the same three — but it is the WEAKEST of them, and the prompt must say so alongside `{outcome_detail}`: no budget expired, so there is nothing a longer one buys, and a bot that declined this HEAD answers a re-trigger with another decline rather than a review. On `outcome: timed_out` with a non-empty `declined_bots` the wait is worth less than it looks, and the prompt must say that too: a longer budget can still land the review of the bot that timed out, but each bot in `{declined_bots}` answers the re-trigger with another decline, so this HEAD stays unreviewed by it however long the wait. ⚠ On `rate_window_not_awaitable` and on `rate_window_exhausted` this option is likewise still OFFERED — the envelope returns the same three — and it changes the outcome only when the bot has stopped refusing by the time the fresh dispatch reads the PR; the prompt must say so alongside `{outcome_detail}`. A `rate_window_not_awaitable` bot whose `refusal_class` is `hard_quota` or `unknown` has a limit that does not reopen on a timescale a wait covers, so the fresh dispatch meets the same class and escalates again without claiming or waiting for anything. ⚠ **The account-scoped case is the exception, and the prompt must say so:** it is the SAME escalation reason with `refusal_class: awaitable_window` (the envelope publishes no inner sub-reason), and what cannot move it is a PR-level move, not a wait — its rolling window does reopen, so waiting is a productive option there and close-and-reopen is the one the selector refuses to choose. `rate_window_exhausted` is NOT reset by the re-dispatch — the recursion cap is stored per (bot, plan) and survives, so the fresh dispatch will re-escalate rather than silently re-triggering the bot a third time. For `rate_window_not_awaitable` and `rate_window_exhausted` the wait is the weakest of the three options, and the choice that decides the run is between merging unreviewed and deferring. ⛔ **This branch does not exist for `refusal_structural`**, whose envelope deliberately carries no `timeout_seconds` — rendering it there would interpolate an unresolved placeholder into a non-option.
        - **"Merge anyway — proceed unreviewed"** → decision-log a WARNING, then record the terminal step outcome on the `plan-marshall:automatic-review` REQUIRED step BEFORE advancing, then continue the FOR loop (advance to `branch-cleanup`). The terminal record is mandatory: `plan-marshall:automatic-review` is head-dependent (its doc declares `head_dependent: true`) and a REQUIRED step in the `phase_steps_complete` handshake — without an `--outcome done` record on this branch the handshake deadlocks at the 6-finalize phase transition with a `step_record_missing` gap. `plan-marshall:automatic-review` requires a `--head-at-completion {sha}` on its terminal `done` record; resolve `{sha}` by reason:
           - `reason: re_review_timeout` → use the `{head_sha}` from the escalation envelope (the unreviewed commit the operator's decision applies to).
           - `reason: rate_window_timeout` / `rate_window_not_awaitable` / `rate_window_exhausted` → the envelope carries no `head_sha`; resolve the live worktree HEAD via `git -C {worktree_path} rev-parse HEAD` and stamp that.

             python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
               decision --plan-id {plan_id} --level WARNING \
               --message "(plan-marshall:phase-6-finalize) plan-marshall:automatic-review {reason} ({outcome_detail}): user chose merge-anyway — advancing UNREVIEWED head_sha={head_sha}"

             python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
               --plan-id {plan_id} --phase 6-finalize --step plan-marshall:automatic-review --outcome done \
               --display-detail "proceeded unreviewed (head {head_sha})" \
               --head-at-completion {head_sha}

        - **"Defer merge"** → same as `action: defer` above (skip the merge, leave the step record absent so the resumable re-entry check re-issues `plan-marshall:automatic-review` on the next finalize entry, and HALT).

        ⛔ **`reason: refusal_structural` — its OWN branch table. Do not route it through the four above.** Its `prompt_options[]` are *"Split the PR into diffs under the cap"* / *"Accept the coverage gap (record reason)"*, and **neither maps to any branch above**. Two options, not three: a required reviewer is never demoted, so no disable-this-reviewer arm exists. Render the returned options and, alongside the question, name the two figures the envelope carries — `cap` (the ceiling the bot's own notice stated) and `measured_diff_size` (how big the refused diff was), each the literal `unknown` when unavailable — so an operator choosing to accept the gap accepts a quantified one. Read them as a corroboration rather than a ratio: the two may name different dimensions (a file count against a changed-line measure), so compare them as an order of magnitude at best. Branch on the operator's selection:
          - **"Split the PR into diffs under the cap"** → decision-log at WARNING and take the SAME path as `action: defer` (skip the merge, leave the `plan-marshall:automatic-review` step record ABSENT so the resumable re-entry check re-issues it, and HALT). Splitting is a plan-shape change the operator performs outside this run; the absent record is what lets the smaller PR be reviewed on re-entry. This workflow never performs the split itself.
          - **"Accept the coverage gap (record reason)"** → decision-log a WARNING naming the bot, the `cap`, and the `measured_diff_size`; resolve the live worktree HEAD (the envelope carries no `head_sha`); stamp the terminal `--outcome done --head-at-completion {sha}` record; and continue the FOR loop.

            ⛔ **Mint the authorization HERE — the step record alone does not carry the ruling.** The pre-merge barrier re-derives participation from the provider and re-checks authorization at its own resolved HEAD, so a `done` record buys no merge; and under the DEFAULT `pre_merge_comment_barrier: fail_into_loopback` the barrier never re-PROMPTS — it records a loop-back and logs the remedies, so nothing asks the operator to accept the gap a second time. Without a grant at this site the operator selects "Accept the coverage gap", gets no merge, no second prompt, and no record of what they accepted: an option whose label promises an outcome it does not deliver. Grant it at the same `{sha}` stamped above (see `manage-status` Canonical invocations → `merge-authorization — grant`), carrying both figures so the record says WHICH gap was accepted rather than merely that one was:

            ```bash
            python3 .plan/execute-script.py plan-marshall:manage-status:manage-status merge-authorization grant \
              --plan-id {plan_id} --kind barrier-ask-override --head {sha} --gap-class review-barrier-gap \
              --granted-over "refused_structural={bot_kind}, cap={cap}, measured_diff_size={measured_diff_size}" \
              --reason "{reason}" \
              --operator-answer "Accept the coverage gap (record reason)" \
              --override-label "Accept the coverage gap (record reason)"
            ```

            ⚠ The grant is HEAD-bound. If anything rebases between this hook and the barrier, it lapses and the barrier re-reports the gap — correct behaviour (the operator authorized a tree they saw), not a defect to work around.
          - **No demotion arm.** The former disable-the-reviewer option — moving a REQUIRED bot to `optional_bots` — is withdrawn, here and in the producer that renders the option list: a required reviewer is mandatory and is never demoted (`../automatic-review/standards/coderabbit.md` § 'Operator review policy'). A `required_bots` that lists a bot means its silence blocks until it reviews or an operator records an authorization over the gap, and `step-params set` reclassification is not a remedy this workflow offers.

  ### Loop-back Target Contract

  Two invariants govern every loop-back outcome emitted by a phase-6-finalize step. Both are structural: a violation is a contract bug, not a degraded run.

  - **Target phase invariant**: every loop-back-emitting finalize step MUST persist a `loop_back_target` value on its `mark-step-done --outcome loop_back` call. The persisted target MUST be one of `5-execute` or `6-finalize` — no other phases (notably `2-refine`, `3-outline`, or `4-plan`) are legal targets. The two-value enumeration is structural: `5-execute` denotes a full-phase rollback for fix-task-required dispositions (FIX with `fix_tasks_created > 0`, `overflow_deferred > 0`); `6-finalize` denotes inline replay of the same finalize step for inline-fixable dispositions (SUPPRESS, narrow-rationale ACCEPT, single-annotation FIX). The continuation hook (§ 7b below) routes deterministically on the field value — when target is `5-execute`, the loop-back-emitting step also persists `current_phase: 5-execute` via `manage-status set-phase --phase 5-execute` BEFORE its terminal `mark-step-done` call; when target is `6-finalize`, the persisted `current_phase` stays at `6-finalize` (no `set-phase` call) and the continuation hook replays the loop-back-marked step via the resumable re-entry check. Authoritative call sites: `../automatic-review/SKILL.md` and `workflow/sonar-roundtrip.md` — each carries an inline "Loopback target invariant" marker above its `set-phase` block (or, when target is `6-finalize`, above the conditional that suppresses the `set-phase` call) as the structural guard against silent drift. The dispatcher-level enforcement of this invariant lives in `plan-marshall/workflow/execution.md` § "Loop-back continuation" → ELSE branch (the persisted-phase assertion that fires before any user-facing prompt).

  - **Granularity invariant**: loopback granularity is the **triage workflow's responsibility**, encoded in the `loop_back_target` field on the `mark-step-done --outcome loop_back` call. Two granularity tiers govern every loop-back iteration: `5-execute` denotes a **full-phase rollback** for fix-task-required dispositions (FIX with `fix_tasks_created > 0`, `overflow_deferred > 0`) — the continuation hook (§ 7b) re-enters `phase-5-execute` from the top of its `manage-tasks next` loop, the execute pipeline drives the freshly-allocated fix tasks to done, then transitions `5-execute → 6-finalize` via the standard `plan.phase-6-finalize.finalize_without_asking` gate. `6-finalize` denotes an **inline replay** of the same finalize step for inline-fixable dispositions (SUPPRESS, narrow-rationale ACCEPT, single-annotation FIX with no fix-task allocation) — the continuation hook stays in `6-finalize`, does NOT call `set-phase`, and re-fires the loop-back-marked step via the resumable re-entry check. **The dispatcher MUST honour the `loop_back_target` field; it MUST NOT decide granularity itself.** This replaces the prior "all loopbacks are full phase rollbacks" invariant: the answer to the canonical user question "are all loopback-triggered changes done as full phase changes, or are inline changes done as well?" is now **both, depending on the triage classification — fix-task-required dispositions roll back the phase; inline-fixable dispositions replay the same finalize step in place**.

  Cross-references: `../automatic-review/SKILL.md` § "Handle findings (loop-back)" and Branch D, `workflow/sonar-roundtrip.md` § "Handle findings (loop-back)" and Branch D — each carries the conditional `set-phase` / `mark-step-done --loop-back-target` shape described above. `plan-marshall/workflow/triage.md` § Step 7 owns the granularity classification rule (the table that maps disposition types to the two `loop_back_target` values). The dispatcher-level enforcement of the invariant lives in `plan-marshall/workflow/execution.md` § "Loop-back continuation" → ELSE branch (the persisted-phase assertion). The four-corner truth table for the `finalize_without_asking` × `loop_back_without_asking` flag combinations is documented in § 7b below.

  ### Yield-Name Contract

  Every phase-6-finalize yield carries its own name from the CLOSED set — the composed manifest's frozen `phase_6.steps` list — on its `mark-step-done --step` call, and the handler refuses any other name (`unknown_yield_name`, nothing written). A yield that names nothing real cannot route: the continuation hook (§ 7b) reads the recorded outcome back under the manifest step key, so a paraphrased or invented name would orphan the record and deadlock the re-entry check. See `manage-status` "CLOSED yield-name set" for the roster derivation and the warning branch.

  The same call carries the execute-time doc-obligation: a one-line progress narrative in `--display-detail` saying what the step did. Control intent already rides the closed `outcome` / `loop-back-target` fields; the narrative must be actual narrative — a bare control token restated as the detail is refused (`display_detail_is_control_token`, nothing written). The check fires at yield time, so an undocumented yield never enters the record. See `manage-status` "Progress separated from control".

  7b. Loop-back continuation hook (consult the just-recorded outcome):
      Read the step's recorded outcome from `status.metadata.phase_steps["6-finalize"][step_id]` (the dispatched agent's `mark-step-done` call wrote it). When `outcome == "loop_back"`, also read the persisted `loop_back_target` field from the same record — it is structurally guaranteed to be present on every `loop_back` outcome (the manage-status `--loop-back-target` validation contract enforces this; absence is a dispatcher contract bug, not a routing case to handle). The two legal values are `5-execute` (full-phase rollback) and `6-finalize` (inline replay). Read the persisted `loop_back_cause` field too: `fix` (the reading of an absent field, for a record written before the field existed) or `await`.

      **(i) Ceiling admission gate — the FIRST thing item 7b evaluates, on BOTH knob branches.**

      The ceiling is evaluated BEFORE the `loop_back_without_asking` knob is even read, so it bounds both knob branches on the same terms. Nested inside the `value == true` branch it would leave `loop_back_without_asking: false` with a declared ceiling that could never be reached: each halt-and-prompt returns control, the operator re-runs finalize, and a count that did not survive the halt would start again from zero. The knob decides HOW a loop-back continues; the ceiling decides WHETHER one is admitted at all, and the second question comes first.

      **The budget is per requesting source AND per cause.** Each source that requests a loop-back spends rounds from its own count in `status.metadata.loop_back_budgets`, so a source that exhausts its rounds cannot starve another of rounds it never used. Within one source the CAUSE selects the count: a `fix` round spends the source's fix-and-recheck budget, and an `await` round — one that only waits on an external quota — spends the source's separate WAIT budget, stored at the `{step_ref}#await` key. Waiting therefore cannot consume the rounds a source holds for reviewing the fixes its last round raised, and a wait budget exhausts on its own count rather than borrowing the fix budget's headroom. The source here is `{step_ref}` — the step whose `mark-step-done` recorded the `loop_back` outcome. The ceilings are `phase-6-finalize.max_iterations` (default 3, read in Step 2) for a `fix` round and `phase-6-finalize.max_wait_iterations` (default 10, read in Step 2) for an `await` round; each is the number of rounds EACH requesting step may spend on that cause, not a total shared across them.

      **Admission is ONE call.** It reads the source's persisted count for the cause, runs the comparison, and on an admission persists the increment in the same call — the count lives in status metadata, never in model context, and the decision cannot come apart from the write (see `manage-status` Canonical invocations → `loop-back — admit`):

         python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back admit \
           --plan-id {plan_id} --source {step_ref} --ceiling {max_iterations|max_wait_iterations} --cause {fix|await}

      Capture `admitted`, `source`, `cause`, `iteration` and `effective_ceiling` from the returned TOON. `iteration` is the round this call decided on (the source's spent count plus one), and `effective_ceiling` is the bound it was compared against. On any `status` other than `success`, log the returned `error` and `message` at ERROR and STOP — an unreadable budget is not an admission.

      **The loop-back is a named continuation, so it is checked as one — but the round is already spent.** On `admitted == true` the increment is persisted, so issue the `loop_back` check (§ "Halt continuation roster") knowing that a refusal (`halt_continuation_refused`, `escalation_unanswered`, `halt_unreadable`) STOPs here with the refusal surfaced AND costs the round it admitted: `loop_back admit` is the only writer, its contract is decision-and-write-in-one-call, and `halt_continuation check` never touches the budget. There is no free round. That is deliberate — a count that could be handed back after a write would be a count two places can disagree about — and it is why the refusal surfaces the budget the round came from: an operator who has to re-run finalize after repairing a suspension has spent one round of it, and the grant is the remedy.

         python3 .plan/execute-script.py plan-marshall:phase-6-finalize:halt_continuation check \
           --plan-id {plan_id} --phase 6-finalize --step {step_ref} --continuation loop_back

      **In-flight rule.** A status that still carries the retired scalar `loop_back_iteration` is not read: the scalar is attributed to no source, and every source starts at zero.

      **The comparison is an ADMISSION test over the round about to be spent, not a report on one already spent.** Branch on `admitted`:

         WHEN `admitted == false` (the source has spent every round it holds for this cause):

             ⛔ **The two causes have their OWN refusal prompts, and each names only its own budget.** A wait refusal is not a fix refusal: waiting out an external quota has cost no round of fixing, so an operator told "nothing checked your fixes" would be reading a cost this run did not pay. Render the one that matches the recorded cause, and keep the grant remedy's `--cause` identical to the cause the admit call named — a grant that names the other cause extends the other budget.

             WHEN `cause == fix`:

             python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
               work --plan-id {plan_id} --level WARNING \
               --message "[STATUS] (plan-marshall:phase-6-finalize) Loop-back ceiling breached — {step_ref} requested iteration {iteration} of its fix budget against a ceiling of {effective_ceiling}; refusing to admit it. The findings this round raised have no remaining iteration in which their fixes could be reviewed."

             Display: "Stopped one round short. {step_ref} is allowed {effective_ceiling} rounds of fix-and-recheck; all {effective_ceiling} are spent, and it asked for another, so the run halted instead of granting it. What that costs you: the problems found in this last round ARE recorded, but nothing checked the fixes for them — there was no round left to do it in. Nothing was merged.
               See exactly what is unreviewed with 'python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings qgate list --plan-id {plan_id} --phase 6-finalize --resolution pending',
               and the fix tasks still open for them with 'python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks list --plan-id {plan_id} --status pending'.
               To give {step_ref} another round, grant it one and say why — the reason is kept on the plan's record:
               'python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back grant --plan-id {plan_id} --source {step_ref} --cause fix --reason "{reason}"'.
               To stop here instead and ship with the problems you choose to accept, close {step_ref} on them — each one you accept is named, and your reason is kept on the plan's record. Take the full commit id from 'git -C {worktree_path} rev-parse HEAD', then:
               'python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back close --plan-id {plan_id} --step {step_ref} --head {full_sha} --rationale "{rationale}" --accept {hash_id}'
               (repeat --accept for each problem you accept; add --waive-refire {other_step} for a check you do not want run again at this commit).
               Either way, then re-run finalize."

             WHEN `cause == await`:

             python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
               work --plan-id {plan_id} --level WARNING \
               --message "[STATUS] (plan-marshall:phase-6-finalize) Wait-budget ceiling breached — {step_ref} requested iteration {iteration} of its wait budget against a ceiling of {effective_ceiling}; refusing to admit it. No fix round was spent on that wait, so the fix-and-recheck budget is untouched."

             Display: "Stopped waiting. {step_ref} is allowed {effective_ceiling} wait rounds on the review bot's quota; all {effective_ceiling} are spent, and it asked for another, so the run halted instead of waiting any longer. What that costs you: the reviewer this run is waiting for has not reviewed the current commit, and nothing has been merged. No fix round was spent on that wait — the fix-and-recheck budget is untouched — but the wait itself has reached its own ceiling.
               To give the WAIT budget another round, grant it one and say why — the reason is kept on the plan's record:
               'python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back grant --plan-id {plan_id} --source {step_ref} --cause await --reason "{reason}"'.
               To stop waiting and ship with what the review found so far, close {step_ref} on the open findings — each one you accept is named, and your reason is kept. Take the full commit id from 'git -C {worktree_path} rev-parse HEAD', then:
               'python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back close --plan-id {plan_id} --step {step_ref} --head {full_sha} --rationale "{rationale}"'. Add '--accept {hash_id}' once for each finding you accept, and OMIT it when the wait produced none — a quota wait can end with no finding to accept, and a placeholder id would be refused as `finding_not_pending`.
               Either way, then re-run finalize."

             STOP.

      These two verbs are the only sanctioned ways past this refusal (see `manage-status` Canonical invocations → `loop-back — grant` and `loop-back — close`), and they answer it in opposite directions. The grant adds a round to that one source and records who granted it and why; the re-run's `admit` call then admits against the raised `effective_ceiling`. The close ends the loop for that step: it records the step `done` as an operator override (`may_close=operator_override`), resolves the findings the operator named as `accepted`, and the re-run's re-entry check then finds the step `done` at the live HEAD and skips it. Neither is a `mark-step-done --force` written by hand, and no such mark is a sanctioned way past the ceiling: it would record neither who decided nor on what.

      **This refusal is a distinct terminal outcome**, not the ordinary halt-and-prompt of the `loop_back_without_asking: false` branch below. The two are reported separately on purpose: the knob halt means *"a loop-back is available and awaits your go-ahead"*, whereas this one means *"a loop-back was requested and REFUSED, and the work it would have reviewed is unreviewed"*. Collapsing them into one message would tell an operator the run merely paused where in fact the review chain ended one round short.

      Otherwise (`admitted == true`) the round IS admitted, and the `admit` call has ALREADY persisted the increment — there is no separate write, so a session lost mid-round cannot silently return the source a free one. Emit the canonical iteration log line:

         python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
           work --plan-id {plan_id} --level INFO \
           --message "[STATUS] (plan-marshall:phase-6-finalize) Loop-back iteration {iteration}/{effective_ceiling} for {step_ref}"

      `max_iterations` and `max_wait_iterations` keep their declared defaults (3 and 10) — this gate makes the existing values load-bearing per requesting source and cause and does not change them.

      **(i-b) Declared-footprint refresh — re-derive `references.affected_files` on the admitted loop-back.**

      A loop-back is the point at which the plan's scope moves after phase-3: the disposition that raised it opens fix tasks, revises the outline, or widens the surface, and every finalize-time consumer that reads `references.affected_files` on the re-entry would otherwise read the phase-3 snapshot. **A faithful read of a stale value cannot detect its own staleness** — re-reading the key returns exactly what was written, so no consumer downstream can tell a current declared footprint from a superseded one. Only a re-derivation can. Re-run the derivation here, once per admitted iteration:

         python3 .plan/execute-script.py plan-marshall:manage-references:manage-references sync-affected-files \
           --plan-id {plan_id}

      The `affected_files` write is a set union over the existing value, so the refresh only ever ADDS to that key: it is never narrowed, and a re-entry whose outline did not move changes nothing (`added_count: 0`). The claim is scoped to `affected_files` deliberately — the sibling `read_intent_files` key the verb also writes CAN have its stored half narrowed by the persisted mutation-wins subtraction (`stored_read_reclassified_count`), and no finalize-time consumer reads that key. See `manage-references` Canonical invocations → `sync-affected-files`.

      **Placement is load-bearing — it is BEFORE the (ii) knob check, deliberately.** Both continuations re-read the key: the `value == true` branch re-enters the FOR loop in this same dispatch, and the `value == false` branch halts for an operator re-run that re-enters finalize fresh. Refreshing after the knob would leave the halting (`value == false`) configuration re-entering against the stale snapshot — the configuration that loops most.

      Branch on the returned `status`. On `success`, bind `{added}` to the returned `added` list — the verb reports the newly-unioned paths themselves alongside `added_count`, so the promise below costs no extra call — and log the refresh only when it changed something (`added_count > 0`), naming those paths so the scope movement is auditable. A count alone is not auditable: it says the surface moved without saying where, which is the one thing an operator reading this line needs:

         python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
           work --plan-id {plan_id} --level INFO \
           --message "[STATUS] (plan-marshall:phase-6-finalize) Declared-footprint refresh on loop-back iteration {iteration} for {step_ref}: {added_count} path(s) added, total {total} — added: {added}"

      On any error status — the `sync-affected-files` error set, whose single source of truth is [`../manage-references/SKILL.md`](../manage-references/SKILL.md) § "Error Responses" (the rows tagged `sync-affected-files`); it is cross-referenced rather than restated so this call site cannot drift out of agreement with its sibling consumers — the refresh wrote nothing. This is **non-blocking** — the loop-back still proceeds, because the `affected_files` union never removes anything and a failed refresh leaves the key exactly as the last successful derivation left it. Log the failure at WARNING so the re-entry is not silently reading an unrefreshed value, then continue to (ii):

         python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
           work --plan-id {plan_id} --level WARNING \
           --message "[STATUS] (plan-marshall:phase-6-finalize) Declared-footprint refresh did not run ({error}) — references.affected_files is unchanged from the last successful derivation and may understate scope added this round"

      **(ii) Symmetric-knob check (AFTER the ceiling gate, BEFORE the granularity branch)** — the `loop_back_without_asking` knob applies uniformly to BOTH granularity tiers and gates whether the admitted loop-back executes inline or halts and prompts. The `loop_back_target` value selects the dispatch shape AFTER this gate passes.

      Consult the symmetric auto-continuation knob to decide whether to halt or re-enter inline:

         python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
           plan phase-6-finalize get --field loop_back_without_asking

      Read the returned `value`:

      - IF `value == false`: halt the FOR loop, mark the finalize phase as needing a re-entry, and emit the user-facing prompt (named for the persisted `loop_back_target`). The round has already been admitted and persisted, so the operator's re-run resumes against the source's incremented count rather than a fresh zero:
          python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
            work --plan-id {plan_id} --level INFO \
            --message "[STATUS] (plan-marshall:phase-6-finalize) Loop-back signalled by {step_ref} (target={loop_back_target}), iteration {iteration}/{effective_ceiling} admitted: returning control to user (loop_back_without_asking=false)"
        IF `loop_back_target == "5-execute"`:
          Display: "Review turned up problems, and tasks to fix them have been written. Nothing is merged yet. Run '/plan-marshall-plan-marshall action=execute plan={plan_id}' when you are ready to work through them."
        IF `loop_back_target == "6-finalize"`:
          Display: "Review turned up problems that can be settled without changing any code. Nothing is merged yet. Run '/plan-marshall-plan-marshall action=finalize plan={plan_id}' to pick the run back up at the step that raised them."
        STOP.

      - IF `value == true` (default): proceed directly to the granularity branch below. The ceiling has already been evaluated and the round already persisted at (i), so this branch performs no counting of its own.

      **Granularity branch (AFTER the symmetric-knob and ceiling gates have passed)** — the `loop_back_target` value selects only the dispatch shape. It does not select the budget: a source spends from its one count whichever target its loop-back names, so both branches are bound by that source's count and ceiling.

      - IF `loop_back_target == "6-finalize"` (inline replay for inline-fixable dispositions): the calling step did NOT issue a `manage-status set-phase --phase 5-execute` call, so the persisted `current_phase` is still `6-finalize`. The continuation hook **skips the phase-5-execute re-dispatch entirely** — do NOT call `manage-status set-phase`, do NOT load `Skill: phase-5-execute`. Just BREAK out of the current FOR iteration and RE-ENTER the FOR loop from the start of `manifest.phase_6.steps`. The resumable re-entry check (item 1 above) sees the `loop_back`-marked step and re-fires it directly.

      - IF `loop_back_target == "5-execute"` (full-phase rollback for fix-task-required dispositions): the calling step issued `manage-status set-phase --phase 5-execute` before its terminal `mark-step-done`, so the persisted `current_phase` is `5-execute`. Dispatch the inline execute pipeline. The inline re-entry mirrors the forward `plan.phase-6-finalize.finalize_without_asking` path (`workflow/execution.md` § Execute Phase Completion) — it runs the execute pipeline against the freshly-allocated fix tasks, transitions back to `6-finalize`, and re-enters this FOR loop:

             1. Set the plan back to phase-5-execute (the loop-back-emitting step typically did this already via `manage-status set-phase`; idempotent re-issue is safe):
                python3 .plan/execute-script.py plan-marshall:manage-status:manage-status set-phase \
                  --plan-id {plan_id} --phase 5-execute

             2. Dispatch the execute pipeline inline by re-loading `phase-5-execute`:
                Skill: plan-marshall:phase-5-execute
                  Arguments: --plan-id {plan_id}

                The execute pipeline picks up the freshly-allocated fix tasks (created by the FIX disposition or by the overflow-handling path) via the standard `manage-tasks next` loop, drives them to done, then transitions `5-execute → 6-finalize` via the existing `plan.phase-6-finalize.finalize_without_asking` gate. When `finalize_without_asking == false`, the inline re-entry halts at the standard prompt — symmetric loop-back is gated by both knobs in series, so a project can turn automated loop-back continuation off while keeping automated forward continuation.

             3. After phase-5-execute returns, BREAK out of the current FOR loop iteration position and RE-ENTER the FOR loop from the start of `manifest.phase_6.steps`. The resumable re-entry check (item 1 above) skips already-`done` steps, retries `failed` steps, and re-fires the `loop_back`-marked step now that its preconditions have been addressed.

             Note: the BREAK + RE-ENTER above is a control-flow construct, not a per-step skip. The FOR loop re-iteration uses the same manifest list and the same per-step resumable check; the only state that changes is the `phase_steps["6-finalize"][step_id]` records (the dispatched agent will record a fresh outcome on its next run).

      Each source's count is PERSISTED in `status.metadata.loop_back_budgets` and read back by the `admit` call at (i) on every evaluation. It is deliberately NOT held in model context: a count that lives only for the duration of one dispatch is reset by a session restart, by a phase re-entry, and — most importantly — by every halt-and-prompt cycle of the `loop_back_without_asking: false` configuration, which is precisely the path that loops most. A fresh phase-6-finalize entry therefore resumes against the counts the previous entry left behind, so each source's ceiling bounds that source's whole review chain instead of one uninterrupted dispatch. The manifest's resumable re-entry check is unchanged: it still skips already-`done` steps, so re-entering after a restart re-runs only the steps that recorded `loop_back` or `failed` on the previous invocation.

  7c. Wait-region unified triage hook (fires after the LATER wait-region producer completes):

      The two wait-region producers (`plan-marshall:automatic-review`, `default:sonar-roundtrip`) are FIND-only — each is gated on its own `_ci_barrier` arm (the per-signal precondition: `review` / `sonar` arm), files its `pr-comment` / `sonar-issue` findings, marks done, and dispatches NO triage of its own. After BOTH have FILED, the dispatcher runs ONE unified triage over the union of their pending findings, replacing the two retired per-producer triage dispatches (`producer=pr-comment`, `producer=sonar`) with a single pass via the `producer=finalize-feedback` mode — see [`../plan-marshall/workflow/verification-feedback.md`](../plan-marshall/workflow/verification-feedback.md) § "Producer modes".

      Fire this hook when the just-completed step is the LATER of the two producers present in `manifest.phase_6.steps` (canonically `default:sonar-roundtrip`, which the manifest orders after `plan-marshall:automatic-review`) AND every wait-region producer that IS in the manifest has recorded a terminal `done` outcome on `status.metadata.phase_steps["6-finalize"]`. When only one of the two producers is in the manifest, that one is the "later" producer and the union query naturally covers only its finding-type.

      (0) **Stamp the pushed fix commits, then run the respond pass again.** A `fixed` finding's reply is held until a commit that contains its fix is stamped on the finding and is on the pull request head (see [`../plan-marshall/workflow/verification-feedback.md`](../plan-marshall/workflow/verification-feedback.md) § "Step 8", "Ordering"). The triage that resolved the finding could not stamp it — no commit carried the fix then. This hook stamps it once the fix is pushed, and it does so FIRST on every firing: by the time the later producer has completed again, the `push` step has re-fired and every fix commit made in between is on the remote.

          List the `fixed` `pr-comment` findings and keep those that carry no `fix_commit_sha`:

          ```bash
          python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings list \
            --plan-id {plan_id} --type pr-comment --resolution fixed
          ```

          When none is left there is nothing to stamp before the respond pass: skip the two shapes below and continue with the respond pass. Otherwise handle the two shapes:

          - **A finding with a `fix_task_number`** (a task fix). Read the task; keep it only when its `status` is `done`:

            ```bash
            python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks read \
              --plan-id {plan_id} --task-number {fix_task_number}
            ```

            A `done` fix task has its fix in a commit: phase-5-execute commits a deliverable's changes at its Step 10a and hands back to finalize on a clean worktree. What is still open is whether that commit is on the remote. When at least one fix task is `done`, read the push parity of the branch once in this firing (see `workflow-integration-git` Canonical invocations → `branch-sync-state`):

            ```bash
            python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow branch-sync-state \
              --plan-id {plan_id}
            ```

            Stamp only on `state: synced`. The local head and the remote head are the same commit on that state, and the payload's `head_sha` is that commit — the pushed head, `{pushed_head_sha}`. Branch on the member itself: every other state (`ahead`, `remote_absent_landed`, `remote_absent_unverified`) and a `status: error` return stamp nothing, because the fix is not known to be on the remote.

            One call per `done` fix task stamps every finding that task owns:

            ```bash
            python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings stamp-fix-commit \
              --plan-id {plan_id} --commit-sha {pushed_head_sha} --task-number {fix_task_number}
            ```

            ⚠ **The stamped commit is the pushed head at the time of stamping, which may be later than the commit that made the fix.** It contains the fix. It is a different commit from the one that changed the lines whenever anything was committed on top of that one before this firing — another fix task's commit, or a finalize step's. The `Fix commit:` line of the reply therefore names a commit as of which the fix is on the pull request, and a reviewer who opens it may see a change that is not the fix.

            A pushed head passes the respond pass's check once the head's CI has passed: `post_responses` releases a `fixed` finding when GitHub reports the stamped commit as the pull request head or as an ancestor of it AND the overall CI conclusion of that head is `success`. At stamping time the stamped commit is the head, so the ancestry half holds by construction; the CI half does not, and while the head's CI is still running, has failed, or cannot be read, the finding is held with `pr_head_ci_pending`, `pr_head_ci_failed` or `pr_head_ci_unreadable` until a respond pass runs after that CI has passed. When the head moves again before a respond pass reads the stamp — further commits pushed on top — the stamped commit is an ancestor of the new head and still passes. Only a rewritten branch fails the check: after a rebase or a force-push that replaces the stamped commit the finding is held with `fix_commit_not_on_pr_head` until it is stamped again. This step stamps it again after its respond pass below, and only with a commit on the branch that carries the same change to the finding's file as the replaced commit did; a finding for which no such commit is found stays held.

            A task that is not `done` is not stamped, and no task is stamped while the branch is not `synced`. Their findings stay held, and the respond pass below reports them as `deferred_until_commit`; the next firing reads the task and the push parity again.
          - **A finding with no `fix_task_number`** (an inline fix). An inline fix is stamped at (4a) below, in the firing that commits its edit, with the commit that holds the edit. Every firing runs (4a) on every return of the triage, before it evaluates any gate, so a halt at item 7b leaves no inline fix behind. One still unstamped here therefore belongs to a firing that ended before (4a) wrote its stamp — the commit or the push failed, or the session ended in between. This firing stamps it only with a commit that is shown to hold inline edits to the finding's file: a commit this hook made at (4a) under its fixed message `fix(review): apply inline review dispositions`, after the reviewed commit, on the pushed head, touching the finding's file. A changed file alone is not evidence, and the pushed head is never stamped here. The search for that commit is issued only when both of these hold:

            - the `branch-sync-state` read of this firing reports `state: synced` — the same call as in the task-fix branch above, issued here when this firing has not issued it yet. Its `head_sha` is `{pushed_head_sha}`;
            - the finding carries a `file_path` and a `reviewed_commit_sha`.

            The search is one command:

            ```bash
            git -C {worktree_path} log --no-merges --format=%H%x09%s --fixed-strings --grep="fix(review): apply inline review dispositions" {reviewed_commit_sha}..{pushed_head_sha} -- {file_path}
            ```

            Each output line is a commit id, a tab and the subject of that commit. `--grep` matches any line of a commit message, so a line is counted only when the text after the tab equals `fix(review): apply inline review dispositions` exactly. The hook branches on the exit status and on the number of counted lines:

            | What the search returns | The finding |
            |-------------------------|-------------|
            | Exit status 0 and exactly one counted line | Is stamped with that commit, `{evidence_commit_sha}` — the 40 characters before the tab. |
            | Exit status 0 and no counted line | Is not stamped. |
            | Exit status 0 and more than one counted line | Is not stamped. |
            | Any other exit status | Is not stamped. The search could not be made — for example a reviewed commit the clone does not know. |

            A finding with no `file_path` (a `review_body` or `issue_comment` finding) or with no `reviewed_commit_sha` is not searched for and is not stamped. On any state other than `synced`, and on a `status: error` return of the parity read, no inline fix is stamped here.

            One call per finding with exactly one counted line:

            ```bash
            python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings stamp-fix-commit \
              --plan-id {plan_id} --commit-sha {evidence_commit_sha} --hash-id {hash_id}
            ```

            ⚠ **The commit shows that this hook committed inline dispositions to the finding's file after the review. It does not show which of several edits in that commit belongs to this finding, nor that a later commit kept the edit.** A second inline edit to the same file in the same commit, and a commit that reverts the edit afterwards, each leave exactly one counted line.

            Every inline fix left unstamped here is logged at WARNING, naming its `hash_id` and the reason — the branch is not `synced`, no commit with the hook's message touches the file, more than one does, the search exited with a non-zero status, or the finding carries no `file_path` or no `reviewed_commit_sha` — and stays held.

            An edit a stopped firing left uncommitted in the worktree has no such commit yet. (4a) of the next firing commits it under the same message and leaves the finding out of its own stamps, because (0) logged it in that firing; (0) of the firing after that finds the commit and stamps it.

          These stamps are written before the respond pass, so that pass sends their replies. Run the respond pass once, whether or not anything was stamped in this firing — a finding that already carries a stamp may still be waiting for its commit to reach the pull request:

          ```bash
          python3 .plan/execute-script.py plan-marshall:workflow-integration-github:github_pr \
            post_responses --pr-number {pr_number} --plan-id {plan_id}
          ```

          Read `status`, `count_untransmitted`, `count_deferred_until_commit` and the `deferred_until_commit` rows from the return, and log the three values.

          **Stamp again a stamp that does not reach the pull request head.** A `deferred_until_commit` row whose `reason` is `fix_commit_not_on_pr_head` names a finding whose stamped commit GitHub does not report on the pull request head: a rebase or a force-push replaced it. The row shows that a stamp was written, so the fix was committed and pushed once — for a task fix and for an inline fix alike. It does not show that the rewrite kept the fix, so the pushed head is not stamped. The finding is stamped again only with the one commit on the branch whose change to the finding's file equals the replaced commit's. Branch on the row's `reason`:

          | Row `reason` | What this step does |
          |--------------|---------------------|
          | `fix_commit_not_on_pr_head` | Looks for the commit on the branch whose patch for the finding's file equals the replaced commit's, as stated below, and stamps the finding again with that commit when exactly one is found. It does so only when the `branch-sync-state` read of this firing reports `state: synced` — the same call again, issued here when this firing has not issued it yet. |
          | `pr_head_unreadable` | Stamps nothing. A failed read does not show that the stamped commit was replaced. |
          | `fix_commit_ancestry_unreadable` | Stamps nothing, on the same ground. |
          | `pr_head_ci_pending` | Stamps nothing. The stamped commit is on the pull request head; the reply waits for that head's CI, and a later respond pass releases it once the CI has passed. |
          | `pr_head_ci_failed` | Stamps nothing, on the same ground. |
          | `pr_head_ci_unreadable` | Stamps nothing, on the same ground. |

          On any state other than `synced`, and on a `status: error` return of the parity read, nothing is stamped again. On `synced`, read each such finding for its `file_path` and its current `fix_commit_sha`, here `{stamped_commit_sha}`:

          ```bash
          python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings get \
            --plan-id {plan_id} --hash-id {hash_id}
          ```

          `{base_branch}` is the plan's base branch. Item 7c has no other read of it, so the hook reads it once per firing, before the first comparison:

          ```bash
          python3 .plan/execute-script.py plan-marshall:manage-references:manage-references get \
            --plan-id {plan_id} --field base_branch
          ```

          The comparison is one command, with no pipe:

          ```bash
          git -C {worktree_path} log --cherry-mark --right-only --no-merges --format=%m%H {stamped_commit_sha}...{pushed_head_sha} ^{stamped_commit_sha}^ ^origin/{base_branch} -- {file_path}
          ```

          `^{stamped_commit_sha}^` leaves the stamped commit as the only commit on the left side. The right side is the commits of the pushed head that are reachable neither from the stamped commit nor from the base branch, limited to those that touch `{file_path}`. `--cherry-mark` compares patches restricted to that path: it prints `=` in front of a right-side commit whose patch for the file equals the stamped commit's, and `>` in front of every other. The hook branches on the exit status and on the lines that start with `=`:

          | What the comparison returns | The finding |
          |-----------------------------|-------------|
          | Exit status 0 and exactly one line that starts with `=` | Is stamped again with that commit, `{evidence_commit_sha}` — the 40 characters after the `=`. |
          | Exit status 0 and no line that starts with `=` | Is not stamped again. |
          | Exit status 0 and more than one line that starts with `=` | Is not stamped again. |
          | Any other exit status | Is not stamped again. The comparison could not be made — the stamped commit is not in the local repository, it has no parent, or the base ref is unknown. |

          A finding with no `file_path` (a `review_body` or `issue_comment` finding), and a finding whose `fix_commit_sha` cannot be read, is not compared and is not stamped again. One call per finding with exactly one `=` line:

          ```bash
          python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings stamp-fix-commit \
            --plan-id {plan_id} --commit-sha {evidence_commit_sha} --hash-id {hash_id}
          ```

          Every finding left unstamped here is logged at WARNING, naming its `hash_id` and the reason — the branch is not `synced`, no commit carries an equal patch for the file, more than one does, the comparison exited with a non-zero status, or the finding carries no `file_path` or no readable `fix_commit_sha` — and stays held.

          When at least one finding was stamped again, run the respond pass once more, with the same `github_pr post_responses` call as above and no added flag. When none was, the respond pass is not repeated.

          ⚠ **An equal patch for one file shows that this file's change is in a commit on the branch. It does not show that a later commit did not undo it, and it says nothing about other files the fix touched.** A `review_body` finding has no file path, so after a rewrite it stays held until it is re-resolved or stamped by hand.

          A non-zero `count_deferred_until_commit` on the last respond pass of (0) is not a failure of this hook; it names fixes that are still on their way, or that never arrived. On a GitLab project skip (0) entirely: the GitLab verb reads no stamp and has already transmitted every `fixed` reply.

      (1) Resolve the level-bound target under the `verification-feedback` role, passing the dispatch context so the **resolve seam** emits the standardized `[DISPATCH]` work-log line and its paired decision-log resolution record itself — see [`../ref-workflow-architecture/standards/dispatch-logging.md`](../ref-workflow-architecture/standards/dispatch-logging.md) § Emission contract. Do NOT hand-write a separate `[DISPATCH]` line; each re-fire of this hook re-runs the resolve, so the record is re-emitted per firing:
          ```bash
          python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
            effort resolve-target --phase phase-6-finalize --role verification-feedback \
            --workflow plan-marshall:plan-marshall/workflow/verification-feedback.md \
            --plan-id {plan_id} --caller plan-marshall:phase-6-finalize
          ```
          Extract the `target` field from the TOON output; the same seam call has already written the `[DISPATCH]` work-log line and its paired decision-log resolution record, so no separate emit step follows.
      (2) Dispatch ONE `verification-feedback` envelope with `producer=finalize-feedback` over the union — by reference (the subagent issues its own union `manage-findings list` as its first workflow step):
          ```text
          Call the `invoke_subagent` tool with `subagent_type: "{target}"` and this prompt body:
            prompt: |
              name: wait-region-unified-triage
              plan_id: {plan_id}
              skills[7]:
              - plan-marshall:manage-findings
              - plan-marshall:manage-tasks
              - plan-marshall:manage-architecture
              - plan-marshall:manage-config
              - plan-marshall:manage-execution-manifest
              - plan-marshall:workflow-integration-github
              - plan-marshall:workflow-integration-sonar
              workflow: plan-marshall:plan-marshall/workflow/verification-feedback.md

              producer: finalize-feedback
              caller_phase: phase-6-finalize
              pr_number: {pr_number}

              WORKTREE: {worktree_path}
          ```
      (4) Consume the return, in two parts and in this order: (4a) commit the triage's own edits, push, stamp and respond; (4b) route the return. ⛔ **(4a) runs on EVERY return of the unified triage — `status: loop_back` and `status: success` alike — and it runs to completion BEFORE (4b) evaluates anything.** Item 7b has two paths that STOP: the ceiling refusal at its (i), and the `loop_back_without_asking: false` halt at its (ii). Both are reached from (4b), so both halt with the triage's edits already committed and pushed. No return of the triage and no path through (4b) leaves an inline edit uncommitted in the worktree.

          **(4a) On every return, before anything is routed — commit the triage's own edits, push, stamp the inline fixes, respond again.** The triage applies its inline edits (a SUPPRESS annotation, or the one edit of an inline fix) in the worktree and commits nothing. The triage is not a manifest step, so item 5f never sees those edits; this hook commits them, whatever `status` the triage returned and on either `loop_back_target`:

          - Check the worktree and, when it is dirty, commit exactly as item 5f (a)-(b) does for a mutating step — `git -C {worktree_path} status --porcelain`, then `Skill: plan-marshall:workflow-integration-git` with `push: false` and the message `fix(review): apply inline review dispositions`, and forward `step: {step_id}` — the wait-region producer whose completion fired this hook, which is a member of `manifest.phase_6.steps` — and resolve the new HEAD as `{inline_commit_sha}` with `git -C {worktree_path} rev-parse HEAD`. Emit the item 5f (d) freshness reconciliation record for it. A clean worktree means the triage edited nothing: skip the rest of (4a) and go to (4b).

            **Why the step id travels.** The triage is not a manifest step, but the `6-finalize` source-commit gate sanctions a source commit only by a composed phase-6 manifest step id, an open fix task or a section-6 record ([`workflow-integration-git` SKILL.md](../workflow-integration-git/SKILL.md) § Commit Changes). Handing the producer's id over is what sanctions the commit instead of leaving the hook to improvise a route, and it keys the commit's `kind=change` row under the step that owns the fix. The forwarded id is the producer that completed in this iteration — never an invented name: the FOR loop iterates `manifest.phase_6.steps`, so `{step_id}` names a member by construction.

          - Re-invoke the `push` step, as item 5f § "Post-PR re-push" does, so the commit is on the pull request.
          - Stamp each inline fix this firing resolved: every `fixed` `pr-comment` finding with no `fix_task_number` and no `fix_commit_sha`, except the ones (0) left unstamped and logged in this same firing — which commit holds their edit is not known to this firing. An inline fix (0) stamped with its evidence commit carries a `fix_commit_sha` and is not selected here:

            ```bash
            python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings stamp-fix-commit \
              --plan-id {plan_id} --commit-sha {inline_commit_sha} --hash-id {hash_id}
            ```

          - Run the respond pass again, with the same `github_pr post_responses` call as (0). It transmits the inline fixes just stamped; a task fix resolved in this firing has no commit yet and stays `deferred_until_commit` until (0) of a later firing stamps it.

          On a GitLab project the commit and the push still happen; the stamp and the second respond pass are skipped, as in (0).

          When the commit or the push fails, mark the wait-region producer whose completion fired this hook `failed`, log the failure at ERROR, and STOP here, before the stamp and before (4b): nothing is stamped with a commit that is not on the pull request, and nothing is routed past an edit that is not committed. `{step_id}` is that producer — the step this FOR iteration just completed — and `{failed_action}` is `commit` or `push`:

          ```bash
          python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
            --plan-id {plan_id} --phase 6-finalize --step {step_id} --outcome failed \
            --display-detail "unified triage: {failed_action} of the inline review edits failed"
          ```

          **Parse the failed-record result.** Read the returned `status`. On anything other than `success`, log the returned `error` and `message` at ERROR and STOP — do NOT continue as though the failure had been recorded:

          ```bash
          python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
            work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Failed record for step {step_id} was refused: {error} — {message}"
          ```

          On `status: success`, log the failure itself:

          ```bash
          python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
            work --plan-id {plan_id} --level ERROR \
            --message "[ERROR] (plan-marshall:phase-6-finalize) Wait-region unified triage: {failed_action} of the inline review edits failed — marked {step_id} failed so the next finalize entry retries it and fires this hook again"
          ```

          The `failed` record is what the next finalize entry acts on. A `done` producer is skipped by the item-1 re-entry check while HEAD is unchanged, and this hook then never fires; a `failed` step is retried there whatever HEAD is. The retried producer completes, this hook fires again, and (4a) of that firing commits every tracked edit the worktree holds — one a previous firing left behind included — and pushes. A commit that was made and not pushed is on the remote before that: item 1 re-fires the `push` step on `state: ahead`.

          The triage of that later firing finds no pending finding and returns `status: success`. (4b) below still routes the loop-back the stopped firing owed: an edit committed by (4a) is routed as a `6-finalize` loop-back, and a fix task the stopped firing allocated is still pending and is routed to `5-execute`.

          **(4b) Route the return — only after (4a) has finished.** The unified triage owns the RESPOND loop (both `github_pr post_responses` for `pr-comment` thread-replies AND `sonar post_responses` for `sonar-issue` server-side dismissals, each keyed by `hash_id`); its pass transmits every disposition except a `fixed` one whose fix commit is not yet stamped, which this hook transmits at (0) or at (4a). On `status: loop_back` (a FIX disposition in either shape, an overflow deferral, or an inline-fixable disposition such as a SUPPRESS annotation — see [`../plan-marshall/workflow/triage.md`](../plan-marshall/workflow/triage.md) § Step 7), route it through the SAME continuation machinery as item 7b: read `loop_back_target` from the return, run the item-7b admission gate, then apply the symmetric `loop_back_without_asking` knob. The unified triage is dispatcher-owned and is not a manifest step, so it has no `step_ref` to spend from — the admission call passes the fixed source name `wait-region-unified-triage` (`loop-back admit --source wait-region-unified-triage --ceiling {max_iterations} --cause fix`), which gives the triage a budget of its own, separate from every step's. That name stands wherever item 7b names `{step_ref}`, so a refused triage round is granted to `wait-region-unified-triage` and to no step. Omit the refusal Display's `loop-back close` remedy for the triage: `close` takes a manifest step, and the triage is not one. Re-enter per the granularity branch (`5-execute` full-phase rollback / `6-finalize` inline replay). A `6-finalize` re-entry re-fires the wait-region producers (they are HEAD-dependent — a fix commit advanced HEAD), which re-FIND against the new tree, and this hook runs the unified triage again. On `status: success`, read the plan's pending tasks before continuing:

          ```bash
          python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks list \
            --plan-id {plan_id} --status pending
          ```

          Read `counts.pending` and take the first row that applies:

          | `status: success` return | Route |
          |--------------------------|-------|
          | `counts.pending` above zero | A fix task is allocated and has not run. Every task of the plan was done when finalize was entered, so a pending one is a fix task a firing of this hook allocated and never routed — that firing stopped at (4a). Log it at WARNING and route the return exactly as a `status: loop_back` return with `loop_back_target: 5-execute`. |
          | `counts.pending` zero, and (4a) committed an edit | See the next paragraph: routed as a `loop_back_target: 6-finalize` loop-back. |
          | `counts.pending` zero, and (4a) found the worktree clean | Every pending finding resolved with no loop-back — continue the FOR loop. |

          A `status: error` return of the read is handled as a failed commit is in (4a) — mark `{step_id}` `failed` with the same call and a `--display-detail` of `unified triage: pending-task read failed`, parse that call's result exactly as (4a) does, log the returned message at ERROR, and STOP. A task count that could not be read is not a count of zero, and the `failed` record makes the next finalize entry fire this hook and read it again.

          A `status: success` return on which (4a) committed an edit is NOT continued past. The commit advanced HEAD beyond the tree the wait-region producers read, and a return that edited a file owed a `loop_back` (`triage.md` § Step 7). Log it at WARNING, naming `{inline_commit_sha}`, and route it exactly as a `status: loop_back` return with `loop_back_target: 6-finalize` — through the same admission gate and knob, under the same `wait-region-unified-triage` source. The `5-execute` row above routes through that same gate, knob and source.

      This hook is dispatcher-owned and produces NO `phase_steps["6-finalize"]` record of its own (it is not a manifest step); the wait-region producer steps carry the `done` records. The one record it writes is on the producer that fired it: `failed`, when its own commit, push or pending-task read fails ((4a), (4b)). The single unified pass is the ONLY place `pr-comment` and `sonar-issue` findings are triaged in finalize — the retired per-producer `producer=pr-comment` and `producer=sonar` dispatches no longer run.
END FOR
```text

**Critical invariant**: This loop iterates **only** the manifest list. A step that is NOT in `manifest.phase_6.steps` MUST NOT fire under any circumstance — there is no fallback to a "default" step set, no inference from config booleans, no per-step skip logic. The manifest is the contract. If a deployment requires a different step set, recompose the manifest at outline time.

**Lessons-capture unconditionality**: When `lessons-capture` IS in `manifest.phase_6.steps` (the composer includes it for every non-trivial change-type), this loop dispatches it on every Phase 6 entry. It is not gated on PR state, CI state, or earlier step outcomes — reaching Phase 6 is itself the trigger.

**Adr-propose conditionality**: `adr-propose` is its sibling under the `post-run-review` role but is dispatcher-gated, not unconditional. When `adr-propose` IS in `manifest.phase_6.steps` (the composer includes it alongside `lessons-capture` for every non-trivial change-type), the loop evaluates the decision-shape Signal Gate (Step 3 § "Adr-propose Signal Gate") on every Phase 6 entry. The envelope is dispatched only when the plan carries a decision-shape signal; absent one, the dispatcher records `outcome=skipped` directly without spawning the envelope.

**Symmetric auto-continuation invariant**: The `loop_back_without_asking` flag is the structural counterpart to `plan.phase-6-finalize.finalize_without_asking`. The two knobs together define the four corners of the unattended-vs-interactive matrix:

| `finalize_without_asking` | `loop_back_without_asking` | Behaviour |
|---------------------------|----------------------------|-----------|
| `false` | any | The forward `5-execute → 6-finalize` transition halts and prompts the user. Loop-back never fires inline because finalize is not entered in the same orchestration cycle. |
| `true` (default) | `false` | Forward auto-continuation; loop-back halts at the inline execute re-entry point and prompts the user. Each requesting step is bounded by `max_iterations` exactly as in the row below — the ceiling is evaluated before this knob is read, and each source's count is persisted, so the operator's re-run resumes against it instead of restarting at zero. |
| `true` (default) | `true` (default) | Full unattended cycle — the default shape. A loop_back outcome continues inline until the step that requested it has spent its `max_iterations` rounds, then a further one from that step is refused even with the flag set. |
| `false` | `true` | Effectively `false`/`false` from the user's perspective: forward halts and prompts before phase-6-finalize ever runs, so the loop-back hook is unreachable in the same orchestration cycle. |

**The ceiling binds both rows, per requesting source.** It is evaluated at the item-7b admission gate BEFORE `loop_back_without_asking` is consulted, and each source's count is persisted to `status.metadata.loop_back_budgets` by the same `loop-back admit` call that decides the admission. Evaluating it ahead of the knob read is what makes it bind the auto-continuing default, where the ceiling is the ONLY terminator of a source's cycle. Persisting the count is what makes it bind the `false` configuration too: a ceiling counted in model context would leave that shape unbounded in practice, because every halt-and-prompt returns control and a re-entry that restarted the count at zero would let a plan loop indefinitely one operator re-run at a time while `max_iterations` was nominally in force. Because the count is kept per source and per cause, the plan's total number of rounds is not `max_iterations` — it is at most `max_iterations` (fix) plus `max_wait_iterations` (wait) for each source that requests either.

Note the mechanics differ from the same-suffixed merge knob: `loop_back_without_asking=false` halts the dispatcher and *instructs* the operator via a Display + STOP prompt (no `ask_question` is fired — see § "Loop-back continuation hook" item 7b), whereas `final_merge_without_asking=false` fires a genuine inline pre-merge `ask_question` gate (see [standards/branch-cleanup.md](standards/branch-cleanup.md) § "Pre-Merge Confirmation Gate") — same suffix, opposite mechanics.

#### Post-dispatch completion guard

The post-dispatch completion guard sub-step above (the `assert-step-recorded` check inside the dispatch branch) is the deterministic completion guard. It calls the read-only `plan-marshall:manage-status:manage-status assert-step-recorded` verb with `--require-terminal` after every dispatched-step return and converts a missing terminal record into an attributed `failed` outcome plus a pipeline halt. Three placement facts govern its interaction with the rest of the Execute Step Pipeline step:

- **Placement relative to resumable re-entry**: the guard fires at the END of a FOR-loop iteration (after the dispatch and the metrics items 5b/5c), whereas the resumable re-entry check (item 1) runs at the START of each iteration. The `failed` record the guard writes is therefore retried by the start-of-iteration resumability check on the next finalize entry — the guard does not re-fire the step itself; it records the violation and halts, and the existing `failed`→retry path picks it up. This reuses the existing control flow with zero new branches.

- **Interaction with the HEAD-dependent table**: the guard is orthogonal to the HEAD-dependent re-fire table (the `head_at_completion` comparison in item 1 and § HEAD-dependent steps), which is consulted at iteration start to decide SKIP vs RE-FIRE for a head-dependent step. The guard only asserts that *some* terminal record exists; it does not read or compare `head_at_completion`. A `loop_back` record counts as terminal for guard purposes, so a loop-back-emitting step satisfies the guard and proceeds to item 7b unchanged.

- **Relationship to the `phase_steps_complete` handshake**: the guard is the earlier, attributed sibling of the existing `phase_steps_complete` handshake invariant (see [standards/required-steps.md](standards/required-steps.md)). The handshake catches a missing step record at the phase transition, but with no per-step attribution — it only reports that the phase is incomplete. The guard catches the same omission immediately after the offending step returns, names the step, and halts, so the violation surfaces at per-step granularity in the work-log and the Step 4 output template rather than as an opaque transition deadlock.

- **`escalate_ask` guard invariant**: `escalate_ask` is a legitimate non-terminal return owned exclusively by item 7a (the escalate-ask continuation hook). When `plan-marshall:automatic-review` returns `status: escalate_ask` — under ANY `reason`, which item 7a enumerates and this invariant deliberately does not — the leaf legitimately recorded no terminal `mark-step-done` outcome because the continuation — firing the `ask_question`, or deferring the merge — belongs to item 7a, not to the leaf. The completion guard MUST NOT assert terminality for an `escalate_ask` return regardless of `reason`: doing so produces a false `step_record_missing` halt that fires BEFORE item 7a runs, leaving item 7a unreachable for the escalate-ask path. This is the dispatcher-side half of the symmetric no-mark contract — the leaf does not record terminality (see [`../automatic-review/SKILL.md`](../automatic-review/SKILL.md) § "`escalate_ask` return (timeout escalations)"), and the guard does not assert it.

The guard is scoped to dispatched (Task-agent) steps only, and within that scope it exempts three classes uniformly — inline steps record their mark synchronously in the main context, the item-5 timeout path already records `outcome=failed`, and `escalate_ask`-returning steps legitimately leave no terminal record because item 7a owns their continuation. All three are exempt under the same gate as items 5b/5c, extended in item 5d with the `escalate_ask` carve-out.

#### Halt continuation roster

The **closed** set of continuations a halted step may take. A *halt* is any stop that is not a completion: the post-dispatch guard's own `failed` record at item 5d.b, a step's `mark-step-done --outcome failed`, or an `escalate_ask` return (whose operator prompt item 7a owns). The roster below is the declaration; `plan-marshall:phase-6-finalize:halt_continuation check` mirrors it and refuses every other token, and the halt state itself is written with `plan-marshall:manage-status:manage-status halt`.

| continuation | What it is | Bound |
|---|---|---|
| `retry` | the resumable re-entry check (item 1) re-runs the failed step from scratch | **once per finalize invocation** (item 1) — the bound is the workflow's constant, and a retry that states a wider one is refused |
| `loop_back` | the step handed control upstream through its recorded `loop_back_target` (item 7b) | the per-source `max_iterations` budget (item 7b) |
| `operator_question` | the operator is asked and their selected option is executed as worded | the operator's answer |

Record the halt, then check the continuation before taking it:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt record \
  --plan-id {plan_id} --phase 6-finalize --step {step_id} --outcome {failed|halted} \
  --reason "{why the step stopped}" [--escalate-ask --option "{option label}" ...]

python3 .plan/execute-script.py plan-marshall:phase-6-finalize:halt_continuation check \
  --plan-id {plan_id} --phase 6-finalize --step {step_id} --continuation {retry|loop_back|operator_question} \
  [--attempt {n} --max-attempts {bound}]
```

`check` answers `allowed: true` for a named continuation, and refuses with `error: halt_continuation_refused` naming all three otherwise; `retry_bound_required` when a retry states no attempt, `retry_bound_not_documented` when it claims a bound wider than the documented one, `retry_bound_exhausted` when the attempt exceeds it, `escalation_unanswered` while the halt carries an unanswered `escalate_ask`, and `halt_unreadable` when the stored record cannot be parsed. The retry bound is the workflow's (`DOCUMENTED_RETRY_BOUND = 1`, item 1's "exactly one retry per invocation") and is not a caller parameter — a bound the party it binds can widen is no bound. A step with no halt record admits every continuation — there is nothing to constrain.

**It is checked at every site that CONTINUES the step**, not at the site that stops it: item 1 issues the `retry` check before re-dispatching a failed step, and item 7b issues the `loop_back` check before it replays or rolls back. Item 7a needs no check of its own: while an escalation is unanswered the only admitted continuation IS `operator_question`, which is what that hook fires, and once it is answered the answer's own branch runs. Stopping and handing control back is not a continuation, so item 5d.b records its halt and stops without one. The refusal names the way forward, so a halt cannot be resumed by an unnamed verb even when the caller never read this section.

**A halt never erases an unanswered escalation.** `halt record` replaces the previous record, so it REFUSES to replace one whose `escalate_ask` is still unanswered (`error: escalation_open`) unless `--replace-escalation` is passed, which only the operator's own answer can justify. A guard that fires on such a step leaves the escalation standing and stops.

**Undocumented harness recovery verbs are not continuations.** `session_move` (OpenCode), a session resume, or an ad-hoc re-dispatch is named nowhere in the roster, so `check` refuses it — by construction, because the set is closed, not because a blocklist happens to list it. A halt the log calls "halted" ends the step: the only ways forward are the three above.

**An operator escalation is recorded, asked, and answered.** When a halt hands the decision to the operator, record it with `--escalate-ask` and one `--option` per option the operator will be shown (for item 7a, the envelope's own `prompt_options[]` labels — the envelope is the authority on the option set), fire the question, and record the option the operator selected with `plan-marshall:manage-status:manage-status halt answer --selected "{option label}"`. The answer is matched against the recorded options: a paraphrase or a free-text "ok" is refused with `selected_not_offered`, because the operator's decision is the label they chose, not the caller's summary of it. Until that answer exists, `mark-step-done` refuses a `done` / `skipped` resolution (`error: escalation_unanswered`) and `halt_continuation check` admits only `operator_question`. No step therefore completes on a decision the operator never made — the leaf cannot mark past an escalation, and neither can the dispatcher.

**The option the operator selected is executed as worded.** The selected option names the branch it selects (the option-text-names-the-branch rule), and that branch is the one that runs — a different branch is a refused run, not a cheaper equivalent. "Wait another 600s" waits; it does not stand in for a CI wait.

**An operator-reported problem is a stop, not a trigger.** When the operator reports a failure ("the build is red", "CI is not green"), take no remedial action they did not choose: state the options and ask. Re-running the failed check or re-triggering the review unasked is a *remedial action*, and it is the one that let an unrelated auto-merge proceed.

#### Pre-Archive Snapshot Hook



When the NEXT step to dispatch is `default:archive-plan` (always the last CONFIGURED step), capture a snapshot of plan state BEFORE dispatching archive-plan. The archive step moves `.plan/local/plans/{plan_id}/` to `.plan/local/archived-plans/{date}-{plan_id}/` and invalidates subsequent `manage-status read` calls against the live path, so the renderer (Step 4) would be unable to read state after archive returns.

The snapshot is held in **model context (in-memory)** — do NOT write a work file to disk. It flows directly from this hook into Step 4's render procedure.

Capture the following values:

1. **`status.metadata.phase_steps["6-finalize"]`** — dict of `{step_name: {outcome, display_detail}}` from `manage-status read --plan-id {plan_id}`.
2. **Deliverables list** — from `manage-solution-outline read --plan-id {plan_id}` (ordered list of titles and per-deliverable state).
3. **Manifest `phase_6.steps` list** — from `manage-execution-manifest read --plan-id {plan_id}` (already fetched in Step 2; capture the bare-name list for renderer ordering).
4. **Repository state** — branch via `git -C {main_checkout} branch --show-current`, porcelain via `git -C {main_checkout} status --porcelain`.
5. **PR state + number** — via `ci pr view --plan-id {plan_id}` (preferred) or `ci pr view --project-dir {main_checkout}` (escape hatch). The disposition of a `status: error` return is owned by the Snapshot Procedure referenced below — do NOT collapse it here. A `pr view` error is an exit-0 `status: error`, which § "Exit-code convention for every script call" above already forbids reading as a usable value, and only one of its `error_cause` arms means *no PR exists*.
6. **Solution outline Summary** — the 2-3 sentence Summary body that feeds the Goal block. Fetch via `manage-solution-outline read --plan-id {plan_id} --section summary` and extract the `content` field. On `section_not_found` or empty content, store the sentinel value `None`; the emission procedure substitutes the defensive placeholder `(no summary recorded)`.
See [standards/output-template.md#snapshot-procedure](standards/output-template.md#snapshot-procedure) for exact commands and field extraction.

After the snapshot is captured, dispatch `default:archive-plan` normally (step 5 in the FOR body above) and capture its returned `archive_path` (step 6). Both the snapshot and `archive_path` flow into Step 4 "Render Final Output Template".

#### Issue-documentation mode — milestone (c): mirror the final completion block

After the merge has completed but BEFORE `default:archive-plan` runs (the plan directory must still be live so the `--plan-id` body store resolves), if the plan originated from a GitHub issue, post the final `[MERGED]` PR completion block to the originating issue as a comment so the issue thread records the shipped outcome. The hook is placed after the merge so the block reflects final state, and pre-archive so the body store is still resolvable via `--plan-id`. It is a clean no-op when the plan did not originate from an issue OR when the PR did not reach a merged state.

1. Read `source` and `source_id` from `request.md` (the plan dir is still live at this point):

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-plan-documents:manage-plan-documents request read \
     --plan-id {plan_id}
   ```

   When `source != issue`, skip the entire hook — no comment is posted. When the pre-archive snapshot's PR `state != merged`, also skip (the block only mirrors a merged outcome).

2. Derive the issue number from `source_id` by splitting the issue URL on `/issues/` and taking the first path segment of the tail.

3. Render the same `[MERGED]` PR completion block that Step 4 emits (from the in-memory pre-archive snapshot — `standards/output-template.md` § Emission Procedure), then post it as a single comment via the path-allocate flow documented in [`tools-integration-ci/standards/issue-operations.md`](../tools-integration-ci/standards/issue-operations.md) § "Workflow: Comment on Issue" (`ci issue prepare-comment` → Write the block → `ci issue comment --issue {issue_number} --plan-id {plan_id}`). The canonical call shape is the `### issue` block in [`tools-integration-ci/SKILL.md`](../tools-integration-ci/SKILL.md) § Canonical invocations — do not inline-copy it here.

**Forbidden**: direct `gh` / `glab`. All issue interactions route through `plan-marshall:tools-integration-ci:ci`.

**Built-in step notes**:
- `default:branch-cleanup`: Do NOT preemptively skip based on PR state. The executor always runs to completion and records `outcome=done` — the dispatcher contract is unchanged. The standard's internal `ask_question` confirmation gate is now **conditional on a conflict-severity classifier** (`baseline-reconcile --no-emit`) per `standards/branch-cleanup.md` § "Conflict-Severity Classifier": clean / auto-resolvable rebases bypass the prompt under the default `no_overlap_only` threshold; genuine `overlap_with_content_conflict` cases still fire the prompt. Only the standard's internal user-interaction surface narrowed; the dispatcher continues to treat the step as a single inline run-to-completion.
- `default:record-metrics`: MUST be the last token-accounting step — it runs after all token-consuming finalize steps (`plan-marshall:plan-retrospective`, `project:finalize-step-lessons-housekeeping`) and before the read-only `default:finalize-step-print-phase-breakdown` / `default:archive-plan` tail, so its `end-phase` accumulator read folds the full phase token spend (including retrospective and lessons-housekeeping) into the closed `6-finalize` row. This step finalizes the `6-finalize` phase with two `manage-metrics` writes (`end-phase` for the closing phase + `generate` for `metrics.md`) and a separate `enrich` for session token capture. Plan finalization has no "next phase" so the fused `phase-boundary` subcommand does not apply here — see `standards/record-metrics.md` for the authoritative sequence. All writes MUST land on the live plan directory; if archive runs first, the target directory no longer exists and each command would recreate a post-archive orphan under `.plan/local/plans/{plan_id}/`.
- `default:archive-plan`: This step MUST be last in the default order because it moves plan files (including status.json), which breaks manage-* scripts. All plan operations must complete before archive.

Do NOT add any further `manage-metrics` invocations after `default:archive-plan` or after `Skill: plan-marshall:phase-6-finalize` returns to its caller. The plan-finalization bookkeeping (`end-phase` + `enrich` + `generate`) is fully contained by `default:record-metrics`.

### Step 4: Render Final Output Template

`default:archive-plan` in Step 3 atomically marks the active phase done and sets `current_phase: complete` on the live status.json BEFORE moving the plan directory — see `manage-status:_cmd_lifecycle.py cmd_archive`. A separate `manage-status transition --completed 6-finalize` call MUST NOT be issued from this phase; it would fail with `file_not_found` because archive has already invalidated the live path.

**This step ALWAYS runs** — it is NOT configurable via the `steps` list. It is the terminal action of the phase, invoked after `default:archive-plan` returns in Step 3.

Load the renderer specification:

```text
Call the `view_file` tool on `plan-marshall-phase-6-finalize/SKILL.md` before continuing.
  Standards: standards/output-template.md
```

**Inputs** (both already in model context from Step 3):

- **Pre-archive snapshot** — captured by the Pre-Archive Snapshot Hook before `default:archive-plan` dispatched. Contains `phase_steps` map, deliverables list, configured `steps` list, repository branch/porcelain, PR state/number, and the solution outline Summary text captured via `manage-solution-outline read --section summary`.
- **`archive_path`** — returned by `default:archive-plan` in Step 3.

**Procedure:** Follow the emission procedure in [standards/output-template.md#emission-procedure](standards/output-template.md#emission-procedure). The renderer is a pure assembler:

1. Resolve the headline token (`MERGED` / `OPEN` / `LOOP_BACK` / `SKIPPED` / `FAILED`) via the precedence chain.
2. Build the headline.
3. Build the Goal block (literal `Goal` header, blank line, Summary text wrapped to ~78 chars with 2-space indent; defensive `(no summary recorded)` fallback when Summary is `None` or empty).
4. Build the Deliverables block (one row per deliverable, icon by outcome).
5. Build the Finalize steps block (one row per configured step, padded 33-char name + `display_detail`). When the Phase Breakdown override is active (see `standards/output-template.md § ## Phase Breakdown Override`), the per-step iteration substitutes the `record-metrics` row with the literal `Phase Breakdown` header + blank line + verbatim `phase_breakdown_override_content`. Every other step row emits unchanged.
6. Build the Repository trailer (main state | worktree token | working tree state).
7. Emit the five blocks separated by blank lines as a plain-text, user-facing output.

**No additional script calls are needed for this step** — the renderer consumes only the in-memory snapshot plus `archive_path`. It performs no `manage-status` / `manage-solution-outline` / `ci pr view` reads of its own.

The emitted template is a **user-facing text block printed to the model's output**, not a log entry. It is the primary surface reported to the user at the end of the finalize phase.

### Step 5: Log Phase Completion

Final metrics are already recorded inside the Step 3 pipeline by `default:record-metrics` (the last token-accounting step, which runs after all token-consuming steps and before the `print-phase-breakdown`/`archive-plan` tail). This step only logs phase completion to work.log.

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-6-finalize) Plan completed: {steps_count} steps executed"
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  separator --plan-id {plan_id} --type work
```

**Note**: `manage-logging` operates on log files, not the plan directory, so these calls remain valid after `default:archive-plan` has moved the plan state.

---

## Output

**Success** (user-facing):

The primary output is the five-block template rendered by Step 4. It is a plain-text, user-facing block — not TOON — assembled from the pre-archive snapshot plus `archive_path`. See [standards/output-template.md](standards/output-template.md) for the full renderer specification.

Example:

```text
[MERGED] PR #212 -- 5 deliverable(s) shipped, all green

Goal
  Enrich the phase-6-finalize output with a terminal-rendered three-block
  template so the user sees a single at-a-glance summary of the plan's
  outcome, deliverables, and finalize-step results.

Deliverables (5/5)
  [OK]  1. Extend manage-status mark-step-done with --display-detail
  [OK]  2. Create standards/output-template.md
  [OK]  3. Wire renderer into phase-6-finalize/SKILL.md
  [OK]  4. Simplify standards/record-metrics.md
  [OK]  5. Add display_detail to 9 step standards docs

Finalize steps (9/9 done)
  [OK]  push                              -> a1b2c3d
  [OK]  create-pr                         #212
  [OK]  plan-marshall:automatic-review                  3 comment(s) resolved (no loop-back)
  [OK]  sonar-roundtrip                   quality gate passed
  [OK]  lessons-capture                   no lessons recorded
  [OK]  adr-propose                       no ADRs proposed
  [OK]  record-metrics                    1591s / 209327 tokens
  [OK]  branch-cleanup                    main pulled, branch deleted (local+remote), worktree removed
  [OK]  archive-plan                      -> .plan/local/archived-plans/2026-04-17-lesson-2026-04-17-005

Repository: main up-to-date | worktree removed | working tree clean
```

**Success** (machine-facing minimal TOON — retained for callers that parse phase output):

```toon
status: success
plan_id: {plan_id}
archive_path: .plan/local/archived-plans/{date}-{plan_id}
next_state: complete
```

**Loop Back** (PR issues found, and the requesting step still held a round — `iteration` is that step's own round):

```toon
status: loop_back
plan_id: {plan_id}
iteration: {iteration}
reason: {ci_failure|review_comments|sonar_issues}
next_phase: 5-execute
fix_tasks_created: {count}
```

**Error**:

```toon
status: error
plan_id: {plan_id}
step: {commit|push|pr|automated_review|sonar}
message: {error_description}
recovery: {recovery_suggestion}
```

---

## Error Handling

On any error, **first log the error** to work-log:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) {step} failed - {error_type}: {error_context}"
```

See `standards/validation.md` for specific error scenarios and recovery actions.

---

## Resumability

Step activation is determined by presence in `manifest.phase_6.steps` — absent steps are NEVER executed under any circumstance.

The Step 3 dispatch loop is fully resumable across re-entries: each step's `status.metadata.phase_steps["6-finalize"][step_id].outcome` drives the per-step decision on a fresh phase-6-finalize invocation:

| Outcome on re-entry | Action |
|---------------------|--------|
| `done` | Skip dispatch entirely. The step ran successfully on a previous invocation; do not re-execute. |
| `failed` | Retry from scratch — continue at item 2 of the Step 3 loop, whose `Executing step` line is logged, then dispatch as a fresh run. The previous run produced a `failed` record (typically a timeout or step-internal abort); the new invocation gets exactly one fresh attempt. |
| `loop_back` | Re-fire (treat as no record — continue at item 2 of the Step 3 loop, whose `Executing step` line is logged, then dispatch as a fresh run). The previous run recorded a deliberate loop-back iteration and signalled that the dispatcher should re-execute the step on next phase entry. |
| (no record) | Dispatch as a first-time run. |
| any other value | Dispatch as a first-time run (treat as a degraded record). |

**Special case — head-dependent steps** (`pre-push-quality-gate` is the canonical example): a head-dependent step's resumable check is augmented with a worktree-HEAD comparison, so a `done` record is not taken at face value once HEAD has advanced. **Step 3 owns both halves of this case — which steps it applies to AND what a differing SHA does** — see § "Special case — HEAD-dependent steps" there; the membership discriminator and the differing-SHA action are stated once, in that section, and are not restated here. Every step that does not declare the fact uses the general table above verbatim.

| Outcome on re-entry | `head_at_completion` vs live HEAD | Action |
|---------------------|-----------------------------------|--------|
| `done` | matches live `git -C {worktree_path} rev-parse HEAD` | Skip dispatch entirely (steady-state — gate already validated this exact tree). |
| `done` | differs from live HEAD | **Consult the verdict-currency classifier — see Step 3's table, which owns this decision.** The action is NOT an unconditional re-fire: a step that declares a `verdict_inputs` surface the tree difference does not touch resolves `preserved` and SKIPs. |
| `done` | `head_at_completion` field absent | Re-fire AND report the prior verdict UNVERIFIED — a record with no SHA was never anchored to a tree, so it is never left standing as green. The re-fire continues at item 2 of the Step 3 loop, whose `Executing step` line is logged. |
| `failed` | n/a | Retry from scratch — continue at item 2, whose `Executing step` line is logged, then dispatch as a fresh run. |
| (no record) | n/a | Dispatch as a first-time run (unchanged). |
| any other value | n/a | Dispatch as a first-time run (unchanged). |

The live HEAD MUST be resolved fresh per iteration via `git -C {worktree_path} rev-parse HEAD` — do NOT cache across the loop, so a step that advances HEAD mid-loop is observed correctly by every later check. Cross-reference: `standards/pre-push-quality-gate.md` "Mark Step Complete" Branch A, which persists `head_at_completion` on the success path.

This makes finalize safe to interrupt and re-enter — completed work is preserved, failed work gets a retry, never-run work runs for the first time, and a HEAD-dependent step whose validated tree has been superseded is re-decided rather than skipped on a stale record. Whether that re-decision re-fires the step or preserves its verdict is the verdict-currency classifier's call (Step 3), not an unconditional re-fire. There is no separate "resume" mode; every Phase 6 entry is implicitly resumable.

In-step state checks (consulted by individual standards docs after dispatch — these guard idempotent operations, not skip activation):

1. **Uncommitted changes?** `git status --porcelain` — the dispatcher's commit instrumentation (item 5f) commits any `mutates_source: true` step's output before the `push` barrier runs, so `push` asserts a clean tree and pushes.
2. **PR exists?** `ci pr view` — `status: success` → `create-pr` re-uses the existing PR.
3. **Plan complete?** `manage-status read` — `current_phase: complete` → finalize has nothing to do; return immediately.

---

## Standards (Load On-Demand)

| Standard | Step Name | Purpose |
|----------|-----------|---------|
| `standards/finalize-step-sync-baseline.md` | `default:finalize-step-sync-baseline` | Early baseline rebase — `baseline-reconcile --no-emit` classify + `worktree-rebase-to` onto `origin/{base_branch}` at the start of finalize (no force-push, no `ci wait` at this order); `auto_rebase_threshold`-gated |
| `workflow/functional-review.md` | `default:functional-review` | Functional review — every outline deliverable and success criterion graded against evidence, unrequested changes and false self-reports audited; a separately dispatched verifier accepts or rejects the verdict |
| `workflow/code-review.md` | `default:code-review` | Code review — every changed file judged against the resolved domain review rules, the code-review spine and the project's conventions; a separately dispatched verifier accepts or rejects the findings |
| `standards/review-rubric.md` | — | Shared grading, citation forms, loop-back targets, verifier questions and the delta-then-closing-round rule for both review steps |
| `standards/push.md` | `default:push` | Pure push barrier — freshness precondition + workflow-integration-git push (no commit logic; the dispatcher's instrumentation owns commits) |
| `workflow/create-pr.md` | `default:create-pr` | PR existence check, body generation, CI pr create |
| `standards/ci-verify.md` | `default:ci-verify` | Inline deterministic executor (`scripts/ci_verify.py`) — green CI that passes the truthful-green gate marks done with zero dispatch; red CI classifies failures into the multi-failure-mode taxonomy, files one triage finding per failing check, and returns the single `ci-verify` producer needs-triage signal |
| `standards/architecture-refresh.md` | `default:architecture-refresh` | Tier-0 deterministic `architecture discover --force --apply plan` gated on its attribution verdict, with `diff-modules --pre-ref origin/main` scoping the `chore(architecture)` commit; Tier-1 LLM re-enrichment with `prompt`/`auto`/`disabled` modes; respects `architecture_refresh.tier_0` / `tier_1` run-config knobs and `change_type ∈ {bug_fix, verification}` shortcut |
| `../automatic-review/SKILL.md` | `plan-marshall:automatic-review` | Review-bot comment FIND (per-signal review-arm gate; file `pr-comment` findings); the unified wait-region triage consumes them. Architectural flow: [`findings-pipeline.md`](../ref-workflow-architecture/standards/findings-pipeline.md) |
| `workflow/sonar-roundtrip.md` | `default:sonar-roundtrip` | Sonar FIND (fetch new-code issues, file `sonar-issue` findings); the unified wait-region triage consumes them. Architectural flow: [`findings-pipeline.md`](../ref-workflow-architecture/standards/findings-pipeline.md) |
| `workflow/lessons-capture.md` | `default:lessons-capture` | manage-lesson add command |
| `workflow/adr-propose.md` | `default:adr-propose` | manage-adr create command — propose ADRs from plan decisions (advisory, dispatcher-gated) |
| `standards/branch-cleanup.md` | `default:branch-cleanup` | Branch cleanup with user confirmation — PR mode (merge + CI) or local-only (switch + pull) |
| `standards/record-metrics.md` | `default:record-metrics` | Record final plan metrics before archive |
| `standards/finalize-step-print-phase-breakdown.md` | `default:finalize-step-print-phase-breakdown` | Optional override mode: capture Phase Breakdown table for the renderer (replaces per-step [OK] block) |
| `standards/archive-plan.md` | `default:archive-plan` | Archive the completed plan |
| `standards/output-template.md` | — | Renderer specification for the five-block final output template (Step 4) |
| `standards/required-steps.md` | — | Canonical list of steps enforced by the `phase_steps_complete` handshake invariant |
| `standards/source-edit-pushability.md` | — | General contract for finalize steps that edit source: a source-editing step MUST run pre-merge so its edit is pushable and CI-covered; a step that discovers an edit only post-merge MUST emit an explicit follow-up artifact, never silently revert |
| `standards/validation.md` | — | Configuration requirements, error scenarios |
| `standards/lessons-integration.md` | — | Conceptual guidance on lesson capture |

---

## Templates

| Template | Purpose |
|----------|---------|
| `templates/pr-template.md` | PR body format |

---

## Scripts

| Script | Notation | Purpose |
|--------|----------|---------|
| `scripts/ci_verify.py` | `plan-marshall:phase-6-finalize:ci_verify` | Inline deterministic `default:ci-verify` executor — green CI that passes the truthful-green gate marks the step done with zero dispatch; red CI classifies failures and returns the single `ci-verify` producer needs-triage signal |
| `scripts/ci_complete_precondition.py` | `plan-marshall:phase-6-finalize:ci_complete_precondition` | Resolver for the `requires: [ci-complete]` frontmatter precondition, with a per-HEAD cache and a foreground-window clamp |
| `scripts/derive_gate_bundles.py` | `plan-marshall:phase-6-finalize:derive_gate_bundles` | Derives the unique bundle set the pre-push quality gate runs over, from the live footprint |
| `scripts/review_commitments.py` | `plan-marshall:phase-6-finalize:review_commitments` | Reconciles a simplify pass's deletions against the review commitments made earlier in the SAME finalize run — reports conflicts, gates nothing |
| `scripts/review_support.py` | `plan-marshall:phase-6-finalize:review_support` | Deterministic halves of the functional and code reviews: per-deliverable attribution with unrequested-change candidates and delta-round selection (`attribution`), the reviewed domain set with provenance (`domains`), verdict validation that derives the grading, loop-back target, `may_close` and the recorded facts (`validate`), the sealed-verdict writer (`author-verdict`), the frozen Done-when criteria still open — the standing finalize triage source (`open-criteria`), whose one reader the completion gate imports directly — the changed tests whose assertions the branch removed or filtered (`test-integrity`), and the accepted-scope writer for an operator-requested change (`accept-scope`); the blocking line it applies is stated in [`standards/review-rubric.md`](standards/review-rubric.md). Private modules it is built from: `_review_support_attribution.py` owns attribution and the domain set, `_review_support_validate.py` owns verdict validation and grading, and `_review_support_integrity.py` owns test-integrity detection |
| `scripts/pr_intent_section.py` | `plan-marshall:phase-6-finalize:pr_intent_section` | Renders the distilled `## Intent` section into the generated PR body — owns the character budget and its visible truncation, and omits the section entirely (heading included) when the plan has no outline intent |
| `scripts/post_run_source_guard.py` | `plan-marshall:phase-6-finalize:post_run_source_guard` | Runtime tracked-source guard for the `post_run_review` band (item 5f sub-item 0) — reports dirty TRACKED paths (source, or a tracked `.plan/` config/descriptor) left by a step that declared `mutates_source: false`; the `.plan/` exemption is keyed on git trackedness, not the path prefix; publishes the examined population (`considered_paths` / `exempted_paths` / `offending_paths`); advisory and non-blocking (always exits 0) |
| `scripts/verdict_currency.py` | `plan-marshall:phase-6-finalize:verdict_currency` | Classifies whether a HEAD advance invalidates a head-dependent step's recorded verdict, by diffing the recorded SHA's tree against the live HEAD over the step's declared `verdict_inputs` surface; fails closed to `invalidated` on every uncertainty (`classify`). Its read-only `changed-paths` verb lists the paths that differ between a step's own recorded `head_at_completion` and the live HEAD, through the same tree-difference derivation |
| `scripts/foreign_pr_gate.py` | `plan-marshall:phase-6-finalize:foreign_pr_gate` | Pre-archive foreign-PR landing gate — refuses to archive while any *foreign* deliverable's change is `pushed_no_pr` (committed and pushed to a branch no PR carries). Consumes deterministic signals, never artifact prose — its population and exclusion reporting are specified in [`standards/archive-plan.md`](standards/archive-plan.md) § "Pre-Archive Foreign-PR Landing Gate". Returns `clear` / `blocked` / `error`; fails CLOSED, so unreadable evidence stops the archive exactly as `blocked` does |
| `scripts/pre_merge_gate.py` | `plan-marshall:phase-6-finalize:pre_merge_gate` | Pre-merge gate that owns the merge dispatch for `default:branch-cleanup` — proves five invariants in order (this plan holds the merge mutex; the finalize step sequence below `branch-cleanup` is complete; the `6-finalize` blocking-findings store is clean through the `phase_handshake findings-check` handler; the merge candidate is the HEAD the head-dependent gates validated; every required reviewer's participation is proven) and, only then, issues the routed merge verb (`ci pr safe-merge` or `ci pr merge-queue`). Any failed invariant returns `dispatched: false` and merges nothing: `merge_lock_not_held`, `merge_earlier_step_unrecorded`, `blocking_findings_present` / `query_failed`, `merge_candidate_not_gated`, `merge_participation_unproven`. See [`standards/branch-cleanup.md`](standards/branch-cleanup.md) § "Merge routing (`use_merge_queue`)" |

## Canonical invocations

The canonical argparse surface for `ci_complete_precondition.py`, `pr_intent_section.py`, `post_run_source_guard.py`, `pre_merge_gate.py`, `review_commitments.py`, `review_support.py` and `verdict_currency.py`. The plugin-doctor `missing-canonical-block` rule checks that this section is PRESENT, matching its heading only — the body is never read; `manage-invocation-invalid` derives its accept-set from a live `--help` walk rather than from this section. Consuming docs xref this section by name instead of restating the command inline. See [`pm-plugin-development:plugin-script-architecture` cross-skill-integration.md](../../../pm-plugin-development/skills/plugin-script-architecture/standards/cross-skill-integration.md) § "Script invocation in documentation".

### ci_complete_precondition — resolve

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:ci_complete_precondition resolve \
  --plan-id PLAN_ID --worktree-path WORKTREE_PATH --pr-number PR_NUMBER \
  [--timeout TIMEOUT] [--mode {strict,consume-failures}] [--signal-arm {ci,review,sonar}]
```

### pr_intent_section — render

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:pr_intent_section render \
  --plan-id PLAN_ID --draft-path DRAFT_PATH --body-path BODY_PATH
```

### post_run_source_guard — check

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:post_run_source_guard check \
  --step-id STEP_ID --project-dir MAIN_CHECKOUT
```

`--project-dir` is required and takes the MAIN CHECKOUT — it carries no default
because every caller runs after `default:branch-cleanup` removed the worktree,
so a cwd default would silently observe a deleted tree.

### pre_merge_gate — merge

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:pre_merge_gate merge \
  --plan-id PLAN_ID --pr-number PR_NUMBER --route {safe-merge,merge-queue} \
  --project-dir PROJECT_DIR [--conflict-merge-route {safe-merge,merge-queue,stop}] \
  [--strategy {squash,merge,rebase}] [--delete-branch] [--admin-merge-on-stuck-state]
```

`--strategy` is required on the `safe-merge` route; `--strategy`, `--delete-branch`
and `--admin-merge-on-stuck-state` are refused on the `merge-queue` route. When
`--conflict-merge-route` is supplied, `--route` must equal it and a `stop` outcome
refuses the dispatch. These rules are enforced by the gate itself, not by argparse:
a call that breaks one returns exit `0` with an invocation refusal. Only a call
argparse cannot parse (a missing required flag, a value outside a `choices` set)
exits `2` with no TOON — a STOP, see `branch-cleanup.md`. Branch on `dispatched`
first, then on `refusal_category`. `dispatched: false` with
`refusal_category: invocation` is a malformed call (`strategy_required`,
`flag_not_applicable_to_route`, `unknown_route`, `unknown_conflict_merge_route`,
`route_contradicts_conflict_gate`): nothing was evaluated or merged, and re-issuing
the same call refuses again, so STOP. `dispatched: false` without that field carries the findings refusal
(`blocking_findings_present`, `query_failed`, …) and nothing was merged. `true`
carries the routed verb's payload verbatim plus `findings_gate: clean`.
`--plan-id` scopes the manifest read, the per-step `assert-step-recorded` calls and the findings check, and is never forwarded to the CI router.

### verdict_currency — classify

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:verdict_currency classify \
  --step STEP --head-at-completion HEAD_AT_COMPLETION \
  [--worktree-path WORKTREE_PATH] [--live-head LIVE_HEAD]
```

`--live-head` is resolved from `git -C {worktree-path} rev-parse HEAD` when omitted.
The command always exits `0` — an `invalidated` verdict is a normal answer, not an
error — so the caller branches on the returned `verdict` field, never on the exit
code. See [`standards/verdict-currency.md`](standards/verdict-currency.md) for the
model this verb serves.

### verdict_currency — changed-paths

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:verdict_currency changed-paths \
  --plan-id PLAN_ID --step STEP [--worktree-path WORKTREE_PATH]
```

Read-only. Reads the step's `6-finalize` record from the plan's status and lists
the paths that differ between its `head_at_completion` and the live HEAD — the
same tree difference `classify` computes. `--worktree-path` defaults to `.`.

Read `outcome` before anything else; `changed_paths` is present on `computed`
ONLY, where an empty list means the two trees are equal on every path:

| `outcome` | Meaning | `changed_paths` |
|-----------|---------|-----------------|
| `computed` | The difference was computed. | present (may be empty) |
| `first_firing` | The status holds no record for the step; `recorded_head: none`. | absent |
| `last_firing_not_done` | A record exists but its outcome is not `done`, or it carries no `head_at_completion`. | absent |
| `diff_unavailable` | The live HEAD is unresolvable, the recorded commit is unreachable, or git failed. | absent |

The three non-`computed` outcomes compared nothing, so an absent key is never
read as an empty list. Every payload also carries `step`, `recorded_head` and
`live_head`, plus `recorded_facts` — the record's `facts` map — when the record
has one. An unreadable status or an unknown plan returns `status: error` with a
named `error`. The command exits `0` on every outcome, so the caller branches on
`status` and then `outcome`, never on the exit code.

### review_commitments — reconcile

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:review_commitments reconcile \
  --plan-id PLAN_ID --diff-file DIFF_PATH
```

`--diff-file` takes a path to a unified diff of the simplify pass's own edits — the
`git diff` over the worktree BEFORE the dispatcher's commit instrumentation commits
them. Read from a file rather than stdin so the invocation stays one Bash call with
no shell plumbing.

Returns `verdict: clear | conflict` plus one `conflicts[]` record per deletion that
removes a line the review process committed to earlier in the same run. It reports
and never decides: the envelope carries `proves: removal_conflict_only` and
`gates_merge: false` in as many words, and no caller may read a conflict as a merge
verdict. Two undetermined states fail CLOSED to a conflict rather than to silence —
an untriaged (`pending`) finding, whose disposition nobody has decided yet, and a
finding with a path but no line anchor, which binds its whole file. An error return
carries NO `verdict` field, so a crashed reconciliation reads as UNKNOWN rather than
as a clear pass. See
[`standards/finalize-step-simplify.md`](standards/finalize-step-simplify.md)
§ "Reconcile against the run's review commitments".

### review_support — attribution

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:review_support attribution \
  --plan-id PLAN_ID [--delta-step DELTA_STEP]
```

Read-only. Per outline deliverable it returns one `deliverables[]` row carrying
`attribution_source: ledger | declared_only`; a `declared_only` row names its
`reason` — `no_ledger_rows`, `deliverable_id_absent`, `commit_not_on_branch` (the
normal case after a rebase rewrote the SHAs) or `branch_unresolved`. `files[]`
lists each deliverable's code set — its declared write set plus the files the
change ledger's on-branch `kind=change` rows attribute to it — with each path's
`origin`. `unrequested_candidates` lists the realized-footprint files no
deliverable owns; it is ABSENT, never empty, when the footprint could not be
derived (`footprint_source: unresolved`).

With `--delta-step`, the round is anchored on that step's recorded completion
(the same tree difference `verdict_currency changed-paths` computes):
`round_kind: delta` keeps only the deliverables whose code set intersects the
changed paths, and `round_kind: full` is returned when the outcome is
`first_firing`, `last_firing_not_done` or `diff_unavailable`. Without the flag the
round is `full` (`round_reason: no_delta_step`).

### review_support — domains

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:review_support domains \
  --plan-id PLAN_ID
```

Read-only. Returns the union of the plan's `references.json` `domains` and every
configured skill domain whose `file_globs` match the realized footprint, each row
carrying `provenance: declared | footprint | both`. The footprint is read by the
script itself, so no path is interpolated into a command line. When neither the
live worktree diff nor the captured `references.realized_footprint` can be read,
the verb fails closed with `status: error` and `error: footprint_unresolved`
rather than answering with the declared domains alone.

### review_support — validate

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:review_support validate \
  --plan-id PLAN_ID --kind {functional,code} --verdict-file VERDICT_FILE \
  [--verifier-file VERIFIER_FILE]
```

Checks the author's JSON verdict against the schema documented in the script's
module docstring and grades it on the blocking line of
[`standards/review-rubric.md`](standards/review-rubric.md). A `met` criterion
without evidence is rewritten to `unevidenced` and listed under `rewrites`; an
uncited code finding is listed under `rejected_findings`. A verdict with a schema
error or a rejected finding returns `valid: false` with `may_close: false` and
carries no `facts`, `findings` or `loop_back_target`. A valid verdict returns the
graded `findings[]`, `loop_back_target` (`5-execute` when any blocking finding is an
implementation gap, `6-finalize` when every one is a correction, `none` without a
blocking finding), `may_close` (no blocking finding AND a verifier answer of
`accepted`) and the `facts` the step records. `verifier` is `accepted` when the
verifier answered `grading_supported: true` — a `may_close: false` answer on a
round with a blocking finding is the expected answer, not a refusal — and
`declined` when it rejected the grading or refused closure on a round without a
blocking finding. An unreadable verdict file or a
missing outline returns `status: error`. The command exits `0` on every outcome.

## Related

| Resource | Purpose |
|----------|---------|
| [references/workflow-overview.md](references/workflow-overview.md) | Visual diagrams: 6-Phase Model and Shipping Pipeline |
| `plan-marshall:persona-plan-marshall-agent` | Bash safety rules, tool usage patterns |
| `plan-marshall:workflow-integration-git` | Commit, push workflow |
| `plan-marshall:tools-integration-ci` | PR operations, CI status |
| `plan-marshall:workflow-integration-github` | CI monitoring, review handling (GitHub) |
| `plan-marshall:workflow-integration-sonar` | Sonar quality gate |
| `plan-marshall:phase-5-execute` | Loop-back target for fix task execution |
| `plan-marshall:manage-lessons` | Lessons capture |

### Phase-boundary metric bookkeeping

Phase finalization has no "next phase" — it closes the plan. The fused
`manage-metrics phase-boundary` subcommand therefore does NOT apply at this
boundary. The closing sequence (`end-phase 6-finalize` → `enrich` →
`generate`) lives in `standards/record-metrics.md` and remains a three-call
sequence by design. The fused `phase-boundary` call is only used at
inter-phase transitions (`1-init → 2-refine` … `5-execute → 6-finalize`),
recorded by the orchestrator workflows.
