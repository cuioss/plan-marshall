---
name: plan-marshall-phase-5-execute
description: "Execute phase skill for plan management. Manifest-driven task runner that executes tasks from TASK-*.json files sequentially and runs the per-deliverable plus end-of-phase verification sweep from manifest.phase_5.verification_steps."
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: plan-marshall
  skill: phase-5-execute
  implements: plan-marshall:extension-api/standards/ext-point-execution-context-workflow
---

# Phase Execute Skill

**Role**: DUMB TASK RUNNER that executes tasks from TASK-*.json files sequentially.

**Execution Pattern**: Locate current task → Execute steps → Mark progress → Next task

**Phase Handled**: execute

## Foundational Practices

```text
Call the `view_file` tool on `plan-marshall-persona-plan-marshall-agent/SKILL.md` before continuing.
```

A foundational skill that cannot be loaded **aborts this phase** with a structured error — never skipped, never downgraded to a warning. The rule and its rationale live in [`ref-workflow-architecture/standards/agents.md`](../ref-workflow-architecture/standards/agents.md) § "Foundational Skills: load or fail closed".

## Enforcement

> **Shared lifecycle patterns**: See [phase-lifecycle.md](../ref-workflow-architecture/standards/phase-lifecycle.md) for entry protocol, completion protocol, and error handling convention.

**Execution mode**: DUMB TASK RUNNER — locate task, execute steps, mark progress, next task. Follow workflow steps sequentially.

**Prohibited actions:**
- Never access `.plan/` files directly — use manage-* scripts via Bash (Edit/Write tools trigger permission prompts on `.plan/` directories)
- Never skip the phase transition — use `manage-status transition`
- Never improvise script subcommands — use only those documented below
- Never target file paths outside the active git worktree.
- Never stop to ask the user "should I run the integration/e2e tests?" — every entry in `manifest.phase_5.verification_steps` runs automatically. The manifest is the single authority for which verification steps fire; the composer already footprint-gated and resolvability-skipped each entry at compose time, so there is no per-run human decision about whether to run a given canonical verify step.

**Constraints:**
- Strictly comply with all rules from persona-plan-marshall-agent, especially tool usage and workflow step discipline

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

Two obligations this phase carries at its own call sites:

- On phase entry (Step 4), resolve the active worktree absolute path and surface it as a `[STATUS]` work-log line so it stays visible in model context throughout the run.
- Every subagent dispatch (Task / Skill / execution-context invocation) MUST pass `plan_id` as an input parameter to satisfy the subagent's Input Contract (e.g., `execute-task`, `execution-context`). Under the cwd-pinned model the worktree binding is inherited via the pinned cwd, not forwarded per call — subagents resolve `.plan/` cwd-relatively. A short reminder header MAY be embedded (see **Dispatch Protocol** below); it is a salience reminder, not a path-routing mechanism.

See `workflow-integration-git/standards/worktree-handling.md` for the worktree-specific application of this rule (path convention, never-edit-main-checkout invariant, cwd-pinned dispatch inheritance, `--plan-id`/`--project-dir` escape-hatch contract).

## Phase-Entry Worktree Assertion

The Phase Entry Protocol's `phase_handshake verify --phase {previous_phase_key} --strict` call (see [`ref-workflow-architecture/standards/phase-lifecycle.md`](../ref-workflow-architecture/standards/phase-lifecycle.md#phase-handshake-verify-phases-2-6)) asserts the worktree-resolution contract before any phase-5-execute work begins: when `metadata.use_worktree==true`, `metadata.worktree_path` MUST be non-empty AND filesystem-resolvable (the directory exists AND `git -C {path} rev-parse --show-toplevel` returns the same canonical path). When the assertion fails, the script returns `status: error, error: worktree_unresolved` and (under `--strict`) exits 1 — phase entry refuses to advance until the persisted metadata is repaired. Plans with `metadata.use_worktree==false` skip the assertion (main-checkout flow). The assertion fires uniformly at every phase boundary; see deliverable 8 in the originating lesson plan for the full contract.

**Phase 5 is the materialization phase.** Phases 1–4 only *declare* the worktree intent (`metadata.use_worktree`, written by `phase-1-init`); the feature branch is not recorded early — Step 2.5 below is the single point where the worktree directory and feature branch are actually created on disk, deriving the branch as `feature/{plan_id}` and persisting `metadata.worktree_branch` then. **Step 2.5 is unconditional and runs BEFORE the `early_terminate` short-circuit evaluation (Step 2.6 below).** Hoisting Step 2.5 above the short-circuit guarantees that `metadata.worktree_path` is always backfilled regardless of the manifest's `early_terminate` flag — otherwise an analysis-only plan that the composer marks `early_terminate=true` would transition to finalize without ever populating the worktree path, and the `phase_handshake verify` assertion at the 5→6 boundary would fail with `worktree_unresolved`. This ordering rules out an early-terminate path that transitions to finalize without ever populating the worktree path. Re-entry semantics: when phase-4-plan's capture ran without a populated `metadata.worktree_path` (because Step 2.5 had not yet executed), the `phase_handshake verify --phase 4-plan --strict` call MUST tolerate the still-empty value at phase-5 entry, then Step 2.5 populates `worktree_path` in both `references.json` and `status.metadata` before any task dispatch. On every subsequent phase-5 re-entry (orchestrator re-dispatch), Step 2.5's idempotence guard observes the populated `worktree_path` and short-circuits — no re-creation, no duplicate `git checkout -b`.

## Dispatch Protocol (cwd-Pinned Inheritance)

Under the move-based, cwd-pinned model (ADR-002), the worktree binding is carried by the **pinned current working directory**, not by per-call path forwarding. Step 2.5 pins the orchestrator's cwd to the worktree root after `prepare_execute.py` moves the plan directory and the executor in; every subprocess spawned and every subagent dispatched inherits that cwd, and `.plan/` resolution is cwd-relative (`file_ops.get_base_dir()` walks up to the nearest ancestor containing `.plan/local`). A dispatched subagent therefore resolves the worktree-resident state without being told a path. See [`../tools-script-executor/standards/cwd-policy.md`](../tools-script-executor/standards/cwd-policy.md) for the single cwd-unchanged invariant — it is not restated here.

**Consequence for dispatch**: subagents do NOT forward `--plan-id` or `--project-dir` to working-tree-touching scripts for path resolution — the inherited pinned cwd binds them. The only structured input a dispatched workflow takes is `plan_id` as the *plan-identifier* prompt-body field (selecting which plan's metadata to operate on; unrelated to cwd binding), per the dispatched workflow's own Input Contract (`execute-task`, the per-phase workflow doc loaded by `execution-context-{level}`).

When the plan runs in an isolated worktree (see the `[STATUS] Active worktree` work-log line from Step 4), a short reminder header MAY be embedded as the first lines of the dispatch prompt to keep the never-edit-main-checkout invariant salient through free-form delegation:

```text
WORKTREE: cwd is pinned to this plan's worktree (ADR-002 cwd-pinned model).
Resolution is cwd-relative — do NOT forward a worktree path; do NOT pass --project-dir.
All Edit/Write/Read tool calls and tool invocations (git, mvn, npm) operate against the pinned cwd.
NEVER edit the main checkout. See tools-script-executor/standards/cwd-policy.md.
```

The header is a **reminder, not a path-routing mechanism** — the binding holds whether or not the header is present, because cwd-pinning carries it. The worktree absolute path MUST NOT appear in dispatch prompts. `--project-dir <abs>` survives only as the **escape hatch** for callers invoked outside a pinned-cwd context (post-worktree-removal cleanup, fixture-driven test invocations); it MUST NOT be forwarded inside a phase-5+ pinned-cwd dispatch. The complete contract — cwd-pinned inheritance, the merge-lock exception, and the `--plan-id`/`--project-dir` three-state escape-hatch binding — is documented in `workflow-integration-git/standards/worktree-handling.md` § Dispatch Protocol and `../tools-script-executor/standards/cwd-policy.md`.

The `[STATUS] Active worktree: ...` work-log line is the observability signal that the worktree was materialized and cwd was pinned. Child agents inherit the same pinned cwd and MUST NOT re-derive or forward a worktree path into any further dispatch.

This applies to every dispatch in the execution loop, including (but not limited to) **Step 6 (Execute Steps)** task dispatches and **Step 9 (Independent Change Verification)** subagent invocations.

See `standards/operations.md` for the complete set of dispatch pattern templates and `workflow-integration-git/standards/worktree-handling.md` for the worktree-specific application of this rule.

### Common anti-patterns to avoid (mirrored from persona-plan-marshall-agent)

Each Bash tool call dispatched during execute must contain exactly ONE command. Never combine with newlines, `&`, `&&`, `;`, or inline env-var assignment of the form `VAR=val cmd`. The `VAR=val cmd` shape combines the assignment and the command into one shell argument, which trips the host platform's permission UI and obscures the env-var contract by hiding the variable inside the command line rather than declaring it explicitly.

**Anti-pattern**: `MY_VAR=value python3 some_command.py ...`

**Safe alternative (option A)** — Pass the value as a flag arg:

`python3 some_command.py ... --my-var value`

**Safe alternative (option B)** — Set the env var in the command's invocation header (e.g., a separate `env MY_VAR=…` line, NOT inline) before launching the bash command, or define the value as a Python module-level constant lookup inside the script itself.

See [`persona-plan-marshall-agent` Hard Rules](../persona-plan-marshall-agent/SKILL.md#bash-one-command-per-call) for the authoritative source.

## cwd for `.plan/execute-script.py` calls

> `manage-*` scripts (Bucket A) resolve `.plan/` via `git rev-parse --git-common-dir` and work from any cwd. Build / CI / Sonar scripts (Bucket B) bind to a working tree via `--plan-id` when a worktree is active. See `plan-marshall:tools-script-executor/standards/cwd-policy.md` for the Bucket A/B split and `workflow-integration-git/standards/worktree-handling.md` for the worktree-specific application of this rule.

---

## Standards (Load On-Demand)

### Workflow
```text
Read standards/workflow.md
```
Contains: Task execution pattern, phase transition, auto-continue behavior

### Operations
```text
Read standards/operations.md
```
Contains: Delegation patterns for builds, quality checks, PR creation

### Recovery Patterns
```text
Read standards/recovery.md
```
Contains: First-line response to mid-plan `origin/main` advances — stash + merge + pop, with works/does-not-work conditions and rationale vs rebase; plus the `partial_envelope` classification and the batch remedy for a task over a large file that exhausts its envelope.

### Coverage Contract (per-task scope × thoroughness)
```text
Read ../persona-plan-marshall-agent/standards/thoroughness.md
```
Contains: the *scope × thoroughness* coverage contract each task body honors at its execution coverage point — the thoroughness ladder (T1–T5), the scope ladder, the grade-to-the-floor rule, and the coupling constraint `reject thoroughness ≥ T4 ∧ scope < component`. Per-task work covers its declared cell; the floor-graded self-report states asked-for vs achieved.

---

## Dispatched workflows vs inline steps

**This document IS the phase-5 envelope workflow.** The orchestrator's Execute-phase dispatch (see [`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "Execute Phase") MUST wire its `workflow:` field to `plan-marshall:phase-5-execute/SKILL.md` — THIS runner, which drives the envelope task loop and LOADS `execute-task` in-context per task. The `execution-context` dispatcher **executes the `workflow` doc**; the `skills[]` list is loaded only for context. Wiring the `workflow:` field to `plan-marshall:execute-task/SKILL.md` (the single-task runner that returns `next_action: task_complete` after ONE task) is the dispatch defeat: the leaf then runs exactly one task and echoes `task_complete`, forcing the orchestrator into a wasteful per-task re-dispatch loop. `execute-task` appears in `skills[]` because THIS workflow loads it in-context per task — never as the dispatched `workflow`.

**One-context-per-phase invariant (durable contract).** A core phase completes in exactly ONE `execution-context` dispatch per envelope group — precisely `envelope_count` dispatches (typically 1, and NEVER one dispatch per task). The bin-packer pre-computed the envelope grouping at plan time; the executor drives its whole assigned `envelope_id` group to exhaustion inside a single dispatch, yielding only at the four sanctioned TASK-boundary points (`budget_yield` / `verification_handback` / `triage_required` / `baseline_drift`). The only sanctioned sibling dispatches OUT of this envelope are the ones the main-context orchestrator owns (the `verification-feedback` triage and the adversarial validators) — the leaf returns a signal, it never dispatches. Returning a bare `task_complete` echo while pending same-envelope tasks remain is the **`task_complete_returned_verbatim`** defect (see § "Forbidden: agent-initiated checkpoints"): it collapses the envelope loop into a per-task re-dispatch and is a control-flow violation, NOT a legitimate yield.

This phase dispatches under one role key: **`phase-5-execute`** (resolves through `phase-5-execute.default`). The dispatch unit is **envelope-bounded** — explicitly NEITHER per-task NOR per-deliverable. The continue-vs-yield decision is **pre-computed at plan time**: phase-4-plan's bin-packer (`manage-tasks pack-envelopes`) groups tasks into execution envelopes in `depends_on` order under `per_envelope_budget_tokens`, stamps each task with an `envelope_id`, and records `envelope_count` in the manifest. The orchestrator then dispatches ONE `execution-context` envelope per `envelope_id` group (exactly `envelope_count` dispatches), passing each its assigned `envelope_id`; the dispatched executor runs **only the tasks whose `envelope_id` matches its assigned group** and yields when its group is exhausted — a trivial countable "is the next pending task in MY envelope?" equality check with **NO runtime cost-summing, NO threshold evaluation, NO self-measurement** (the subagent cannot measure its own mid-turn context usage; only the orchestrator sees post-return `<usage>`, which it feeds back to recalibrate the size→token table). Per task the envelope LOADS the unified `execute-task` skill in-context as a `Skill:` with the task-declared skill list as runtime input — leaf-legal in-context skill loading per [`persona-plan-marshall-agent`](../persona-plan-marshall-agent/SKILL.md), explicitly NOT a per-task `Task:` subagent dispatch. The envelope yields to the orchestrator — which then re-dispatches the next envelope group — only at one of four TASK-boundary re-dispatch points: (a) envelope-group exhaustion (the next pending task's `envelope_id` differs from the assigned group → a `budget_yield` decision is logged and a wrapped terminal TOON is returned); (b) an orchestrator-tier build hand-back (`verification_handback: true` beside a non-empty `pending_verify_steps[]`); (c) `triage_required` (Step 11/11b verify / quality-gate failure); (d) `baseline_drift`. It is NOT one envelope per task and NOT one envelope per deliverable. Deliverable boundaries govern the COMMIT + FOCUSED-BUILD points only — the Step 10 Per-Deliverable Chain-Tail (an unconditional per-deliverable commit, plus a focused per-module build) is a **sub-event that fires within OR across envelopes, decoupled from where the budget sentinel yields, and is NOT a dispatch boundary**; because the sentinel yields at TASK boundaries (between `finalize-step` and the next `manage-tasks next`), a mid-deliverable yield is normal and lossless (`finalize-step` persists in-flight task state, and the Step 10 chain-tail commit still fires whenever the run reaches it, regardless of which envelope gets there). This per-task body runs as a **leaf** inside the `execution-context` envelope — it cannot itself issue a `Task:` dispatch (see [`ref-workflow-architecture/standards/agents.md`](../ref-workflow-architecture/standards/agents.md), the canonical leaf/dispatch-topology contract). The built-in verification steps (the single parameterized `default:verify:{canonical}` step) stay inline as pure build invocations — no LLM judgement, no envelope. Step 9 independent change verification stays inline (three deterministic re-checks: git-diff empty-test, obfuscation-pattern grep, exit-code compare). Steps 11 and 11b detect the test-failure / lint-issue, persist each finding to the per-plan Q-Gate store (`manage-findings qgate add` — a script call, legal inside a leaf), then **return a `triage_required` signal to the main-context orchestrator**; the orchestrator owns the **`verification-feedback`** dispatch (`--phase phase-5-execute --role verification-feedback`, `producer=build-runner`) and consumes its return to drive the fix-task / suppress / accept branch. The leaf never dispatches `verification-feedback` itself. For the rationale see [dispatch-granularity.md](../extension-api/standards/dispatch-granularity.md) § 2, § 4 (Heuristic 3 — per-iteration `Task:` dispatch only when models differ OR iterations parallelise; the budget-bounded task loop is the iterate-in-context application), and § 5.1 (script over dispatch; phase-scoped resolution + producer-mode bundling).

## Execution Loop

### Step 1: Get Routing Context (Once at start)

Get current phase, skill routing, and progress in a single call:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status get-routing-context \
  --plan-id {plan_id}
```

Returns:
```toon
status: success
plan_id: {plan_id}
current_phase: 5-execute
skill: plan-marshall:phase-5-execute
skill_description: Execute phase skill for task implementation
total_phases: 4
completed_phases: 2
phases:
- init: complete
- refine: complete
- execute: in_progress
- finalize: pending
```

Use `current_phase` for logging, `skill` for dynamic routing, and `completed_phases/total_phases` for progress display.

### Step 2: Read Execution Manifest (Once at start)

**Read the execution manifest** — the manifest is the single source of truth for which Phase 5 verification steps fire. It is composed by `phase-4-plan` Step 8b and stored at `.plan/local/plans/{plan_id}/execution.toon`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  read --plan-id {plan_id}
```

Extract `phase_5.early_terminate` (bool), `phase_5.verification_steps` (list[string]), and `phase_5.step_execution_tier` (list of `{step_id, tier}` records) from the output. **Do NOT evaluate `early_terminate` yet** — Step 2 only reads the manifest and caches the values. Step 2.5 (worktree materialization) MUST run before the `early_terminate` short-circuit fires, so the short-circuit evaluation is deferred to Step 2.6 below.

The verification steps to execute at end of phase come from `phase_5.verification_steps` — this **replaces** today's lookup of `marshal.json`'s `phase-5-execute.steps`. The list is consumed by Step 11b (Final Quality Sweep) and the verification dispatch loop. See **Verification Step Types** below for dispatch rules. Each verification step's runnability is governed by the `execution_tier` the leaf resolves LIVE when it runs that step; the cached `phase_5.step_execution_tier` entry is the advisory compose-time expectation — see **Per-step `execution_tier` (advisory compose-time stamp; live resolve routes)** below.

The step IDs in the manifest are **bare** — `cmd_compose`'s boundary normalization strips only the leading `default:` prefix, so a built-in canonical-verify step appears as `verify:{canonical}` (e.g., `verify:quality-gate`, `verify:module-tests`, `verify:coverage`). Translate them to the `default:` prefixed names used by the Built-in Step Dispatch Table by prepending `default:` for built-in steps — e.g., `verify:quality-gate` → `default:verify:quality-gate`. Steps that already contain `:` beyond the `verify:` segment for project/skill steps (a `project:` or `bundle:skill` prefix) are passed through verbatim.

---

## Verification Step Types

The `phase_5.verification_steps` list from the manifest contains verification step references. Three step types are supported, distinguished by prefix notation (same model as phase-6-finalize):

| Type | Notation | Resolution |
|------|----------|------------|
| **built-in** | `default:` prefix (e.g., `default:verify:quality-gate`) | Execute built-in verification command (see dispatch table) |
| **project** | `project:` prefix (e.g., `project:verify-step-lint`) | `Skill: {notation}` with interface contract |
| **skill** | fully-qualified `bundle:skill` (e.g., `my-bundle:my-verify-step`) | `Skill: {notation}` with interface contract |

**Type detection logic**:
- Starts with `default:` -> built-in type (strip prefix, execute built-in command)
- Starts with `project:` -> project type
- Contains `:` (other) -> fully-qualified skill type

Each verify step declares an `order: <int>` value in its authoritative source — frontmatter on built-in standards docs (`standards/{name}.md`), frontmatter on project-local `SKILL.md` for `project:` steps, and the return-dict `order` field for extension-contributed skills. `marshall-steward` sorts the `steps` list by this value when writing it to `marshal.json`. This skill iterates the list as written and does NOT re-sort or validate `order` at runtime — the persisted order is the runtime order.

### Built-in Step Dispatch Table

| Step Name | Action | Description |
|-----------|--------|-------------|
| `default:verify:{canonical}` | Resolve the trailing `{canonical}` via `architecture --plan-id {plan_id} resolve --command {canonical}` and run the resolved executable | Single parameterized verify step backing every canonical (`quality-gate`, `module-tests`/`verify`, `coverage`, `integration-tests`, `e2e`, …); the canonical is a parameter, not a hardcoded branch — see `standards/canonical_verify.md` |

**Dispatch detection**: a step ID starting with the `default:verify:` prefix routes to the single parameterized canonical-verify step. The SKILL strips the `default:` prefix and feeds the trailing `{canonical}` segment to `architecture --plan-id {plan_id} resolve --command {canonical}`. The full step body — canonical resolution, `execution_tier`/`bash_timeout_seconds` handling, the unresolved-canonical skip, and the module-scoped vs whole-tree invocation contract — lives in `standards/canonical_verify.md`; do NOT restate it here. Threshold enforcement for `coverage` is native to the resolved build command (pytest `--cov-fail-under`, JaCoCo build-tool config) — no secondary parse-and-check call is required.

### Footprint gating (build-decision consult) for the end-of-phase `default:verify:{canonical}` loop

The end-of-phase whole-tree verification dispatch — Step 11b Final Quality Sweep and the loop that runs each `default:verify:{canonical}` step from `phase_5.verification_steps` — is **footprint-gated at execution time** via the `manage-config build-decision` verb, the sole build/no-build authority (see ADR-004 § "Amendment: `build-decision` is the sole build/no-build authority"). The consult call, the `not_necessary` skip path, and the `decision != not_necessary` run path are the same mechanics Step 11b spells out below for `quality-gate`; do NOT restate them here for other canonicals — apply the identical shape per-canonical. **A step listed in the manifest's `phase_5.routed_verification_steps` is task-declared and exempt from the `not_necessary` skip** (it proceeds to resolution and execution; see [`standards/canonical_verify.md`](standards/canonical_verify.md) § Footprint gate). This gate applies ONLY to the **whole-tree** end-of-phase surface — the one footprint-blind phase-5 build surface. **Steps 10b (focused per-deliverable build) and 11c (Execute-Exit Verify Gate) are already footprint-aware — they derive the live footprint on demand and already skip when no buildable module is present — and are UNCHANGED by this gate.**

### Per-step `execution_tier` (advisory compose-time stamp; live resolve routes)

Every entry of `phase_5.verification_steps` carries a stamped `execution_tier` in the manifest's `phase_5.step_execution_tier` record list (`{step_id, tier}` per step; `tier ∈ {per_task, orchestrator}` — see [`manage-execution-manifest/SKILL.md`](../manage-execution-manifest/SKILL.md) § "Per-step execution_tier stamping").

**The stamp is ADVISORY; the live re-resolve is the routing authority.** The stamped tier derives from run-config state every intervening build updates — whether the command key has been measured at all, and the adaptive learned duration once it has — so a step's tier legitimately changes between compose and execute: an unmeasured step stamps `orchestrator` and re-stamps `per_task` after its first observed run only when that stamp fits the foreground window, and a window-adjacent step's tier flips as its learned duration moves. The leaf therefore **re-resolves the tier live** as it runs each step, per [`standards/canonical_verify.md`](standards/canonical_verify.md) § Workflow steps 1-2, and routes on THAT verdict. Read the stamp for planning — how many orchestrator-tier steps this plan expects — never as the sole routing input. A stamp that disagrees with the live tier is expected behaviour, not a defect: the live tier wins, always.

This dispatched phase-5 leaf branches on the **live-resolved** tier for every whole-tree verification step it would run (Step 11b Final Quality Sweep and Step 11c Execute-Exit Verify Gate) and for each `default:verify:{canonical}` end-of-phase step:

- **`tier == per_task`** — the step is in the leaf's **runnable slice**. Run the resolved executable inline (synchronously) per `standards/canonical_verify.md`, honouring the resolved `bash_timeout_seconds`. Read the result TOON.
- **`tier == orchestrator`** — the step is **NOT in the leaf's runnable slice**. The leaf MUST NOT run it (inline OR backgrounded). Return an orchestrator-tier yield signal (`status: blocked`, `voluntary_checkpoint`, `verification_handback: true`) carrying the owed steps in `pending_verify_steps[]` (the `phase_5.verification_steps` step ids this return hands back) so the main-context orchestrator runs them through the [`await-long-running`](../plan-marshall/workflow/await-long-running.md) detach-and-notify seam (the only component permitted to background a build). For a `module-tests` step the yield is the last part of a fixed three-part order — resolve the scope, run the narrow units inline, then hand back only what is left: before returning the yield, the leaf resolves the test scope (the `resolve-test-scope` verb of the build skill the `module-tests` canonical resolves to), resolves each entry of the returned `narrow_units` against the returned `narrow_unit_module` through `architecture resolve --module {narrow_unit_module} --narrow-unit`, and runs inline every one whose `execution_tier` is `per_task`. The yield then hands back only the wider run — the `recommended_target` module-wide run when that field is non-null, or the whole-tree run — and names the narrow units that already ran green. The procedure is the `execute-task` implementation profile's Step 5 (b) — see [`../execute-task/SKILL.md`](../execute-task/SKILL.md).

A step whose stamped tier is absent (a manifest composed before this field existed) reads as `per_task`. `per_task` is the **permissive default, not a safe floor** — it is the value that would put a long build inline, where the host platform auto-backgrounds it past the foreground window and this leaf cannot reap it. That default is safe only because the leaf re-resolves live before running: the live resolve, not the stamp, is what keeps a long build off the leaf.

### Interface Contract for External Steps

Project and skill steps receive these parameters:

```text
Skill: {step_reference}
  Arguments: --plan-id {plan_id}
```

Input contract: `--plan-id` only. Retry logic is managed by the task runner (Step 11 triage loop with `max_iterations`), not by the step itself.

**Return Contract** (required TOON output from external steps):

```toon
status: passed|failed
message: "Human-readable summary"

# Optional — only when status: failed
findings[N]{file,line,message,severity}:
src/Foo.java,42,Unused import,warning
src/Bar.java,10,Missing null check,error
```

- `status: passed` → step complete, continue to next step
- `status: failed` + `findings[]` → findings fed into Step 11 triage (fix task creation, suppress, or accept)
- `status: failed` without `findings[]` → treated as single unstructured failure, triaged as one finding

---

### Step 2.5: Materialize Worktree and Feature Branch (Once per phase, idempotent)

Phase 5 is the materialization phase for the worktree. Earlier phases only persisted the *intent* (`metadata.use_worktree`, written by `phase-1-init`); this step derives the feature branch `feature/{plan_id}`, creates the worktree directory and that branch on disk, and propagates the resolved path to both `references.json` and `status.metadata.worktree_path` BEFORE Step 3 reads them. The derived branch is persisted to `metadata.worktree_branch` by `prepare_execute`'s bookkeeping loop (via the `--branch` argument below), so every phase-6 reader of `metadata.worktree_branch` stays valid.

**Idempotence guard (must run first)**: read `metadata.worktree_path` and short-circuit when it is already populated — Step 2.5 has already executed on a prior phase-5 entry, the directory exists on disk, and no re-creation is needed.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read \
  --plan-id {plan_id}
```

Extract `metadata.use_worktree`, `metadata.worktree_path`, and the plan's `base_branch` (from `references.json` via `manage-references get`). Derive the feature branch deterministically as `worktree_branch = feature/{plan_id}` — it is NOT read from metadata, since phase-1-init no longer records it. If `worktree_path` is non-empty, log the short-circuit and proceed to Step 3:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO \
  --message "[STATUS] (plan-marshall:phase-5-execute) Step 2.5 short-circuit: worktree_path already populated ({worktree_path}) — skipping materialization"
```

**Materialization branch (when `worktree_path` is empty)**: branch on `metadata.use_worktree`.

**Case A — `use_worktree == true`**: CALL the atomic move-in script `prepare_execute`. In one call it materializes the worktree + feature branch (delegating to `worktree-create`), MOVES the plan directory and the executor into the worktree-resident `.plan/`, and RETURNS the canonical `worktree_path`:

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:prepare_execute prepare \
  --plan-id {plan_id} --branch {worktree_branch} --base {base_branch}
```

Parse `status` and `worktree_path` from the returned TOON. On `status: success`, capture `worktree_path`. The move is atomic-with-rollback and idempotent — a re-entry returns `action: noop` carrying the same path (the idempotence guard above normally short-circuits before this CALL, but the script's own guard is the structural backstop). See `workflow-integration-git` Canonical invocations → `prepare_execute` for the full contract.

**Pin cwd to the returned path**: immediately after a successful CALL, the phase-5 orchestrator pins ITS OWN cwd to `worktree_path` for the remainder of phase-5+ (the script does NOT change the caller's cwd — a subprocess cannot mutate its parent's cwd). Under the uniform cwd rule (ADR-002) every subsequent `.plan/` resolution then targets the worktree-resident state moved in by this CALL. The single execution-time invariant is that cwd is never changed away from the worktree until finalize moves the plan dir back. D8 owns the caller-side cwd-unchanged guard the lifecycle scripts assert.

**Case B — `use_worktree == false`**: the plan runs against the main checkout — there is NO worktree to materialize and NO move-in. Create the feature branch in place via `git -C .`:

```bash
git -C . checkout -b {worktree_branch}
```

Set `worktree_path` to the empty string (the main-checkout flow uses `.` everywhere `worktree_path` would otherwise apply; see Step 3's `worktree_path` absent → substitute `.` rule). Do NOT call `prepare_execute` in Case B — cwd stays on main and resolution is already main-relative.

**Fatal-error contract**: if either branch fails, abort the phase fail-loud and do NOT silently proceed to the task loop. Emit the canonical `[ERROR]` line per the Error Handling section and return the structured error TOON; the orchestrator surfaces the failure for human repair. The failure driver differs by case:

- **Case A failure** (`prepare_execute` returns `status: error` — worktree create failed, the plan dir is missing on main, or a move-in step failed and rolled back): the script's atomic-with-rollback contract guarantees the plan state is left WHOLLY on main, never half-moved. phase-1's expectation has already committed downstream consumers to the worktree path. Do NOT silently fall back to the main checkout — that would orphan every subsequent `--plan-id`-resolved Bucket B call. Do NOT pin cwd, and do NOT proceed to the task loop.
- **Case B failure** (`git checkout -b {worktree_branch}` exits non-zero, branch already exists with divergent history on the main checkout): the plan is already bound to the main checkout; the failure is the inability to create the feature branch in place. Do NOT silently fall back to `main` or `--no-branch` — phase-1 committed downstream consumers to a dedicated feature branch.

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR \
  --message "[ERROR] (plan-marshall:phase-5-execute) Worktree materialization failed for branch {worktree_branch} on base {base_branch}: {error_context}"
```

**Persist `worktree_path` to both stores** on success (skip when empty in Case B — the absence already signals the main-checkout flow):

1. Write to `references.json` via the manage-references typed setter:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-references:manage-references set \
     --plan-id {plan_id} --field worktree_path --value {worktree_path}
   ```

2. Write to `status.metadata.worktree_path` via the metadata setter:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
     --plan-id {plan_id} --set --field worktree_path --value {worktree_path}
   ```

Both writes are required: `references.json` is the canonical artifact Step 3 reads to resolve `worktree_path`; `status.metadata.worktree_path` is the value the `phase_handshake verify` assertion checks on every subsequent phase boundary, and the value the idempotence guard above reads on phase-5 re-entry.

Log the materialization outcome:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO \
  --message "[STATUS] (plan-marshall:phase-5-execute) Step 2.5 materialized worktree at {worktree_path} on branch {worktree_branch}"
```

Proceed to Step 2.6.

### Step 2.6: Evaluate `early_terminate` Short-Circuit (Once at start)

This step evaluates the `phase_5.early_terminate` flag cached at Step 2 and is intentionally placed AFTER Step 2.5 so the worktree directory and `metadata.worktree_path` are always populated before any early-exit path runs. The manifest composer narrows `early_terminate=true` to plans where BOTH `verification_steps == []` AND the task queue is empty (no pending or in-progress tasks).

**Early-terminate decision**: If `phase_5.early_terminate == true`, log the decision and transition directly to `phase-6-finalize` — skip the entire execute loop including Steps 3 through 12:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO \
  --message "(plan-marshall:phase-5-execute) Early terminate — manifest.phase_5.early_terminate=true; skipping execute loop and transitioning directly to phase-6-finalize"
```

Then jump directly to **Phase Transition** (below) to advance to finalize. Do NOT execute Steps 3–12. Because Step 2.5 already ran unconditionally, `metadata.worktree_path` is populated and the 5→6 `phase_handshake verify` assertion will succeed.

**Otherwise** (`early_terminate == false`): proceed to Step 3.

### Step 3: Baseline Fast-Path Check (Once per phase)

Substantive baseline reconciliation now happens at refine time — see [phase-2-refine/standards/refine-workflow-detail.md § Step 3d](../phase-2-refine/standards/refine-workflow-detail.md#step-3d-baseline-reconciliation). Phase-5-execute is a fast-path "still clean?" verification: if the worktree branch is still ahead of (or merged with) `origin/{base_branch}`, continue to the task loop; if upstream commits have landed since the refine baseline-reconciliation pass, error out with a clear redirect — re-running phase-2-refine is the documented path. Phase-5-execute MUST NOT perform substantive reconciliation (no merge, no rebase).

Full procedure, fast-path semantics, error contract, and main-checkout fallback are documented in [standards/sync-with-main.md](standards/sync-with-main.md).

Inlined flow:

1. **Resolve `base_branch` and `worktree_path`** from `references.json` (written at `phase-1-init` Step 6):

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-files:manage-files read \
     --plan-id {plan_id} --file references.json
   ```

   Extract `base_branch` and `worktree_path`. If `worktree_path` is absent, the plan runs against the main checkout; substitute `.` for `{worktree_path}` in every git command below.

2. **Entry guard — stale `base_branch` check**: before fetching, verify that `origin/{base_branch}` still resolves on the remote. A merged-and-deleted feature branch produces an empty `ls-remote` result, and a downstream `git fetch origin {base_branch}` will fail with a misleading `could not find remote ref` error.

   ```bash
   git -C {worktree_path} ls-remote --heads origin {base_branch}
   ```

   When the output is empty, return a structured error and ABORT the phase:

   ```toon
   status: error
   error: base_branch_unresolvable
   base_branch: {value}
   suggested_fix: "Update references.json:base_branch to the repo default (main/master), then re-enter phase-5-execute. Run phase-2-refine to invoke baseline-reconcile auto-update."
   ```

   `baseline-reconcile` (invoked by phase-2-refine Step 3d) self-heals stale base-branch values by detecting the remote default and writing the new value to `references.json`; the canonical recovery is therefore to re-run phase-2-refine, not to manually fix-up references.json in-place. The entry guard here is purely a fail-loud surface so the orchestrator does not waste a `fetch` round-trip on a known-bad input.

3. **Fetch base** (read-only network round-trip):

   ```bash
   git -C {worktree_path} fetch origin {base_branch}
   ```

4. **Fast-path check** — verify the current branch tip already contains `origin/{base_branch}`:

   ```bash
   git -C {worktree_path} merge-base --is-ancestor origin/{base_branch} HEAD
   ```

   Exit code `0` means up to date. Log, then **proceed to Step 4** — this is one of the only two branches that reach it:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level INFO \
     --message "[STATUS] (plan-marshall:phase-5-execute) Baseline fast-path: worktree already up to date with origin/{base_branch}"
   ```

5. **Drift detected** — exit code non-zero means upstream has new commits the worktree does not contain. Do NOT merge, do NOT rebase, do NOT continue to Step 4 yet. First capture the divergent commits for both logging and the self-absorb decision below:

   ```bash
   git -C {worktree_path} log --oneline HEAD..origin/{base_branch}
   ```

   Record the output as `{divergent_commits}`.

6. **Invoke `baseline-reconcile` to obtain a deterministic overlap predicate**. The script runs `git merge-tree` against `HEAD` and `origin/{base_branch}` and returns `conflict_count` — the number of files where the three-way merge would conflict. This is the structural "overlap" signal: `conflict_count == 0` means the upstream commits and the worktree's in-flight changes touch disjoint sets of files, so absorbing the upstream tip into the baseline metadata is safe without any working-tree mutation. `--no-emit` suppresses Q-Gate finding emission — phase-5-execute self-absorption is the wrong place to surface refine-time findings:

   ```bash
   python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow \
     baseline-reconcile --plan-id {plan_id} --no-emit
   ```

   **Branch on the returned `status` BEFORE reading `conflict_count`.** The wrapper prints the payload through a helper that always exits 0, so an "if the script exits non-zero" test never fires, and the probe's non-classifying returns carry **no `conflict_count` field at all**. An agent that reads the absent field as falsy records a new baseline on the strength of a probe that declined to classify:

   - **`status: error`** (e.g. `error: probe_mutated_head`) → ABORT. Return the structured drift TOON with `error: baseline_drift` per step 8 below; do NOT self-absorb and do NOT enter the task loop. A probe that could not be trusted to classify the state it reported is not evidence that the drift is safe to absorb.
   - **`status: skipped`** → the same abort, with `display_detail` carrying the returned `reason` (`main_checkout_flow`, `worktree_not_materialized`, `status_not_found`, `status_module_unavailable`, `worktree_path_missing`, `worktree_path_not_a_directory`, `no_remote`, `fetch_failed`, `head_unresolved`, `merge_base_unresolved`). A skip is the probe **declining to classify**, which is not evidence of zero overlap.
   - **`status: success`** → and only then, parse `conflict_count`, `upstream_commit_count`, and `upstream_commits` from the returned TOON and continue to step 7.

   An absent `conflict_count` is **never** treated as zero. Only a `conflict_count` read off a `status: success` payload may drive the self-absorption branch in step 7.

7. **Self-absorption branch — `status: success` AND `conflict_count == 0`** (zero-overlap case): the upstream tip can be absorbed into the baseline metadata without re-authoring the request, the outline, or any task. Persist the new `worktree_sha` (the current HEAD sha after the fetch — unchanged, but recorded for audit) and the new `main_sha` (the resolved `origin/{base_branch}` sha) into `status.metadata` via a single fused `manage-status metadata --set` call:

   ```bash
   git -C {worktree_path} rev-parse HEAD
   ```

   Capture as `{worktree_sha}`.

   ```bash
   git -C {worktree_path} rev-parse origin/{base_branch}
   ```

   Capture as `{main_sha}`. Then write both keys:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
     --plan-id {plan_id} --set --field worktree_sha --value {worktree_sha}
   python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
     --plan-id {plan_id} --set --field main_sha --value {main_sha}
   ```

   Emit exactly ONE decision-log entry naming the absorbed commits — the entry is the audit trail that ties the new metadata to the specific upstream commits that were absorbed:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     decision --plan-id {plan_id} --level INFO \
     --message "(plan-marshall:phase-5-execute:self-absorb) Absorbed {upstream_commit_count} upstream commits with zero overlap: {divergent_commits}"
   ```

   Log the work-log `[STATUS]` line for grep-ability:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level INFO \
     --message "[STATUS] (plan-marshall:phase-5-execute) Self-absorbed zero-overlap drift: {upstream_commit_count} commits, new main_sha={main_sha}"
   ```

   Then **continue the task loop** — no return to orchestrator, no dispatch to phase-2-refine, no architecture reload, no source-premise verification, no Q-Gate. Self-absorption is metadata-only: the request narrative, solution outline, task list, and confidence score remain valid because the upstream commits touched no overlapping files. **Proceed to Step 4** — the second and last branch that reaches it.

8. **Drift contract — `conflict_count > 0`, or a non-`success` probe return**: either the upstream commits touch files that overlap with the worktree's in-flight changes, or the probe declined to classify at all. ABORT the phase fail-loud — re-authoring is required and only refine's iterate-to-confidence loop can absorb the overlap correctly. Return the structured drift TOON for the orchestrator's drift-recovery branch to act on (see `plan-marshall:plan-marshall/workflow/execution.md` § "Baseline drift recovery (non-zero overlap)"):

   ```toon
   status: error
   error: baseline_drift
   divergent_commits: {divergent_commits}
   upstream_commit_count: {upstream_commit_count}
   conflict_count: {conflict_count}
   display_detail: "baseline drift: {upstream_commit_count} upstream commits"
   ```

   On the non-`success` route from step 6 there is no overlap verdict to report, so the payload carries the probe's own outcome instead of a fabricated count — `conflict_count` is **omitted**, never sent as `0`, and `upstream_commit_count` is the count of `{divergent_commits}` captured from `git log` in step 5, not a probe-derived field:

   ```toon
   status: error
   error: baseline_drift
   reconcile_status: skipped | error
   reason: {reason from a skipped return, or the error token from an error return}
   divergent_commits: {divergent_commits}
   upstream_commit_count: {count of divergent_commits}
   display_detail: "baseline drift: probe {reconcile_status} ({reason})"
   ```

   Log the failure to work-log. **The message is route-specific, because the two routes establish different things** — a log line MUST NOT assert a cause the probe never established, the same rule `pre-commit-verify-freshness` applies to its own stale reasons.

   On the **`conflict_count > 0`** route the probe DID classify, so the message may name the overlap:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level ERROR \
     --message "[ERROR] (plan-marshall:phase-5-execute) Baseline drift at {worktree_path} — origin/{base_branch} contains commits not in HEAD and the merge-tree probe found {conflict_count} conflicting file(s): {divergent_commits}. Returning structured drift TOON; orchestrator will re-dispatch phase-2-refine."
   ```

   On the **non-`success`** route there is NO overlap verdict, so the message reports the probe's own outcome instead and claims nothing about conflicts:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level ERROR \
     --message "[ERROR] (plan-marshall:phase-5-execute) Baseline drift at {worktree_path} — origin/{base_branch} contains commits not in HEAD and baseline-reconcile returned {reconcile_status} ({reason}), so no overlap verdict was established: {divergent_commits}. Returning structured drift TOON; orchestrator will re-dispatch phase-2-refine."
   ```

   Phase-5-execute does NOT perform substantive reconciliation for non-zero overlap. The orchestrator's drift-recovery branch dispatches phase-2-refine, which surfaces the upstream commits as Q-Gate findings and runs the iterate-to-confidence loop to absorb the overlap.

   ⛔ **This step is TERMINAL. Do NOT continue to Step 4.** Return the structured drift TOON above and stop. Exactly two branches reach Step 4 — the fast path (step 4) and the zero-overlap self-absorption (step 7) — and each says so at its own exit, which is why no unconditional continuation follows this abort: an agent that has just aborted would read one and enter the task loop on a baseline nothing classified, silently undoing the status-branch contract step 6 establishes.

### Step 4: Log Phase Start and Surface Active Worktree (Once per phase)

At the start of execute or finalize phase, resolve the pending-task count and emit the canonical `[STATUS]` entry:

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks list \
  --plan-id {plan_id} --status pending
```

Parse the row count from the returned `tasks_table` and substitute it as `{N}`.

**Differentiate first entry from re-entry**: the discriminator is a phase-5-owned first-entry marker in `status.metadata` — `metadata.phase_5_first_entry_logged`. Read it from `manage-status read`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read \
  --plan-id {plan_id}
```

Locate `metadata.phase_5_first_entry_logged` in the returned TOON. Then:

- **Marker ABSENT (first entry)** → emit the `Starting` line AND set the marker. **The emission and the marker write are ONE indivisible pair** — exactly as the `[DISPATCH]` line and its dispatch are one pair: never emit without writing the marker (the next entry would re-report a first entry), and never write the marker without emitting (the first-entry signal is lost for good).

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-5-execute) Starting execute phase — {N} tasks pending"
  ```

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
    --plan-id {plan_id} --set --field phase_5_first_entry_logged --value true
  ```

- **Marker PRESENT (re-entry**; e.g., orchestrator re-dispatched a execution-context after a previous turn ended without completing the queue) → emit the `Re-entering` line only; the marker is already set and is NOT re-written:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-5-execute) Re-entering execute phase — {N} tasks pending"
  ```

The marker is **branch-independent**: it is written by this step alone and carries the same meaning whether `metadata.use_worktree` is `true` (Case A) or `false` (Case B). `metadata.worktree_path` MUST NOT be used as the signal — it is populated in Case A and empty in Case B, so it would misread every main-checkout plan's first entry as a re-entry.

Both forms emit exactly one `[STATUS]` line, with the literal marker text `Starting execute phase` / `Re-entering execute phase` under the `[STATUS] (plan-marshall:phase-5-execute)` prefix. That shape is byte-compatible with the retrospective consumer's `_STARTING_RE` / `_RE_ENTERING_RE` in `plan-retrospective/scripts/analyze-logs.py`; the wording difference is what makes first entries and re-entries separately countable during retrospective gap analysis.

**Surface the active worktree absolute path** so it remains visible in model context for every subsequent Edit/Write/Read call. Read the worktree path from status metadata:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read \
  --plan-id {plan_id}
```

Extract `worktree_path` from the output. If present (plan runs in an isolated worktree), emit:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-5-execute) Active worktree: {worktree_path} — all Edit/Write/Read tool calls MUST target this path. See workflow-integration-git/standards/worktree-handling.md for the full worktree contract."
```

If `worktree_path` is absent (plan runs against the main checkout), skip emission. See `workflow-integration-git/standards/worktree-handling.md` for the worktree-specific application of this rule (path binding, tool cwd flags, Write/Edit-only file authoring, never-edit-main-checkout invariant).

For each task in current phase:

### Step 5: Locate Task with Context

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks next \
  --plan-id {plan_id} \
  --include-context
```

Returns next task with status `pending` or `in_progress`, including embedded goal context (title, body) for immediate use without additional script calls. A `null` answer that lists `tasks_without_open_step`, or that leaves tasks pending, is handled under § "Pending-task drift (fatal)".

### Step 6: Execute Steps

For each step in task's `steps[]` array:
1. Parse the step text
2. Execute the action (delegate if specified) — when delegating to a subagent via `Task:`, `Skill:` (prompt-accepting), or `execution-context`, the subagent inherits the pinned cwd per the **Dispatch Protocol** section above; pass `plan_id` as the structured input and optionally embed the reminder header.
3. Mark step complete via `manage-tasks:finalize-step` — every step except the last open one, whose call closes the task after verification (see [`../execute-task/SKILL.md`](../execute-task/SKILL.md) § "Step: Resolve the Execution Tier")

**Per-task seam routing — resolved by the orchestrator, not here.** This envelope resolves no sub-agent seam of its own: the main-context orchestrator resolved the platform-runtime sub-agent seam for this envelope before dispatching it, at its per-harness dispatch branch ([`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "Orchestrator per-harness dispatch branch") — native where the harness exposes a spawning tool, otherwise the explicit logged inline branch under `dispatch_mode: inline` — and that branch writes the envelope's one dispatch-boundary row when this envelope returns. The seam decision is therefore per envelope, not per task, and usage propagates as `unknown` on every path where no dispatch happened.

**Infeasible deliverable — report, never silently substitute**: when a step's declared deliverable turns out to be infeasible during execution — the target cannot be cleanly built as the task specifies (the required surface does not exist, a precondition the deliverable assumed is false, or building the named artifact is structurally impossible as scoped) — the agent MUST report the infeasibility back through the gate and MUST NOT silently substitute a different, weaker deliverable under the same name. Mark the task `infeasible` — a first-class terminal status — via `manage-tasks update --status infeasible`, and have the leaf return a structured `status: infeasible` TOON carrying an `infeasibility_reason` field naming why the deliverable cannot be built as scoped. The `infeasible` task flows into the **Step 11 (Triage Verification Failure)** path, where the dedicated "For infeasible blocks" sub-section routes it to a planning-level gate decision (drop / re-scope / abort) rather than the `verification-feedback` code-fix loop. Narrowing the deliverable into a buildable-but-valueless artifact under the original name — so the step "passes" while delivering none of the declared value — is prohibited; the infeasibility is a real failure and belongs on the triage surface, not hidden behind a substituted deliverable. `infeasible` is terminal: it is resolved by the gate decision, never by resuming the same task.

### Step 6.5: Scope-Creep Guard (per-task)

After Step 6 completes its file-system changes but BEFORE running task verification (Step 7's `finalize-step` records "done" only after this guard clears), invoke the deterministic scope-creep helper. The helper computes the residual file-set drift — files among the plan's own changes since the branch diverged from its base that are NOT declared in the union of all deliverables' `affected_files` — and files a `triage` Q-Gate finding carrying the rule key `scope_creep_warning` when the residual cardinality exceeds the configured threshold.

```bash
python3 .plan/execute-script.py plan-marshall:phase-5-execute:scope_creep_check \
  check --plan-id {plan_id}
```

The helper reads `base_branch` from `references.json` (absent or blank reads as `main`), resolves the merge-base of `HEAD` and `origin/{base_branch}` in the worktree, computes `git diff --name-only {merge_base}..HEAD` from it, subtracts the union of `affected_files` from every deliverable, and returns ONE of three shapes. The guard does not fetch: it reads `origin/{base_branch}` as the local repository already has it.

**Measured** — the comparison ran:

```toon
status: success
residual_count: N
threshold: T
threshold_source: flag|config|default
threshold_config_error: "<why>"            # only when a marshal.json value was present but unusable
finding_emitted: true|false
finding_resolved_as: accepted|suppressed   # only when this residual set was already resolved that way
finding_hash_id: {hash_id}                 # only together with finding_resolved_as
residual_files[N]:                 # omitted entirely when the residual is empty
  - {path}
```

A residual set already resolved as `accepted` or `suppressed` is not filed again — the run reports `finding_emitted: false` with those two fields naming the record that settled it — while a changed residual set is filed as a new finding.

**Could not look** — the guard performed no comparison at all:

```toon
status: could_not_look
reason: merge_base_unresolved | guard_disabled
detail: "<why nothing was measured>"
threshold: T
threshold_source: flag|config|default
threshold_config_error: "<why>"            # only when a marshal.json value was present but unusable
finding_emitted: false
```

**Error** — the guard could not complete, and says so rather than reporting a clean comparison:

```toon
status: error
```

Two causes reach this shape. `git_diff_failed` means the diff itself could not be computed — the `error` line carries the token followed by the underlying exception, not the token alone. `finding_persist_failed` means a residual set OVER the threshold was measured but its finding could not be written, so the run reports the rejected finding's content inline (`message`, `finding_title`, `finding_detail`, `residual_count`, `threshold` with its `threshold_source`, and `residual_files` as a simple array) rather than absorbing the loss. Both return exit code `1` — unlike the `could_not_look` shape above, an error IS a failure of the guard.

⛔ **`residual_count` is ABSENT on the `could_not_look` shape, and that absence is the contract.** The count is the field consumers gate on, so a `0` published by a run that never compared anything is indistinguishable from "compared, and found no scope creep" — a `reason` field alone does not fix that, because it is advisory and trivially dropped. Read `status` FIRST: on `could_not_look` there is no measurement to act on, and a caller that branches on `residual_count` finds no key rather than a false zero. Never substitute `0` for the missing key.

Both `could_not_look` reasons return exit code `0` — an unmeasurable guard is not a failure of the run it guards.

When `finding_emitted: true`, the helper has already persisted the warning to the Q-Gate findings store as `manage-findings qgate add --type triage --rule scope_creep_warning` would — type `triage`, rule key `scope_creep_warning`. The finding flows into the Step 11 triage loop alongside other verify findings (same resolution path: FIX / SUPPRESS / ACCEPT). No additional surface action required here — the standard triage loop handles it.

**Threshold configuration**: the threshold is resolved in a fixed order — the explicit `--threshold` flag, else `plan.phase-5-execute.scope_creep_threshold` in `marshal.json`, else the default `5` — and every output names which one applied in `threshold_source` (`flag` / `config` / `default`). The `marshal.json` key is a non-negative integer and is absent unless the project adds it to the tracked file; it carries no registered default, so the `manage-config` `plan phase-5-execute` `get` and `set` verbs answer `Unknown field` for it. A threshold of `0`, from either source, disables the guard entirely — which yields the `could_not_look` shape with `reason: guard_disabled`, never a clean zero. ⛔ A `marshal.json` value that is present but unusable — the file cannot be read or parsed, a section has the wrong shape, or the key holds anything but a non-negative integer — is never read as a value and never as `0`: the guard runs at the default and reports `threshold_source: default` together with `threshold_config_error` naming what was wrong.

### Step 7: Mark Step Complete

The leaf passes `--verification-owed` on the task-closing `finalize-step`
call exactly when its task verification resolved to the orchestrator tier
(the live `execution_tier` re-resolve routed the build to the orchestrator);
on a `per_task` verification it closes without the flag. The profile name alone never
triggers the hold — see `manage-tasks/SKILL.md`
§ "Finalize-step verification-owed flag contract". The phase-5 return that
carries that owed build (the loop hand-back to the orchestrator) sets
`verification_handback: true` beside the step id in `pending_verify_steps[]`,
exactly as Step 11b/11c do; the two fields together are the return contract's
build obligation. A task stamped `verification.owed_rung: deferred` by compose
is NOT such a task — its `(deliverable, command)` rung is deferred to the chain tail, so
it closes without the flag and without a hand-back (see
`manage-execution-manifest/SKILL.md` § "Deliverable chain-tail rung deferral").

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks finalize-step \
  --plan-id {plan_id} \
  --task-number {task_number} \
  --step {step_number} \
  --outcome done \
  [--reversal-verdict-file PATH]
```

The task-closing call carries the check's verdict record as `--reversal-verdict-file {verdict_file}` — growing the close by the `--reversal-verdict-file` argument — see [`../execute-task/SKILL.md`](../execute-task/SKILL.md) § "Approved-Decision Binding Contract" for the verdict and its refusal codes.

### Step 8: Log Task Completion

After each task completes, the canonical `[OUTCOME]` work-log line is emitted **inside `manage-tasks finalize-step`** — see `manage-tasks/SKILL.md` § "Script-Level `[OUTCOME]` + `[ARTIFACT]` Emission (`finalize-step`)" for the contract. The script fires exactly one `[OUTCOME] (plan-marshall:phase-5-execute) Completed TASK-NNN: {title} ({M} steps)` line on the task-closing finalize call. **Skills MUST NOT emit a manual `[OUTCOME]` line here** — duplicating the script-level guard creates double entries; the line is lost whenever an execution-context is re-dispatched and the original agent's working context is discarded before its caller-side `[OUTCOME]` can fire, which is exactly why the emission was moved into the script.

The `[ARTIFACT]` lines ride the SAME script call. `manage-tasks finalize-step` emits one `[ARTIFACT]` entry per file the task changed, immediately after the `[OUTCOME]` line, from the same task-closing branch — the contract is the same `manage-tasks/SKILL.md` section the paragraph above already cites. See `standards/workflow.md` § **Task Completion Emission ([STEP] + [ARTIFACT])** for the status-code mapping, the rename-handling rule, and the three-segment caller-prefix exception. The script owns the diff base too (`task_start_sha`, captured at the task's `in_progress` transition), so no baseline needs to be recorded by hand. The `finalize-step` result echoes `artifact_lines` — the count the script emitted; what a `0` there does and does not tell you is the cited `manage-tasks/SKILL.md` section's contract, not restated here. **Skills MUST NOT emit `[ARTIFACT]` lines by hand**, for the same reason they must not emit `[OUTCOME]` by hand: a caller-side emission is lost whenever an execution-context is re-dispatched before it fires, and a duplicated line double-counts the change.

### Step 8b: Persist Per-Task Subagent Usage to Accumulator

**Applies when**: the task was executed by dispatching to a Task agent / `execute-task` Skill that returned a `<usage>` tag. Inline tasks (or task agents that produced no `<usage>` tag) skip this step.

Persist the agent's `<usage>` totals to the on-disk per-phase accumulator so `manage-metrics phase-boundary` can read them at end-of-phase, regardless of whether the model context survives until the next orchestrator turn:

```bash
python3 .plan/execute-script.py plan-marshall:manage-metrics:manage-metrics accumulate-agent-usage \
  --plan-id {plan_id} --phase 5-execute \
  --total-tokens {total_tokens} --tool-uses {tool_uses} --duration-ms {duration_ms}
```

Replace the placeholders with the integers parsed from the dispatched agent's `<usage>...</usage>` block. The canonical token key inside the `<usage>` block is `total_tokens` — the same integer forwarded to `--total-tokens` — so emitters use the canonical key the `manage-metrics enrich` parser prefers. The script reads `.plan/local/plans/{plan_id}/work/metrics-accumulator-5-execute.toon` (initialising it on first call), sums in the supplied values, increments `samples`, and writes the file back. The on-disk file is the only source of truth — do NOT also keep a parallel tally in model context. See `manage-metrics/standards/data-format.md` § "Per-Phase Subagent Accumulator" for the file schema.

The orchestrator's `phase-boundary` call in `workflow/execution.md` (recorded at end of execute) reads this accumulator as a fallback when its `--total-tokens` / `--tool-uses` / `--duration-ms` flags are omitted. Inline tasks contribute nothing — `manage-metrics enrich` (run by `phase-6-finalize:default:record-metrics`) sweeps the transcript for any subagent `<usage>` tags whose timestamp falls inside the `5-execute` window and adds them to the per-phase `subagent_*` columns of the metrics report as a post-hoc safety net.

### Step 8c: Record Per-Step Execution Outcome to the Manifest

**Applies to**: every Phase 5 verification step the envelope dispatches — the per-task `default:verify:{canonical}` built-in steps, the Step 11b final quality sweep, and each external (`project:` / `bundle:skill`) verification step. This is the consuming side of the `record-step` contract published by `manage-execution-manifest` (see that skill's Producers table — `phase-5-execute` is named as a `record-step` producer).

After a verification step settles (its build/check completes with a known outcome), append one execution-log row to the manifest so per-step execution metadata is loggable per-plan deterministically, rather than relying on the fragile orchestrator `<usage>`-forwarding boundary call alone:

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest record-step \
  --plan-id {plan_id} --step-id {step_id} --phase 5-execute --outcome {executed|skipped|failed|error} \
  [--total-tokens {total_tokens}] [--tool-uses {tool_uses}] [--duration-ms {duration_ms}]
```

The three token flags are bracketed because omission is a REAL branch, not a
formatting nicety — an inline build invocation carrying no `<usage>` tag passes
none of them, so its columns record as `unmeasured` instead of a fabricated `0`.

See `manage-execution-manifest` Canonical invocations → `record-step` for the authoritative argument surface. Contract:

- `--phase` is always `5-execute` in this phase; `--step-id` is the verification step ID (e.g. `verify:quality-gate`, `verify:module-tests`, `verify:coverage`, or an external step's notation).
- `--outcome` is `executed` when the step ran, `skipped` when a skip rule fired (e.g. the Step 11b skip when `verification_steps` is empty, or the Step 10b documentation-only / empty-list skip), and **`failed` when the step's build/check RAN and exited non-zero** (recorded BEFORE the Step 11/11b `triage_required` return so the failed attempt is on the execution log). Reserve `error` for a build that never rendered a verdict — the invocation raised, timed out, or was cut short. A red gate is a negative verdict from a run that completed, not a run that broke, and the same partition governs the phase-6 producer: see [`../manage-execution-manifest/standards/manifest-schema.md`](../manage-execution-manifest/standards/manifest-schema.md) § "Which situation each `outcome` value means". Recording a red build as `error` is the collapse this partition exists to undo — it makes an archive-wide `error` count grade a gate that worked as a gate that broke.
- The token-attribution triple (`--total-tokens` / `--tool-uses` / `--duration-ms`) is the per-step cost, and it is **three-state, not defaulted**. Supply the integers parsed from the dispatched agent's `<usage>` block when one is available. **OMIT the flags entirely** for an inline build invocation that carries no `<usage>` tag — nothing was measured, and `record-step` records the omission as the `unmeasured` token rather than as a fabricated `0`. Pass an explicit `0` only where zero is what you actually measured: a step that was **skipped** genuinely consumed nothing, so `--total-tokens 0 --tool-uses 0 --duration-ms 0` is the correct record for a skip. Passing `0` for an unmeasured column is the prohibited move — it is byte-identical to a measured zero and no reader can recover the difference. See [`../manage-execution-manifest/standards/manifest-schema.md`](../manage-execution-manifest/standards/manifest-schema.md) § "`execution_log[]` — the per-step execution log". The integers you DO supply are the SAME ones forwarded to the Step 8b `accumulate-agent-usage` call — Step 8b sums them into the per-phase accumulator that fills the `total_tokens` column, while Step 8c records the per-step breakdown; the two are complementary, not redundant.
- The manifest MUST already exist (composed by `phase-4-plan` Step 8b); `record-step` returns `file_not_found` otherwise. The append is atomic and one decision-log line is emitted per record.

**Exec-blind contract**: Phase 5 exec token counts MUST be recorded on EVERY plan. The combination of Step 8b (`accumulate-agent-usage` → fills the per-phase `total_tokens` column) and the orchestrator's end-of-execute `phase-boundary` call (which always fires at the `5-execute → 6-finalize` transition, reading the accumulator as its fallback) guarantees the phase-5 `total_tokens` in `metrics.toon` is non-zero — closing the historical exec-blind path where phase-5 `total_tokens==0`. Step 8c's per-step `execution_log[]` rows are the auditable per-step breakdown behind that aggregate. Because the `phase-boundary` record is reached unconditionally at the transition (Step 12 → **Phase Transition**), there is no plan path that skips the closing-phase token record.

### Step 9: Independent Change Verification

**Applies to**: `implementation` and `module_testing` profile tasks only. Skip this step for `verification` profile tasks.

After task completion but before committing, independently verify that the task agent produced genuine results rather than trusting self-reports. Any subagent dispatch made during this step (e.g., a follow-up Task invocation) inherits the pinned cwd per the **Dispatch Protocol** section above and resolves `.plan/` cwd-relatively.

**9a. File-change invariant**: Verify that at least one file was modified in the worktree. Run in the worktree directory (or main checkout if no worktree):

```bash
git -C {worktree_path} diff --name-only HEAD
```

If the diff output is empty (no files changed) for an `implementation` or `module_testing` task:
- Leave the task unfinished with reason `no_changes_detected`: do not close it, and do not set it `blocked`, which only the counted reset does (see [`task-contract.md`](../manage-tasks/standards/task-contract.md) § "Verification Rounds")
- Log:
  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    work --plan-id {plan_id} --level WARNING --message "[VERIFY] (plan-marshall:phase-5-execute) No file-system changes detected for {task_id} — task left unfinished"
  ```
- Skip Steps 9b and 9c, proceed to Step 11 (Triage)

**9b. Obfuscation spot-check** (conditional): When the task's verification criteria include checking for absence of a specific token (e.g., "zero grep hits for `--body`"), grep the modified files for common obfuscation patterns around that token:
- String concatenation splitting the token (e.g., `'--' + 'body'`, `"--" + "body"`)
- Variable assignment that reconstructs the token from parts

If any obfuscation pattern is found:
- Log each hit:
  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    work --plan-id {plan_id} --level WARNING --message "[VERIFY] (plan-marshall:phase-5-execute) Obfuscation pattern detected in {file}: {pattern} — manual review recommended"
  ```
- Do NOT auto-block (false positives are possible) — flag for human review only

**9c. Verification cross-check**: Re-execute the task's `verification.commands` independently and compare the exit code against what the agent reported:

```bash
# Run the same verification command the agent claims to have passed
{verification_command}
```

If the agent reported `verification.passed: true` but the independent run returns a non-zero exit code:
- Leave the task unfinished with reason `verification_mismatch`, as 9a does for its reason
- Log:
  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    work --plan-id {plan_id} --level WARNING --message "[VERIFY] (plan-marshall:phase-5-execute) Verification mismatch for {task_id}: agent reported pass but independent run failed — task left unfinished"
  ```
- Proceed to Step 11 (Triage)

If independent verification also passes, continue to Step 10.

### Step 10: Per-Deliverable Chain-Tail (Commit + Focused Build)

Step 10 fires at the **per-deliverable chain-tail point** — the moment all tasks for the just-completed deliverable are done. Two independent concerns hang off this point: the (unconditional) per-deliverable commit and the focused per-deliverable build (gated on `per_deliverable_build`). Both evaluate the same chain-tail predicate; the commit runs first, then the build.

**Chain-tail predicate**: Does any other pending/in-progress task have `depends_on` pointing to the just-completed task?
- **YES** → a downstream task still needs to run → this is NOT the chain tail → skip both the commit and the focused build, proceed to Step 11.
- **NO** → all tasks for this deliverable are done → this IS the chain tail → run the commit (Step 10a) then the focused build (Step 10b).

#### Step 10a: Per-Deliverable Commit

The per-deliverable commit fires UNCONDITIONALLY at every chain tail — **regardless of which tier ran the preceding build.** Whether the deliverable's verification ran as an inline `per_task` build (reaped synchronously by the leaf) or as an `orchestrator`-tier build detached through the [`await-long-running`](../plan-marshall/workflow/await-long-running.md) seam, the commit obligation is identical: it is owner-independent. The build's tier decides *who runs and reaps the build*, never *whether the commit fires*. The commit consumes only the tier-agnostic `kind=build` freshness stamp written at the executor dispatch boundary (see [`../manage-change-ledger/SKILL.md`](../manage-change-ledger/SKILL.md)), which is present for the detached orchestrator build exactly as for an inline per-task build.

**Commit-ownership contract**: the phase-5-execute envelope is the SOLE owner of every per-deliverable commit — Step 10a is the one place a deliverable's changes are committed. A leaf (`execute-task` load) returning `done` while its edits sit uncommitted past the deliverable's chain tail is a contract violation, which the clean-tree post-condition at the `5-execute → 6-finalize` transition converts into a `worktree_dirty_at_boundary` refusal (see `manage-status` `cmd_transition`) — the code for a tree that WAS read and carries uncommitted changes, enumerated in `dirty_files`. That boundary's sibling refusal, `worktree_unreadable_at_boundary`, reports the structurally different condition that `git status` could not read the tree at all: it carries no `dirty_files` (nothing was enumerated, so an empty list there would be a measured zero about an unexamined tree) and it is resolved by repairing the worktree, never by a settlement commit. Both are members of `VERIFY_REFUSAL_ERRORS`, so both block the transition and both drive the CLI exit-1 wrapper. The boundary settlement bookkeeping documented in [`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "Execute Phase Completion" is the RECOVERY for that refusal, not the norm — it attributes each dirty path back to its owning deliverable, cuts one settlement commit per implicated deliverable (each with its own Step 10a-shaped `kind=change` ledger append), and halts loudly on any path that maps to no deliverable; commits belong here, at the chain tail. The initial-envelope backgrounding concern is closed by the leaf's live tier re-resolve, which runs before EVERY whole-tree verification step it would execute — so the leaf's `per_task`-only runnable slice and the orchestrator's `await-long-running` ownership of `orchestrator`-tier steps apply uniformly from the very first envelope dispatch onward, with no step for a leaf to background-and-lose. The compose-time stamp (`manage-execution-manifest._stamp_phase_5_step_execution_tier`) is total over `verification_steps` but advisory — it records the expected tier for planning, and the live resolve is what routes.

1. **Commit**:
   ```text
   Skill: plan-marshall:workflow-integration-git
   Parameters:
     - message: conventional commit derived from task title
     - push: false
     - create-pr: false
   ```

2. **Log commit outcome**:
   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level INFO --message "[OUTCOME] (plan-marshall:phase-5-execute) Per-deliverable commit: {task_id} ({commit_hash})"
   ```

3. **Resolve the git-sourced `commit_sha`** — capture the SHA the commit just produced:

   ```bash
   git -C {worktree_path} rev-parse HEAD
   ```

   Record the output as `{commit_sha}`.

4. **Source the changed paths from git** — the `kind=change` entry's `changed_paths` MUST be git-sourced (NOT self-computed from the deliverable's declared `affected_files`). Create the temp directory first, then enumerate the paths with git writing them STRAIGHT into a file:

   ```bash
   mkdir -p {worktree_path}/.plan/temp
   ```

   ```bash
   git -C {worktree_path} diff-tree --no-commit-id --name-only -r --root -z \
     --output={worktree_path}/.plan/temp/{plan_id}-changed-paths.nul {commit_sha}
   ```

   `git` does not create the directory `--output` names, and a fresh worktree carries `.plan/local` only, so the `mkdir -p` is required — it is idempotent, so running it when another step already created the directory costs nothing.

   Nothing reads that file back out of the shell: `-z` makes it NUL-separated (with git's default `core.quotePath` a non-ASCII path comes back quoted on a line-oriented read, and the ledger stores what it is given verbatim), `--root` enumerates a repository's first commit like any other, and `--output` is what keeps the procedure followable — the Bash tool renders a NUL byte as a space, so a list read back out of the shell cannot be re-joined without losing it.

5. **Append the `kind=change` ledger entry** — record the per-deliverable commit transition to the unified change-ledger. The verb stores the supplied `changed_paths` list verbatim; do NOT inline-copy the ledger API details — see [`../manage-change-ledger/SKILL.md`](../manage-change-ledger/SKILL.md) § "Canonical invocations" → `append (kind=change)` for the authoritative argument surface:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-change-ledger:manage-change-ledger append \
     --kind change --deliverable-id {deliverable} --commit-sha {commit_sha} \
     --changed-paths-file {worktree_path}/.plan/temp/{plan_id}-changed-paths.nul \
     --task-id {task_id}
   ```

   The commit in step 1 passes no `--record-change`, on purpose: an unmarked
   commit makes the verb record nothing, so THIS append is the commit's one row.
   That marker is what the orchestrator uses for a commit no settlement owns (a
   gate rewrite, a style fix made after the envelope) — see
   [`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md)
   § "Orchestrator-tier phase-5 verification". Never do both: a commit the verb
   recorded must not be appended again here.

#### Step 10b: Focused Per-Deliverable Build (module-scoped canonical-verify steps)

The mid-execute per-deliverable build is **focused** by design: it runs the `per_deliverable_build` list of `default:verify:{canonical}` step IDs **module-scoped** over the changed module(s), never a whole-tree sweep. The whole-tree quality sweep stays **once** at end-of-phase (Step 11b/11c) and is never repeated mid-execute — whole-tree gates (e.g. `integration-tests`, `e2e`) are NOT permitted in `per_deliverable_build`; they live in `verification_steps`. This step fires at the chain tail, after the Step 10a commit decision.

1. **Read the `per_deliverable_build` list** from the plan-scoped config:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
     plan phase-5-execute get --field per_deliverable_build --audit-plan-id {plan_id}
   ```

   The value is a **LIST** of `default:verify:{canonical}` step IDs (the same vocabulary as `verification_steps`); the default is `[default:verify:compile, default:verify:module-tests]`, which reproduces today's compile + scoped-test behaviour. The empty list `[]` means "no per-deliverable build" (the end-of-phase sweep is the only build). The vocabulary and its list-membership validator are owned by `plan-marshall:manage-config` (`per_deliverable_build` field) — do NOT restate the validation here; this step consumes the resolved list.

2. **Empty list `[]`** → skip the per-deliverable build entirely. The end-of-phase Step 11b/11c sweep is the only build. Log the decision and proceed to Step 11:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     decision --plan-id {plan_id} --level INFO \
     --message "(plan-marshall:phase-5-execute) per_deliverable_build=[] — skipping focused build for deliverable {deliverable}; end-of-phase sweep is the only build"
   ```

3. **For each `default:verify:{canonical}` entry in the list**, invoke the **canonical-verify step module-scoped** over the changed module(s): resolve `architecture --plan-id {plan_id} resolve --command {canonical} --module {changed_module}` and run the resolved executable, honouring the returned `execution_tier` / `bash_timeout_seconds`. Do NOT restate the resolution/execution-tier logic here — see [`standards/canonical_verify.md`](standards/canonical_verify.md) § "Module-scoped vs whole-tree invocation" and § "Workflow" for the authoritative step body (module-scoped invocation supplies `--module {changed_module}`; the unresolved-canonical skip and the tier hand-off apply identically). After each build call, inspect the result TOON — read `status` and the `errors[]` rows, not the harness exit code (the build wrapper exits 0 even on failure).

   **Documentation-only short-circuit**: a changed-path set with no buildable module yields no module-scoped run (the canonical does not resolve / there is no changed module). Log:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     decision --plan-id {plan_id} --level INFO \
     --message "(plan-marshall:phase-5-execute) No buildable module for deliverable {deliverable} — no module-scoped build runs for this deliverable"
   ```

4. **On non-zero exit** — route the failure through the **existing Step 11 per-task triage path**: persist each failing finding to the Q-Gate store (`manage-findings qgate add`) and return the `triage_required` signal to the orchestrator. Do NOT invent a new triage surface — reuse the Step 11 contract verbatim (`producer=build-runner`, `finding_type=test-failure`).

> **Guideline — file-relocation lint gap.** When a deliverable RELOCATES a file (moves it from one path/module to another), the focused module-scoped per-deliverable build above can MISS lint/structural findings that only surface in a whole-tree sweep: a moved file implicates BOTH its old and new module, but a module-scoped gate sees only one of them. Sequence a relocation deliverable so the whole-tree verify runs AFTER the move completes, and NEVER skip the orchestrator whole-tree gate (Step 11c, Execute-Exit Verify Gate) on a plan that relocates files. The module-scoped per-deliverable build is NOT a substitute for the whole-tree gate on relocations.

### Step 11: Triage Verification Failure

**Applies when**:
- A `profile=verification` task completes with `verification.passed: false` / `next_action: requires_triage`, OR
- Step 9 left a task unfinished with reason `no_changes_detected` or `verification_mismatch`, OR
- A task was marked `infeasible` per Step 6 ("Infeasible deliverable — report, never silently substitute") — the leaf returned `status: infeasible` with an `infeasibility_reason`; this routes to the dedicated "For infeasible blocks" sub-section below, NOT the `verification-feedback` code-fix loop, OR
- The in-context `execute-task` load returned `escalate_ask: true` with `prompt_options[]` — a scope-deviation and/or `smart_and_ask` gate fired and the task is left not-done; this routes to the dedicated "Scope-deviation / `smart_and_ask` escalation yield" sub-section below, NOT the `verification-feedback` code-fix loop

The per-finding LLM core (FIX / SUPPRESS / ACCEPT / AskUserQuestion decisions over the failing findings) is owned by [`../plan-marshall/workflow/verification-feedback.md`](../plan-marshall/workflow/verification-feedback.md). This per-task body is a leaf and does NOT dispatch it — the leaf persists the findings and returns a `triage_required` signal; the main-context orchestrator dispatches `verification-feedback` under `--phase phase-5-execute --role verification-feedback` with `producer=build-runner` (see [`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) and the canonical contract in [`ref-workflow-architecture/standards/agents.md`](../ref-workflow-architecture/standards/agents.md)).

#### Scope-deviation / `smart_and_ask` escalation yield (`escalate_ask`)

**Applies when** the in-context `execute-task` load returned `escalate_ask: true` with `prompt_options[]` — a scope-deviation escalation (Handle Verification Results) and/or a `smart_and_ask` compatibility gate fired, and the leaf left the task not-done. This is a **planning-level operator decision, NOT a fixable code failure** — it is explicitly NOT routed through `verification-feedback` (there is no test/lint/build finding to FIX, SUPPRESS, or ACCEPT). The canonical deviation taxonomy, the three-option shape, and the prohibited "log-and-continue" anti-pattern live in [`ref-workflow-architecture/standards/scope-deviation-escalation.md`](../ref-workflow-architecture/standards/scope-deviation-escalation.md).

Because this per-task body is a **leaf**, it CANNOT fire `ask_question` and CANNOT dispatch. It collects the `prompt_options[]` from the returned `escalate_ask` — batching across every deviation / `smart_and_ask` gate that fired anywhere in this envelope into ONE `prompt_options[]` list — and **yields an `escalate_ask` envelope to the main-context orchestrator** as a new TASK-boundary yield reason alongside `budget_yield` / `blocked` / `infeasible`. The leaf returns a wrapped terminal payload and stops; the orchestrator fires ONE batched `ask_question` and applies each option's side effect post-return (see [`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "Post-return `escalate_ask` batched deviation dispatch"). The leaf's return payload:

```toon
status: escalate_ask
display_detail: "{task_number} escalate_ask: {N} deviation prompt(s)"
escalate_ask: true
plan_id: {plan_id}
prompt_options[N]{id,question,header,options,recommended}:
  ...
```

The orchestrator resolves the prompt and re-dispatches phase-5-execute with each resolution baked in: **Hold the line** resumes the fix loop with the requirement intact; **Accept with rationale** persists the rationale to `decision.log` and the PR body; **Split into follow-up plan** seeds a successor lesson. The leaf performs none of the operator-facing interaction.

#### Pre-triage scope cross-reference

Before composing the triage dispatch, classify the failing file paths against the plan's live footprint (derived on demand from the worktree — `{base}...HEAD` ∪ porcelain). The cross-reference is deterministic — a small Python helper that subtracts the footprint from the union of error paths and returns a `exclusively_out_of_scope` flag:

```bash
python3 .plan/execute-script.py plan-marshall:phase-5-execute:verify_failure_scope \
  classify --plan-id {plan_id} --error-paths {comma_separated_paths}
```

The script derives the live footprint from the worktree (reading `references.json` only for the base ref), classifies each error path, and returns:

```toon
status: success
footprint_resolved: true|false
unresolved_reason: {reason}        # only when footprint_resolved: false
total: N
in_scope_count: I
out_of_scope_count: O
exclusively_out_of_scope: true|false
out_of_scope_paths[O]:
  - {path}
unclassified_paths[N]:             # only when footprint_resolved: false
  - {path}
```

The payload is emitted through the canonical `serialize_toon`, so both path lists are TOON simple arrays that `parse_toon` reads back as lists — parse the block, do not pattern-match it. Each list key is **omitted entirely when its list is empty**, so read the counts (`out_of_scope_count`, `total`) for cardinality and treat an absent key as the empty list rather than as a missing field.

**Read `footprint_resolved` FIRST.** When it is `false` the live footprint could not be derived, so no path was classified: both scope counts are zero, every error path is listed under `unclassified_paths`, and `exclusively_out_of_scope` is `false` because nothing substantiates it. Treat the classification as **absent**, not as a measured "nothing foreign here" — proceed to the standard triage dispatch and do NOT offer the stash remedy below. An unmeasurable footprint reported as an empty one would attribute every failure away from the plan on no evidence.

**When `exclusively_out_of_scope: true`** (which requires `footprint_resolved: true`): the failing tests originate ENTIRELY outside the plan's declared scope (a sibling refactor on the same branch surfaced unrelated breakage). The `[BLOCKED]` triage message MUST include the distinction (e.g., `"All N failures originate outside plan scope: {paths}"`) and the AskUserQuestion offered to the user MUST present **"Stash foreign files and re-verify"** as the default recommended action, alongside the standard FIX / SUPPRESS / ACCEPT options.

**When `exclusively_out_of_scope: false`** (the common case): proceed to the standard triage dispatch below without the foreign-failure annotation. The classification is informational only.

#### Planned-failure exception (breaking-refactor task split)

**Applies before** the standard triage branches below, to a build the leaf ran itself. When a task with `profile: implementation` produces a verification failure that its downstream test-contract task is scoped to fix, the leaf MAY proceed to that task without flagging the failure as an error — this is the only case where "tests fail" is the planned outcome of the implementation step.

The exception, its boundary conditions and who evaluates them belong to [`../phase-4-plan/standards/breaking-refactor-task-split.md`](../phase-4-plan/standards/breaking-refactor-task-split.md) § "(c) The phase-5-execute planned-failure exception" and are not restated here. Evaluate every condition of that section against the build's raw log. The same conditions decide a red narrow unit the leaf runs in the breakable-test gate of `execute-task`.

When any condition does not hold, fall through to the standard triage branches below. When the result is complete and holds planned failures beside the others, name them in the `triage_required` return as `planned_tests[]`, one entry for each failing test (`{test_file}::{test_name}`) and, for a failure that names no test, one for its test file: the orchestrator passes the list to the triage, which creates no fix task for them (see [`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "Verification-feedback triage").

When all conditions hold, log the planned-failure decision, mark the implementation task as `done` with the closing `finalize-step`, and proceed to the next task in the queue (which will be the test-contract task by `depends_on` ordering):

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO \
  --message "(plan-marshall:phase-5-execute) Planned-failure exception applied for {task_id}: verification failed as expected; downstream test-contract task TASK-{downstream_number} will rewrite the affected tests"
```

After the test-contract task completes, the standard verification path resumes — the test-contract task itself MUST produce a green test run; if it does not, that is a real failure and goes through standard triage.

**For infeasible blocks**: The leaf returned `status: infeasible` with an `infeasibility_reason` — the declared deliverable cannot be built as scoped. This is a **planning decision, NOT a fixable code failure**: it is explicitly NOT routed through `verification-feedback` (there is no test/lint/build finding to FIX, SUPPRESS, or ACCEPT). The orchestrator's handling:

1. **Mark the task `infeasible` in the ledger** (the leaf has already done this via `manage-tasks update --status infeasible`; the orchestrator confirms the terminal status is recorded). Because `infeasible` is a terminal state the loop-exit guard does NOT count, it never re-enters the task loop.
2. **Raise `ask_question`.** Open the question by naming what execution has already established — which deliverable could not be built, and the `infeasibility_reason` that stopped it — and then what only the operator can settle: whether the plan is still worth having without it. Offer exactly three gate-level options, the recommended one first:
   - **(a) Re-scope via a new task (recommended)** — the value is still worth having, just not in the shape that was planned; a replacement task carrying a buildable, value-preserving deliverable supersedes the infeasible one and enters the queue.
   - **(b) Drop the task** — this deliverable is not built at all; it leaves the active scope and the rest of the queue carries on without it, so the plan ships smaller than it was written to be.
   - **(c) Abort the plan** — the rest of the plan rests on this deliverable, so continuing would ship something incoherent; the run stops and returns for re-planning.
3. **Record the chosen option to `decision.log`** and act on it. Do NOT dispatch `verification-feedback` on this path — the AskUserQuestion gate is the resolution mechanism.

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     decision --plan-id {plan_id} --level INFO \
     --message "(plan-marshall:phase-5-execute) Infeasible {task_id}: operator chose ({a|b|c}) — {infeasibility_reason}"
   ```

**Acting on (a) — how the replacement task is created and linked.** "Enters the queue" names an existing mechanism, not an aspiration: the replacement is allocated through the same two-step add flow every other run-time task allocation uses, so no new verb is needed and none may be invented.

1. `manage-tasks prepare-add --plan-id {plan_id}` returns a scratch path.
2. Write the replacement task's definition to that path: the buildable, value-preserving deliverable that supersedes the infeasible one, the SAME `deliverable` id as the task it replaces, and a `depends_on` list carrying whatever the infeasible task depended on — the substitution must not lose its position in the ordering.
3. `manage-tasks commit-add --plan-id {plan_id}` creates `TASK-NNN.json` and returns the allocated number as `{replacement_number}`.
4. **Find the dependants before re-pointing them.** No verb answers "which tasks depend on TASK-N" — `manage-tasks list` emits a `tasks_table` that puts `depends_on` out of reach (the verb's own `--help` states that shape contract, and [`../manage-tasks/scripts/_tasks_query.py`](../manage-tasks/scripts/_tasks_query.py) is the producer it is derived from), and `read` needs the task number up front. The dependant set is therefore derived by walking the plan: `list` enumerates every task number, `read` returns each one's `depends_on`, and every task whose returned `depends_on` names the infeasible task is a dependant.

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks list \
     --plan-id {plan_id}
   ```

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks read \
     --plan-id {plan_id} --task-number {number}
   ```

   Walk **every** number `list` returned, including tasks already `done` — a `done` dependant still carries the stale reference, and leaving it there misreports the plan's dependency graph. ⛔ A missed dependant is not a cosmetic omission: it waits forever on a task that is terminal and never becomes runnable, so it stays `pending`, `manage-tasks loop-exit-guard` keeps returning `status: continue` naming it, and the phase never exits. Enumerate exhaustively rather than re-pointing only the dependants that happen to be remembered from planning.

5. Re-point every dependant found in step 4 at the replacement, one call per dependant, so the edge the substitution broke is restored. ⛔ `--depends-on` **replaces the dependant's entire `depends_on` list** — it does not swap one entry into it — so each call MUST carry the dependant's full intended list, not just the new edge. Read the current list first — the same `read` call step 4 makes against this dependant, re-read here so the list written back is the one on disk now:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks read \
     --plan-id {plan_id} --task-number {dependant_number}
   ```

   The returned `task.depends_on` is the list to rewrite: drop the infeasible reference, keep every other one, add `TASK-{replacement_number}`, and pass the whole result space-separated, where `{surviving_refs}` stands for every reference the dependant keeps:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks update \
     --plan-id {plan_id} --task-number {dependant_number} \
     --depends-on {surviving_refs} TASK-{replacement_number}
   ```

   Passing `--depends-on TASK-{replacement_number}` on its own does not restore the broken edge — it silently discards every OTHER dependency the task carried, making it runnable ahead of tasks it still waits on.

The infeasible task itself stays `infeasible`. It is terminal and is never reset to `pending` — the replacement is what carries the work, and re-opening the original would put an unbuildable deliverable back in the queue. Nothing then has to force the loop to resume: the replacement is a pending task, so `manage-tasks loop-exit-guard` returns `status: continue` naming it in `pending_ids`, and that is the signal Step 12a already reads.

**Acting on (b) — how the stale edges are removed.** (b) allocates nothing: the infeasible task stays terminal and the loop continues over whatever pending tasks remain. But where a downstream task depended on the dropped one, that reference has to come OUT of the dependant's `depends_on`, and removing it is a task write the operator MUST perform. ⛔ Leaving it in place is the same deadlock step 4 of (a) above guards against, with no replacement to re-point at: the dependant waits forever on a task that is terminal and never becomes runnable, so it stays `pending`, `manage-tasks loop-exit-guard` keeps returning `status: continue` naming it, and the phase never exits.

1. **Find the dependants exactly as step 4 of (a) above does.** There is no reverse-dependency query on this path either — `list` enumerates every task number, `read` returns each one's `depends_on`, and every task whose returned `depends_on` names the dropped task is a dependant. Walk **every** number `list` returned, `done` tasks included.

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks list \
     --plan-id {plan_id}
   ```

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks read \
     --plan-id {plan_id} --task-number {number}
   ```

2. **Rewrite each dependant's `depends_on`, one call per dependant.** ⛔ `--depends-on` **replaces the dependant's entire `depends_on` list** here exactly as it does under (a) — it does not remove one entry from it — so each call MUST carry the dependant's full intended list. Read the current list first, so the list written back is the one on disk now:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks read \
     --plan-id {plan_id} --task-number {dependant_number}
   ```

   Drop the dropped task's reference from the returned `task.depends_on`, keep every other one, and pass the whole remainder space-separated, where `{surviving_refs}` stands for every reference the dependant keeps:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks update \
     --plan-id {plan_id} --task-number {dependant_number} \
     --depends-on {surviving_refs}
   ```

   When the dropped task was that dependant's **sole** dependency, `{surviving_refs}` is empty and there is nothing to pass back — clear the list explicitly instead, which is the only case this form is correct in:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks update \
     --plan-id {plan_id} --task-number {dependant_number} \
     --depends-on none
   ```

   Never reach for `--depends-on none` while other references survive: it clears EVERY edge outright rather than removing the one, making the dependant runnable ahead of tasks it still waits on.

**Acting on (c).** The run stops with no further task write at all — no dependant is re-pointed and none is cleared, because the plan is going back for re-planning rather than continuing over the remaining queue.

**For `no_changes_detected`**: The implementation task produced no file changes. Triage options:
- **RETRY** → reset the task with `manage-tasks update --status pending`, which reopens every failed step, and its last step when it has no open one (see [`task-contract.md`](../manage-tasks/standards/task-contract.md) § "Task State Machine")
- **FAIL** → mark task `failed` with outcome `no_changes_detected`, log, continue

**For `verification_mismatch`**: The agent claimed verification passed but independent re-run failed. Triage options:
- **FIX** → create fix task to address the actual verification failure
- **RETRY** → reset the task with `manage-tasks update --status pending`, as for `no_changes_detected`
- **FAIL** → mark task `failed` with outcome `verification_mismatch`, log, continue

**For verification task failures** (original behavior):

**11a**: Leave the task's status as it is. This per-task body neither counts nor checks a verification round: the orchestrator's reset that starts the next one (11e) does both, with `manage-tasks update --status pending --count-verification-round`.

**11b**: Go on to 11c however many rounds the task has had. When they are spent, that reset sets the task `blocked` instead of `pending` (see [`task-contract.md`](../manage-tasks/standards/task-contract.md) § "Verification Rounds").

**11c**: Persist each failing finding to the Q-Gate findings store (producer-side; the triage dispatch reads from the store by reference):

```bash
python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings \
  qgate add --plan-id {plan_id} --phase 5-execute --reopen \
  --source qgate --type test-failure --severity {severity} \
  --title "{finding_message}" --detail "{file}:{line}"
```

(One `qgate add` call per finding; the verification task's structured `findings[]` output drives this loop. `--reopen` re-arms a recurrence: a re-filed failure matching a record the previous triage resolved `fixed` returns to `pending` instead of being kept, so the orchestrator's repeated-failure short-circuit guard observes the recurrence in the pending set rather than dropping it through the no-pending branch.)

**Readback gate (mandatory).** A `qgate add` that the primitive REJECTS still exits `0` — per the Operation-failure carve-out above, a zero exit is not evidence the record landed. Because §11d's `triage_required` return is a **by-reference referral** ("the findings are in the store, go read them"), the referral MUST NOT be emitted until the store is observed to hold them. After the `qgate add` loop, read the store back:

```bash
python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings \
  qgate list --plan-id {plan_id} --phase 5-execute --resolution pending
```

Capture each `qgate add` call's returned `status` and test membership in `QGATE_PERSIST_OK` (`success`, `deduplicated`, `reopened`, `kept`), never `status == 'success'` — a rejected persist (`error`) still exits `0`. A persist with status `error` takes the short-readback branch immediately: the record is not in the store. Otherwise compare the returned pending count against the success-plus-reopened count only: a `deduplicated` persist is already pending under its existing hash and a `kept` persist stays under its recorded non-pending resolution by design (the unchanged re-emission keeps resolution, detail and timestamp), so neither adds a pending record and neither may trip the short-readback branch. **When the readback covers them, proceed to §11d.** When the readback is SHORT against that count — one or more `success`/`reopened` findings are absent from the store — do NOT return `triage_required`; take the short-readback branch in §11d instead. A shortfall against the raw persisted total that is fully explained by `kept`/`deduplicated` persists is not a short readback.

**11d**: This per-task body is a **leaf** — it MUST NOT dispatch `verification-feedback` itself. After §11c has persisted each failing finding to the Q-Gate store **and the readback gate has confirmed the store holds them**, return a structured terminal payload to the main-context orchestrator and stop; the orchestrator owns the triage dispatch. See [`ref-workflow-architecture/standards/agents.md`](../ref-workflow-architecture/standards/agents.md) for the canonical leaf/dispatch-topology contract.

**Short-readback branch.** When the readback gate reports fewer findings than the success-plus-reopened count, or any persist returned status `error`, the by-reference referral would point the orchestrator at a store that lacks them — the finding would be silently lost. Return an error payload that carries the un-persisted findings **inline in the payload** instead:

```toon
status: error
error: finding_persist_failed
display_detail: "{task_number} finding_persist_failed: {K} finding(s) lost"
plan_id: {plan_id}
persisted_count: {N}
readback_count: {M}
pending_verify_steps[0]:
unpersisted_findings[K]{type,severity,title,detail}:
  ...
```

The orchestrator consumes the inline findings directly; it does NOT query the store for them.

The leaf's return payload carries the discriminators the orchestrator needs to compose the dispatch:

```toon
status: blocked
display_detail: "{task_number} triage_required: {N} verification finding(s)"
triage_required: true
producer: build-runner
finding_type: test-failure
plan_id: {plan_id}
pending_verify_steps[0]:
```

(`finding_type: lint-issue` for the Step 11b sweep path.) `pending_verify_steps` is empty on this return — it hands back triage, not a build. The return also carries `planned_tests[]` when the planned-failure passage above named planned failures. The findings are already in the per-plan store — the orchestrator's `verification-feedback` dispatch queries them by reference; the leaf does not embed the findings in its return.

**Leaf `running` hand-back (Steps 11 and 11b).** A daemon-routed build that outlives the wrapper bound returns `status: running` with the daemon `job_id` instead of a terminal verdict — on EVERY tier, including a `per_task` leaf run. A leaf that observes `running` MUST NOT background a wait, poll, or re-attach in-leaf, and MUST NOT route it through `verification-feedback` triage (a hand-back carries no findings). It treats the hand-back exactly like an `orchestrator`-tier yield for that step: it leaves the verification uncut, carries the step id in `pending_verify_steps[]`, sets `verification_handback: true`, and returns the orchestrator-tier yield signal (`status: blocked`, `voluntary_checkpoint`) so the orchestrator re-attaches with a bounded `wait` on the handed-back id (see `plan-marshall/workflow/execution.md` § "Orchestrator-tier phase-5 verification", `running` row, and `standards/canonical_verify.md` § "Leaf contract for a `running` hand-back"). The task stays `in_progress` WITHOUT `verification_owed`, because an in-flight step cannot be closed with the hold; the B7 predicate credits that one task to this return's own marker when no owed task is in flight, so a prescribed `running` hand-back is never reclassified as a stall (see `plan-marshall/workflow/execution.md` § "B7").

The orchestrator-side handling — resolving the `verification-feedback` target via `manage-config effort resolve-target --phase phase-5-execute --role verification-feedback`, emitting the `[DISPATCH]` log line, dispatching `verification-feedback` (`producer=build-runner`, `caller_phase: phase-5-execute`) as a top-level `Task:` in the main context, and consuming the triage return to drive the §11e branch — lives in [`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "Verification-feedback triage (leaf returned triage_required)". The per-finding triage core (FIX / SUPPRESS / ACCEPT / AskUserQuestion, smart grouping, overflow, and the Scope-Deviation Escalation guard) is owned by [`../plan-marshall/workflow/triage.md`](../plan-marshall/workflow/triage.md); the dispatch is by-reference (the subagent queries the store as its first workflow step).

**11e** (orchestrator-owned): The orchestrator inspects the `verification-feedback` return per [`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md):

- If `fix_tasks_created > 0` → reset the verification task with `manage-tasks update --status pending --count-verification-round`, which counts the round, reopens every failed step, and reopens the last step of a task that has no open one (a verification-owed task) — see [`task-contract.md`](../manage-tasks/standards/task-contract.md) § "Verification Rounds". A call that returns `status: error` stops the run, and on `limit_spent: true` the task is `blocked` and the run stops, both per [`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "Ending the rounds of a task"; otherwise continue the execution loop (fix tasks execute before the re-queued verification task via the fix-task-first `next` ordering).
- If `fix_tasks_created == 0` AND `overflow_deferred == 0` → mark the verification task complete: finalize every open step, the last one with the closing `finalize-step`; a verification-owed task has no open step, so repeat its last step with `--verification-complete` and `--reversal-verdict-file` naming the record of a fresh reversal check (see [`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "The reversal check of an owed close") (all findings suppressed / accepted / `taken_into_account`).
- If `overflow_deferred > 0` → leave the verification task `pending`; the orchestrator re-fires the triage dispatch on the next phase-5-execute entry (no round is counted).

### Step 11b: Final Quality Sweep (After All Tasks)

After every task in the phase has completed (and Step 11 has resolved any per-task verification failures), but **before** Step 12 transitions the phase, run **one canonical `quality-gate` invocation** as a final sweep — but ONLY when BOTH (a) `phase_5.verification_steps` (cached from Step 2) is non-empty AND (b) the live footprint requires a build, **or `verify:quality-gate` is listed in `phase_5.routed_verification_steps`** (a task-declared routed sweep, compared by its bare step ID — never the `default:`-prefixed form). The whole-tree quality sweep is the ONE footprint-blind phase-5 build surface (Steps 10b and 11c already derive the live footprint on demand and skip when no buildable module is present — see the **Footprint gating** note under the Built-in Step Dispatch Table); condition (b) closes that gap by consulting the **existing** `manage-config build-decision` verb (a thin wrapper over `extension_base.should_execute_build`, the same `build.map ∩ footprint` authority phase-6 uses — NOT a new verb and NOT a blanket phase-5 short-circuit).

**Skip rule (empty list)**: If `phase_5.verification_steps` is empty (e.g., docs-only plans where the manifest composer dropped all verification steps), skip this step entirely — no final sweep, no log, proceed directly to Step 12.

**Already-completed sweep guard (before any resolve/yield)**: read the manifest's `execution_log[]` (`manage-execution-manifest read`). When it already holds a `verify:quality-gate` row with `phase: 5-execute` and `outcome: executed`, the sweep completed — inline or via an orchestrator handback — so do NOT resolve, run, or yield it again; proceed directly to Step 11c. The orchestrator records that row when a handed-back verification step succeeds (`plan-marshall/workflow/execution.md` § "Orchestrator-tier phase-5 verification"), which is what prevents a re-entered leaf yielding the same routed sweep forever.

**Footprint-gate consult (fire condition (b))**: When `phase_5.verification_steps` is non-empty, consult the build-necessity verdict for `quality-gate` BEFORE resolving or running the sweep:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config build-decision \
  --command quality-gate --plan-id {plan_id}
```

Parse `decision` and `reason` from the returned TOON. **When `decision == not_necessary`** (the live footprint is empty or touches no registered `build.map` glob — the docs-only nifi scenario), SKIP the sweep: do NOT resolve, do NOT run any build — **unless `verify:quality-gate` is listed in `phase_5.routed_verification_steps`** (bare-step-ID membership; never compare a `default:`-prefixed form), in which case the task-declared routed sweep proceeds to the resolution and execution steps below and only a footprint-inferred sweep skips. For a skipped sweep, emit a decision-log line naming the footprint `reason`, record the step as `skipped`, and proceed directly to Step 11c:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO \
  --message "(plan-marshall:phase-5-execute) Final quality sweep skipped — build-decision quality-gate returned not_necessary: {reason}"
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest record-step \
  --plan-id {plan_id} --step-id verify:quality-gate --phase 5-execute --outcome skipped \
  --total-tokens 0 --tool-uses 0 --duration-ms 0
```

**When `decision != not_necessary`** (the live footprint touches a buildable glob), the sweep fires — proceed to run exactly one quality sweep, regardless of whether `quality-gate` already appears in the list:

1. Resolve the canonical `quality-gate` build command via the architecture API:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture \
     --plan-id {plan_id} resolve --command quality-gate --audit-plan-id {plan_id}
   ```

   The top-level `--plan-id`, written before the verb, makes the returned `executable` carry the plan id, so the sweep is recorded under this plan — see [`standards/canonical_verify.md`](standards/canonical_verify.md) § Workflow step 1.

2. **Branch on the tier the resolve in step 1 just returned.** That live `execution_tier` is the routing authority (see **Per-step `execution_tier`** above); the manifest's `verify:quality-gate` stamp is the advisory expectation, not the decision. When the live `tier == orchestrator`, the sweep is NOT in the leaf's runnable slice — do NOT run it; return the orchestrator-tier yield signal (`status: blocked`, `voluntary_checkpoint`, `verification_handback: true`) carrying the sweep in `pending_verify_steps[]` so the orchestrator runs it via `await-long-running`. Only when the live `tier == per_task` does the leaf execute the returned `executable` inline. On non-zero exit, persist the failures to the Q-Gate findings store (`manage-findings qgate add --type lint-issue …`) and **return the `triage_required` signal to the orchestrator** with `producer=build-runner` and `finding_type=lint-issue` — same leaf-returns-signal shape as Step 11d above, only the finding type changes. The leaf does NOT dispatch `verification-feedback` itself; the orchestrator owns the dispatch (see [`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "Verification-feedback triage (leaf returned triage_required)") and drives the same fix-task / suppress / accept branch (Step 11e). When the inline `per_task` run returns `status: running` with a daemon `job_id`, the leaf yields exactly as on the `orchestrator` tier above (Step 11 leaf `running` hand-back) — it does NOT triage a hand-back that carries no findings. After the orchestrator's triage resolves, the sweep is NOT re-run — Step 11b runs at most once per phase entry.

3. Emit the bound report — `pass` requires BOTH artifacts observed in THIS entry, in this order; the emission branches on what was actually observed, never on a bare `{pass|fail}` interpolation:

   - (a) **Verdict artifact**: the sweep in step 2 above ran inline AND returned `status: success`, AND its `record-step --outcome executed` call for step id `verify:quality-gate` returned `recorded: true`; OR the sweep completed via the orchestrator's successful handback and its `verify:quality-gate` `execution_log[]` row records `phase: 5-execute` with `outcome: executed` (the already-completed guard above reads that completion). When the sweep was skipped (footprint-gated), yielded to the orchestrator (orchestrator tier) without a completed handback, handed back `running`, or returned anything but success, (a) does not hold — log `"Final quality sweep: pending"` and stop: a canonical that never executed produced no verdict, and a non-verdict binds the report to `pending`, never to `pass`.
   - (b) **Clean-tree observation**: only when (a) holds, run the clean-tree observation below. On `clean: true` log `"Final quality sweep: pass"`. On `clean: false` (corroborated by the non-zero exit) do NOT log `pass`: persist the offending paths as an uncommitted-work finding (`manage-findings qgate add --type lint-issue …`) and return the `triage_required` signal (Step 11d shape, `finding_type: lint-issue`) instead.

This step is the single source of "did the phase end clean?" — it appends the canonical `quality-gate` once after all task-level verification has settled, providing a stable end-of-phase quality signal. Only the manifest's `verification_steps` list controls whether it fires; per-doc skip logic has been removed in favor of this manifest-driven gate (the single parameterized `canonical_verify.md` step carries no embedded skip logic).

**Green-report binding (fail-closed).** A `{pass}` report from this sweep — and from the Step 11c per-bundle gate — is bound to TWO artifacts, and both must hold before the word `pass` is emitted:

1. **The verdict artifact** — the executed canonical's success result, recorded via `manage-execution-manifest record-step --outcome executed` for that step id (Step 8c). A canonical that never executed — unresolved, footprint-gated to `skipped`, or otherwise absent from `execution_log[]` — produced no verdict. No verdict artifact binds the report to `pending`, never to `pass`: a skipped canonical is a non-verdict, not a pass. See [`standards/canonical_verify.md`](standards/canonical_verify.md) § "Fail-closed green-report binding" for the canonical-side statement of this rule.
2. **The clean-tree observation** — a dirty-tracked-source observation of the worktree that returns clean:

   ```bash
   python3 .plan/execute-script.py plan-marshall:phase-6-finalize:post_run_source_guard check \
     --step-id {step_id} --project-dir {worktree_path} --fail-on-dirty
   ```

   A dirty observation — `clean: false` in the payload, corroborated by the non-zero exit — blocks the `pass` report: persist the offending paths as an uncommitted-work finding (`manage-findings qgate add --type lint-issue …`) and return the `triage_required` signal (Step 11d shape, `finding_type: lint-issue`) instead of logging `pass`.

Unverified work therefore reports `pending`, never green — green is unreachable without the verdict artifact on a clean tree.

### Step 11c: Execute-Exit Verify Gate (One `verify` per Affected Bundle)

Per-task verification runs each task's `verification.commands`: the derived ladder the deriver wrote at compose time (per-class `compile` / `test-compile` / `module-tests`, scoped to the deliverable's changed module), plus the resolved quality-gate command the composer appended whenever that gate's step is stamped `per_task`. That ladder is the per-deliverable gate. The **execute-exit verify gate** is the single end-of-phase whole-bundle `verify` that fires exactly **once per affected bundle** at the FINAL state of execute, after every deliverable has settled — replacing both the per-task full suites and the retired holistic verification tasks. Running it once at the queue tail, rather than once per task, is the asymmetric-cost collapse: a whole-bundle `verify` re-runs the same suite no matter how many deliverables touched the bundle, so one run at the final state covers them all.

This gate runs after Step 11b's quality sweep and before Step 12.

1. **Resolve the affected bundle set** from the live plan footprint. Derive the footprint (`{base}...HEAD` ∪ porcelain) and map each path to its owning module:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture \
     which-module --path {changed_path}
   ```

   Collect the distinct module values into the affected-bundle set. The build-class classification and the derived-command mapping are owned centrally by the deriver — see [`../manage-architecture/SKILL.md`](../manage-architecture/SKILL.md) (`derive-verification` subcommand) and [`../manage-architecture/standards/resolve-command.md`](../manage-architecture/standards/resolve-command.md) for the build_map consumer API. Do NOT inline-copy the path heuristics or the build_class → command table here; the central standards are the single source of truth.

2. **Run exactly one `verify` per affected bundle** — for each distinct `{bundle}` in the affected set, resolve and execute the whole-bundle `verify`:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture \
     --plan-id {plan_id} resolve --command verify --module {bundle} --audit-plan-id {plan_id}
   ```

   Branch on the `execution_tier` this resolve just returned — the live tier is the routing authority (the manifest's `verify:module-tests` stamp, which backs the `verify` canonical, is the advisory expectation only). For `tier=per_task` run the build inline with `timeout: bash_timeout_seconds * 1000`; for `tier=orchestrator` the step is NOT in the leaf's runnable slice — return control to the orchestrator carrying the owed bundle verifies in `pending_verify_steps[]` with `verification_handback: true` to run the long build via `await-long-running` (do NOT run it inline, do NOT background it). After each build call the leaf runs, inspect the result TOON — read `status` and the `errors[]` rows, not the harness exit code.

3. **On non-zero exit** — route the failure through the **same leaf-returns-signal path** as Step 11b: persist each failing finding to the Q-Gate store (`manage-findings qgate add --type lint-issue …`) and return the `triage_required` signal to the orchestrator with `producer=build-runner` and `finding_type=lint-issue`. The leaf does NOT dispatch `verification-feedback` itself. The gate runs at most once per phase entry.

4. Emit the bound report per affected bundle — `pass` requires BOTH artifacts observed in THIS entry for THAT bundle, in this order:

   - (a) **Verdict artifact**: that bundle's `verify` in step 2 above ran AND returned `status: success`, AND its `record-step --outcome executed` call for that bundle's verify step id returned `recorded: true`. When the bundle's verify did not run or returned anything but success, (a) does not hold — log `"Execute-exit verify for {bundle}: pending"` and stop.
   - (b) **Clean-tree observation**: only when (a) holds, run the same clean-tree observation Step 11b uses (the `post_run_source_guard check --fail-on-dirty` gate). On `clean: true` log `"Execute-exit verify for {bundle}: pass"`. On `clean: false` do NOT log `pass`: persist the finding and return the `triage_required` signal exactly as Step 11b does.

   The Step 11b **Green-report binding** applies verbatim — `pass` requires the verdict artifact plus the clean-tree observation.

**Skip rule**: when the affected-bundle set is empty (no buildable footprint — e.g., a documentation-only plan whose changed paths resolve to no module), skip the gate entirely. The deriver already stamped zero Python commands on each such deliverable's per-task ladder, so there is no whole-bundle `verify` to run.

### Step 12: Next Task or Phase

- If more tasks in phase → Continue to next task
- If phase complete → run **Step 12a (Pending-tasks transition guard)** below, then log phase outcome and auto-transition to next phase
- If all phases complete → Mark plan complete

#### Step 12a: Pending-tasks transition guard

Before invoking `manage-status transition --completed 5-execute` (see **Phase Transition** section below), refuse to transition when any pending tasks remain OR when the freshness gate refuses. The predicate is a disjunction — either gate refusing alone is enough to refuse the transition, which is exactly what the procedure below implements. Pending-queue emptiness is **necessary but not sufficient**: a task that was marked `done` against a prior code state still leaves the queue empty, yet the codebase the orchestrator is about to ship has never been verified end-to-end. The canonical failure mode for this gap: `loop-exit-guard` returns `pending_count: 0` while the most recent `verify` predated the last source-file mutation, and CI fails on the pushed commit. Step 12a therefore enforces two co-equal gates: (a) `manage-tasks next` only surfaces the head of the queue, so a `null` next does NOT prove the queue is empty when downstream tasks are still in `pending` — fix tasks created by Step 11 triage commonly land here, and a premature transition silently abandons them; (b) the worktree state must clear the freshness gate — either a successful `kind=build` entry exists whose `worktree_sha` matches the current working-tree currency hash (`fresh`), or the single build/no-build authority ruled that no build was owed for this footprint at all (`exempt`, returned before any ledger row is read). Both permit; they are separate status members precisely so the transition record can state which of the two authorised it.

**Script-level enforcement**: the authoritative pending-count check is `python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks loop-exit-guard --plan-id {plan_id}` — see `manage-tasks/SKILL.md` § "Loop-Exit Guard". `status: continue` (with `pending_count > 0` and `pending_ids`) forces the orchestrator to re-dispatch the execution-context; `status: blocked` (with `blocked_ids`) holds the phase without a dispatch, as step 5 below states; `status: success` (with `pending_count: 0`) is the precondition for recording the `clean_exit_queue_empty` termination cause via the `manage-metrics record-dispatch-boundary` verb. The list-based check below remains documented for backwards compatibility with existing callers — both forms read the same on-disk state, but `loop-exit-guard` is the canonical surface and the verb the orchestrator MUST consult.

**Worktree-state freshness enforcement**: the authoritative freshness check is `python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks pre-commit-verify-freshness --plan-id {plan_id}` — see `manage-tasks/SKILL.md` § "Pre-Commit Verify Freshness". The script reaches its verdict by one of **two disjoint routes**, and the status member it returns names which one ran:

- **The exemption route.** The script first consults the single build/no-build authority. On a `not_necessary` verdict no `kind=build` entry could legally exist for this footprint, so it returns `exempt` carrying the authority's own `reason` **before any ledger row is read**. Nothing about the working tree was examined.
- **The ledger-scanned route.** Otherwise it recomputes the current working-tree currency hash (`worktree_sha`) and scans the unified change-ledger for a `kind=build` entry with `status == success` whose `worktree_sha` matches — `status`, not `exit_code`, because the build wrapper exits 0 on timeout. The primary predicate is tier-agnostic: it filters on `kind`, `status`, and `worktree_sha` only, never `plan_id`, so an orchestrator-driven global-tier build satisfies the gate exactly as a plan-scoped build does. Each matching row's `notation` is then cross-checked against the build notations this project's architecture resolves, so a row naming a build this project never runs cannot prove freshness; the check stays build-tool-agnostic, since a Maven/Gradle/npm build passes whenever the architecture resolves that notation here. Citable rows that cover the change — one alone, or several between them — yield `fresh`, naming the rows the verdict rests on. See `marketplace/bundles/plan-marshall/skills/manage-change-ledger/SKILL.md` for the ledger and `worktree_sha` primitive.

The script returns one of **four** statuses. Exactly two of them permit the transition, and they permit **on different bases**: `fresh` (a build was observed against this exact tree) and `exempt` (no build was owed, so nothing was examined). `stale` and `undecidable` block the transition with the same `[BLOCKED]` log line shape used for the pending-tasks branch. ⛔ Read the member — a predicate of the shape "not `stale` and not `undecidable`" admits any future member the script gains, which is the fail-open ADR-009 forbids. The gate fails closed by design — there is no LLM judgement and no "probably fine" fallback. Pending-queue emptiness and worktree freshness are **co-equal** gates: both MUST succeed before the phase may transition.

Both gates are **evaluated before either is acted on**. Evaluation order is fixed: the freshness check runs FIRST, unconditionally, and the pending-count query runs second — neither short-circuits the other. This ordering is load-bearing, not cosmetic: a procedure that branched on the pending count first would leave the freshness gate unevaluated whenever pending tasks remain, and step 6's `--force` escape would then bypass a gate that never ran, leaving no record that the tree was never examined. Running both first puts both verdicts in hand no matter which one refuses.

1. Run the freshness check — **unconditionally, and before any branch on the pending count**:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks \
     pre-commit-verify-freshness --plan-id {plan_id}
   ```

   Parse `status` from the returned TOON, along with whichever of `reason`, `worktree_sha`, `ledger_path`, `matched_notation`, and `observed_status` the returned payload carries. A `fresh` payload also carries `contributing_rows` (every row the verdict rests on), and a cross-check `stale` payload carries `missing_analyses` (what to run); both are defined in `manage-tasks/SKILL.md` § "Pre-Commit Verify Freshness" and are not restated here. Hold the verdict; do not act on it yet.

2. Query the pending-task list:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks list \
     --plan-id {plan_id} --status pending
   ```

   Parse the row count and the `TASK-{number}` identifiers from the returned `tasks_table`. Hold that verdict too.

3. **Freshness gate verdict.** Branch on the status member itself — never on the absence of a refusal. The two permitting branches record a basis line; because the transition now also depends on the pending gate, that basis line is emitted at step 5, once both gates have permitted and the transition is actually going ahead. The two refusing branches log their `[BLOCKED]` line here, at the point the refusal is established.

   **On `status: fresh`**, a build was observed against this exact working tree. The freshness gate PERMITS on `basis=ledger-verified`; the basis line emitted at step 5 is:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level INFO \
     --message "[STATUS] (plan-marshall:phase-5-execute) Worktree freshness: basis=ledger-verified (worktree_sha={worktree_sha}, matched_notation={matched_notation}) — transitioning 5-execute -> 6-finalize."
   ```

   That is the single-row form. When `contributing_rows` holds two or more rows, append the `rows={N}` term directly after the basis value — the multi-row term owned by `phase-6-finalize/standards/push.md` § "Mark Step Complete", where `{N}` is the length of `contributing_rows`.

   **On `status: exempt`**, no build was owed for this footprint, so **nothing was examined** — the freshness gate PERMITS on the exemption, not on evidence. It is authorised, and the record must say so, because a transition record identical to the `fresh` one would leave no reader able to tell an observed tree from an unexamined one. The basis line carries the gate's own `reason` and is emitted at step 5:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level INFO \
     --message "[STATUS] (plan-marshall:phase-5-execute) Worktree freshness: basis=exempt-unscanned (reason={reason}) — no build was owed for this footprint, so no ledger row was read and the working tree was not examined. Transitioning 5-execute -> 6-finalize on the exemption, not on observed build evidence."
   ```

   **On `status: stale` or `status: undecidable`**, the freshness gate REFUSES. Log a `[BLOCKED]` line here — the refusal is established at this point regardless of what the pending gate says:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level ERROR \
     --message "[BLOCKED] (plan-marshall:phase-5-execute) Worktree state not verified: {reason} (worktree_sha={worktree_sha}, ledger_path={ledger_path}) — refusing to transition 5-execute → 6-finalize. Re-dispatch a verify run, or invoke with --force to override."
   ```

   Substitute the placeholders with the corresponding fields from the script's TOON output. **Both refusing branches carry `reason`**; which further fields a given route carries — and which it omits — varies by route, so append whichever the returned payload actually carries and substitute `-` for any field absent from it. The reasons each refusing status has, the fields each route carries, and the remedy each one owes are the reason table in `manage-tasks/SKILL.md` § "Pre-Commit Verify Freshness"; read them there rather than from a copy here, so this site cannot fall behind the vocabulary as it grows. Do NOT call `manage-status transition` and do NOT auto-continue to finalize.

   **The recovery path depends on the `reason` — do not re-dispatch reflexively.** Read the remedy the returned `reason` owes from that same table before dispatching anything.

4. **Pending-tasks gate verdict.** **If the count parsed at step 2 is zero**, the pending gate PERMITS. **If it is non-zero**, the phase is NOT complete and the pending gate REFUSES — log a `[BLOCKED]` line here:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level ERROR \
     --message "[BLOCKED] (plan-marshall:phase-5-execute) Pending tasks: {ids} — refusing to transition 5-execute → 6-finalize. Re-enter the execute loop to complete pending tasks, or invoke with --force to override."
   ```

   `{ids}` is a comma-separated list of `TASK-{number}` identifiers parsed from the `tasks_table`. Do NOT call `manage-status transition` and do NOT auto-continue to finalize.

5. **Combine the two verdicts.** The gates are co-equal and conjunctive to permit: the transition proceeds only when the freshness gate permitted (step 3) AND the pending gate permitted (step 4). Emit the step-3 basis line for the permitting freshness member, then proceed to Phase Transition.

   Neither gate sees a task whose verification rounds have ended: such a task is `blocked`. Call `manage-tasks loop-exit-guard --plan-id {plan_id}`; when it answers `status: blocked`, or a pending finding is owned by a `failed` or `infeasible` task, do NOT emit a basis line and do NOT call `manage-status transition`, whatever the two gates say: return to the orchestrator, which applies [`plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "Ending the rounds of a task". The transition refuses a blocked task on its own (`blocked_tasks_hold_phase`). The way past is the operator's decision described there, not step 6.

   **If EITHER gate refused**, abort — the refusing gate has already logged its `[BLOCKED]` line, and both gates' verdicts are on the record either way. Do NOT emit a basis line when the transition is not going ahead: `basis=ledger-verified` / `basis=exempt-unscanned` is a record OF a transition, and emitting one for a transition that was refused would assert a phase advance that never happened. Do NOT call `manage-status transition` and do NOT auto-continue to finalize. The only route past a refusal is step 6.

6. **`--force` escape**: when the orchestrator is invoked with `--force`, log the override decision, then proceed to Phase Transition. The escape covers both gates — pending tasks left intact AND a refusing freshness status (`stale` or `undecidable`) — and it can do so honestly precisely because steps 1-4 evaluated BOTH gates before either was acted on: every placeholder below carries a real value read off a verdict that was actually reached, never a placeholder for a gate that was skipped. Emit one decision line per gate that **actually refused**; a gate that permitted is not being overridden and gets no line. A `fresh` or `exempt` freshness verdict therefore produces no freshness override line, because it permitted on its own and needed no override.

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     decision --plan-id {plan_id} --level WARNING \
     --message "(plan-marshall:phase-5-execute) Pending-tasks guard overridden via --force — transitioning with {count} pending task(s): {ids}"
   ```

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     decision --plan-id {plan_id} --level WARNING \
     --message "(plan-marshall:phase-5-execute) Worktree-freshness guard overridden via --force — transitioning with status={status}"
   ```

   Append `reason={reason}` to the message body on **both** refusing branches — `stale` and `undecidable` alike carry one — and append `observed_status={observed_status}` as well whenever the field is present. An override is precisely the moment the reason matters most: overriding a `build_killed` refusal is a materially different decision from overriding a `worktree_mutated` one, and a decision line that omits which was overridden is not an audit record. This mirrors the `--force` escape format in `phase-6-finalize/standards/push.md` § Freshness precondition.

   The `--force` escape is a deliberate safety valve for triage-driven aborts (the user has already decided the pending tasks are out-of-scope, or that the stale-freshness signal is being addressed elsewhere) — never invoke it programmatically from inside the loop. `--force` does not pass a `blocked` task: the transition refuses it whatever was logged here, and only the operator's call on the task, described in the section step 5 names, lets the phase end.

### Step 4.5: Capture Session Token (Once per phase)

At phase start, capture the runtime session token so downstream metrics operations can reference it:

```bash
python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime \
  session capture --plan-id {plan_id}
```

On Claude Code the runtime reads the stored `session_id` from the `SessionStart` hook. On OpenCode it measures `$OPENCODE_SESSION_ID` against the session store, resolves it to the plan's ROOT session (bounded by the plan's worktree, so a long-lived outer session the operator left open is not taken as the plan's root) and stores that root in the plan's `session_ids` metadata. An absent or unresolvable store declines with its named reason, and the phase proceeds normally.

### Step 13: Log Phase Completion (When phase completes)

Substitute `{N}` with the count of tasks marked `done` during this phase entry and `{M}` with the total task count from the plan, then emit the canonical phase-exit `[STATUS]` line:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-5-execute) Execute phase complete — {N}/{M} tasks done"
```

**Add visual separator** after END log:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  separator --plan-id {plan_id} --type work
```

---

## Delegation

When checklist items specify delegation, invoke the appropriate agent/skill:

| Checklist Pattern | Delegation |
|-------------------|------------|
| "Run build" / "maven" / "npm" | See `standards/operations.md` |
| "Delegate to {agent}" | `Task: {agent}` |
| "Load skill: {skill}" | `Skill: {skill}` |
| "Run /command" | `SlashCommand: /command` |

---

## Auto-Continue Behavior

Execute continuously without user prompts except:
- Error blocks progress
- Decision genuinely required
- User explicitly requested confirmation

**Do NOT prompt for**:
- Phase transitions
- Task transitions
- Routine confirmations

### B7 — voluntary_checkpoint no-progress reclassification

The deterministic no-progress rule is owned by `manage-tasks loop-exit-guard`'s no-progress mode (`evaluate_no_progress` in `_tasks_query.py`): it is entered for a return provisionally classified `voluntary_checkpoint` and for a return that carries a hand-back pair (the latter with `--provisional-cause voluntary_checkpoint`, so the predicate can decide it), passing `--consumed-tokens` and `--completed-tasks-delta` plus — for a hand-back — `--verification-handback` with `--pending-verify-steps`, and for a pending operator escalation — `--operator-escalation` with a positive `--operator-escalation-questions`; record the `classification` it returns. Every other return keeps its own cause and is not evaluated. The predicate, its 50,000-token threshold, the owed-task exclusion, the scoped hand-back and operator-escalation exemptions and the decision-log shape are stated once in [`plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "B7 — voluntary_checkpoint no-progress reclassification" and are not restated here. A hand-back exempts only the task it is about: an owed task never counts toward the predicate's `in_progress_count`; a `running` hand-back, whose task stays `in_progress` without the owed hold, credits that one task to the return's own marker when no owed task is in flight; a further non-owed stall beside a hand-back is still `error`; and a hand-back naming a step id outside the manifest's composed list exempts nothing. A pending operator escalation exempts only the task the return is about on the same scoped terms — it is not exempt without a question, and a further stalled neighbour still makes the predicate hold. Both measurements are required and neither may be negative; an absent or negative figure is `no_progress_not_decidable`. A genuine stall routes to `error` with all three predicate values logged.

### Forbidden: agent-initiated checkpoints

Phase-5-execute MUST drive the task loop to one of three terminal outcomes inside a single dispatch:

1. All pending tasks complete and the phase transitions to `6-finalize`.
2. A fatal error captured via the **Error Handling** section (including the pending-task drift error below).
3. A triage-driven `blocked` outcome that the skill itself acknowledges via `manage-tasks` status updates.

**Improvising a "progress checkpoint" return is a workflow violation.** Specifically, the dispatched agent MUST NOT:

- Emit a "Returning control to orchestrator" / "checkpoint reached" / "partial-completion handoff" line and stop with pending tasks still in the queue.
- Return a TOON payload that summarises "N of M tasks done, please re-dispatch" without one of the three terminal outcomes above.
- Ask the user whether to continue when no genuine decision is required (loop fatigue is not a decision point).
- Return the bare `task_complete` payload from the in-context `execute-task` load verbatim while pending tasks in the SAME `envelope_id` group remain. This is the **`task_complete_returned_verbatim`** defect and the direct violation of the one-context-per-phase invariant (§ "Dispatched workflows vs inline steps"): the phase completes in exactly ONE dispatch per envelope group — `envelope_count` dispatches, NEVER one per task — so a bare `task_complete` echo collapses the envelope loop into a wasteful per-task re-dispatch. `execute-task`'s `next_action: task_complete` is a PER-TASK signal THIS envelope loop consumes to advance to the next same-`envelope_id` task; it is never the envelope's terminal return. The envelope MUST keep looping over its own group until the group is exhausted, then yield via the wrapped `budget_yield` payload (§ "Deterministic exit clause") — never a bare `task_complete`.

Agent-initiated re-dispatch is a control-flow drift that can cause `[OUTCOME]` log coverage gaps — the script-level `[OUTCOME]` guard in `manage-tasks finalize-step` closes the audit-trail gap, but the underlying drift also needs to be ruled out at the skill level. The orchestrator (`plan-marshall` workflows) is the single component allowed to start, re-dispatch, or terminate phase-5-execute; the dispatched agent does not get to vote.

**The two legitimate yields.** Two returns leave the loop without a fatal error and without improvisation, and each is distinguished from a forbidden checkpoint by MANDATORY observable signals:

1. **`budget_yield`** — the envelope-group read (see § "Deterministic exit clause (envelope-group read)") yields when the next pending task's `envelope_id` differs from the assigned group. This is NOT a forbidden checkpoint — it is the plan-time-packed dispatch boundary the bin-packer pre-computed. Signals: (a) a `budget_yield` decision-log entry naming the assigned and next `envelope_id`, and (b) a wrapped terminal TOON carrying `budget_yield: true` with `tasks_remaining > 0` — never the bare `task_complete` echo. The orchestrator classifies the wrapped, logged yield as `termination_cause: budget_yield` (a legitimate yield) and re-dispatches the next envelope group; a bare `task_complete` return with pending tasks is still classified as the `task_complete_returned_verbatim` drift.

2. **`verification_handback`** — the leaf hands an orchestrator-tier build back instead of running it (Step 11b, Step 11c, the `running` hand-back, or a per-task verification closed with `--verification-owed`). This is NOT a forbidden checkpoint either: the workflow PRESCRIBES it, and the leaf cannot reap that build. Signals: (a) `verification_handback: true` on the terminal payload, and (b) a NON-EMPTY `pending_verify_steps[]` naming the steps it hands back. The orchestrator runs those steps through `await-long-running`, and classifies the return as `termination_cause: verification_handback` when every named id is in the manifest's composed `phase_5.verification_steps` and no FURTHER non-owed task stalled in the same dispatch (§ "B7"); otherwise the returned cause stands. A yield that names no step (a `true` with an empty list, or an empty list in free text) IS a forbidden checkpoint: it reports an obligation it cannot name.

These two are the only yields that are NOT error handling: they leave the loop on a non-error return and are recognised by the signals above. A genuine stall beside a valid hand-back overrides that classification: when the return carries a valid `verification_handback` pair AND a further non-owed task is still `in_progress` AND the predicate's other two conjuncts hold (a `0` completed delta and more than 50,000 consumed tokens), the B7 predicate reclassifies the dispatch as `error` with `classification_reason: no_progress_predicate_holds_beside_handback` (§ "B7"), so it is recorded as `error`, not as `verification_handback`. The other two sanctioned TASK-boundary re-dispatch points named in § "Dispatched workflows vs inline steps" are equally prescribed non-completions with their own ledger causes, not clean yields: `triage_required` hands the orchestrator a findings signal to triage (`returned_with_findings`), and `baseline_drift` is the recoverable conflict a `2-refine` re-cycle answers (`baseline_drift`). Neither is a fatal error and neither is a forbidden checkpoint. A return that carries no discriminator, no findings signal, no drift, no error and pending tasks in the assigned envelope group is the forbidden checkpoint the three terminal-outcome rule above describes.

### Deterministic exit clause (envelope-group read)

The loop's continue-vs-yield decision is **pre-computed at plan time** by the bin-packer (phase-4-plan's `manage-tasks pack-envelopes`, deliverable 3) — the executor makes NO runtime cost decision at all. **Harness reality (the WHY):** a running subagent CANNOT measure its own context-window usage mid-turn — no tool, env var, signal, or API returns "tokens used/remaining" to the model during execution; the `<usage>` block reaches the *caller* only AFTER the subagent returns. A runtime `remaining_budget` therefore has no source and cannot be the comparand. The packing decision is consequently moved entirely to plan time, where every task's `predicted_cost_tokens` is a known constant: the bin-packer groups tasks (in `depends_on` order, accumulating cost under `per_envelope_budget_tokens`) and stamps each with an `envelope_id`. At runtime the executor only READS that grouping.

The continue-vs-yield clause is therefore a trivial countable check, evaluated in canonical order:

> **Small-plan short-circuit**: If `tasks_total <= 2` (read from `phase_5.tasks_total` in the execution manifest cached at Step 2), the queue is trivially one envelope — continue to the next task until the queue is empty or a terminal outcome fires. (Informational only under plan-time packing; a small plan already packs to a single envelope.)
>
> **Final-task long-running-verify short-circuit**: If BOTH (a) the current task is the final task in the queue (`task_index + 1 == tasks_total`) AND (b) its resolved verification command is in the known long-running build set (`verify`, `coverage`, `quality-gate` fully scoped), continue and finish in-dispatch. Re-dispatching at the queue tail to run a long-running build pays the full dispatch overhead for zero scheduling benefit (no subsequent task ever runs). Log the suppression decision via `manage-logging decision`. (Informational only under plan-time packing; the final task is already inside the last envelope.)
>
> **Envelope-group read** (applies when neither short-circuit fires): After the just-completed task, peek the next pending task via `manage-tasks next` and read its `envelope_id` (surfaced on the `next` result dict). **If the next pending task's `envelope_id` equals the assigned group: continue to it. Else (the next task belongs to a different envelope, or the queue is empty): yield.** This is a pure equality check — NO cost summing, NO threshold evaluation, NO `remaining_budget`, NO self-measurement.

The packing already encodes the budget decision, so the two short-circuits above are now informational rather than the budget mechanism. The clause runs once after each task completes — between `manage-tasks finalize-step` of the closing step (which fires the canonical `[OUTCOME]`) and the next `manage-tasks next` call. There is no intermediate decision point.

A fix task allocated after packing carries its assigned envelope explicitly (at-creation assignment — the live envelope when the fix blocks pending tasks in it, otherwise a new trailing envelope), so the equality check above treats it exactly like a packed task: a fix assigned to this envelope continues in-dispatch (and `next` already returns it ahead of the envelope's remaining deliverable tasks via the fix-task-first ordering), while a fix in a trailing envelope yields through the group-exhausted path below.

**Group-exhausted yield path** — when the envelope-group read decides to yield because the next pending task's `envelope_id` differs from the assigned group (and the queue is NOT empty), the executor MUST distinguish this legitimate plan-time-packed yield from a forbidden checkpoint by doing BOTH:

1. **Log a `budget_yield` decision** naming the assigned `envelope_id`, the just-completed task, and the next task's differing `envelope_id`:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     decision --plan-id {plan_id} --level INFO \
     --message "(plan-marshall:phase-5-execute) budget_yield: envelope {my_envelope_id} exhausted after {task_id}; next pending task TASK-{next_number} belongs to envelope {next_envelope_id} — yielding to orchestrator for the next envelope-group dispatch"
   ```

2. **Return a wrapped, discriminated terminal TOON** carrying an explicit yield discriminator — `status: success`, a `display_detail` naming the envelope-group yield, and `tasks_remaining > 0` — NEVER the bare `task_complete` echo from `execute-task`:

   ```toon
   status: success
   display_detail: "envelope {my_envelope_id} exhausted — {tasks_remaining} task(s) remain in later envelopes"
   plan_id: {plan_id}
   tasks_completed: {N}
   tasks_remaining: {M}
   budget_yield: true
   envelope_id: {my_envelope_id}
   next_envelope_id: {next_envelope_id}
   pending_verify_steps[0]:
   ```

   The orchestrator classifies this return as `termination_cause: budget_yield` (see [`plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "Termination-cause classification") — distinct from the `task_complete_returned_verbatim` failure mode — and re-dispatches the next envelope group.

**Cross-reference to the three terminal outcomes** — the envelope-group read is the **continue-vs-yield** decision, not a fourth terminal outcome. When it says "yield", the agent still exits via the group-exhausted yield path above (a wrapped terminal TOON with `budget_yield: true`), which is a legitimate use of the queue-not-empty success return — NOT a partial-completion checkpoint (that path is explicitly forbidden by the section above). The in-flight task's state is already persisted by `manage-tasks finalize-step` so resumption by the next envelope dispatch is lossless.

**Audit diagnostic ledger** — when investigating throughput or calibration questions, compare each envelope's per-dispatch ACTUAL tokens (the orchestrator's post-return `<usage>`) against the SUM of `predicted_cost_tokens` for the tasks in that envelope (prediction-vs-actual calibration of the size→token table). A systematic over- or under-prediction across envelopes is the signal that the `cost_size_token_table` magnitudes (`per_envelope_budget_tokens` consumers) need recalibration; the orchestrator owns that feedback loop because only it sees the post-return token counts.

---

## Phase Transition

When transitioning from execute phase to finalize, first record phase metrics through the platform runtime:

```bash
python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime \
  metrics capture --plan-id {plan_id} --phase 5-execute
```

On Claude Code the runtime reads the stored `session_id` and captures token usage from the transcript. On OpenCode it returns `no-op` for the PERSISTENCE boundary, but token accounting is not lost: `metrics enrich` measures the plan's captured session ids against the OpenCode session store and attributes the measured usage to the phase windows, so manual `--total-tokens` is a fallback rather than the only source.

Then update the phase status:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status transition \
  --plan-id {plan_id} \
  --completed 5-execute
```

**On any non-`success` result, the phase did NOT advance.** Apply the [refused-transition halt rule](../ref-workflow-architecture/standards/phase-lifecycle.md#refused-transition-halt-rule): ANY result whose `status` is not `success` — exit 1 or exit 0, `status: drift` included — emits the `[ERROR]` work-log line carrying the refusal payload verbatim, reads no auto-continue config, and returns the structured error payload (§ Error Handling) carrying the transition's refusal payload verbatim. This leaf performs no recovery itself: the orchestrator's [`execution.md`](../plan-marshall/workflow/execution.md) § "Execute Phase Completion" routing — including the two tree-state recovery codes — decides the next move.

**After a `status: success` transition**, check `finalize_without_asking` config:
```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-6-finalize get --field finalize_without_asking
```

- **IF `finalize_without_asking == true`**: Log and auto-continue to finalize phase
- **ELSE (default)**: Stop and display `"Run '/plan-marshall-plan-marshall action=finalize plan={plan_id}' when ready."`

---

## Output

phase-5-execute returns on five terminal paths (queue empty → transition; fatal error; triage `blocked`; deliverable `infeasible`; scope-deviation `escalate_ask`). The minimum contract every workflow doc that implements `ext-point-execution-context-workflow` MUST return is:

```toon
status: success | error | blocked | infeasible | escalate_ask
display_detail: "<{tasks_completed} tasks complete, {tasks_remaining} remaining>"
plan_id: {plan_id}
tasks_completed: {N}
tasks_remaining: {N}
verification_handback: {true | false}
pending_verify_steps[N]: {step ids from phase_5.verification_steps this return hands back — present on every branch, [0] when none}
infeasibility_reason: {required when status=infeasible — why the declared deliverable cannot be built as scoped}
prompt_options[N]{id,question,header,options,recommended}: {required when status=escalate_ask — the batched scope-deviation / smart_and_ask questions for the orchestrator to fire}
```

`display_detail` shape on success: `"{tasks_completed} tasks complete, {tasks_remaining} remaining"` (e.g. `"7 tasks complete, 0 remaining"`). `pending_verify_steps` is carried on every branch — only the orchestrator-tier yield lists owed steps; every other branch carries it `[0]` (empty), so a leaf that owes the orchestrator a build never reports it in free text. **`verification_handback` is the discriminator that names that obligation: it is `true` on exactly the returns whose `pending_verify_steps[]` is non-empty** — Step 11b, Step 11c, the leaf `running` hand-back, and a per-task verification that resolved to the orchestrator tier and was closed with `--verification-owed` — and `false` on every other branch. A `true` without a non-empty list is malformed: the orchestrator ignores the discriminator and treats the return as no build obligation. The orchestrator classifies a valid discriminator+list pair as `termination_cause: verification_handback`, never as `voluntary_checkpoint` and never as `error` unless the B7 predicate reclassifies it because a further non-owed task stalled in the same dispatch (see [`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § B7). On `blocked`: `"{task_number} blocked: {short reason}"`. On `infeasible`: `"{task_number} infeasible: {short reason}"`. On `escalate_ask`: `"{task_number} escalate_ask: {N} deviation prompt(s)"`. On error: short error label from § Error Handling. All values are ≤80 chars, ASCII, no trailing period. The `infeasible` return carries `infeasibility_reason`; the orchestrator routes it to the Step 11 "For infeasible blocks" planning gate (drop / re-scope / abort via AskUserQuestion), NOT the `verification-feedback` code-fix loop. The `escalate_ask` return carries `prompt_options[]`; the orchestrator fires ONE batched `ask_question` (§ "Post-return `escalate_ask` batched deviation dispatch" in `execution.md`) and re-dispatches with the resolutions baked in, NOT the `verification-feedback` code-fix loop.

---

## Error Handling

On any error, **first log the error** to work-log:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-5-execute) {task_id} failed - {error_type}: {error_context}"
```

### Script Failure (Lessons-Learned Capture)

**ON SCRIPT FAILURE**: When any `python3 .plan/execute-script.py` invocation exits non-zero, emit the canonical `[ERROR]` script-failure line to work-log BEFORE any retry or abort. This is distinct from the `[ERROR]` task-failure line above — that one captures end-of-task failure context; this one captures every individual non-zero script exit so caller-name drift, argparse rejections, and "Unknown notation" failures stay visible in `work.log` instead of hiding in `script-execution.log`.

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-5-execute) Script {notation} {sub} failed: exit_code={N}, args={...}"
```

Substitute `{notation}` with the failing script's `bundle:skill:script` notation, `{sub}` with the subcommand (or `-` when none), `{N}` with the observed exit code, and `{...}` with a compact rendering of the call's arguments (mask any obviously sensitive values).

After the emit:
1. Capture error context (script path, exit code, stderr)
2. Continue with normal error recovery (retry, fail task, etc.)

**A script or a verb that the plan itself adds.** The executor of the worktree carries the script map and the argparse surface it was generated with, so it refuses a script or a verb that the plan itself adds in its own branch — an `Unknown notation` for a new script, an `unknown_verb` for a new verb. That refusal is no defect of the call. Refresh the executor of the worktree, then repeat the refused call:

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow worktree-executor-refresh \
  --plan-id {plan_id}
```

Read `executor_regenerated` from the result: on `true` repeat the refused call; on `false` report the returned `executor_detail` and continue with the error recovery above. Never rebuild the executor by calling `generate_executor.py` directly. The verb's contract is stated in [`../workflow-integration-git/SKILL.md`](../workflow-integration-git/SKILL.md) § "worktree-executor-refresh" and is not restated here. A refusal of a script or a verb the plan does not add is an ordinary script failure and takes the recovery above.

### Pending-task drift (fatal)

**ON a `null` next that carries `tasks_without_open_step`**: this is no drift yet. Run the `way_out` call of each listed task, then call `manage-tasks next` again and continue with the task it returns. An `add-step` call leaves its target and intent open; when the task's own record does not name them, go on to the fatal route below. So does a `way_out` call that is refused, and a second `null` answer.

**ON `manage-tasks next` returning any other `null` next while pending tasks remain**: this is a fatal control-flow drift, not a routine "no work to do" signal. The two known triggers are (a) a malformed `depends_on` graph that leaves every pending task waiting on a non-existent predecessor and (b) a misclassified `in_progress` task that the loop cannot advance. Either way, transitioning to finalize would silently abandon the pending tasks.

When the loop receives such a `next: null` from `manage-tasks next`, immediately query `manage-tasks list --status pending`. If the pending count is non-zero, treat it as a fatal error:

1. Emit the canonical `[ERROR]` line to work-log:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-5-execute) Pending-task drift: manage-tasks next returned null while {N} task(s) still pending — {ids}. This is a fatal control-flow error; do NOT transition to finalize."
   ```

2. Do NOT call `manage-status transition --completed 5-execute`. Do NOT auto-continue. Return a structured error payload (see **Error Handling** above) so the orchestrator can either re-enter execute (if the cause is a recoverable dependency-graph repair) or surface the failure for human review.

The Step 12a "Pending-tasks transition guard" (in the Execution Loop) is the structural check that prevents the transition; this section names the failure mode at the error-taxonomy level so the orchestrator can route the recovery.

### Other Errors

| Error | Options |
|-------|---------|
| Build failure | Fix and retry / View log / Skip task |
| Test failure | Fix tests / View details / Skip task |
| Dependency not met | Complete dependency / Skip check |

---

## Integration

### Command Integration
- **/plan-marshall-plan-marshall action=execute** - Primary entry point invoking this skill

### Related Skills
- **phase-4-plan** - Creates tasks from deliverables (previous phase)
- **phase-6-finalize** - Shipping workflow (commit, PR) (next phase)

### Phase-boundary metric bookkeeping

The `5-execute → 6-finalize` phase boundary itself is recorded by the
orchestrator (`plan-marshall:plan-marshall` workflows) via the fused
`manage-metrics phase-boundary` call — see
`marketplace/bundles/plan-marshall/skills/manage-metrics/SKILL.md` §
`phase-boundary` for the API. Per-task `manage-tasks finalize-step` calls
during the execution loop are unchanged.

Per-task subagent token aggregation is handled by Step 8b
(`accumulate-agent-usage`) which persists each dispatched agent's `<usage>`
totals to `.plan/local/plans/{plan_id}/work/metrics-accumulator-5-execute.toon`.
The orchestrator's `phase-boundary` call reads this accumulator file as a
fallback when its explicit token flags are omitted — so the orchestrator
does not need to maintain a parallel running sum in model context.

**Loop-back re-entry and boundary monotonicity.** A finalize loop-back
re-enters `5-execute` and re-records its work under `phase=5-execute`, so a
later phase's `start_time` can end up preceding this phase's already-closed
`end_time`. `manage-metrics generate` carries a render-time monotonicity
detector that surfaces the resulting non-monotonic boundary (a top-level
`boundary_monotonicity` warning plus a per-phase annotation) and guards the
idle residual for the affected phase, rather than silently emitting a corrupt
residual derived from the overlapping window. The detector is read-only — it
never rewrites the recorded `start_time` / `end_time` fields and never touches
the `#812` `end_time`-keyed partial verdict. See
`manage-metrics/standards/data-format.md` § "Boundary Monotonicity (Loop-Back
Re-entry)".

## Canonical invocations

The canonical argparse surface for the three entry-point scripts this skill registers: `scope_creep_check.py`, `verify_failure_scope.py` and `reversal_check.py`. The plugin-doctor `missing-canonical-block` rule checks that this section is PRESENT, matching its heading only — the body is never read; `manage-invocation-invalid` derives its accept-set from a live `--help` walk rather than from this section. Consuming docs xref this section by name instead of restating the command inline. See [`pm-plugin-development:plugin-script-architecture` cross-skill-integration.md](../../../pm-plugin-development/skills/plugin-script-architecture/standards/cross-skill-integration.md) § "Script invocation in documentation".

### scope_creep_check — check

```bash
python3 .plan/execute-script.py plan-marshall:phase-5-execute:scope_creep_check check \
  --plan-id PLAN_ID [--threshold THRESHOLD]
```

### verify_failure_scope — classify

```bash
python3 .plan/execute-script.py plan-marshall:phase-5-execute:verify_failure_scope classify \
  --plan-id PLAN_ID [--error-paths ERROR_PATHS]
```

### reversal_check — check

```bash
python3 .plan/execute-script.py plan-marshall:phase-5-execute:reversal_check check \
  --decisions DECISIONS_JSON --diff DIFF_FILE \
  [--base-ref TASK_START_SHA] [--repo-root REPO_ROOT] \
  [--confirmed-reading IDS] [--verdict-out VERDICT_JSON]
```

`--base-ref` names the task baseline a directory `path_preserved` decision is read from with `git ls-tree` (with `--repo-root`, default the current directory); without a readable base a directory decision is `not_checkable`. When `--base-ref` is supplied the success output carries the `worktree_digest` of the evaluated state; `--confirmed-reading IDS` records the not_checkable decisions read by the leaf and `--verdict-out PATH` writes the integrity-digested `verdict_record` (also echoed in the success output) the closing `finalize-step` receives as `--reversal-verdict-file`; the bare check without `--verdict-out` emits no record.

### reversal_check — diff

```bash
python3 .plan/execute-script.py plan-marshall:phase-5-execute:reversal_check diff \
  --base-ref TASK_START_SHA [--repo-root REPO_ROOT] --output DIFF_FILE
```

The producer writes the pinned-flag worktree diff against `--base-ref` through the shared `worktree_digest._DIFF_FLAGS` tuple and exits non-zero without writing `--output` on failure; callers check its exit status before running `check`.

