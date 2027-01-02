---
implements: plan-marshall:extension-api/standards/ext-point-execution-context-workflow
---

# Execution Workflows (Phases 5 & 7)

Workflows for plan execution phases: execute (task implementation + verification) and finalize (commit, PR).

> **cwd for `.plan/execute-script.py` calls**: `manage-*` scripts (Bucket A) resolve `.plan/` via `git rev-parse --git-common-dir` and work from any cwd — do **NOT** pin cwd, do **NOT** pass routing flags, and never use `env -C`. Build / CI / Sonar scripts (Bucket B) accept `--plan-id {plan_id}` (preferred — auto-resolves the worktree via `manage-status get-worktree-path`) or `--project-dir {worktree_path}` (escape hatch / explicit override); the two flags are mutually exclusive. See `plan-marshall:tools-script-executor/standards/cwd-policy.md`.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Phase Handshake

Every phase transition is guarded by the `phase_handshake` script, which captures a fingerprint of key invariants on phase completion and verifies them on the next phase's entry. Drift between captured and observed invariants blocks progress until resolved or overridden. See [`../references/phase-handshake.md`](../references/phase-handshake.md) for the full contract, storage format, and invariant registry. The entry/completion protocols in [`phase-lifecycle.md`](../../ref-workflow-architecture/standards/phase-lifecycle.md) invoke the handshake automatically for all 6 phases.

## Action Routing

| Action | Workflow |
|--------|----------|
| `execute` (default) | Run execute phase (task iteration + verification) |
| `finalize` | Run finalize phase (commit, PR) |

### Default (no parameters)

Shows executable plans for selection:

```text
Executable Plans:

1. jwt-authentication [execute] - Task 3/12: "Add token validation"
2. user-profile-api [finalize] - Ready to commit

0. Exit (use /plan-marshall to create or refine plans)

Select plan to execute:
```

### With plan parameter

Execute specific plan from its current phase:

If plan is in 1-init, 3-outline, or 4-plan phase:
```text
Plan 'jwt-auth' is in '3-outline' phase.

This workflow handles 5-execute/6-finalize phases only.
Use /plan-marshall to complete 1-init through 4-plan phases first.
```

---

## Step 0: Entry-point preflight (cross-session re-anchor)

A fresh session entering this workflow directly via `/plan-marshall action=execute plan={plan_id}` or `/plan-marshall action=finalize plan={plan_id}` runs from the main checkout. Under the ADR-002 move-based model a phase-5+ plan's directory has already been MOVED into its worktree, so a routing/status call run from main resolves nothing and fails with `plan_not_found`. Before any phase-5/6 work — including the metrics boundary call and the phase handshake below — resolve where the plan dir currently lives and re-anchor cwd into the worktree when needed.

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow locate-plan-checkout \
  --plan-id {plan_id}
```

(See [`workflow-integration-git` SKILL.md](../../workflow-integration-git/SKILL.md) Canonical invocations → `locate-plan-checkout` for the verb's argparse surface and the three-state output contract.) Branch on the returned `location`:

- **`location == worktree`** — the plan dir was moved into the worktree carried in `worktree_path`. Log a `[STATUS]` re-anchor decision, then issue a STANDALONE `cd {worktree_path}` Bash call (exactly one command — no `&&`, no chaining), and re-run the plan's routing/status resolution from inside the worktree before any phase-5/6 work — concretely, the metrics boundary call and the phase-handshake `capture`/`verify` calls (owned by `plan-marshall:plan-marshall:phase_handshake`, NOT by `manage-status`) in the steps below now resolve against the worktree-resident plan dir, not main. (The SKILL.md Auto-Detect entry path re-runs `get-routing-context` at this same point; execution.md is entered with the phase already known, so the equivalent re-resolution is the metrics-boundary + phase-handshake calls below.) After the `cd`, cwd is pinned to the worktree and the single uniform cwd-relative rule resolves every subsequent `.plan/` lookup to the worktree-resident copy; the orchestrator's own cwd-pinning responsibility (§ "Orchestrator cwd-pinning") is already satisfied for the re-entry case.
- **`location == current`** — the plan dir is on the current checkout (a main-checkout plan, or an already-cwd-pinned worktree). Proceed unchanged; do NOT `cd`.
- **`location == not_found`** — neither the current checkout nor any registered worktree holds the plan dir. Emit the existing `plan_not_found` error and stop.

The preflight is **idempotent**: a session already cwd-pinned inside the worktree resolves `current` (the verb's on-disk probe finds the plan dir on the current checkout), so there is no double-`cd`. It runs from the main checkout using main's present executor — main's `.plan/execute-script.py` stays present and untouched throughout phase-5+ (per PR-558, the executor is per-tree derived state generated into the worktree at move-in, never removed from main).

**Resume-time metrics boundary reconciliation (after re-anchor, before phase work).** A cross-session resume into a phase-5+ phase may find the prior session's metrics boundary half-stamped: `manage-status transition` and `manage-metrics phase-boundary` are two independent operations, and if the prior session self-transitioned the status, the resuming orchestrator's transition is a no-op that skips the paired `phase-boundary` call along with it — silently dropping the previous phase's token/duration attribution. Once cwd is re-anchored above, the direct-entry metrics block for the resolved phase (`5-execute` or `6-finalize`, below) carries the `boundary-status` → conditional `phase-boundary` reconciliation; follow that block's reconciliation guard so a resume into any phase-5+ phase that finds the prior boundary half-stamped records it before dispatching the current phase. See `manage-metrics` Canonical invocations → `boundary-status`.

---

## Execute Phase (DUMB LOOP Pattern)

### Orchestrator cwd-pinning (phase-5+)

Per [ADR-002](../../../../../../doc/adr/002-Plan-scoped_operations_move_into_a_cwd-pinned_hermetic_worktree.adoc), phases 5 and 6 operate from the plan's own worktree with the orchestrator's working directory pinned to the worktree root. At phase-5 entry the orchestrator performs the atomic move-in by calling the dedicated lifecycle script (deliverable 4), then pins ITS OWN working directory to the path the script returns:

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:prepare_execute prepare \
  --plan-id {plan_id} --branch {worktree_branch} [--base {base_ref}]
```

`{worktree_branch}` is **derived** as `feature/{plan_id}` at this point — it is NOT read from persisted metadata (phase-1-init records only `metadata.use_worktree`). `prepare_execute.py` materializes the worktree + that derived feature branch, MOVES the plan-scoped non-git state (the plan directory and the executor) into the worktree, persists `metadata.worktree_branch` from the `--branch` value via its bookkeeping loop (so every phase-6 reader stays valid), and RETURNS the canonical `worktree_path` together with a `status`. It does NOT change the caller's working directory — a subprocess cannot mutate its parent's cwd. The orchestrator reads the returned `worktree_path` and pins its own working directory there for the remainder of phase-5+. From that point the single uniform cwd/worktree-relative rule resolves every `.plan/` lookup to the worktree-resident copy (there is exactly one authoritative copy — main no longer holds it during execution), so no per-phase resolution branch and no reconcile-or-merge step is required. The move-in is atomic-with-rollback (a failed move-in leaves plan state wholly on main) and idempotent (an already-moved plan is a no-op success returning the same path), so a phase-5 re-entry re-pins to the same path without re-moving. The orchestrator returns its working directory to main only at finalize, AFTER the move-back script completes — see § "Finalize Phase" → "Return-to-main ordering" and `phase-6-finalize/SKILL.md`. The worktree-lifecycle and dispatch contract is the central standard at `marketplace/bundles/plan-marshall/skills/workflow-integration-git/standards/worktree-handling.md`; this section documents only the orchestrator's cwd-pinning responsibility and does not re-inline that contract.

**Metrics**: The start of `5-execute` was already recorded by the
`4-plan → 5-execute` fused boundary call emitted at the end of the planning
workflow (see `workflow/planning.md`). When the execute workflow is entered
directly (e.g. via `/plan-marshall action=execute plan={plan_id}` against a
plan already past `4-plan`), use a fused boundary call to close the
previously active phase and start `5-execute` in one step:

```bash
python3 .plan/execute-script.py plan-marshall:manage-metrics:manage-metrics phase-boundary \
  --plan-id {plan_id} --prev-phase 4-plan --next-phase 5-execute
```

**Resume reconciliation (already transitioned, boundary never stamped)**: when a
prior session self-transitioned the status into `5-execute`, the resuming
orchestrator's `manage-status transition` is a no-op and the paired fused
`phase-boundary` call above may have been skipped along with it — dropping the
`4-plan` token/duration attribution. Before relying on the fused call above,
reconcile via `boundary-status`; on `classification: missing`, issue the
`phase-boundary --prev-phase 4-plan --next-phase 5-execute` call above and log a
`[STATUS]` reconciliation decision; on `stamped` / `not_applicable`, proceed
unchanged:

```bash
python3 .plan/execute-script.py plan-marshall:manage-metrics:manage-metrics boundary-status \
  --plan-id {plan_id} --prev-phase 4-plan --next-phase 5-execute
```

(See `manage-metrics` Canonical invocations → `boundary-status`.)

**Phase handshake** (direct-entry variant): capture the just-closed `4-plan` phase before continuing. When entering after the planning workflow already captured `4-plan`, this is idempotent — `capture` upserts the row.

```bash
python3 .plan/execute-script.py plan-marshall:plan-marshall:phase_handshake capture \
  --plan-id {plan_id} --phase 4-plan
```

**Phase handshake (verify)**: Before iterating tasks, verify the captured invariants for `4-plan` still match the live state. Stop on `status: drift`.

```bash
python3 .plan/execute-script.py plan-marshall:plan-marshall:phase_handshake verify \
  --plan-id {plan_id} --phase 4-plan --strict
```

The execute phase runs as ONE `execution-context` envelope dispatched under the `phase-5-execute` role key. **This execution-context dispatch is the ONLY documented per-task execution path** — there is no "delegate to a domain agent" alternative. Mirror the explicit per-phase dispatch block that the sibling `planning.md` provides for every phase dispatch.

Compute the dispatch target via the role resolver and resolve the active worktree path so the Worktree Header can be populated explicitly (when `metadata.use_worktree==false`, `get-worktree-path` returns the main checkout, so the same call covers both flows):

The resolve carries the dispatch context (`--workflow`/`--plan-id`/`--caller`), so the seam emits the standardized `[DISPATCH]` work-log line and its paired decision-log record itself — see [`../../ref-workflow-architecture/standards/dispatch-logging.md`](../../ref-workflow-architecture/standards/dispatch-logging.md) § Emission contract. Do NOT hand-write a separate `[DISPATCH]` line; re-running this resolve on a re-fire re-emits, per firing.

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  effort resolve-target --phase phase-5-execute \
  --workflow plan-marshall:phase-5-execute/SKILL.md --plan-id {plan_id} \
  --caller plan-marshall:plan-marshall
```

Extract the `target` field from the TOON output. Use that value as `{target}` in the dispatch below.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status \
  get-worktree-path --plan-id {plan_id}
```

Extract the `worktree_path` field from the TOON output. Use that value as `{worktree_path}` in the dispatch's `WORKTREE:` header below.

Dispatch:

```text
Call the `invoke_subagent` tool with `subagent_type: "{target}"` and this prompt body:
  prompt: |
    name: phase-5-execute
    plan_id: {plan_id}
    skills[N]:
    - plan-marshall:phase-5-execute
    - plan-marshall:execute-task
    - <task-declared domain skills>
    workflow: plan-marshall:phase-5-execute/SKILL.md
    WORKTREE: {worktree_path}
    task_number: {N}
    envelope_id: {E}
```

Forward `task_number: {N}` as the per-task runtime input and `envelope_id: {E}` as the assigned envelope-group key (the executor runs only tasks whose `envelope_id` equals `{E}`, then yields). The dispatched subagent **inherits the orchestrator's pinned cwd** (the worktree root pinned at phase-5 entry by `prepare_execute.py`, per ADR-002) — it does NOT start at the repo root and does NOT need a worktree path forwarded for `.plan/` resolution, which is cwd-relative; the `WORKTREE` prompt-body field is the never-edit-main-checkout salience reminder, not a path-routing mechanism. This refutes the "a subagent starts at repo root and cannot resolve the moved plan state" worry. See [`../../phase-5-execute/SKILL.md`](../../phase-5-execute/SKILL.md) § "Dispatch Protocol (cwd-Pinned Inheritance)" for the canonical contract — it is not restated here.

Inside that single envelope, for each task:
1. Read task details via `manage-tasks next --plan-id {plan_id}`
2. Load `execute-task` in-context as a `Skill:` (leaf-legal in-context skill loading per `persona-plan-marshall-agent` — NOT a per-task `Task:` subagent dispatch; the dispatch block above is the orchestrator-to-execute-envelope dispatch, not a per-task subagent spawn) and run the profile-appropriate workflow
3. Mark step/task complete via `manage-tasks finalize-step --plan-id {plan_id} --task-number {task_number} --step {step_number} --outcome done`

**Orchestrator per-harness dispatch branch.** The envelope above is the dispatch unit on every harness; only the spawning tool differs per harness. For the phase-5 envelope this branch is the one place the sub-agent seam is resolved: a dispatched leaf cannot dispatch, so no leaf resolves it. Resolve it **before** executing the dispatch block above, once per envelope — not once per phase — for the resolved dispatch target (`{target}` from the `effort resolve-target` call above), and pass whether the spawning tool exists in this envelope:

```bash
python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime subagent dispatch \
  --agent {target} \
  --context '{"plan_id": "{plan_id}", "spawning_tool_available": {true|false}}'
```

- `status: success` — the envelope runs dispatched through the returned `invocation.tool`, carrying THIS envelope's `prompt:` body and `name:` from the block above as the invocation's prompt and description; the runtime's defaults do not replace them, because the prompt body is what tells the leaf its workflow, skills, `WORKTREE`, `task_number` and `envelope_id`.
- `status: no-op` — the orchestrator takes the explicit inline branch: `dispatch_mode: inline`, the same task loop runs inline in the main context with that same prompt body, and the seam's `reason` is logged at INFO. Inlining is per envelope and logged per envelope, never a silent fallback.

Either arm returns to this orchestrator, which records the envelope's boundary — exactly ONE `record-dispatch-boundary` row per envelope, the inline arm included — by the call in "After execution-context returns".

The dispatch unit is the **execution envelope pre-computed at plan time** — neither per-task nor per-deliverable. phase-4-plan's bin-packer (`manage-tasks pack-envelopes`) grouped tasks into envelopes (in `depends_on` order, under `per_envelope_budget_tokens`), stamped each task with an `envelope_id`, and recorded `envelope_count` in the manifest. **The orchestrator drives exactly `envelope_count` phase-5-execute dispatches — one per envelope group — passing each its assigned `envelope_id`.** Each dispatched executor runs only the tasks whose `envelope_id` matches its group and yields at a TASK boundary when its group is exhausted (the next pending task belongs to a different envelope → `budget_yield`), on `triage_required` / `baseline_drift`, or when it hands an orchestrator-tier build back (`verification_handback`). The orchestrator re-dispatches the next envelope group to resume the loop until all tasks are done. There is no runtime cost-summing or budget read inside the envelope — the harness cannot self-measure mid-turn, so the continue-vs-yield decision was fully pre-computed at plan time and the executor only reads its `envelope_id` group.

**At-creation envelope assignment is the one mechanism for tasks allocated after packing.** A triage fix task created mid-run via `prepare-add` → `commit-add` carries its `envelope_id` (and the derived cost fields) from creation: it joins the current live envelope when the fix blocks pending tasks in it, otherwise it opens a new trailing envelope with the manifest envelope count raised to cover it (see `plan-marshall:manage-tasks/standards/task-contract.md` § Cost-Sizing Fields). Every task therefore reads a non-null `envelope_id` back from `get` — a null-envelope dispatch is not defined as an alternative and no dispatch path handles one. When the fix opens a trailing envelope the orchestrator drives one more dispatch for it, exactly as for a packed group.

**The dispatched leaf's verification slice is `per_task`-only.** Before running any whole-tree verification step, the leaf resolves that step's `execution_tier` (`per_task` | `orchestrator`) live via `architecture resolve`. It runs only `per_task`-tier steps inline; every `orchestrator`-tier step is OUTSIDE the leaf's runnable slice and is owned HERE by the main-context orchestrator through the [`await-long-running`](await-long-running.md) detach-and-notify seam — the only component permitted to background a build (see [`../../ref-workflow-architecture/standards/agents.md`](../../ref-workflow-architecture/standards/agents.md) § "Leaf cannot reap a backgrounded build"). The manifest's `phase_5.step_execution_tier` stamp (composed by `manage-execution-manifest`) records the same field at compose time and is **advisory**: it tells this orchestrator how many orchestrator-tier steps to expect, but because the tier derives from the adaptive learned build duration it drifts between compose and execute, so the leaf's live resolve is what routes. See § "Orchestrator-tier phase-5 verification (await-long-running)" below for the handler.

### After execution-context returns

After every `execution-context` dispatch returns control to the orchestrator —
whether the agent ran the full execute loop to completion, voluntarily
emitted a "Returning control" line with pending tasks, was cancelled by the
host platform, raised a fatal error, or returned for a reason the
orchestrator cannot classify — the orchestrator MUST record the termination
boundary by calling `manage-metrics record-dispatch-boundary` with parsed
`<usage>` totals and a classified termination cause. An envelope that ran
through the inline branch returns the same way and is recorded by the same
call. The accumulating
artifact at `work/metrics-dispatch-boundaries-5-execute.toon` is the
audit trail that `plan-retrospective` correlates with `[OUTCOME]`-log
coverage gaps to detect agent-initiated re-dispatch.

**Termination-cause classification** — the orchestrator MUST classify every
return into exactly one of the eight values below. The detection rules apply
to the agent's terminal payload (text + structured TOON return):

| Cause | Detection rule | pending_verify_steps |
|-------|----------------|----------------------|
| `task_complete_returned_verbatim` | The agent returned the bare `task_complete` payload from `execute-task` verbatim, without wrapping it in a phase-5-execute terminal payload — AND no `budget_yield` decision-log entry / wrapped `budget_yield` payload is present. (Implies the agent skipped the loop's bookkeeping after a single task.) A return that DOES carry the `budget_yield` discriminator (wrapped terminal TOON with `budget_yield: true` AND a `budget_yield` decision-log entry) is the legitimate `budget_yield` cause below, NOT this drift. | pending_verify_steps[0] — the bare echo hands back no build |
| `budget_yield` | The agent yielded because its assigned `envelope_id` group is exhausted (the next pending task belongs to a different envelope) after completing ≥1 task — returns a wrapped phase-5-execute terminal payload with `tasks_remaining > 0` and `budget_yield: true`, AND a `budget_yield` decision-log entry exists naming the assigned and next `envelope_id`. This is a LEGITIMATE plan-time-bin-packed yield (the bin-packer pre-computed the grouping), distinct from `task_complete_returned_verbatim`. The orchestrator re-dispatches the next envelope group. | pending_verify_steps[0] — the group-exhausted yield hands back no build |
| `verification_handback` | The return carries `verification_handback: true` beside a NON-EMPTY `pending_verify_steps[]` — the leaf handed an orchestrator-tier build back because the workflow told it to (§ "Orchestrator-tier phase-5 verification") — and every named id is in the manifest's composed `phase_5.verification_steps`. The four returns that set it are Step 11b, Step 11c, the leaf `running` hand-back and a per-task verification closed with `--verification-owed`. The orchestrator runs those steps through the `await-long-running` seam. **The exemption is scoped to the task the return is about — the owed hold when one is in flight, otherwise the return's own marker**: a further non-owed task that stalled in the SAME dispatch is still decided by the B7 predicate below — which can therefore reclassify a valid hand-back as `error` — and a hand-back naming a step id the manifest does not carry exempts nothing, so such a return reads as `voluntary_checkpoint`. | the step ids the return hands back — never empty on this cause |
| `voluntary_checkpoint` | The agent emitted any of "Returning control to orchestrator", "progress checkpoint", "partial-completion handoff", or returned a non-error payload while pending tasks remain in the queue **without a valid hand-back pair** — the discriminator absent, the discriminator `true` beside an empty `pending_verify_steps[]` (a yield that names no step, which § "Forbidden: agent-initiated checkpoints" grades a forbidden checkpoint), or an id it names outside the manifest's composed list. **See "B7 — voluntary_checkpoint no-progress reclassification" below for the deterministic predicate that reclassifies a sub-class of voluntary_checkpoint returns as `error`.** | pending_verify_steps[0] when no build is owed; a non-empty, manifest-valid list is the hand-back cause above, never this one |
| `harness_cancellation` | The dispatch ended with a host-platform cancellation marker (timeout, context-window limit, etc.). | pending_verify_steps[0] — no structured hand-back is observed |
| `error` | The agent returned a structured error payload via the skill's Error Handling section (including the pending-task-drift fatal error), EXCLUDING the `error: baseline_drift` discriminator below. | pending_verify_steps[0] — an error return hands back no build |
| `baseline_drift` | The agent returned `status: error, error: baseline_drift` from phase-5-execute Step 3 because `baseline-reconcile` reported `conflict_count > 0` (non-zero overlap between upstream commits and the worktree's in-flight changes). Triggers the **Baseline drift recovery (non-zero overlap)** sub-section below. The zero-overlap case (`conflict_count == 0`) NEVER reaches this branch — phase-5-execute self-absorbs it internally via the metadata-only contract documented in `phase-5-execute/standards/sync-with-main.md` § "Self-absorption contract", then continues its task loop without returning. | pending_verify_steps[0] — a drift abort hands back no build |
| `clean_exit_queue_empty` | Canonical value for clean exits where the loop drove to completion AND `manage-tasks loop-exit-guard` confirmed the pending queue is empty. The orchestrator MUST classify clean exits as `clean_exit_queue_empty`, NEVER fall back to a non-canonical value — missing or unrecognised causes are recorder-level script errors (the recorder no longer accepts the legacy `unknown` fallback). | pending_verify_steps[0] — the clean exit hands back no build |

**Script-level pending-count enforcement**: before classifying any return as `clean_exit_queue_empty`, the orchestrator MUST call `python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks loop-exit-guard --plan-id {plan_id}` and confirm it returns `status: success` with `pending_count: 0`. `status: continue` forces re-dispatch — the orchestrator is forbidden from softening this signal. See `manage-tasks/SKILL.md` § "Loop-Exit Guard".

**Bash invocation** — issue the call **before** any subsequent dispatch or
phase-boundary action so the audit trail captures the actual termination
order:

```bash
python3 .plan/execute-script.py plan-marshall:manage-metrics:manage-metrics record-dispatch-boundary \
  --plan-id {plan_id} --phase 5-execute --termination-cause {voluntary_checkpoint|task_complete_returned_verbatim|budget_yield|verification_handback|harness_cancellation|error|baseline_drift|clean_exit_queue_empty} \
  --total-tokens {n} --tool-uses {n} --duration-ms {n}
```

Substitute the `--termination-cause` value with the canonical cause from the
table above and `{n}` with the integer parsed from the agent's
`<usage>...</usage>` block (use `0` when the field is absent).

**B7 — voluntary_checkpoint no-progress reclassification (deterministic)**:

After a dispatch returns, evaluate the deterministic no-progress predicate in exactly two cases, BEFORE invoking `record-dispatch-boundary`: (a) the return is provisionally classified `voluntary_checkpoint` per the table above, and (b) the return carries a hand-back pair — `verification_handback: true` beside a non-empty `pending_verify_steps[]`. Case (b) is passed with `--provisional-cause voluntary_checkpoint`, because the predicate is the only thing that can see a non-owed task stalling beside the hand-back; the `classification` it returns then overrides the table's provisional cause. Every other return — `budget_yield`, `clean_exit_queue_empty`, `triage_required`, `harness_cancellation`, `error`, … — keeps its own classification and is not passed through the predicate. **The predicate is implemented once, in `manage-tasks loop-exit-guard`'s no-progress mode** (`evaluate_no_progress` in `_tasks_query.py`); the prose here states it and the call below is the only way to apply it:

> `in_progress_count > 0 AND completed_tasks_delta == 0 AND consumed_tokens > 50000`

where:

- `in_progress_count` is the `in_progress_count` value returned by `manage-tasks loop-exit-guard` for the current iteration, MINUS the tasks it reports as owed (`owed_count`). A task held open with `verification_owed: true` is `in_progress` by design — it is waiting on an orchestrator-tier build this same workflow handed back — so it can never be evidence that the loop made no progress. It still blocks the clean exit; only the predicate excludes it.
- `completed_tasks_delta` is the difference between this iteration's done count and the previous iteration's snapshot. Both counts come from the `done_count` field a **plain** `manage-tasks loop-exit-guard` call reports — the same queue walk that produces `in_progress_count`. The sequence is fixed: issue a plain call **before** the dispatch and record its `done_count` as the before-snapshot; after the dispatch returns, issue a plain call again and record its `done_count` as the after-count; subtract the before figure from the after figure; pass that difference to the evaluating call below. The evaluating call takes the difference as an INPUT and cannot report the before figure, so it is not a source for both counts. The before-snapshot lives in orchestrator context beside the dispatch; a resumed session re-derives it with one plain call before its first post-resume dispatch, so a resume never invents a zero (a call that reaches the predicate with no snapshot has no `--completed-tasks-delta` to pass and is refused, below). It is never defaulted to `0`: a call that omits it is refused as `no_progress_not_decidable`, because an input nobody supplied is not evidence that no task completed.
- `consumed_tokens` is the `total_tokens` value parsed from the just-returned agent's `<usage>...</usage>` block. An absent figure is substituted with `0`, and that asymmetry with `completed_tasks_delta` is deliberate: the substitution can only SUPPRESS a reclassification (the `> 50000` conjunct fails), never manufacture one, and a harness that emits no `<usage>` envelope would otherwise lose the classification entirely (the recorded cause then stays the provisional one). A `0` delta, by contrast, MANUFACTURES the stall verdict, which is why its absence is refused as `no_progress_not_decidable`.

**The hand-back exemption is scoped to the task the return is about — the owed hold when one is in flight, otherwise the return's own marker.** An owed task is the one the workflow itself is holding open, so the predicate's owed-task subtraction above already keeps it out of `in_progress_count`. A `running` hand-back leaves its task `in_progress` WITHOUT `verification_owed` — an in-flight step cannot be closed with the hold — so when no owed task is in flight the valid hand-back credits exactly one in-progress task: its own. Neither case exempts the REST of the queue. A dispatch that hands one build back while a further non-owed task stalled in the same iteration is therefore `error`: the prescribed yield does not license a genuine stall beside it, and the reclassification's `classification_reason` names that case (`no_progress_predicate_holds_beside_handback`). Classifying it `error` does not drop the handed-back build — the owed `verification_owed` hold, or the hand-back the orchestrator re-attaches, stays until that build reports. The named ids are checked against the plan's manifest; a plan whose manifest is missing or unreadable has no composed list, so a hand-back there names nothing it could be owed for and exempts nothing. A pending operator escalation is exempt on the same scoped terms — see the paragraph below.

**A pending operator escalation is exempt on the same scoped terms.** A return that carries a prompt-required envelope holding a pending operator question — `escalate_ask` or any prompt-required return — is progress-neutral the way a valid hand-back is: pass `--operator-escalation` beside a positive `--operator-escalation-questions {N}`, and the evaluation credits exactly the one in-progress task the return is about (with the same owed-hold guard as the hand-back: no credit is taken while an owed task is in flight), so a `voluntary_checkpoint` holding that question stays `voluntary_checkpoint` (its `classification_reason` is `pending_operator_escalation`) instead of being reclassified as `error`. A further non-owed task stalled in the same dispatch still makes the predicate hold (`no_progress_predicate_holds_beside_operator_escalation`), and an escalation naming no question is not exempt. The termination cause recorded by `record-dispatch-boundary` stays `voluntary_checkpoint`; the closed termination-cause list is unchanged.

Evaluate it through the same verb that reports the queue state, passing the return's own discriminator and step ids:

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks loop-exit-guard \
  --plan-id {plan_id} \
  --provisional-cause voluntary_checkpoint \
  --consumed-tokens {X} --completed-tasks-delta {D} \
  [--verification-handback] [--pending-verify-steps "{step_id,step_id}"] \
  [--operator-escalation] [--operator-escalation-questions {N}]
```

Both `--consumed-tokens` and `--completed-tasks-delta` are required once the mode is entered; a call carrying one without the other returns `status: error, error: no_progress_not_decidable` and no classification, and no dispatch may be classified from that result. A negative figure is refused the same way: a reopened done task makes the delta negative, and a negative delta is not a measured zero. The same call reports `done_count`; take a NEW plain snapshot before the next dispatch, after any orchestrator-side task updates (a build that closes an owed task moves it), so those completions are not credited to the next iteration.

**An undecidable evaluation is a named stop, not a silent zero.** When the result is `status: error, error: no_progress_not_decidable`, there is no classification to record, so the dispatch is not classifiable: record its termination as `termination_cause: error`, log the refusal at decision level naming the absent or negative input(s) it reported, and take the `error` recovery/escalation path on the next line. A hand-back carried on the SAME return still owes its build: consume the handed-back steps through the `await-long-running` seam (see § "Orchestrator-tier phase-5 verification") before applying the error decision, so the `verification_owed` hold can still close. The workflow never substitutes a `0` for the missing measurement and never invents a classification the predicate refused to produce.

`classification` in the result is the cause to record; `predicate_holds`, `predicate_in_progress_count`, `predicate_completed_tasks_delta` and `predicate_consumed_tokens` are the values the decision-log line must carry. When `classification: error`, record the dispatch as `error` rather than its provisional cause BEFORE the `record-dispatch-boundary` call. The reclassification routes the dispatch into the shorter retry-budget / escalation path already coded for `error` — the **Boundary-call fence** below names it: an `error` return is re-dispatched only for a recoverable case and otherwise escalated to the user rather than being allowed to transition to `6-finalize`, so the orchestrator does not burn additional rounds on a non-progressing loop. Log the reclassification at decision level — the entry MUST carry all three predicate values so retrospective forensic analysis can reconstruct the decision:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO \
  --message "(plan-marshall:phase-5-execute:no-progress) reclassified voluntary_checkpoint as error — in_progress={N}, completed_delta={D}, tokens={X}"
```

The marker string above is the one `manage-logging signal-scan` counts for lessons Signal 3 — see the `signal_script_failure_clusters_count` bullet in [`phase-6-finalize/workflow/lessons-capture.md`](../../phase-6-finalize/workflow/lessons-capture.md), whose marker source is `manage-logging/scripts/_signal_scan.py`. Change it in both places or neither.

When `predicate_holds` is false (no non-owed in-progress task, OR a task DID complete in the iteration, OR consumed_tokens <= 50000), the returned `classification` stands as-is: `verification_handback` for a valid hand-back, `voluntary_checkpoint` otherwise. Current behaviour is preserved for plans that ARE making progress under the checkpoint flow. The 50K threshold is intentional: it filters out cheap no-op iterations that legitimately bounce off the queue boundary without burning real budget.

The reclassification is a forensic + control-flow decision, not a soft-failure escalation: the dispatch is still recorded via `record-dispatch-boundary` (with `--termination-cause error`), and the orchestrator's downstream `error` handling — including the `error_type` discriminator and the user-facing escalation prompt — runs unchanged.

**A `partial_envelope` stall is named before the generic error recovery.** When the reclassified `error` is the no-progress stall above, the in-flight task's write target is above the large-file threshold, and the dispatch consumed the budget on that one target, record the cause `partial_envelope` in the same decision-log entry and apply [`phase-5-execute/standards/recovery.md`](../../phase-5-execute/standards/recovery.md) § "Symptom: a task over a large file exhausts its envelope (`partial_envelope`)" — the batch split with its replacement transition — instead of the generic retry/escalation. The same classification applies to a `harness_cancellation` whose recorded reason names the host context-window limit on such a task: record `partial_envelope` and apply that recovery instead of the generic cancellation/escalation path. The `error` / `harness_cancellation` accounting and the dispatch-boundary record are unchanged; only the remedy the operator sees is named.

**Pre-dispatch queue peek** — before issuing any phase-5-execute *re-dispatch* (a dispatch motivated by the prior return classifying as anything other than `clean_exit_queue_empty`, and excluding the human-escalation cases `error` and repeated `harness_cancellation`), the orchestrator MUST first call `manage-tasks loop-exit-guard` as a cheap pre-flight to decide whether the queue is empty. This short-circuits the ~30s envelope dispatch when there is no work left. The SOLE exception is the post-build re-entry ordered by § "Orchestrator-tier phase-5 verification" below: after an orchestrator-tier build returns `success`, the orchestrator re-dispatches phase-5-execute WITHOUT the peek — the queue is legitimately empty (every task is done) and the leaf must still re-enter so the freshness gate observes the `kind=build` stamp the build just wrote.

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks loop-exit-guard \
  --plan-id {plan_id}
```

Inspect the returned TOON:

- **`status: success` with `pending_count: 0` AND `in_progress_count: 0`** — the queue is empty by the broadened predicate (see `manage-tasks/SKILL.md` § "Loop-Exit Guard"). Exception: while a pending finding is owned by a `failed` or `infeasible` task, this is no clean exit and § "Ending the rounds of a task" applies instead. Otherwise the orchestrator MUST NOT re-dispatch the execution-context. Instead, synthesize the boundary record with the canonical clean-exit cause (the peek itself is the clean signal — there is no agent return to parse, so token / tool-use / duration counters are recorded as `0`):

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-metrics:manage-metrics record-dispatch-boundary \
    --plan-id {plan_id} --phase 5-execute --termination-cause clean_exit_queue_empty \
    --total-tokens 0 --tool-uses 0 --duration-ms 0
  ```

  Then proceed directly to the **Execute Phase Completion** transition (capture invariants for `5-execute`, transition status, run the fused `5-execute → 6-finalize` `phase-boundary` call only once the transition returned `status: success`, and route through the `finalize_without_asking` gate). No phase-5-execute dispatch occurs.

- **`status: blocked`** — a task is `blocked` (`blocked_ids` names it): its verification rounds have ended. Do NOT re-dispatch, because a dispatch would run nothing for it, and do NOT go to Execute Phase Completion, whatever the other counts say. Apply § "Ending the rounds of a task".

- **`status: continue`** — at least one task is `pending` OR `in_progress`. The broadened predicate (Deliverable 2 of the originating plan) treats both axes as blocking; the `message` field of the guard return names which axis was non-empty so the orchestrator's log surfaces the reason. Proceed with the normal re-dispatch path below.

The peek is the same `loop-exit-guard` verb that the **Boundary-call fence** below uses as its post-classification enforcement. Relocating one invocation to the pre-dispatch decision point lets the orchestrator avoid paying the full envelope cost when the queue is already drained — the structural fix for the empty-queue waste failure mode (two consecutive zero-task dispatches return identical zero-task summaries after a full envelope round-trip).

**Boundary-call fence** — the existing `5-execute → 6-finalize` fused
`phase-boundary` call MUST only fire on a clean exit, defined as
`termination-cause == clean_exit_queue_empty` AND `manage-tasks loop-exit-guard`
returning `status: success` with `pending_count: 0` (a `status: blocked` answer is
never a clean exit), outside the exception the
pre-dispatch queue peek above names — and, within
**Execute Phase Completion**, only after `manage-status transition --completed 5-execute`
returned `status: success`. For every other
classified cause, the orchestrator MUST re-dispatch the execution-context
(recoverable cases) or escalate to the user (`error` / repeated
`harness_cancellation`) — it MUST NOT transition to `6-finalize` while
pending work remains. This fence is the control-flow analogue of the
Step 12a "Pending-tasks transition guard" in `phase-5-execute` SKILL.md
(which now points to the same `loop-exit-guard` verb as its authoritative
enforcement) and is the structural complement to the script-level `[OUTCOME]`
guard in `manage-tasks finalize-step`.

### Verification-feedback triage (leaf returned triage_required)

**Trigger**: the just-returned phase-5-execute dispatch carries `triage_required: true` in its terminal payload (the leaf detected a test-failure or lint-issue in Step 11 / Step 11b, persisted each finding to the per-plan Q-Gate store via `manage-findings qgate add`, and returned the signal instead of dispatching). The payload carries `producer` (always `build-runner`) and `finding_type` (`test-failure` or `lint-issue`). The leaf is a **leaf** — it cannot dispatch `verification-feedback` itself; the orchestrator owns that dispatch. See [`../../ref-workflow-architecture/standards/agents.md`](../../ref-workflow-architecture/standards/agents.md) for the canonical leaf/dispatch-topology contract.

**Short-circuit guard — failures a pending fix task already owns (runs before any dispatch).** A repeated identical build failure re-files pending findings the previous triage already resolved `fixed` against a fix task that is still not done. Dispatching triage again would allocate a second fix task for the same failure. Before resolving the target below, run this deterministic ownership check against the failure stores — the per-plan Q-Gate slice for the phase, where the leaf already persisted the failures (`manage-findings qgate add --reopen`, so a recurrence reopens the fixed record back to `pending` instead of being kept), PLUS the plan-scoped build store for the orchestrator-tier error row (the `_build_shared.py` auto-store path writes `build-error` / `test-failure` / `lint-issue` via the plan-scoped `add_finding`, never via `qgate add` — consulted read-only at outline, no failure migration, so the guard reads both stores); the guard reads those slices by reference and files no copy by hand:

1. Read the pending Q-Gate set:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings qgate list \
     --plan-id {plan_id} --phase 5-execute --resolution pending
   ```

   1b. Read the pending plan-scoped build set (the orchestrator-tier error row — an `error` build that carried findings stores them here, not in Q-Gate; this slice is what keeps a red orchestrator-tier build whose failure is still pending or was reopened from `fixed` out of the `no-pending` branch, while a recurrence the store folds onto a finding already dismissed as `rejected` is by design not re-armed and so is absent from it):

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings list \
     --plan-id {plan_id} --type build-error,test-failure,lint-issue --resolution pending
   ```

2. For each pending finding in the UNION of both reads (Q-Gate pending plus plan-scoped build pending), read its own structured task reference `fix_task_number` (never parsed out of the free-text `resolution_detail`) and read the owning task (`manage-tasks get --plan-id {plan_id} --task-number {N}`): the pending finding is owned when the referenced task exists and is still not done. A pending finding with no `fix_task_number`, or whose referenced task is already done, is new — not owned. Ownership is decided from the pending record itself because under the kept/reopen dedup there is no separate identical `fixed` record left to match: the reopened recurrence IS the pending record, carrying its `fix_task_number` forward. A plan-scoped build finding is owned on the same terms: the auto-store path itself never writes a `fix_task_number`, but it files with dedup, so a re-detected failure whose record a fix task already owns comes back as that same pending record — reopened from `fixed`, carrying its `fix_task_number` forward — while a first-seen failure is the freshly stored record, which carries none and is new. A recurrence the store folds onto a record resolved under another disposition (`kept`) is not pending at all, so it contributes no owner and, alone, does not make the union non-empty.
3. Branch on the verdict:
   - **All owned (`all-owned-by-TASK-N`)** (requires a non-empty UNION pending set, and every member owned by a still-open fix task) — every pending finding is owned by a still-open fix task. SKIP the `verification-feedback` dispatch entirely: no second fix task is allocated for a failure an open fix task already owns. An empty UNION pending set never takes this branch: vacuous truth is not ownership, so a zero pending count across BOTH stores resumes the normal post-return classification without re-dispatching phase-5-execute. Make the owners runnable instead, in this order:
     1. An owner that is `blocked`, `failed` or `infeasible` ends the rounds: go to § "Ending the rounds of a task" and reset nothing.
     2. Reset every owner that is `in_progress`, in ascending task number, whether one of its steps is open or not. Such an owner has run since its last reset: its build was red, or was handed back as `running` and reported red afterwards. The call counts the round, by the rule in [`task-contract.md`](../../manage-tasks/standards/task-contract.md) § "Verification Rounds":

        ```bash
        python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks update \
          --plan-id {plan_id} --task-number {N} --status pending --count-verification-round
        ```

        An owner that is `pending` has not run since its last reset: it is not reset and no round is counted for it.
     3. Reset with the same call the task whose verification just failed, when it owns none of the findings and still has an open step: `next` selects an `in_progress` task before every pending one, so it would run again ahead of the owner.
     4. Read the result of each reset before the next call. A call that returns `status: error` was refused and wrote nothing: stop, name the error and its task to the operator, and do not dispatch; the tasks reset before it stay reset and counted. A call that returns `limit_spent: true` ends the rounds: go to § "Ending the rounds of a task" without another reset. When every reset is made, log the decision naming each owning task and the `verification_round` its reset returned, and re-dispatch phase-5-execute.
   - **Empty pending set (`no-pending`)** (a zero pending count across BOTH the Q-Gate slice AND the plan-scoped build slice owns nothing: vacuous truth is not ownership, so resume the normal post-return classification without re-dispatching phase-5-execute).
   - **New findings (`new-findings`)** — at least one pending finding in either store is new (no owned match — including a first-seen plan-scoped build finding, which the auto-store writes without a `fix_task_number`). Proceed to the handling procedure below and dispatch triage normally.

**Handling procedure** (runs in the orchestrator's main context):

1. **Resolve the verification-feedback target** via the role resolver, passing the dispatch context so the seam emits the standardized `[DISPATCH]` work-log line and its paired decision-log record itself — see [`../../ref-workflow-architecture/standards/dispatch-logging.md`](../../ref-workflow-architecture/standards/dispatch-logging.md) § Emission contract. Do NOT hand-write a separate `[DISPATCH]` line; each re-fire of this triage loop re-runs the resolve, so the record is re-emitted per firing:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
     effort resolve-target --phase phase-5-execute --role verification-feedback \
     --workflow plan-marshall:plan-marshall/workflow/verification-feedback.md \
     --plan-id {plan_id} --caller plan-marshall:phase-5-execute
   ```

   Extract the `target` field from the TOON output. Use it as `{target}` in the dispatch below.

2. **Dispatch `verification-feedback`** as a top-level `Task:` in the main context (the dispatch is by-reference — the subagent queries the per-plan findings store as its first workflow step; the findings are NOT embedded in the prompt):

   ```text
   Call the `invoke_subagent` tool with `subagent_type: "{target}"` and this prompt body:
     prompt: |
       name: verification-feedback
       plan_id: {plan_id}
       skills[4]:
       - plan-marshall:manage-findings
       - plan-marshall:manage-tasks
       - plan-marshall:manage-architecture
       - plan-marshall:manage-config
       workflow: plan-marshall:plan-marshall/workflow/verification-feedback.md

       producer: build-runner
       caller_phase: phase-5-execute

       WORKTREE: {worktree_path}
   ```

   `caller_phase: phase-5-execute` is the legitimate top-level phase-context field the orchestrator passes for this phase-agnostic workflow (see [`../../extension-api/standards/ext-point-execution-context-workflow.md`](../../extension-api/standards/ext-point-execution-context-workflow.md) § Phase-context propagation for phase-agnostic workflows). The Scope-Deviation Escalation guard lives in [`triage.md`](triage.md) § Step 6.

   **Name the planned failures.** When planned failures are among the pending findings, add them to the prompt below `caller_phase`, one entry for each failing test and, for a failure that names no test, one for its test file:

   ```text
       planned_tests[{N}]:
       - {test_file}::{test_name}
       - {test_file}
   ```

   A planned failure is a failure of a complete result that the test-contract task of the failed implementation task lists; [`breaking-refactor-task-split.md`](../../phase-4-plan/standards/breaking-refactor-task-split.md) § (c) owns the conditions that say so. The list comes from the leaf, which returns it as `planned_tests[]` for a build it ran itself, or from § "Closing an owed task on a planned failure" for a handed-back build. Pass it whenever there is one, also when only one task is owed, and omit the line when there is none. The triage creates no fix task for a finding the list names and leaves that finding pending ([`triage.md`](triage.md) § "Planned failures").

3. **Consume the triage return** to drive the branch:

   - If `fix_tasks_created > 0` → reset the verification task with `manage-tasks update --status pending --count-verification-round` — its last step is reopened when it has no open one, so an owed task runs again, and the call counts the round (see [`task-contract.md`](../../manage-tasks/standards/task-contract.md) § "Verification Rounds"). A call that returns `status: error` stops the run as step 4 of the "All owned" branch above states. On `limit_spent: true`, go to § "Ending the rounds of a task"; otherwise re-dispatch the execution-context (fix tasks execute before the re-queued verification task and the remaining pending deliverable tasks via the fix-task-first `next` ordering).
   - If `fix_tasks_created == 0` AND `overflow_deferred == 0` → mark the verification task complete (all findings suppressed / accepted / `taken_into_account`, or left pending as planned failures), an owed one with a fresh verdict per § "The reversal check of an owed close"; resume the normal post-return classification.
   - If `overflow_deferred > 0` → leave the verification task `pending`; re-fire this triage dispatch on the next phase-5-execute entry (no round is counted).

This dispatch lives in the main-context orchestrator so every cross-envelope dispatch originates there, while the leaf retains all deterministic, store-mutating work (failure detection, scope cross-reference, planned-failure exception for a build the leaf ran itself, and `manage-findings qgate add` finding persistence). The exception for a handed-back build is the orchestrator's (§ "Closing an owed task on a planned failure"), and so is every reset that counts a round.

#### Ending the rounds of a task

The rounds end when a counted reset returns `limit_spent: true`, or when the owner of a pending finding is `blocked`, `failed` or `infeasible`. `blocked` has one meaning: the rounds of the task have ended and the operator decides. Only the counted reset sets it. The task cannot run, so another dispatch would report the same failure again:

1. Tell the operator, for each such task, its number and title, its status, the `count` and `limit` when a reset returned them, and every open finding it owns or reported. Name the fix tasks that are still `pending` as well: a triage that ran before the reset has resolved its findings `fixed`, so they no longer show as open.
2. Log it at ERROR in the work log, one line for each such task, with `none` for `{hash_ids}` when no finding is open:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level ERROR \
     --message "[BLOCKED] (plan-marshall:plan-marshall) Verification rounds ended for TASK-{N}: status={status}, open findings: {hash_ids}"
   ```

3. Stop. Do not dispatch phase-5-execute, and do not transition to `6-finalize`. The scripts hold the phase for a `blocked` task: while one exists, `loop-exit-guard` answers `status: blocked` and names it in `blocked_ids`, and `manage-status transition --completed 5-execute` refuses with `blocked_tasks_hold_phase`. A `failed` or `infeasible` task is not counted by the guard, so its `status: success` is no clean exit while a pending finding is owned by a `failed` or `infeasible` task: read the pending findings and their owners as the short-circuit guard above does.

   This binds the pre-dispatch queue peek of a later entry as well, because the peek reaches the transition without another build.

How the work goes on is the operator's decision. `manage-tasks update --status pending` without `--count-verification-round` runs a `blocked` task again however many rounds it has had. Tell the operator that the counter stays where it is, so a task reset this way is `blocked` again by its next red build; `manage-tasks read` shows it as `verification_rounds`. Whichever way the operator chooses, the other owners of the same round whose verification is still owed are reset with the counted call before the next dispatch, by steps 2 and 4 of the "All owned" branch above: the rounds ended before their reset was made. To go on without the task, resolve the findings it owns as the operator decided and record the decision on the task with one call:

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks update \
  --plan-id {plan_id} --task-number {N} --status infeasible
```

`infeasible` is terminal and means the task is dropped; the call is the record of the decision, and after it the guard and the boundary let the phase end. Then take the task out of the `depends_on` of every task that names it, as [`phase-5-execute/SKILL.md`](../../phase-5-execute/SKILL.md) § "Acting on (b)" describes for a dropped task; a dependant that keeps the reference never runs.

### Post-return `escalate_ask` batched deviation dispatch (conditional)

**Trigger**: the just-returned phase-5-execute dispatch carries `status: escalate_ask` with a `prompt_options[]` list in its terminal payload. A scope-deviation escalation (execute-task Handle-Verification) and/or a `smart_and_ask` compatibility gate fired inside the envelope; the leaf left the affected task not-done and batched every gate that fired into ONE `prompt_options[]` list. This is a **planning-level operator decision, NOT a fixable code failure** — it is explicitly NOT routed through `verification-feedback`. The canonical deviation taxonomy, three-option shape, and side-effect contract live in [`../../ref-workflow-architecture/standards/scope-deviation-escalation.md`](../../ref-workflow-architecture/standards/scope-deviation-escalation.md).

Because the dispatched leaf cannot reach the operator but this orchestrator runs in the main context and can (see [`../../ref-workflow-architecture/standards/agents.md` § Leaf cannot fire AskUserQuestion](../../ref-workflow-architecture/standards/agents.md#leaf-cannot-fire-askuserquestion--return-a-prompt-required-envelope)), the orchestrator owns the prompt — mirroring D1's `planning.md` § 2-Refine `refine_prompt` handling:

1. **Fire ONE batched `AskUserQuestion`** covering EVERY entry in `prompt_options[]`, presenting each with the leaf's `recommended` default. Each option's label MUST name the branch it selects (Hold the line / Accept with rationale / Split into follow-up plan) per the option-text-names-the-branch authoring rule.

2. **Apply each resolution's side effect** post-return per `scope-deviation-escalation.md` § "Resolution Handling":
   - **Hold the line** → re-dispatch phase-5-execute so the leaf resumes the fix loop with the hard requirement intact.
   - **Accept with rationale** → prompt for the rationale (free-form follow-up `AskUserQuestion`), persist it to `decision.log` at INFO with a `(scope-deviation:accept)` marker, AND surface it verbatim in the PR body under a "Scope Deviation Accepted" subsection.
   - **Split into follow-up plan** → create a successor lesson via `manage-lessons add` capturing the deferred portion; the current plan continues with only the additive scope.

3. **Re-dispatch phase-5-execute** via the standard execute-phase envelope (per the dispatch block above), baking each resolution into the dispatch prompt so the re-entered leaf resolves each deviation deterministically. The in-flight task state is already persisted, so resumption is lossless. When the `escalate_ask` payload is absent, skip this block.

### Baseline drift recovery (non-zero overlap)

**Trigger**: the just-returned execution-context dispatch is classified `termination-cause == baseline_drift` (`error: baseline_drift` with `conflict_count > 0`, or the non-`success` probe return that carries `reconcile_status` and its `reason` instead of a count — both are the non-zero-overlap case as far as this recovery is concerned; the zero-overlap case is self-absorbed inside phase-5-execute and never reaches here). The recovery is a `2-refine` re-cycle: log the drift, `set-phase 2-refine`, re-dispatch phase-2-refine via the standard `planning.md` § "2-Refine Phase" envelope, and on its return bring the branch onto the new base — rebase through `git-workflow worktree-rebase-to` and remap the change ledger for the rewritten commits — before re-entering phase-5-execute. It is bounded twice: a drift return whose probe (`divergent_commits` plus `conflict_count`) equals the previous return's stops at once with `drift_unchanged`, and a consecutive-drift-loop cap of **3** escalates with the `drift_loop_cap_exceeded` error TOON; both bounds reset on any non-`baseline_drift` return. The full step-by-step recovery procedure lives in [`../standards/execution-recovery.md`](../standards/execution-recovery.md) § "Baseline drift recovery (non-zero overlap)".

### Envelope-group re-dispatch (budget_yield)

**Trigger**: the just-returned phase-5-execute dispatch is classified `termination-cause == budget_yield` (a wrapped terminal payload with `budget_yield: true`, `tasks_remaining > 0`, and a matching `budget_yield` decision-log entry). This is the legitimate plan-time-bin-packed yield — the executor exhausted its assigned `envelope_id` group and the next pending task belongs to a later envelope.

**Handling**: the orchestrator simply re-dispatches the next envelope group — increment the assigned `envelope_id` to the next group and re-dispatch the phase-5-execute envelope (per the dispatch block above, forwarding `envelope_id: {E+1}`). The in-flight task state is already persisted, so resumption is lossless. The orchestrator drives exactly `envelope_count` (from the manifest) such dispatches in total; when the final envelope group runs to a `clean_exit_queue_empty` exit, the **Boundary-call fence** fires the phase transition. `budget_yield` never transitions to finalize while pending work remains — it always re-dispatches the next group.

**No `loop_back` field**: this branch deliberately does NOT introduce a `loop_back` input on the phase-2-refine dispatch envelope. The orchestrator's existing phase-6-finalize → phase-5-execute loop-back routing is unrelated and remains the single owner of that field-shape. Drift recovery uses standard `set-phase` + dispatch, which is structurally simpler.

**Cross-references**:
- `phase-5-execute/SKILL.md` Step 3 — the deterministic drift detection that produces the structured TOON this branch consumes
- `phase-5-execute/standards/sync-with-main.md` § "Self-absorption contract" — the zero-overlap case that NEVER reaches this branch
- `plan-marshall/workflow/planning.md` § "2-Refine Phase" — the standard refine dispatch envelope this branch reuses

### Orchestrator-tier phase-5 verification (await-long-running)

**Trigger**: the just-returned phase-5-execute dispatch yielded an orchestrator-tier verification signal — it carries `verification_handback: true` beside a non-empty `pending_verify_steps[]` (step ids from `phase_5.verification_steps` whose LIVE-resolved `execution_tier` is `orchestrator`) (the leaf's Step 11b Final Quality Sweep or Step 11c Execute-Exit Verify Gate resolved a step outside its `per_task` runnable slice and yielded rather than running it, or a per-task verification resolved to the orchestrator tier and was closed with `--verification-owed`). **A `running` hand-back is included regardless of tier**: a `per_task` build that outlives the wrapper bound is handed back exactly like an orchestrator-tier one (see `phase-5-execute/SKILL.md` § "Leaf `running` hand-back"), so its step id enters this handler's work list and the orchestrator re-attaches to its `job_id`. That return is classified `termination_cause: verification_handback` in the table above — never `voluntary_checkpoint`, and never as `error` EXCEPT when the B7 predicate reclassifies it because a further non-owed task stalled beside it, OR when B7 could not decide it (`no_progress_not_decidable`); those cases are hand-backs that are BOTH a build obligation and an `error`, and the fixed order below decides them. The named step is the whole-tree gate the leaf cannot reap. The leaf's live verdict is the trigger — a step the manifest stamped `per_task` legitimately yields here when its learned build duration has since crossed the foreground window.

**A hand-back reclassified `error` still owns its build, and the order is fixed.** When the B7 predicate reclassifies a valid hand-back to `error` (a further non-owed task stalled beside it), or the return is undecidable and recorded `error` (`no_progress_not_decidable`), the dispatch now matches both this handler's trigger AND the `error` recovery path. Run THIS handler first: consume the steps in `pending_verify_steps[]` through the `await-long-running` seam so the handed-back build reports and its `verification_owed` hold can close. THEN apply the `error` decision — retry a recoverable case or escalate, exactly as the Boundary-call fence below states. Owing the build is never cancelled by the error classification, and the error decision is never skipped because the build was consumed. A build that itself reports `error` does not clear the B7 error either: run its `error` row in the table below first — the planned-failure close or the `verification-feedback` triage — but defer any phase-5-execute re-dispatch either would otherwise make until the B7 recovery/escalation decision has run.

Because the `await-long-running` seam is the ONLY component permitted to background a build, the orchestrator owns every `orchestrator`-tier phase-5 verification step. One runnable rule: the wrapper call for a daemon-routed build returns within a bound below the per-call ceiling with a terminal result or a live running status plus job id, and the orchestrator re-attaches with a bounded wait on that id; backgrounding (`run_in_background`) is named only for the non-daemon fallback, never for a daemon-routed build. On this yield the orchestrator:

1. **Take the verification step(s) listed in the leaf's `pending_verify_steps[]`** as the work list. The manifest's `phase_5.step_execution_tier` map MAY be read alongside it for context (how many orchestrator-tier steps this plan expected at compose), but it is advisory — the leaf's live-resolved verdict names the steps to run here, and a disagreement with the stamp is expected, not a defect.
2. **Resolve and run each `orchestrator`-tier step through the [`await-long-running`](await-long-running.md) seam** — for a daemon-routed build the seam is the bounded submit/wait with running hand-back plus re-attach; the detach-and-notify background (`run_in_background: true`) → wake-on-notification → state-gated clear flow applies only to the non-daemon fallback (remote-CI waits and the finalize-wait barrier). Resolve the canonical build via `architecture --plan-id {plan_id} resolve --command {canonical} --audit-plan-id {plan_id}` (whole-tree; the step id `verify:{canonical}` names the canonical) and hand the resolved `executable` to the seam. The orchestrator does NOT block synchronously past the bound and does NOT run the build inline — the seam is the authoritative long-build owner.
3. **Read the build's `status`, and branch on all of it.** The outcome is not a two-way green/red split — a build has six possible outcomes (five terminal verdicts plus the `running` hand-back), and four of them are neither green nor red:

   | Build `status` | Orchestrator action |
   |---|---|
   | `success` | **Once this handback's verification run has terminally succeeded** (the first run when it rewrote no files, or the committed-HEAD re-run when it did), **record the completed handback step** (`manage-execution-manifest record-step --plan-id {plan_id} --step-id {step_id} --phase 5-execute --outcome executed`, omitting the token flags when unmeasured) so the re-entered leaf reads the completion marker and does not yield the same sweep again. **If the build rewrote files** (a quality gate's style or whitespace fix), STAGE them (`git add {paths}`) and commit them through the `git-workflow commit` verb with `--record-change`: the verb commits the INDEX, so an empty index fails, and that marker is what gives the commit its own `kind=change` row (see the paragraph after this table). Then run the verification step once more against the committed HEAD, through the same seam, before the re-dispatch — the freshness hash includes HEAD, so the commit invalidates the `kind=build` stamp the first run wrote, and the second run is what leaves a stamp at the new hash. **Branch on the SECOND run's status exactly as this table says for the first**: only its `success` closes each verification-owed task (`verification_owed: true` on the record) via `finalize-step --step {last} --outcome done --verification-complete --reversal-verdict-file {verdict_file}` — the owed close the leaf could not cut — and re-dispatches phase-5-execute (per the dispatch block above) WITHOUT the pre-dispatch queue peek (this post-build re-entry is the sole peek exception) so the leaf resumes, the freshness gate (`pre-commit-verify-freshness`, Step 12a) permitting the transition on the `kind=build` stamp that run wrote. **The ORCHESTRATOR runs the reversal check for the owed close**, after the build's rewritten files are staged and committed (the commit moves the tree state the verdict binds to), as § "The reversal check of an owed close" below states, and passes the emitted record as `--reversal-verdict-file {verdict_file}` on the owed close. When the build rewrote NO files and the recorded verdict is still current, the owed close omits `--reversal-verdict-file` and reuses the stored verdict (`reversal_verdict_stale` is the refusal when the tree moved past it). An `error` takes this table's `error` row, and `timeout`, `killed`, `indeterminate` and `running` take their own rows, unchanged — a non-`success` second run never closes a task or re-dispatches through this row. **When B7 classified this hand-back `error`, or recorded it `error` for an undecidable evaluation (`no_progress_not_decidable`), the successful build closes the owed task but does NOT clear the error: apply the `error` recovery/escalation decision of the Boundary-call fence after the close, and only a recoverable case proceeds to the re-dispatch. A green build answers the build obligation, never the genuine-stall decision.** |
   | `error` | **Test the planned-failure exception before triaging.** For each verification-owed task this build answers for, evaluate the boundary conditions of [`breaking-refactor-task-split.md`](../../phase-4-plan/standards/breaking-refactor-task-split.md) § "(c) The phase-5-execute planned-failure exception", which owns them, against the build's complete failing set. **When all of them hold**, write the `Planned-failure exception applied` decision-log line, close that task through the `success` row's owed close (`finalize-step --step {last} --outcome done --verification-complete`, with the reversal verdict that close requires), and dispatch no triage for it — the dependent test task becomes selectable. **When any condition does not hold**, leave the task owed and route the findings through the same `verification-feedback` triage the leaf's `triage_required` path uses (§ "Verification-feedback triage"), naming the planned failures to it as `planned_tests`. A failure with no test identity (a compile, import or lint error) is judged by the files it names, as that section states. A failing set that cannot be read in full, and one from a build that stopped early, go to triage. § "Closing an owed task on a planned failure" below states how to run this row. **When this hand-back itself was classified `error` by B7 (or was undecidable), close the task or consume the findings first, but defer any phase-5-execute re-dispatch until the B7 recovery/escalation decision has run.** |
   | `timeout` | **Not a failing build.** No verdict was reported and no findings exist, so there is nothing to triage. Re-run the step once; if it recurs, treat the budget as the subject and escalate rather than re-running a third time — see `manage-run-config/standards/run-config-standard.md` § "What `timeout_seconds` actually measures". |
   | `killed` | **Not a failing build and not a timeout** — externally killed, ended by `build_server cancel` (the reason is then `cancelled`), or never run because a new build server did not take it over (`not_taken_over`, with the cause in `refusal`), **not flaky, do not blind-retry.** Establish why the build was killed before dispatching anything; a re-run here is the exact response the condition forbids. |
   | `indeterminate` | Nothing could be concluded. Do not triage (there are no findings) and do not treat it as green. Re-run once to obtain a readable verdict, and record that the first attempt produced none. |
    | `running` | **Not a verdict — re-attach, never background.** The wrapper handed back a live running status plus the daemon `job_id` because the job outlived the bound. Re-attach with a bounded `wait` on that id (the daemon holds the long-poll server-side; a reaped wait costs one re-poll, not the build). After re-attach the job resolves to one of the five terminal rows above; findings are obtained from the re-attached result exactly as for a directly terminal build — the inner wrapper's structured `errors[]` carried on the routed result (`routed_errors`) rendered through the same `cmd_run_common` path, never re-derived by re-parsing the daemon job log. Do NOT dispatch the wait with `run_in_background`: the `await-long-running` seam is the ONLY component permitted to background a build, and its detach-and-notify background applies only to the non-daemon fallback — never to a daemon-routed build, whose wait is recovered by re-issuing `wait`. |

   ⛔ **Do not route a non-finish into `verification-feedback` triage.** That path exists to consume findings from a build that ran and reported them; a `timeout`, `killed`, or `indeterminate` build produces none by design, so the triage would run over an empty set and report a clean sweep — a false green assembled out of a build that never finished.

This handler is the consuming half of the leaf's live `execution_tier` resolution: the leaf hands back every step whose live tier puts it outside the `per_task` slice, and the orchestrator picks it up here. The leaf never backgrounds a build; the orchestrator's `await-long-running` seam backgrounds only the non-daemon fallback, never a daemon-routed build.

**A commit the orchestrator makes after the envelope is a commit no settlement owns — record it through the verb.** A whole-tree gate rewrites files in place (Maven's `verify -Ppre-commit` is the canonical instance), and a style or Javadoc fix made after the leaf's envelope is the same kind of work: neither is a deliverable's settlement, and neither is due at a Step 10a chain tail. Commit it through the gate-bearing `workflow-integration-git` `commit` verb with `--record-change` — never a raw `git commit` — and the verb appends its `kind=change` row under the constant `handback-commit` at the point the commit is made. That verb is the THIRD row owner, beside Step 10a's chain tail (a deliverable commit's one row) and the boundary settlement (an attributed group's one row): it owns the two commits no settlement owns — a `6-finalize` commit always, and a phase-5 hand-back commit when the caller passes `--record-change`. That is what keeps the `5-execute → 6-finalize` boundary from refusing a branch whose work WAS recorded; the one constant is also why a commit touching two deliverables' files needs no attribution decision. The commit also moves HEAD, and the freshness hash includes HEAD, so re-run the verification step once before re-dispatching — the `success` row above states that order, and it is why a gate rewrite costs one re-verify. A planned-failure close is the exception: it leaves no green stamp to renew, so its commit is followed by no re-run (§ "Closing an owed task on a planned failure"). A commit the per-deliverable settlement DOES own stays with Step 10a, whose append is its one row — the verb never writes a second.

**Build hand-back field — `pending_verify_steps[]`, and its `verification_handback` discriminator.** A leaf that owes the orchestrator a build reports it in exactly one structured field, on every terminal payload — never in free text beside `budget_yield`: `pending_verify_steps[N]` lists the `phase_5.verification_steps` step ids (`verify:{canonical}`) the leaf did not execute inline and hands back on THIS return for the orchestrator to run via `await-long-running`. **Every return that hands a build back sets `verification_handback: true` beside that non-empty list** — the four such returns are Step 11b, Step 11c, the leaf `running` hand-back, and a per-task verification that resolved to the orchestrator tier and was closed with `--verification-owed`. The classification table reads that pair as `termination_cause: verification_handback` **only when every listed id is in the manifest's composed `phase_5.verification_steps` and no non-owed task stalled in the same dispatch** — see § "B7" above for the second condition and the scoped exemption. The field is present on every termination branch and is `[0]` (empty) when the return hands back no build — `budget_yield`, `triage_required`, and queue-empty returns all carry it empty, and carry `verification_handback: false` (or omit it). The orchestrator-tier handler above consumes a non-empty list as its work list; an empty list with no other signal is not a build obligation. The same field name is carried in the `phase-5-execute` return contract on every termination branch (see `phase-5-execute/SKILL.md` § Output).

#### The reversal check of an owed close

Both owed closes run this check: the planned-failure close below, and the `success` row's unless that row reuses a stored verdict that is still current. The orchestrator runs it once per owed task, after the files the build rewrote are committed and after every decision-log line the close depends on is written, because each of those moves the state the verdict is bound to. Which decisions bind, and what follows from each outcome, belongs to [`execute-task/SKILL.md`](../../execute-task/SKILL.md) § "Approved-Decision Binding Contract"; the check's inputs and output belong to [`phase-5-execute/standards/workflow.md`](../../phase-5-execute/standards/workflow.md) § "Reversal Check". Every file the recipe writes goes under `.plan/temp/`.

1. **Assemble the decisions document.** Read the recorded decisions:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline \
     criteria-decisions --plan-id {plan_id}
   ```

   Copy every returned `decisions[]` record unchanged: the close compares its `id`, `statement` and `check`. Then read the solution outline (`manage-solution-outline read --plan-id {plan_id}`) and the decision log (`manage-logging read --plan-id {plan_id} --type decision`), and add each approved decision recorded there in prose only that the task's surface could affect. Give it an `id` of its own, its `statement`, and a `check` where it states a concrete invariant. Write the list to `{decisions_file}` as `{"decisions": [...]}`; it is empty when the plan has no approved decision. An `error: snapshot_absent` answer contributes no record and does not stop the close. A read the binding contract stops on (a snapshot that was tampered with, deleted or cannot be read, or a recorded decision with no matching decision-log line) stops the close too.
2. **Produce the diff** against the `task_start_sha` on the task's record. Recover a missing one first, per § "Reversal Check" → "Baseline-less rollout", and stage each untracked path with `git -C {worktree} add -N -- {path}`:

   ```bash
   python3 .plan/execute-script.py plan-marshall:phase-5-execute:reversal_check diff \
     --base-ref {task_start_sha} --repo-root {worktree} --output {diff_file}
   ```

3. **Run the check:**

   ```bash
   python3 .plan/execute-script.py plan-marshall:phase-5-execute:reversal_check check \
     --decisions {decisions_file} --diff {diff_file} --base-ref {task_start_sha} \
     --repo-root {worktree} --verdict-out {verdict_file}
   ```

4. **Read every decision the result lists in `not_checkable`.** `decision_verdicts` states why the check could not judge it. Read its `statement` against `{diff_file}` and against the changed files as they now stand, and decide whether the change leaves the decision in force. Name the decisions that stay in force in a second run over the same document and diff, which replaces the record:

   ```bash
   python3 .plan/execute-script.py plan-marshall:phase-5-execute:reversal_check check \
     --decisions {decisions_file} --diff {diff_file} --base-ref {task_start_sha} \
     --repo-root {worktree} --confirmed-reading {confirmed_ids} --verdict-out {verdict_file}
   ```

   `{confirmed_ids}` is the comma-separated list of their ids. Never name a decision that was not read, that the change undoes, or that the reading leaves in doubt. Such a decision keeps the task open, as a `reversal` verdict and a `status: error` do, and goes to the operator.
5. **Close the task** with the record:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks finalize-step \
     --plan-id {plan_id} --task-number {n} --step {last} --outcome done \
     --verification-complete --reversal-verdict-file {verdict_file}
   ```

#### Closing an owed task on a planned failure

This is the procedure of the handed-back build table's `error` row. The exception and its conditions belong to [`breaking-refactor-task-split.md`](../../phase-4-plan/standards/breaking-refactor-task-split.md) § (c); this section states only what the orchestrator does with them.

1. **Establish the complete failing set.** Read each failing test's file and name from the failure summary of the raw test log. The result's `errors[]` is not that set: it collapses test failures by root cause, caps the rows, and has no test-name column. A daemon-routed result's `log_file` is the daemon job log, which holds the inner wrapper's result; the raw test log is the `log_file` that inner result names. For a failure that names no test, read the files it names. The same log shows whether the build stopped early, which condition 4 of § (c) decides. When the log cannot be read, its failures cannot all be named, or the build stopped early, the set is not established and the row triages.
2. **Judge each verification-owed task on its own, against the whole set.** `manage-tasks loop-exit-guard` names the owed tasks in `owed_ids`; read each one and its candidate test task with `manage-tasks read`. Triage runs when any owed task does not meet the conditions, and when the build answers for no owed task at all. The red build's findings stay pending in the store until the test task's green run resolves them. Every triage dispatched while planned failures are among them is therefore told which tests are planned, as `planned_tests` (§ "Verification-feedback triage", handling procedure step 2): a triage for another owed task of the same build, and also when only one task is owed and a regression stands beside its planned failures. A set that is not established names no planned failure, so that triage gets no list.
3. **Log the decision** for each task the exception covers:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     decision --plan-id {plan_id} --level INFO \
     --message "(plan-marshall:plan-marshall) Planned-failure exception applied for {task_id}: handed-back {step_id} failed as expected; downstream test-contract task TASK-{downstream_number} will rewrite the affected tests"
   ```

4. **Close the task** with the owed close the `success` row states, committing any files the build rewrote first as that row states. This close always runs a fresh reversal check after step 3 (§ "The reversal check of an owed close") and passes its record as `--reversal-verdict-file`, even when the build rewrote nothing: the decision-log line changes the approved-decision state a stored verdict is bound to, and a close that reuses the stored one is refused with `reversal_decisions_changed`. Log every covered task before the first close. No second verification run follows that commit: a second run exists to leave a green stamp, and this build has none to leave.
5. **Do not treat the build as green.** Write no `record-step --outcome executed` row for the handed-back step, so the step stays outstanding for the end of the phase. Re-dispatch phase-5-execute through the ordinary **Pre-dispatch queue peek**: the released test task is pending, so the queue is not empty and the post-build peek exception does not apply.

### Execute Phase Completion

After all tasks complete, transition, record the metrics boundary, and check auto-continue — in that order. During the task loop, maintain a running sum of `total_tokens`,
`tool_uses`, and `duration_ms` from each task agent's `<usage>` tag (the
Claude-target envelope, parsed by `platform-runtime`'s chat/usage ops); the
`5-execute → 6-finalize` boundary that forwards it is recorded only AFTER the
transition below returns `status: success`.

**Phase handshake**: Capture invariants for the just-completed `5-execute` phase. Verification of this row happens at the `6-finalize` entry below.

```bash
python3 .plan/execute-script.py plan-marshall:plan-marshall:phase_handshake capture \
  --plan-id {plan_id} --phase 5-execute
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status transition \
  --plan-id {plan_id} --completed 5-execute
```

**On any non-`success` result, STOP.** Apply the [refused-transition halt rule](../../ref-workflow-architecture/standards/phase-lifecycle.md#refused-transition-halt-rule): ANY result whose `status` is not `success` — exit 1 or exit 0, `status: drift` included — means the phase did NOT advance. Emit the `[ERROR]` work-log line carrying the refusal payload verbatim, then stop. This is one of the call sites that owns a recovery: the two tree-state codes in the table below, the unrecorded-commit code documented under "Recovery branch — `execute_commits_unrecorded`", and the zero-row `phase_end_markers_missing` variant that carries `unrecorded_commits`, have a recovery path; every other refusal halts for the operator. A `blocked_tasks_hold_phase` refusal names in `blocked_ids` the tasks whose verification rounds have ended: apply § "Ending the rounds of a task". Its pair `blocked_tasks_unreadable` means the task store was never read and names no task. The metrics boundary, the config check and the **Finalize Phase** below are reachable only from a `status: success` transition — a boundary recorded for a refused transition would close `5-execute` and open `6-finalize` in the metrics while the plan stays in `5-execute`.

The transition's inline clean-tree post-condition refuses to advance on either of
**two distinct tree-state codes**, and they take **different recovery paths** — read
which code the refusal carries before acting:

| Refusal | Condition it reports | Recovery |
|---|---|---|
| `worktree_dirty_at_boundary` | The tree WAS read and carries uncommitted changes at the `5-execute → 6-finalize` boundary — a phase-5 Step 10a commit obligation was skipped. The refusal TOON carries `dirty_files[]`. | The per-deliverable settlement bookkeeping below. |
| `worktree_unreadable_at_boundary` | `git status` itself failed, so the tree was NEVER read. The refusal is "cannot be proven clean", not "is dirty", and carries **no** `dirty_files` key. | Repair the worktree, then retry — there is nothing to attribute and nothing to commit. |

**Recovery branch — `worktree_unreadable_at_boundary`**: no settlement commit is
owed, and none may be cut. The porcelain read failed, so the plan's dirty set is
**unknown rather than empty** — treating the absent `dirty_files` as an empty list
and advancing would transition on a tree nobody examined. Emit an `[ERROR]`
work-log line carrying the refusal's `message` (it names the worktree path and
git's own stderr), repair the worktree — most often a `metadata.worktree_path`
pointing at a removed or non-git directory — then retry the transition exactly
once. Do NOT cut a commit, and do NOT bypass the guard.

**Recovery branch — `worktree_dirty_at_boundary`**: the recovery is deterministic
**per-deliverable settlement bookkeeping** — in a multi-deliverable plan the dirty
files may span several deliverables, so a single blanket commit attributed to "the
residual deliverable" would be wrong or ambiguous:

1. **Build the attribution map.** Map each path in the refusal's
   `dirty_files[]` back to the deliverable that claims it: match against
   each deliverable's `affected_files` declaration (from the solution
   outline / `references.json`), extended by the already-committed
   `kind=change` ledger rows' `changed_paths` whose row names a deliverable
   (a path a deliverable already touched in a prior settled commit attributes
   to that same deliverable). A row whose `deliverable_id` names no outline
   deliverable — a finalize commit's, which carries a phase-6 manifest step id
   or the constant `finalize-commit`, or a hand-back commit's, which carries the
   constant `handback-commit` — attributes its paths to no deliverable,
   so such a path must be claimed by a declaration or lands in the unmappable
   remainder.
   The result partitions `dirty_files[]` into per-deliverable groups plus a
   possibly-empty *unmappable* remainder.

2. **Halt on any unmappable path.** When ANY dirty path maps to NO
   deliverable, HALT loudly for the operator — emit an `[ERROR]` work-log
   line naming the unmappable path(s) and stop. Attribution ambiguity is a
   contract violation, not a guessing opportunity: committing an
   unattributable path blind would launder unplanned work into the plan's
   ledger. Do NOT commit any group before halting — the operator resolves
   the attribution first.

3. **Commit each group — one settlement commit per deliverable, in
   deliverable order.** When ALL dirty paths map to ONE deliverable this
   degenerates to today's single settlement commit with that deliverable's
   conventional message. When paths map to MULTIPLE deliverables, stage and
   commit each per-deliverable group separately (ascending deliverable
   order), each with its own conventional message — the Step 10a commit
   shape:

   ```text
   Skill: plan-marshall:workflow-integration-git
   Parameters:
     - message: conventional commit derived from that deliverable
     - push: false
     - create-pr: false
   ```

   After EACH group's commit, complete the Step 10a bookkeeping for that
   commit (resolve `{commit_sha}` via `git rev-parse HEAD` in the worktree,
   create the output directory (`mkdir -p {worktree_path}/.plan/temp` — git
   creates none), enumerate the commit's paths with git writing them into a file —
   `git diff-tree --no-commit-id --name-only -r --root -z --output={file} {commit_sha}`,
   the form the Bash tool can follow because nobody has to read a NUL back out
   of the shell — and append the `kind=change` ledger entry with
   `--changed-paths-file {file}` — with that group's `deliverable-id` — per
   [`manage-change-ledger/SKILL.md`](../../manage-change-ledger/SKILL.md) §
   "Canonical invocations" → `append (kind=change)`).

4. **Retry the transition exactly once.** After every group is committed
   and its ledger entry appended, retry the
   `manage-status transition --completed 5-execute` call above **exactly
   once**. A second `worktree_dirty_at_boundary` refusal halts loudly for
   the operator — do NOT loop, do NOT bypass the guard. (The
   single-retry-then-halt contract is unchanged; the per-deliverable
   grouping only changes how the settlement commits are cut, not how many
   transition attempts are allowed.)

The settlement commits are the recovery path, not the norm: commit ownership
lives with the phase-5-execute envelope's Step 10a chain-tail (see
`phase-5-execute/SKILL.md` § Step 10a).

**Recovery branch — `execute_commits_unrecorded`**: a commit was made on the
branch outside all three row owners — Step 10a's chain tail, the boundary
settlement, and the `workflow-integration-git` `commit` verb, which records a
`6-finalize` commit always and a phase-5 hand-back commit marked
`--record-change` — so it carries no `kind=change` row. The
refusal is the repair instruction: `unrecorded_commits[]` enumerates each such
SHA, and `message` names one ready-to-run `append` invocation per SHA. A
whole-tree gate that rewrote files (`verify -Ppre-commit`), a style fix and a
Javadoc fix made after the envelope are the recurring instances. Append the row
for EVERY named SHA — this does not halt for the operator — then retry the
transition:

1. **Source the two facts the invocation leaves as placeholders.** Take the SHA
   from `unrecorded_commits[]` and its paths from git — never from memory and
   never from a declared file list — with git writing them into a file (create
   the directory first: `mkdir -p {worktree_path}/.plan/temp`, because git
   creates none):
   `git -C {worktree_path} diff-tree --no-commit-id --name-only -r -z --output={file} {sha}`,
   then pass `--changed-paths-file {file}`.
   Keep the `-z`: with git's default quoting a non-ASCII path comes back as a
   quoted escape sequence, and the ledger stores what it is given verbatim, so
   the row would name a path that does not exist. `--output` is what makes the
   procedure followable: the Bash tool renders a NUL byte as a space, so a list
   read back out of the shell cannot be split on NUL and re-joined.
   A MERGE commit — a baseline merge on the branch — has no single changed-path
   set, and `diff-tree` over one enumerates nothing, so an append built from it
   would record an empty path list. Enumerate its first-parent diff instead:
   `git -C {worktree_path} diff --no-renames --name-only -z --output={file} {sha}^1 {sha}`.
   `--no-renames` is not optional there: `git diff` follows rename detection by
   default, so a rename the merge made would be recorded at its destination
   only and the removed path would be lost.
2. **Choose `--deliverable-id`.** Use the deliverable whose work the commit is
   when the commit IS a deliverable settlement; otherwise use the constant
   `handback-commit`, which is the id of a commit no deliverable owns — a gate
   rewrite, a style fix, or a commit spanning two deliverables' files. The
   constant ends in no digit, so no reader mistakes it for an outline
   deliverable, and it is one value, so a two-deliverable commit needs no
   attribution decision.
3. **When the payload carries a `remap_invocation`, decide the rewrite before
   remapping, and remap FIRST.** `history_rewritten` is reported for two
   different states, and only one of them establishes a rewrite:
   when the message says EVERY recorded row points outside HEAD's history, a
   rewrite IS established — run the `remap` invocation first (see
   `manage-change-ledger` § `remap`), because it maps a stale row onto the same
   new SHA this recovery would append, and a row written before it is not one
   its duplicate check matches, so appending first can leave two rows for one
   SHA. When the message instead says the WHOLE branch is unrecorded and names
   both possibilities, no rewrite is established: append the missing rows and
   leave the recorded rows alone, because an unscoped remap can match an
   unrelated stale row with the same patch and copy its `deliverable_id` onto
   this branch's commit. The mixed shape — `bookkeeping_gap` carrying a
   `remap_invocation` as well — takes the same rule: remap first.
   Then append only for the named SHAs the ledger still carries no row for.
4. **Run the append** the refusal printed for that SHA: take its `--deliverable-id`
   (`DELIVERABLE_ID`) and `--worktree-root` from that invocation, and supply the
   paths with `--changed-paths-file` from step 1 instead of the printed
   `--changed-paths CHANGED_PATHS` — the printed form is the comma-separated one,
   which is lossy for the paths step 1 exists to preserve, and supplying both
   forms is refused. Repeat for every SHA still unrecorded.
5. **Retry `manage-status transition --completed 5-execute` exactly once.** A
   second refusal halts loudly for the operator — do not loop.

The zero-row variant of `phase_end_markers_missing` — a readable store holding no
`kind=change` row at all — prints the same per-SHA append invocations and takes
this same recovery (it carries `unrecorded_commits`, and the halt rule above
names it for that reason). The `phase_end_markers_missing` shape carrying NO
`unrecorded_commits` key is the store that could not be read: nothing was
enumerated, nothing may be appended, and that one halts for the operator.

**Metrics** (reached only from a `status: success` transition): record the
`5-execute → 6-finalize` boundary in a single fused call, forwarding the
aggregated task-loop totals to the closing phase. The canonical sub-agent
`<usage>` token key is `total_tokens` — emitters MUST use that key (the
`manage-metrics enrich` parser also tolerates the `subagent_tokens` alias as a
recovery fallback, but `total_tokens` is canonical):
```bash
python3 .plan/execute-script.py plan-marshall:manage-metrics:manage-metrics phase-boundary \
  --plan-id {plan_id} --prev-phase 5-execute --next-phase 6-finalize \
  --total-tokens {sum of total_tokens from all task agent <usage> tags} \
  --tool-uses {sum of tool_uses from all task agent <usage> tags} \
  --duration-ms {sum of duration_ms from all task agent <usage> tags}
```

The fused call already recorded the start of `6-finalize`; the
**Finalize Phase** section below MUST NOT call `start-phase 6-finalize`
again.

**Config check** (reached only from a `status: success` transition) — Read `finalize_without_asking` to determine next action:
```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-6-finalize get --field finalize_without_asking
```

**IF `finalize_without_asking == true`**:
- Log: `"(plan-marshall:plan-marshall) Config: finalize_without_asking=true — auto-continuing to finalize"`
- Continue to **Finalize Phase** below

**ELSE (default)**:
- Display: `"Execute phase complete. Ready to finalize."`
- Display: `"Run '/plan-marshall action=finalize plan={plan_id}' when ready."`
- **STOP**

---

## Finalize Phase

**Metrics**: The start of `6-finalize` was already recorded by the
`5-execute → 6-finalize` fused boundary call above (or by an equivalent
boundary when the finalize workflow is entered directly). Skip any explicit
`start-phase 6-finalize` invocation here. When entering this section
directly without a preceding execute phase in the same orchestration cycle,
use a fused boundary call to close the previously active phase and start
`6-finalize`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-metrics:manage-metrics phase-boundary \
  --plan-id {plan_id} --prev-phase {prev_phase} --next-phase 6-finalize
```

**Resume reconciliation (already transitioned, boundary never stamped)**: when a
prior session self-transitioned the status into `6-finalize`, the resuming
orchestrator's `manage-status transition` is a no-op and the paired fused
`phase-boundary` call above may have been skipped along with it — dropping the
`{prev_phase}` token/duration attribution. Before relying on the fused call
above, reconcile via `boundary-status`; on `classification: missing`, issue the
`phase-boundary --prev-phase {prev_phase} --next-phase 6-finalize` call above and
log a `[STATUS]` reconciliation decision; on `stamped` / `not_applicable`,
proceed unchanged:

```bash
python3 .plan/execute-script.py plan-marshall:manage-metrics:manage-metrics boundary-status \
  --plan-id {plan_id} --prev-phase {prev_phase} --next-phase 6-finalize
```

(See `manage-metrics` Canonical invocations → `boundary-status`.)

**Phase handshake** (direct-entry variant): capture the just-closed `{prev_phase}` phase. When entering after the execute workflow already captured `5-execute`, this is idempotent — `capture` upserts the row.

```bash
python3 .plan/execute-script.py plan-marshall:plan-marshall:phase_handshake capture \
  --plan-id {plan_id} --phase {prev_phase}
```

The preceding `manage-status transition --completed 5-execute` call refuses to advance and returns the drift TOON when the captured `5-execute` invariants diverge from live state — no separate verify step is required at this boundary. (The transition verb inlines `phase_handshake verify --phase 5-execute --strict` whenever the next phase is in `_BLOCKING_BOUNDARIES`. The standalone `phase_handshake verify` script remains available for retrospective / diagnostic use.)

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[SKILL] (plan-marshall:plan-marshall) Loading plan-marshall:phase-6-finalize"
```

Resolve the current Claude Code `session_id` from the plan's status metadata before dispatching the skill. The `session capture` operation (run at plan-init time by the platform-runtime `SessionStart` hook) APPENDED it to `status.metadata.session_ids` there — a list, because a plan legitimately spans several sessions and each resume adds an identity rather than replacing the previous one. Pass it alongside `plan_id` so `default:record-metrics` can call `manage-metrics enrich` on the live plan directory before `default:archive-plan` moves it.

**Resolve `session_id`:**

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
  --plan-id {plan_id} --get --field session_ids
```

Parse `value` from the TOON output and take its **last** entry — the most recent session to capture against this plan. When `session_ids` is absent the plan's `status.json` predates the list; re-read the retired scalar `--field session_id` and use that value.

**On `status: error` or empty `value`** — do NOT abort immediately. The session may still be live, so attempt exactly one late session capture before falling back to the hard-block:

```bash
python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime session capture \
  --plan-id {plan_id}
```

Then re-read `status.metadata.session_ids`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
  --plan-id {plan_id} --get --field session_ids
```

- **Late capture succeeded** (`status: success` and `value` now populated): use the captured value as the resolved `session_id` and proceed with the dispatch below.
- **Late capture also failed** (`status: error` or `value` still empty): resolve the target's session identity from the live runtime target at the point of use, using environment-first resolution exactly as `manage-metrics enrich` does (`_resolve_runtime_target`: the detected platform environment signal outranks the marshal-declared `runtime.target`, a tolerated legacy key per `manage-config/standards/data-model.md` § Runtime Target Resolution — never a documented unresolvable default) — then branch on whether that target could resolve an identity this run:

  - **Identity unresolvable this run** (the target's session identity variable is unset, its session store is absent, unreadable or schema-unsupported, or it holds no such session — each surfacing the `session capture` no-op's own named reason: the unset-variable reason, or `db_not_found`, `db_unreadable`, `schema_unsupported`, `session_not_found`): do NOT abort. Log the decision naming the absent identity and the named reason, then dispatch finalize WITHOUT a `session_id`, and let `default:record-metrics` skip `enrich` carrying the population-carrying gap flag:

    ```bash
    python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
      decision --plan-id {plan_id} --level INFO \
      --message "(plan-marshall:plan-marshall) Unresolved finalize identity: no session identity could be resolved on target {runtime_target}; proceeding unenriched without session_id"
    ```

  - **Identity resolvable on a transcript-capable target but absent here**: abort the finalize phase with a clear message naming the missing identity, the blocked finalize dispatch, and the remedy (re-run session capture, check the SessionStart hook) — do **not** invent a filler value and do **not** reach for any `$VAR` expansion. This branch is the home of a `session capture` error whose reason is `hook_not_configured`: an unset `CLAUDE_CODE_SESSION_ID` is that wiring defect, not an absence ground — whereas an unset `OPENCODE_SESSION_ID` is a genuine no-op ground (see `platform-runtime/standards/no-op-policy.md`) and belongs to the branch above, alongside the `db_*` / `session_not_found` store reasons it names. See `phase-6-finalize/SKILL.md` → "How to obtain session_id" for the full resolver contract and forbidden patterns.

The retry runs at most once — never loop the capture call.

Seam attribution: the abort lives HERE in this resolver (the late-capture-failure branch above), NOT in `session_binding.bind` (bool-returning, never aborts); the `no_session_id` absence token lives in `_claude_runtime_impl.py`.

**Dispatch the skill:**

With a resolved `session_id` (late capture succeeded):

```text
Skill: plan-marshall:phase-6-finalize
operation: finalize
plan_id: {plan_id}
session_id: {resolved session_id from resolver above}
```

Without a `session_id` (unresolved-identity late-capture-failure branch only — the decision above is already logged):

```text
Skill: plan-marshall:phase-6-finalize
operation: finalize
plan_id: {plan_id}
```

> **Placeholder contract**: every `{}` in a `Skill:` dispatch template in this workflow must have a documented resolver adjacent to it. `{plan_id}` is the top-level workflow parameter; `{session_id}` is resolved by the script above. Do not add new `{}` placeholders without naming the resolver alongside.

Handles:
- Commit and push changes
- Create PR (if configured)
- Automated review (CI, bot feedback)
- Sonar roundtrip (if configured)
- Knowledge capture (advisory)
- Lessons capture (advisory)
- Record final metrics (`end-phase` + `enrich` + `generate`, inside `default:record-metrics` — plan finalization has no "next phase" so the fused `phase-boundary` does not apply here)
- Mark plan complete
- Archive plan (move `.plan/local/plans/{plan_id}/` to `.plan/local/archived-plans/`)

All three `manage-metrics` commands (`end-phase`, `enrich`, `generate`) are executed inside `default:record-metrics` on the live plan directory before `default:archive-plan` runs. The fused `phase-boundary` subcommand is intentionally NOT used here because plan finalization has no "next phase" to start. Do NOT add any `manage-metrics` invocation after `Skill: plan-marshall:phase-6-finalize` returns — a post-archive write recreates `.plan/local/plans/{plan_id}/` as an orphan directory.

### Loop-back continuation

When `phase-6-finalize` returns `status: loop_back` — a step recorded `outcome: loop_back` with a `loop_back_target` of `5-execute` (fix-task-required dispositions) or `6-finalize` (inline-fixable dispositions) — the orchestrator's behaviour mirrors the forward `finalize_without_asking` shape but is gated by the symmetric reverse-direction `loop_back_without_asking` knob and routed by the persisted target. Read `loop_back_without_asking` (via `manage-config plan phase-6-finalize get --field loop_back_without_asking`) and the `loop_back_target` from the most recent `phase_steps["6-finalize"]` outcome record (via `manage-status read`), then branch:

**IF `loop_back_without_asking == true` (default)** — auto-continue. The actual inline dispatch is performed inside `phase-6-finalize/SKILL.md` Step 3 § Loop-back continuation hook and routes on `loop_back_target`:

- `loop_back_target == "5-execute"`: re-dispatches phase-5-execute against the freshly-allocated fix tasks, then transitions `5-execute → 6-finalize` via the standard `finalize_without_asking` gate. This tier is **doubly-gated**: both `loop_back_without_asking` AND `finalize_without_asking` must be `true` for a full unattended cycle — when `finalize_without_asking` is `false` the inline cycle halts at the same prompt the forward path uses.
- `loop_back_target == "6-finalize"`: skips the phase-5-execute re-dispatch entirely and re-enters the finalize step loop. This tier is single-gated by `loop_back_without_asking` only.

Both branches are capped by `phase-6-finalize.max_iterations` (default 3), counted **per requesting source and cause**: each step that requests a loop-back spends rounds from its own count for that cause, whichever of the two targets its loop-back names, so one step exhausting its rounds leaves every other step's rounds untouched, and a wait round (`--cause await`, capped by `max_wait_iterations`) spends neither. The count is kept and the round admitted by the `manage-status loop-back admit` call in `phase-6-finalize/SKILL.md` Step 3 item 7b.

**ELSE (`loop_back_without_asking == false`)** — assert the persisted `current_phase` matches the recorded `loop_back_target` (else log the invariant violation and **STOP** without prompting), then display the explicit target-named user prompt and **STOP**:

- `loop_back_target == "5-execute"`: prompt the user to run `/plan-marshall action=execute` to dispatch the fix tasks, then `/plan-marshall action=finalize` to re-enter finalize.
- `loop_back_target == "6-finalize"` (inline replay): prompt the user to run `/plan-marshall action=finalize` to replay the finalize step.

**Point the prompt at the decision log.** Both branches above tell the operator HOW to resume and nothing about WHY the loop-back happened or what to change first — and for several blocking dispositions, replaying finalize unchanged reproduces the identical block. The step that looped back has already written its reason, and where a remedy exists it wrote that too: the structural-refusal barrier, for instance, records two copy-runnable remedies (split the diff, or grant a merge-authorization) in a single decision-log entry — a required reviewer is never demoted, so no demotion appears among them. So add to the prompt, whichever target it names:

```text
Why this looped back — and any remedies the step recorded:
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging read --plan-id {plan_id} --type decision
```

This is dispatcher-wide rather than barrier-specific on purpose: the pointer costs one line, holds for every step that can loop back, and needs no edit when a step starts recording remedies. Without it the operator sees a replay instruction alone, and the remedies sit unread in a log nothing told them to open.

Setting `loop_back_without_asking == false` selects the interactive shape, which eliminates any chance of silent re-routing through `2-refine`. On the auto-continuing default that risk does not arise either: the hook re-enters the recorded `loop_back_target` inline, so control never returns to a `/plan-marshall` re-entry where the route resolver could redirect it. The full config-check / target-read / auto-continue routing / persisted-phase assertion / prompt procedure lives in [`../standards/execution-recovery.md`](../standards/execution-recovery.md) § "Loop-back continuation".

### Finalize Validation

If finalize requested but tasks incomplete:
```text
Cannot finalize: 5 tasks remaining.

Complete all tasks first, then run:
  /plan-marshall plan="jwt-auth" action="finalize"
```

## Output

Top-level orchestrator workflow. Conformance to the ext-point output contract:

```toon
status: success | error
display_detail: "<plan {plan_id} reached {terminal_phase}>"
```

The orchestrator emits this shape when wrapped in a `Task: execution-context-{level}` dispatch. When entered interactively, progress is surfaced via `manage-logging` records on each phase boundary; the terminal user-facing message replaces the TOON.
