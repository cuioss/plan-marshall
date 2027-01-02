---
name: plan-marshall-execute-task
description: Execute a single plan task with profile-based workflow selection (implementation, module_testing, verification)
mode: workflow
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: plan-marshall
  skill: execute-task
---

# Execute-Task Skill

**Role**: Unified, domain-agnostic workflow skill for executing tasks during phase-5-execute. Handles all profiles: `implementation`, `module_testing`, and `verification`. Loaded in-context as a `Skill:` by the single `plan-marshall:phase-5-execute` envelope, once per task — this is leaf-legal in-context skill loading, NOT a per-task `Task:` subagent dispatch.

**Key Pattern**: The phase-5-execute envelope loads this unified skill in-context (a `Skill:` load within the single envelope, not a subagent dispatch). The skill reads the task's `profile` and dispatches internally to the appropriate profile workflow. Domain-specific knowledge comes from `task.skills` (loaded in-context alongside this skill).

**Base Contract**: This skill follows the execute-task skill contract defined in [execute-task-skills.md](../ref-workflow-architecture/standards/execute-task-skills.md) for input/output contracts, error handling, and script notations.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Foundational Practices

```text
Call the `skill` tool with `{ id: "plan-marshall-persona-plan-marshall-agent" }` before continuing.
```

## Enforcement

**Prohibited actions:**
- Never target file paths outside the active git worktree. The authoritative source for the worktree root is `manage-status get-worktree-path --plan-id {plan_id}` (resolved internally from the **Input Contract** below); every Edit/Write/Read tool call during task execution MUST resolve against the returned path.
- Never run git as a `cd {worktree_path} && git ...` compound (Forbidden anti-pattern — quoted to forbid it). When the plan runs in a worktree, cwd is pinned to it (ADR-002), so plain `git <subcommand>` already targets the correct tree; reserve `git -C {path}` for a genuinely cross-tree operation, such as a main-checkout read from the worktree.
- Never combine Bash commands with `&&`, `;`, `&`, or newlines in a single Bash tool call. Each Bash tool call MUST contain exactly ONE command. The compound form trips the host platform's permission UI and produces silent swallowing of intermediate exit codes — both are load-bearing failure modes during task execution.
- Never run polling loops (`for`/`while`/`until` loops, `$()` substitution, subshells, heredocs with `#` lines) inside a Bash tool call. Poll conditions belong in a background-completion watch, or are eliminated by running commands synchronously with an explicit timeout. Polling loops trip the host platform's security heuristics and are a structural signal that the verification step is wrong.
- Never use background-wait patterns (`command &`, then `wait` or `sleep` loops) to track a running step. Run verification commands synchronously via Bash with `timeout` set high enough; use `run_in_background: true` only when the task description explicitly requires a background process AND the step does not need to read the result.
- Never suppress errors in Bash tool calls (`2>/dev/null`, `|| true`, `|| :`, `-q` flags that hide exit codes). Every Bash tool call MUST surface its exit code cleanly so the verification loop can detect failures.
- Never dispatch a build-class command with `run_in_background: true` from a task body. This skill runs as a leaf and cannot reap a backgrounded build — resolve every build/verify command through the architecture-resolved envelope and branch on `execution_tier`: run a `per_task` build inline (synchronously, `timeout: bash_timeout_seconds * 1000`) and hand an `orchestrator`-tier build back to the orchestrator's `await-long-running` seam. This is the leaf-no-background-build invariant; the canonical rule and rationale live in the leaf/dispatch-topology SSOT at [`../ref-workflow-architecture/standards/agents.md`](../ref-workflow-architecture/standards/agents.md) § "Leaf cannot reap a backgrounded build" — do not restate them here. Handing a `module-tests` build back is the last part of a fixed order, not the first: the narrow units that resolve `per_task` run inline before it — see the implementation profile's Step 5 (b).
- Never commit, and never defer a commit as this skill's own obligation. Every per-deliverable commit belongs to the phase-5-execute envelope's Step 10a chain-tail (see [`../phase-5-execute/SKILL.md`](../phase-5-execute/SKILL.md) § Step 10a "Commit-ownership contract") — the leaf leaves its edits in the working tree for the envelope to commit; returning `done` while treating the commit as pending leaf work is a contract violation the boundary clean-tree guard converts into a `worktree_dirty_at_boundary` refusal.

**Constraints:**
- Strictly comply with all rules from persona-plan-marshall-agent, especially tool usage and workflow step discipline
- Never bypass the manage-tasks next/finalize-step loop — if parallelization is needed, it must happen at the TASK level, not at the STEP level within a task
- A task in `implementation` or `module_testing` profile MUST NOT be marked `done` until the resolved canonical command (`quality-gate` or `verify` respectively) exits cleanly. Module-tests passing alone is necessary but not sufficient — mypy and ruff must also pass.
- Before every Bash tool call, emit an `[ATTEMPT]` work-log line that names the command being run. Use: `python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging work --plan-id {plan_id} --level INFO --message "[ATTEMPT] (plan-marshall:execute-task) {short description of command}"`. This provides an auditable trail when a Bash call hangs or produces unexpected output.

The plain `git` statement in the bullet above governs here; see `workflow-integration-git/standards/worktree-handling.md` for the worktree-specific application (never-edit-main-checkout invariant, dispatch header propagation).

### Infeasible-deliverable contract

When a planned deliverable turns out to be infeasible during execution — the target cannot be cleanly built as the task specifies (the required surface does not exist, an assumed precondition is false, or building the named artifact is structurally impossible as scoped) — the skill MUST treat this as a first-class terminal outcome, NOT improvise a weaker substitute:

- **(a) Stop, mark, and report.** Stop work on the task, mark it `infeasible` via `manage-tasks update --status infeasible`, and return `status: infeasible` with a populated `infeasibility_reason` field naming why the deliverable cannot be built as scoped. The task flows into the phase-5-execute Step 11 triage surface (the same path a `blocked` task takes) so a gate-level planning decision — drop / re-scope into a new task / abort — resolves it. `infeasible` is terminal: it is never resolved by resuming the same task.
- **(b) No silent substitution.** Narrowing the deliverable into a buildable-but-valueless artifact under the original name — so the step "passes" while delivering none of the declared value — is the PROHIBITED anti-pattern. It is a contract violation equivalent to silently abandoning a `blocked` task, NOT a permitted pivot. The infeasibility is a real failure and belongs on the triage surface, never hidden behind a substituted deliverable.
- **(c) Exact-pattern-spec rule.** When a step specifies an explicit literal — a regex, an enum value, an exact constant, a literal string — that literal is a HARD copy-target. Copy it verbatim from the step; never approximate or reconstruct it from general knowledge. A literal that "looks right" but does not match the spec character-for-character is a defect, not an acceptable rendering.
- **(d) Update-tests-not-implementation rule.** In a breaking redesign, failing tests are MIGRATION WORK: the design specification is the authority, and the tests must be brought into line with it. Preserving the old form to keep tests green inverts the redesign and is prohibited. Update the tests to assert the new specified behavior; do not soften the implementation back toward the legacy form merely to satisfy a stale test. (This is the per-task application of the Scope-Deviation Escalation guard below — when satisfying the spec as written feels structurally riskier than estimated, escalate via AskUserQuestion rather than silently keeping both surfaces.)

### Approved-Decision Binding Contract

An operator-approved outline decision is **binding through execute**. A leaf that believes the decision is wrong MUST NOT re-decide it, revert it, or work around it: it stops, leaves the task not-done, and hands back with the disagreement and its evidence — the same escalation path the Scope-Deviation Escalation guard below uses, never a `log-and-continue`.

The approved decisions are read from:

- the plan's solution outline — the document the operator approved at outline — read with `manage-solution-outline` `read` (see that skill's Canonical invocations → `read`);
- the operator decisions recorded in the plan's criteria snapshot, its `authorized_changes` list of criterion rewrites and retirements, written through `manage-solution-outline` `criteria-authorize` (which accepts an optional recorded `check` of `kind`, `path` and `value`) — the decision content is read with `manage-solution-outline` `criteria-decisions --plan-id {plan_id}`, which authenticates the exact frozen bytes it parses (the same SHA-256 comparison as `criteria-state`) and returns decision records; `frozen_snapshot_tampered` / `frozen_snapshot_deleted` stops the task and hands back, an unparseable snapshot is `snapshot_unreadable`, and `snapshot_absent` is the legacy shape that contributes nothing. `criteria-state --plan-id {plan_id}` is the diagnostic read of the snapshot state (`frozen`, `present`, `tampered`, `deleted`, `none`) and its digest comparison; it is never combined with a separate raw snapshot read as the decision authority. Use the decision records only for an entry corroborated by a matching operator decision in the plan's decision log (`manage-logging` `read --plan-id {plan_id} --type decision`): an `authorized_changes` entry with no matching decision-log line is a provisional or withdrawn authorization, so the leaf stops the task and hands back rather than applying it. A snapshot re-freeze (`criteria-refreeze-authorize`) is a related operator decision recorded as a flag in the plan status, beside the snapshot digest and the frozen/pending markers, not as an `authorized_changes` entry;
- the plan's decision log — read with `manage-logging` `read --plan-id {plan_id} --type decision`.

The closing `finalize-step` records the reversal check's verdict (`status`, `reversal_count`, `not_checkable`, and the record's `verdict_digest`) and refuses to close the task without a verdict record the check emitted after the task's last edit. `manage-solution-outline` `criteria-decisions --plan-id {plan_id}` returns the snapshot's `authorized_changes` as decision records (`decisions[]`) the leaf writes into the decisions document: one record per entry, carrying its recorded `check` when it has one (or `null` when none was recorded), so an approved decision with no recorded check is reported `not_checkable` rather than silently absent. The leaf adds the approved decisions recorded in prose only **that the task's surface could affect** from the solution outline and the decision log, giving each a readable `check` where the decision states a concrete invariant. The leaf then writes the assembled document and the task's diff (against the task's recorded baseline, including uncommitted and untracked changes, regenerated at this moment) under `.plan/temp/` and runs the check — the check's invocation is [`../phase-5-execute/SKILL.md`](../phase-5-execute/SKILL.md) § Canonical invocations, and its inputs and output are stated in [`../phase-5-execute/standards/workflow.md`](../phase-5-execute/standards/workflow.md) § "Reversal Check". The check emits an integrity-digested verdict record (`--verdict-out <path>`): its digest covers the verdict fields (`status`, `reversal_count`, `not_checkable`, `confirmed_by_reading`), the diff bytes it read, the base and the decisions document. The closing `finalize-step` receives that record as `--reversal-verdict-file <path>`; it takes no verdict from free flags, refuses a record whose digest does not cover its fields (`reversal_verdict_untrusted`), and refuses a verdict whose digest is not that of the worktree and decisions state at closure (`reversal_verdict_stale`, `reversal_verdict_unobserved`).

A decision recorded in prose only is still binding: it binds exactly as a structured one does. The closing `finalize-step` refuses with `reversal_verdict_missing` when no verdict record was supplied or recorded, with `reversal_verdict_stale` when the recorded verdict predates a later edit, with `reversal_verdict_unobserved` when the worktree state cannot be observed against the task baseline or the approved-decision authority cannot be read, with `reversal_verdict_untrusted` when the record's digest does not cover its fields, with `reversal_decision_omitted` when the decisions document omits an approved decision `criteria-decisions` returns, with `reversal_decision_mismatch` when an approved decision's id, statement or check was substituted, with `reversal_decisions_changed` when the approved-decision state changed after the verdict was recorded, with `reversal_verdict_reversal` when the check reported a reversal, with `reversal_verdict_error` when the check returned `status: error`, and with `reversal_not_checkable_unconfirmed` when a `not_checkable` decision was not recorded as confirmed by reading. A clean verdict — or `none` for a plan with no approved decisions — closes the task. A reported reversal means the diff undoes an approved decision, so the task stays not-done and hands back; a decision the check reports `not_checkable` closes only when the leaf recorded it as confirmed by reading, never treated as a pass. A `status: error` from the check — a diff it cannot read, such as a hunk line carrying a form feed or U+2028 — leaves the task not-done and hands back with the envelope's `error` and `detail`, never a pass and never a `not_checkable` reading.

---

## Common Workflow

### Input Contract

Every invocation of this skill MUST provide the following inputs:

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `plan_id` | string | Yes | Plan identifier. Used by all manage-* script calls AND as the worktree-binding token: the skill resolves the active worktree internally via `plan-marshall:manage-status:manage-status get-worktree-path --plan-id {plan_id}`. The resolved path is the mandatory root for every Edit/Write/Read tool call during this task. When the plan runs against the main checkout (`metadata.use_worktree == false`), the resolved path is empty and operations target the main checkout directly. See `workflow-integration-git/standards/worktree-handling.md` for the canonical `--plan-id` two-state binding. |
| `task_number` | number | Yes | Numeric task id to execute |
| `worktree_path` | string | Deprecated | **Deprecated** — kept only for backward compatibility with callers that still pass an absolute path. New callers MUST forward only `plan_id`. When supplied, the value MUST agree with the path resolved from `plan_id`; treat any disagreement as fail-loud. |

Callers (the `phase-5-execute` envelope, itself dispatched as `execution-context-{level}` under the `phase-5-execute` role key, which then LOADS this skill in-context once per task — "dispatching this skill" here means in-context `Skill:` loading within that single envelope, never a per-task `Task:` subagent dispatch) MUST forward `plan_id` verbatim — no absolute-path forwarding is required. This skill runs as a leaf and issues no `Task:` subagent dispatches of its own; the path-free worktree binding is inherited via the pinned cwd (ADR-002), not echoed into any further dispatch.

All profiles share the steps below. Profile-specific steps are documented in each profile section.

### Step: Subagent Seam (resolved by the orchestrator)

The seam is resolved once per envelope by the main-context orchestrator's per-harness dispatch branch ([`../plan-marshall/workflow/execution.md`](../plan-marshall/workflow/execution.md) § "Orchestrator per-harness dispatch branch") before this skill runs, so this leaf resolves none itself: a task that needs a further dispatch hands it to the orchestrator, which owns it, and usage propagates as `unknown` on every path where no dispatch happened. Before running any verification command that could exceed the leaf ceiling, re-resolve it live via `architecture resolve` and hand back without starting the run when the live tier is `orchestrator` (stamped values are advisory only).

### Step: Resolve Stale Targets

Check if a rename mapping exists and rewrite step targets before loading the task. This handles cases where earlier tasks renamed directories, making subsequent step targets stale.

```bash
python3 .plan/execute-script.py plan-marshall:manage-files:manage-files exists \
  --plan-id {plan_id} --file work/rename_mapping.toon
```

If `exists: true`, the rename mapping has already been applied to task step targets at recording time (by the `rename-path` subcommand). No further action needed — proceed to Load Task Context. The mapping file serves as an audit trail of path changes during the plan.

### Step: Load Task Context

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks read \
  --plan-id {plan_id} --task-number {task_number}
```

Extract key fields: `domain`, `profile`, `skills`, `description`, `steps`, `verification`, `depends_on`. Verify `profile` matches the expected profile for this execution.

### Step: Resolve the Execution Tier

The `finalize-step` call on the task's last open step closes the task, so the leaf settles before that call whether the task's verification runs here or is owed to the orchestrator. Resolve every build the verification names live and read its `execution_tier`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture \
  --plan-id {plan_id} resolve --command {resolve_command} --module {module} \
  --audit-plan-id {plan_id}
```

`{resolve_command}` per profile is stated in Step: Run Verification. The implementation profile also resolves the wider `module-tests` run of its Step 5 (b), and the verification profile resolves each step's command instead.

| Live `execution_tier` | Verification | Task-closing `finalize-step` |
|-----------------------|--------------|------------------------------|
| `per_task` for every build | Runs inline | After the green run, without `--verification-owed` |
| `orchestrator` for a build | Handed back to the orchestrator; every `per_task` build still runs inline first and must be green | On the hand-back, with `--verification-owed` |
| `orchestrator`, and the task is stamped `verification.owed_rung: deferred` | Not handed back; the chain-tail task owes the build | After the inline runs are green, without `--verification-owed` |
| None — the task has no build: its verification names no command, and its changed paths belong to no buildable module | Nothing runs and nothing is handed back; no `resolve` is issued | After the work of the last step, without `--verification-owed` |
| Not read — a `resolve` returns `status: error` | Not run inline and not handed back: no tier was read, so neither route is chosen. Report the returned error (`status: error`, `next_action: requires_attention`) | None — the last step is not finalized and the task stays open |

The last row covers the builds the verification names. A step that states its own rule for a command that does not resolve — the `module-tests` runs of Step 5 (b) in the implementation profile — follows that rule instead.

Two closes stand on a red run, and neither is decided here. Each uses the same closing `finalize-step`, after every other open step is finalized:

- the planned-failure exception of a breaking refactor — see [`../phase-4-plan/standards/breaking-refactor-task-split.md`](../phase-4-plan/standards/breaking-refactor-task-split.md) § "(c) The phase-5-execute planned-failure exception";
- a verification task whose findings triage settled without a fix task — see [`../phase-5-execute/SKILL.md`](../phase-5-execute/SKILL.md) § "Step 11: Triage Verification Failure".

### Step: Mark Step Complete

After completing each step except the last open one:

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks finalize-step \
  --plan-id {plan_id} --task-number {task_number} --step {N} --outcome done
```

The last open step stays open until its row in Step: Resolve the Execution Tier
allows the close. Its call closes the task and carries the reversal verdict (see
[Approved-Decision Binding Contract](#approved-decision-binding-contract)):

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks finalize-step \
  --plan-id {plan_id} --task-number {task_number} --step {last_step} --outcome done \
  [--verification-owed] [--reversal-verdict-file PATH]
```

The leaf passes `--verification-owed` only on the orchestrator-tier hand-back
branch. The profile name alone never triggers the hold — see
`manage-tasks/SKILL.md` § "Finalize-step verification-owed flag contract".

A pass observed at a HEAD before the current one does not discharge an owed gate.
A green run counts for the state it ran on: after a later commit or edit the gate
is owed again, and only a run on the current state clears it.

### Step: Run Verification

After the work of every step is done, run task verification using commands from `task.verification.commands`.

**Sub-step: Auto-inject `--plan-id` for Bucket B commands**

When the plan resolves to an active worktree, before executing any `task.verification.commands[N]`, resolve the materialization state and route the command through the injection helper, passing `--plan-id {plan_id}` directly:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status get-worktree-path \
  --plan-id {plan_id}
```

Read `worktree_state` (`disabled` | `pending` | `materialized`) and derive `--worktree-materialized`: `materialized` → `true`, `pending` → `false`. When `disabled`, skip the helper and execute the raw command against the main checkout. Otherwise call:

```bash
python3 .plan/execute-script.py plan-marshall:execute-task:inject_project_dir \
  run --command "{verification_command}" --plan-id {plan_id} --worktree-materialized {true|false}
```

Injecting `--plan-id` (rather than `--project-dir {worktree_path}`) lets the Bucket B script auto-resolve the worktree path itself via its `--plan-id`/`--project-dir` two-state contract.

Parse the TOON output from the script's stdout. On `status: error` with `error: worktree_not_materialized`, REFUSE the dispatch: emit a `[CRITICAL]` work-log entry naming the plan and do NOT execute the command — a `pending` state while `use_worktree=true` means `prepare_execute` never materialized the worktree, and executing against the main checkout would repeat the work-on-main failure this gate exists to close. On `status: success`, use the `rewritten_command` value as the command to execute. When `injected` is `true`, log:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO \
  --message "[VERIFY] (plan-marshall:execute-task) Auto-injected --plan-id for {notation} (auto-resolves worktree path for the Bucket B script)"
```

The helper whitelists the eight Bucket B notations from `plan-marshall:tools-script-executor/standards/cwd-policy.md`; Bucket A `manage-*` notations and unknown notations pass through unchanged. The helper skips injection when the command already supplies `--plan-id` (no double injection) and when it already supplies an explicit `--project-dir` (a legacy override is respected untouched). See `scripts/inject_project_dir.py` for the authoritative whitelist.

**Safety net** (should not trigger in normal operation): If verification commands are missing on a task that has a build, log a WARNING and resolve from architecture. A task without a build takes its own row in Step: Resolve the Execution Tier and resolves nothing:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level WARNING --message "[VERIFY] (plan-marshall:execute-task) TASK-{N} missing verification — falling back to architecture resolve"

python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture \
  --plan-id {plan_id} resolve --command {resolve_command} --module {module} \
  --audit-plan-id {plan_id}
```

The top-level `--plan-id`, written before the verb, makes the returned `executable` carry the plan id, so the fallback build is recorded under the plan — see [`../manage-architecture/standards/resolve-command.md`](../manage-architecture/standards/resolve-command.md) § "Plan attribution of the resolved build".

Where `{resolve_command}` depends on profile: `implementation` → `quality-gate`, `module_testing` → `verify`. Verification profile uses commands from task steps directly.

### Step: Handle Verification Results

**If verification passes**: close the task with the closing `finalize-step` on its last open step (Step: Mark Step Complete). It is the only call that closes a task; `manage-tasks update` refuses to.

**If verification fails**:
1. Analyze error output and identify failing component
2. Fix the issue (see profile-specific scope below)
3. Re-run verification
4. Iterate until pass (max `max_iterations` from config, default 5)

If still failing after max iterations: record the details in work.log, report the findings (`status: error`, `next_action: requires_attention`) and leave the task open. The leaf does not set a task `blocked`: that status means the verification rounds have ended, and only the counted reset sets it (see [`task-contract.md`](../manage-tasks/standards/task-contract.md) § "Verification Rounds").

#### Scope-Deviation Escalation (per-task guard)

This skill runs as a **dispatched leaf** — it CANNOT fire `question` (operator input is unreachable inside a dispatched `execution-context` envelope; see [`../ref-workflow-architecture/standards/agents.md`](../ref-workflow-architecture/standards/agents.md#leaf-cannot-fire-askuserquestion--return-a-prompt-required-envelope)). When a per-task verification deviation would soften a request-level hard requirement, the leaf MUST NOT raise the prompt in-leaf and MUST NOT log-and-continue. Instead it detects the softening, leaves the task **not-done**, and surfaces the deviation as a `prompt_options[]` entry handed back to the phase-5-execute loop, which batches it into an `escalate_ask` envelope for the main-context orchestrator to fire. The canonical deviation taxonomy, the three-option shape (Hold / Accept-with-rationale / Split), and the prohibited "log-and-continue" anti-pattern live in [`../ref-workflow-architecture/standards/scope-deviation-escalation.md`](../ref-workflow-architecture/standards/scope-deviation-escalation.md) — the single source of truth.

**Detection**: A deviation softens a hard requirement when, mid-fix-iteration, the implementor concludes that satisfying the request as written is structurally riskier than estimated and the conservative response would be to keep both the old and new surfaces. Concrete signals: verification command reports a non-zero hit count against a "zero-hit grep" gate; tests pass against a legacy code path the deliverable was meant to delete; the implementor is about to add a transition hedge ("until X has fully landed", "callers may still see Y") to satisfy the test gate.

**Envelope shape**: assemble a `prompt_options[]` entry carrying the canonical three-option shape from `scope-deviation-escalation.md`, each option's label naming the branch the orchestrator takes when it is chosen (Hold the line / Accept with rationale / Split into follow-up plan). When BOTH this gate and the `smart_and_ask` Compatibility Strategy gate (Step: Compatibility Strategy above) fire within one task, batch BOTH into ONE envelope rather than two. The leaf does not pause on the prompt — it returns the envelope (see § Return Results) and lets the phase-5-execute loop yield to the orchestrator.

**Resolution (orchestrator-owned)**: the main-context orchestrator fires the batched `question` and applies each option's side effect post-return per `scope-deviation-escalation.md` — Hold the line → resume the fix loop with the requirement intact (do NOT mark the task `blocked` merely because the softening was refused); Accept with rationale → persist the rationale to `decision.log` AND the PR body; Split into follow-up plan → seed a successor lesson. A `[VERIFY]` / `[STATUS]` / `[OUTCOME]` work-log line confirming the user's chosen option is allowed only AFTER the orchestrator resolves the prompt, never as a stand-in for it.

#### Anti-pattern: never batch a destructive checkout to re-baseline

**Prohibition**: When a fix iteration mishandled a too-narrow mechanical transform and the instinct is to "get back to a clean baseline" before re-applying it, NEVER batch `git checkout -- <files>` or `git restore <files>` across the modified files. These commands are **destructive of uncommitted working-tree content with no undo** — content that was never staged is not recoverable via `git fsck`. The risk is amplified by the per-deliverable-commit model this phase runs under: a file that shows as modified-vs-HEAD may carry **another deliverable's uncommitted output**, so a batched revert can silently roll a completed deliverable's files back to pristine while the plan still believes that work is done. The plan's task ledger then disagrees with the worktree, and the loss surfaces only after the missing changes are noticed downstream.

**Safe alternatives** (in preference order):

1. **Operate forward-only.** Do not revert at all. Broaden the mechanical transform so it is idempotent and re-apply it on top of the current tree — dry-run it against a synthetic fixture first to confirm the broadened form converges, then apply it to the real files. A forward-only re-apply never discards working-tree content.
2. **If a revert is genuinely required, scope it to your own files only.** Revert ONLY the specific files YOU modified in THIS task, one path at a time, and only after confirming each carries no other uncommitted content. Per-path proof before each revert: `git status --short <path>` shows only your expected change, and `git diff --quiet HEAD -- <path>` (or an explicit review of `git diff HEAD -- <path>`) confirms there is no foreign work mixed in. A batched, whole-directory checkout never satisfies this proof — it cannot distinguish your changes from a sibling deliverable's.

**When batching IS permissible**: a batched checkout/restore is only safe when every target path is known to hold no uncommitted work — e.g. the files are unmodified-vs-HEAD, or the worktree was committed clean immediately before. Absent that guarantee, treat the batched destructive checkout as forbidden and fall back to alternative 1.

### Step: Record Lessons

On issues or unexpected patterns, first run the canonical three-gate lesson-creation policy in [`../manage-lessons/standards/lesson-creation-policy.md`](../manage-lessons/standards/lesson-creation-policy.md) — Gate 1 (dedup), Gate 2 (active-plan check), Gate 3 (create). The two-step path-allocate flow below is Gate 3, reached only when Gates 1 and 2 both clear; when Gate 1 returns `merge_into` / `already_closed` or Gate 2 finds a covering active plan, extend the existing lesson or fold into the plan instead of allocating a new one. Do not restate the gate mechanics — follow the standard.

When the gates clear, use the two-step path-allocate flow:

1. Allocate a lesson file and capture the returned `path`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-lessons:manage-lessons add \
  --component "plan-marshall:execute-task" --category improvement \
  --title "{issue summary}"
```

2. Parse `path` from the output, then write the lesson body directly to that path via the Write tool. Markdown sections with `##` headings, code fences, and multiple paragraphs are all safe because the body never passes through a shell argument.

### Step: Return Results

Base output contract (profile-specific extensions noted in each section):

```toon
status: success | error | infeasible
plan_id: {echo}
task_number: {echo}
execution_summary:
  steps_completed: N
  steps_total: M
  files_modified: [paths]
verification:
  passed: true | false
  command: "{cmd}"
next_action: task_complete | requires_attention
message: {error message if status=error}
infeasibility_reason: {required when status=infeasible — why the declared deliverable cannot be built as scoped}
escalate_ask: {true when a scope-deviation or smart_and_ask gate fired — the task is left not-done and the phase-5-execute loop batches prompt_options[] into an escalate_ask envelope for the orchestrator to fire}
prompt_options[N]{id,question,header,options,recommended}: {the batched deviation / compatibility questions — present only when escalate_ask is true}
```

When `escalate_ask` is `true`, the leaf leaves the task not-done, sets `next_action: requires_attention`, and populates `prompt_options[]` with the canonical three-option deviation shape (Scope-Deviation Escalation) and/or the uncertain-change compatibility questions (`smart_and_ask`). Both gates firing in one task batch into ONE `prompt_options[]` list. The leaf performs no operator-facing interaction — the main-context orchestrator fires the batched `question` and applies each resolution's side effect post-return (see [`../ref-workflow-architecture/standards/scope-deviation-escalation.md`](../ref-workflow-architecture/standards/scope-deviation-escalation.md) and `plan-marshall/workflow/execution.md` § "Post-return `escalate_ask` batched deviation dispatch").

**`next_action: task_complete` is a per-task signal, not the phase's terminal payload.** It reports single-task completion to the enclosing `phase-5-execute` envelope loop, which consumes it to advance to the next same-`envelope_id` task. Echoing a bare `task_complete` to the orchestrator while pending same-envelope tasks remain is the `task_complete_returned_verbatim` defect — see [`../phase-5-execute/SKILL.md`](../phase-5-execute/SKILL.md) § "Forbidden: agent-initiated checkpoints".

`status: infeasible` is the terminal return for a deliverable that cannot be built as the task specifies (the required surface does not exist, an assumed precondition is false, or building the named artifact is structurally impossible as scoped). It is distinct from `error` (an execution failure that may be retried) — `infeasible` is a planning-level verdict resolved by a gate decision (drop / re-scope into a new task / abort), never by re-running the same task. When `status: infeasible`, the skill MUST have already marked the task `infeasible` via `manage-tasks update --status infeasible` and MUST populate `infeasibility_reason`. See the Infeasible-deliverable contract in the Enforcement section.

---

## Profile: implementation

Production code creation and modification.

### Path Resolution

This skill runs as a leaf inside the `execution-context` envelope — it issues no `Task:` subagent dispatches. When the plan runs in an isolated worktree, cwd is pinned to the worktree root by ADR-002, so every Edit/Write/Read tool call in this profile uses the path verbatim (relative to the pinned cwd). Bucket A `manage-*` scripts remain cwd-agnostic (they take `--plan-id`). See `workflow-integration-git/standards/worktree-handling.md` for the canonical `--plan-id` two-state binding and `plan-marshall:tools-script-executor/standards/cwd-policy.md` for the Bucket A/B split.

### Compatibility Strategy

Before implementing, read the compatibility approach:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-2-refine get --field compatibility --audit-plan-id {plan_id}
```

**No fallback** — if field not found, fail with error and abort task.

Apply throughout all subsequent steps:

- **breaking**: Make changes directly. Remove old code, rename freely, no backward compatibility.
- **deprecation**: Keep old APIs/methods with `@Deprecated` markers. Add new code alongside old. Provide migration notes in commit messages.
- **smart_and_ask**: For each change that could break consumers, evaluate impact. If uncertain, the leaf MUST NOT ask the user in-leaf — a dispatched leaf cannot reach the operator (see [`../ref-workflow-architecture/standards/agents.md`](../ref-workflow-architecture/standards/agents.md#leaf-cannot-fire-askuserquestion--return-a-prompt-required-envelope)). Instead it records the uncertain change as a `prompt_options[]` entry and hands it back to the phase-5-execute loop for the orchestrator to fire, batched into ONE `escalate_ask` envelope together with any scope-deviation entry that fired in the same task. See § Return Results and [`../ref-workflow-architecture/standards/scope-deviation-escalation.md`](../ref-workflow-architecture/standards/scope-deviation-escalation.md).

### Workflow

1. **Understand Context**: Read affected files (`step.target`) if they exist. Use `architecture files --module {module}` to enumerate the module's components and `architecture which-module --path P` / `architecture find --pattern P` for module-spanning lookups; fall back to `Grep` for content-level searches inside known files and `Glob` for sub-module path patterns or when the architecture verb returns elision. Apply domain knowledge from loaded skills. **Opt-in LSP lookup:** when a language server is configured and reachable for the task's language — `plan-marshall:lsp-client`'s `preflight` returns `state: ready` — you MAY locate symbols by coordinate with its `lookup` verb (`definition` / `references` / `document-symbol` / `workspace-symbol`) instead of reading whole files; a `provider_count: 1` result with an empty `locations[]` is a real "found nothing", distinct from a `degraded` (no-server) return. When `preflight` returns `not_configured` or `unreachable`, use the `architecture` / `Grep` / `Glob` / `Read` ladder above — behaviour is byte-identical to a project that never configured a server. See [`../lsp-client/SKILL.md`](../lsp-client/SKILL.md) § Canonical invocations. *How completely the in-radius items are read and how deeply their relations are traced is the task's declared* thoroughness *over its declared* scope *— see the two-dial coverage contract (thoroughness ladder T1–T5, scope ladder, grade-to-the-floor, coupling constraint `reject thoroughness ≥ T4 ∧ scope < component`) in [`persona-plan-marshall-agent/standards/thoroughness.md`](../persona-plan-marshall-agent/standards/thoroughness.md).*
2. **Plan Implementation**: For each step, determine changes needed, domain skill patterns to apply, modification order, and integration considerations.
3. **Implement Changes**: For each step — create new files with `Write`, modify existing files with `Edit`. Apply domain patterns and maintain existing code style. **Opt-in LSP rename:** for a multi-file symbol rename with a configured, reachable server, `plan-marshall:lsp-client`'s `edit` verb produces a `WorkspaceEdit`, captures its footprint from the edit, applies it, and re-runs diagnostics — a worsened diagnostic set fails the step and rolls the change back. ⛔ **A `failed` return does not by itself mean the edit was rejected — read the `reason`.** `diagnostics_worsened` is the rejection: the parser found new errors, they are listed in `new_diagnostics[]`, and you investigate them rather than forcing the edit. `diagnostics_unavailable` is the opposite — the server produced **no verdict**, so nothing is known about the edit and there are no diagnostics to investigate; re-apply the change through `Edit` and judge it on the Step 5 build instead. Your tree is unmodified either way, and `phase` says by which route: `before` means the baseline verdict was missing and nothing was ever written (so `rolled_back: false` here means *nothing to roll back*), `after` means the edit was applied and restored. `phase: before` is what **every** call returns against a server that answers only pull-style diagnostic requests. `unsupported_resource_operation` and `apply_failed` mean the verb refused or could not complete the write. The refusal happens before any file is touched, so nothing on disk changed; `apply_failed` restores every file already written and reports the outcome in `rolled_back` — ⛔ read that flag **together with** `restore_error`, never alone, because the one state that leaves the tree partly edited is `rolled_back: false` *with* a `restore_error` — and that field is derived by re-reading the files, so a write the filesystem refused outright (a read-only path, EPERM) reports no `restore_error`, because it damaged nothing. A `degraded` return is "unavailable" (fall back to `Edit`). This does not replace Step 5 verification — `lsp-client`'s `diagnose` is a pre-build signal that **supplements, never replaces**, the quality gate.
4. **Resolve the Execution Tier**, then **Mark Step Complete** (common steps) — for every step but the last open one, whose call closes the task in step 6
5. **Run Verification** — the per-task gate is two complementary checks: (a) the static-analysis `quality-gate` canonical, then (b) a **task-scoped breakable-test** `module-tests` run over exactly the tests the task's own change could break.

   **(a) Static-analysis gate** — resolve command: `quality-gate` (mypy + ruff on the touched production sources). Resolve it through the architecture-resolved envelope and honour `execution_tier` (run `per_task` inline, hand `orchestrator`-tier back — the leaf-no-background-build invariant in the Enforcement block).

   **(b) Task-scoped breakable-test gate** — run the tests the task's own change could break, scoped to the task's changed files (NOT the whole tree):

   1. Resolve the task's changed paths from git — the files this task modified in the worktree — and join them comma-separated as `{changed_paths}`.
   2. Resolve the scope verb from the task's **resolved build skill** — never a pinned one. Resolve `module-tests` through the architecture-resolved envelope and take the `{bundle}:{skill}:{script}` prefix of its `executable`: that prefix IS the build-skill notation this call dispatches (a Maven project resolves `plan-marshall:build-maven:maven`; a pyprojectx project resolves `plan-marshall:build-pyproject:pyproject_build`), so the verb follows the project's own build skill rather than one project's. ⛔ **A project whose architecture resolves no `module-tests` canonical at all has no test target for this task** — there is no executable to derive a notation from, so record that the breakable-test gate is a no-op for the task (the same condition the pre-push gate records when no `module-tests` canonical resolves) and proceed to Step 6. Then resolve the scoped test target via the task-scoped footprint:

      ```bash
      python3 .plan/execute-script.py {resolved_build_notation} resolve-test-scope \
        --changed-paths "{changed_paths}" --plan-id "{plan_id}"
      ```

      ⛔ **An empty change list omits the flag.** When git reports no file this task modified, `{changed_paths}` is empty: omit `--changed-paths` and resolve with `--plan-id` alone, so the plan's live footprint decides the scope. Never pass an empty `--changed-paths` — the resolver refuses it with `empty_changed_paths` rather than reading it as "nothing changed":

      ```bash
      python3 .plan/execute-script.py {resolved_build_notation} resolve-test-scope \
        --plan-id "{plan_id}"
      ```

      Parse `scoped_modules[]`, `recommended_target`, `divergence_possible`, `root_guards_required`, `excluded_population[]`, `narrow_units[]`, `narrow_unit_module`, and `narrow_units_unresolved[]` from the TOON.
   3. **Branch on the result in this order** — the order of branches 4, 5 and 6 of [`pre-push-quality-gate.md`](../phase-6-finalize/standards/pre-push-quality-gate.md) § "Whole-tree module-tests divergence gate":

      - **`divergence_possible: true`** → the wider run is the whole tree, whatever `scoped_modules` holds. This branch is evaluated first because `scoped_modules` is also empty for a non-empty footprint that resolves to no module (a change to `pyproject.toml` or `build.py` alone, say): the resolver lists those paths in `unresolved_paths` and fails closed, so that case runs the whole tree, never no test run. Continue with sub-step 4.
      - **`divergence_possible: false` and `scoped_modules` is empty** → the footprint is empty and there is nothing to test — run NO tests for this task; the breakable-test gate is a no-op. Proceed to Step 6.
      - **`divergence_possible: false` and exactly one scoped module** → `recommended_target` names that module. Continue with sub-step 4.
   4. On either continuing branch the gate runs in a fixed three-part order — **resolve the scope, run the narrow units inline, then hand back only what is left**:

      1. **Resolve the scope.** Sub-step 2 above did this: `narrow_units` names the test directories and test files the change points at inside its one module, `narrow_unit_module` names that module for the narrow units, and `recommended_target` names the module for the wider run when a module-wide run is enough.
      2. **Run every narrow unit that resolves `per_task`, inline.** Resolve each entry of `narrow_units` on its own, against `narrow_unit_module`:

         ```bash
         python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture \
           --plan-id {plan_id} resolve --command module-tests --module {narrow_unit_module} \
           --narrow-unit {narrow_unit} --audit-plan-id {plan_id}
         ```

         ⛔ The module here is `narrow_unit_module`, never `recommended_target`. The two are different fields with different null rules: `narrow_unit_module` is non-null exactly when `narrow_units` is non-empty, while `recommended_target` is null whenever the wider run is the whole tree (`divergence_possible: true`) — a case in which narrow units are still listed. Interpolating `recommended_target` there would resolve `--module None`.

         Read `execution_tier` from each result. Run every unit whose `execution_tier` is `per_task` inline (synchronously, `timeout: bash_timeout_seconds * 1000`) and read the result TOON `status` / `errors[]` — the wrapper exits 0 even on failure. A red narrow unit is a failure of this gate: fix it before going further, unless it fails only as planned. The boundary conditions of [`breaking-refactor-task-split.md`](../phase-4-plan/standards/breaking-refactor-task-split.md) § "(c) The phase-5-execute planned-failure exception" decide that for a narrow unit as they do for a build, read against the unit's raw log. When all of them hold, do not repair it: the tests belong to the test-contract task, and the gate goes on to the wider run. A unit that is red on a planned and another test is a failure of this gate. An `indeterminate` unit is neither red nor green — the run finished but produced no verdict, and the wrapper names why (`test_run_executed_nothing` when the log carried no test summary and no Surefire/Failsafe report this run wrote showed an executed test, `test_log_unreadable` when the log could not be read). Do not mark the task done on it: re-run the unit with readable output (drop `-q`, leave Surefire's summary on) and read its verdict. A unit whose `execution_tier` is `orchestrator`, or whose resolve returns `status: error`, is not run inline; it stays covered by the wider run below. An empty `narrow_units` list skips this part.
      3. **Hand back only the wider run, and only when its tier is `orchestrator` — and only when this task's recorded rung is not `deferred`.** The wider run is the module-wide `module-tests` of `recommended_target` when it is non-null, or the whole-tree `module-tests` when `divergence_possible: true` (a multi-module or shared-infra change, a change with a path no registered target owns, a change in a test tree that is no bundle or in source reached through the declared source-to-test mapping, or a change that adds or edits a test FILE — `root_guards_required`, because the root-level `test/*.py` guards sit outside every module and no scoped run executes them; each is a change whose scoped run could diverge from a whole-tree run). Never pass an entry of `scoped_modules` or `named_only_modules` as `--module` in place of a null `recommended_target`: a named-only module is not one the architecture resolves. Resolve it through the architecture-resolved envelope and read its `execution_tier`: run a `per_task` build inline exactly as a narrow unit is run; hand an `orchestrator`-tier build back to the orchestrator's `await-long-running` seam (the same leaf-no-background-build invariant). The hand-back names the narrow units that already ran green, so the orchestrator knows which part of the wider run has been observed and which has not. Which task carries the deliverable's owed rung — and what the unmeasured arm places where — is defined once in `manage-execution-manifest/SKILL.md` § "Deliverable chain-tail rung deferral"; this step reads that stamp, it does not derive it.

         **Honour the recorded rung decision.** Compose records, per task, `verification.owed_rung` (`manage-execution-manifest/SKILL.md` § "Deliverable chain-tail rung deferral"): `chain_tail` on the last task of that `(deliverable, rung command)` group's chain, `deferred` on every task before it, absent when no measured over-ceiling rung was found. The leaf honours the recorded decision WITHOUT re-deriving it: on `deferred` it runs the narrow units inline, does NOT hand the wider run back and closes WITHOUT `--verification-owed`, because that group's single build belongs to its chain tail; on `chain_tail` (or absent) it branches on the live tier exactly as above. The stamp is advisory in one direction only — a live `per_task` resolve still runs inline — so a run that later measures below the limit is not forced to defer.

      The narrow units never replace the wider run: a path listed in `narrow_units_unresolved` is covered by no narrow run, and a green narrow unit says nothing about the rest of its module.

      **Red-before-green on the narrow unit.** A task criterion of the form "must be observed failing before the source change" is met on the narrow unit: run the narrow unit that holds the test before the change and observe it red, then after the change and observe it green. The criterion does not wait for the wider run.

      *Worked case — the module-wide `module-tests` resolves `execution_tier: orchestrator` and the resolver lists one narrow unit:* run the narrow unit inline, then hand back the module-wide run, naming the narrow unit as already green.

   **Seam reconciliation** (supersedes the prior "per-task gate resolves `quality-gate` — **not** `module-tests` — by design" narrative for the breakable-test scope): the per-task gate now runs BOTH static analysis AND the task-scoped breakable-test slice — the narrow slice of tests the task's own change could break, kept lean by scoping to the changed files only. This is **complementary** to, not a replacement for, the per-deliverable Step 10b `module-tests` chain-tail in `phase-5-execute`: the per-task gate is the *breakable slice* (caught at the leaf, immediately, per task), while Step 10b is the *deliverable backstop* (module-scoped over the changed module once all the deliverable's tasks settle, correctly resolved after the D1 `which-module` containment fix). The two seams read as a narrow-then-wider ladder, not as duplicate or contradictory gates.
6. **Handle Verification Results** — fix scope: production code (a static-analysis or breakable-test failure is a real regression the task must fix before it is marked `done`; a narrow unit that Step 5 left unrepaired as a planned failure is not one)
7. **Record Lessons**, **Return Results**

### Error Handling

| Failure | Action |
|---------|--------|
| Conflicting changes | Analyze conflict, prefer preserving existing behavior, ask for clarification if needed |

---

## Profile: module_testing

Unit and module test creation.

### Path Resolution

This skill runs as a leaf inside the `execution-context` envelope — it issues no `Task:` subagent dispatches. When the plan runs in an isolated worktree, cwd is pinned to the worktree root by ADR-002, so every Edit/Write/Read tool call in this profile uses the path verbatim (relative to the pinned cwd). Bucket A `manage-*` scripts remain cwd-agnostic (they take `--plan-id`). See `workflow-integration-git/standards/worktree-handling.md` for the canonical `--plan-id` two-state binding and `plan-marshall:tools-script-executor/standards/cwd-policy.md` for the Bucket A/B split.

### Workflow

1. **Understand Implementation Context**: Use `architecture files --module {module}` to enumerate the module's components and `architecture find --pattern '*{name}*'` for module-spanning lookups; fall back to `Grep` for content-level searches inside known files and `Glob` for sub-module path patterns or when the architecture verb returns elision. Read and examine the matched implementation files. Identify testable elements: public methods, edge cases, error conditions, input validation, integration points. (Opt-in: when a language server is configured and reachable, `plan-marshall:lsp-client`'s `lookup` verb locates symbols by coordinate without reading whole files; on `not_configured` / `unreachable` the ladder above is byte-identical — see [`../lsp-client/SKILL.md`](../lsp-client/SKILL.md).)
2. **Plan Test Implementation**: For each step, determine test scenarios, test structure (unit vs integration per domain skills), assertions needed, setup/teardown requirements.
3. **Implement Tests**: For each step — create new test files with `Write`, modify existing test files with `Edit`. Follow the AAA pattern (Arrange-Act-Assert). Include positive and negative test cases with descriptive names.
4. **Resolve the Execution Tier**, then **Mark Step Complete** (common steps) — for every step but the last open one, whose call closes the task in step 6
5. **Run Verification** — resolve command: `verify` (full verify pipeline for the module — quality-gate + module-tests)
6. **Handle Verification Results**:

   **Sub-step: Diff written test identifiers against the module-test log**

   After a green `module-tests` run, for every test function written OR MODIFIED during step 3 (Implement Tests):

   1. Collect pytest nodeids for every test function written or modified during step 3 — `{rel_path}::{test_function}` for each — whether it lives in a newly-created test file or in an existing one that step 3 edited. Write them to a temp file under `.plan/temp/` (one identifier per line). Step 3 explicitly permits modifying existing test files, so collecting from new files only leaves a modified test with no identifier at all, and the assertion below cannot detect its omission from the run — the silent-skip this sub-step exists to catch.
   2. Run the diff assertion helper:

   ```bash
   python3 .plan/execute-script.py plan-marshall:execute-task:assert_test_identifiers \
     run --identifiers-file "{temp_identifiers_file}" --log "{module_test_log_path}"
   ```

   3. **Branch on `status` FIRST, never on `passed`.** The helper returns two shapes, and only one of them carries a verdict:

      | `status` | Exit code | What it established | What to do |
      |----------|-----------|---------------------|------------|
      | `success` | `0` / `1` | The log enumerated a run, and every written identifier was searched for in it. `passed` is the verdict. | Read `passed` — take the `passed: true` branch (mark task done) or the `passed: false` branch (mark `requires_attention`) below. |
      | `could_not_look` | `3` | The supplied log carries **no pytest nodeid on any outcome-bearing line**, so nothing was searched. `passed`, `found_count` and `missing_count` are **absent from the payload**. | Take the `status: could_not_look` branch below — re-supply the right log. |

      ⛔ `could_not_look` is NOT a failure and NOT a pass. Its `found_count` / `missing_count` are omitted precisely so a caller cannot read a measured zero off a run that measured nothing; treating an absent `passed` as falsy re-creates the defect the outcome exists to remove. Both shapes carry `log_enumerates_nodeids` and `log_nodeid_count`, so a green result also states the population its verdict was computed over.

      ⛔ **Only a line on which pytest reported a per-test OUTCOME is evidence.** Both the population count and the per-identifier match consider only lines carrying a `PASSED` / `FAILED` / `ERROR` / `SKIPPED` / `XFAIL` / `XPASS` token — the shape of pytest's `-v` line, its xdist scheduling line, and its `-ra` short-summary line. A nodeid anywhere else proves nothing and is deliberately ignored: a log that merely ECHOES its own invocation (`uv run pytest test/foo.py::test_login -v`) would otherwise supply both a non-zero population and an exact match, reporting a measured pass over a run in which pytest never collected or executed anything. A `--deselect` argument names a nodeid precisely because that test did NOT run, and a bare `--collect-only` listing establishes collection rather than execution — neither qualifies.

      ⛔ **The coverage pair is TRI-STATE, and both fields move together.** `log_enumerates_nodeids: null` with `log_nodeid_count: null` means the log was never opened at all (the empty-identifier vacuous pass), so no population was counted. `false` / `0` is the different, measured fact that the log WAS read and reported no test outcome. Never read a `null` as a `false`.

   4. On `status: success` with `passed: true`: close the task with the closing `finalize-step` (common step: Handle Verification Results).
   5. On `status: success` with `passed: false`: do NOT mark the task `done` — the run was silently incomplete. Log, mark the task `requires_attention`, and surface the mismatch in the return value:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level WARNING \
     --message "[VERIFY] (plan-marshall:execute-task) Diff assertion failed: {missing_count} written test identifiers absent from module-test log — {missing}"
   ```

   6. On `status: could_not_look`: do NOT mark the task `done`, and do NOT report a diff-assertion failure — there is no diff. The usual cause is the WRONG LOG: the build wrapper's own TOON reply and the build-server job log are summaries that name a `log_file` rather than enumerating the run, while the per-run **build-results** log the `log_file` field points at does enumerate every nodeid. The second cause is a log that CARRIES a nodeid but only on its echoed command line — a run that died before collection — which is a real signal that pytest never ran, not a wrong-log mistake. Re-run the assertion against the build-results path. Log the gap and carry it into the return value as an unmeasured check rather than a passed one:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level WARNING \
     --message "[VERIFY] (plan-marshall:execute-task) Diff assertion could not look: the supplied log enumerates no pytest nodeid, so {identifiers_supplied} written identifier(s) went unchecked — re-run against the build-results log named by the build reply's log_file field"
   ```

   On test failure: determine if test logic is wrong or implementation has a bug. If test logic → fix test. If implementation bug → fix production code AND the test. Adapting production code to make tests pass is expected within this profile.
7. **Record Lessons**, **Return Results**

### Output Extensions

```toon
execution_summary:
  tests_written: N
  coverage_impact: {if available}
verification:
  tests_passed: N
  tests_failed: N
  diff_assertion:
    status: success | could_not_look
    log_enumerates_nodeids: true | false | null   # null = the log was never opened
    log_nodeid_count: N | null                    # null = not counted; 0 = counted, none found
    passed: true | false                 # omitted on could_not_look
    missing_count: N                     # omitted on could_not_look
    parametrized_match_count: N          # omitted on could_not_look
    missing[]: [identifier, ...]         # omitted on could_not_look
    identifiers_supplied: N              # could_not_look only — how much went unchecked
```

Note: `diff_assertion.passed: false` overrides `tests_passed` — a green test count does not imply a successful run if written identifiers are absent from the log.

Note: `diff_assertion.status: could_not_look` overrides it differently and must not be collapsed into either verdict — the log enumerated no nodeid, so the assertion established nothing about this run. Carry it forward as an unmeasured check (the task stays not-`done`), never as a pass, and never as the `passed: false` a genuine silent-skip earns.

Note: `parametrized_match_count` is how many identifiers matched only via a per-case nodeid (`name[case]`) rather than exactly. A `@pytest.mark.parametrize` function never appears bare in the log, so a bare stem legitimately matches this way — the count is what keeps that case distinguishable from an exact match, and it carries no failure meaning on its own.

### Error Handling

| Failure | Action |
|---------|--------|
| Implementation not found | Check if implementation task is in dependencies. If yes → report it (`status: error`, `next_action: requires_attention`, naming the dependency) and leave the task open. If no → note in lessons learned |

---

## Profile: verification

Run verification commands without modifying files.

**Note**: The `verification` profile is distinct from the `verification` change-type (see [change-types.md](../ref-workflow-architecture/standards/change-types.md)). The profile determines HOW a task executes; the change-type describes WHY a request was made.

### Workflow

1. **Resolve Worktree Path**: Before executing any verification step, resolve the active worktree path from `plan_id`:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-status:manage-status get-worktree-path \
     --plan-id {plan_id}
   ```

   Capture the returned `worktree_state` (`disabled` | `pending` | `materialized`) alongside `worktree_path`. When the state is `disabled` (main-checkout flow — `metadata.use_worktree == false`), skip the auto-injection sub-step below and execute each raw `step.target` directly against the main checkout. A `pending` state is NOT a skip: the plan opted into a worktree that was never materialized, so the helper must still run — it refuses.

2. **Execute Verification Steps with `--plan-id` Auto-Injection**: Steps contain verification commands (not file paths). Execute sequentially. For each `step.target`:

   a. Route the command through the injection helper, passing `--plan-id {plan_id}` plus the materialization flag derived in Step 1 (`materialized` → `true`, `pending` → `false`):

      ```bash
      python3 .plan/execute-script.py plan-marshall:execute-task:inject_project_dir \
        run --command "{step.target}" --plan-id {plan_id} --worktree-materialized {true|false}
      ```

      Parse the `TOON` output. On `status: error` with `error: worktree_not_materialized`, REFUSE the dispatch: emit a `[CRITICAL]` work-log entry naming the plan and do NOT execute the command. On `status: success`, use the `rewritten_command` value as the command to execute. Injecting `--plan-id` lets the Bucket B script auto-resolve the worktree via its two-state contract.

   b. Execute the resulting command with a Bash timeout derived from the architecture-resolved canonical envelope. See `plan-marshall:persona-plan-marshall-agent` § "Bash: Timeout from architecture-resolved canonical command" for the authoritative rule: read `bash_timeout_seconds` and `execution_tier` from the resolved TOON, pass `timeout: bash_timeout_seconds * 1000` when `execution_tier=per_task`, and hand off to the orchestrator when `execution_tier=orchestrator`. The 600000ms floor (the Claude-target `harness bash-timeout-ceiling` default) still applies to ad-hoc invocations that do not flow through architecture resolve.

   c. On `injected: true`, emit the standard auto-injection work-log entry:

      ```bash
      python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
        work --plan-id {plan_id} --level INFO \
        --message "[VERIFY] (plan-marshall:execute-task) Auto-injected --plan-id for {notation} (auto-resolves worktree path for the Bucket B script)"
      ```

   Check exit code and output of the executed command. This step mirrors the Common Workflow → Step: Run Verification sub-step; see that section for the authoritative whitelist of `Bucket B` notations, the no-inject pass-through rule for `Bucket A` `manage-*` notations, and the rationale for skipping injection when the command already supplies `--plan-id` or an explicit `--project-dir`.

3. **Mark Step Complete** (common step) — the steps are the verification here, so a step whose command ran inline is finalized once that command reported green. When Step 2b handed commands off to the orchestrator, finalize every other step first, the other handed-off ones included, then the last open step with `--verification-owed`: the hold opens only once every step is terminal
4. **Handle Failures**: This is a verification task — do NOT modify source files. Report failures with structured output for triage. If verification fails, report the findings and leave the task open, as Step: Handle Verification Results states.
5. **Record Lessons** (on unexpected failures or environment issues), **Return Results**

No domain skills are needed for this profile.

### Output Extensions

```toon
execution_summary:
  commands_run: [commands]
verification:
  exit_code: {exit_code}
  stderr: "{truncated stderr, max 2000 chars}"
  findings:
    - type: {compile-error|test-failure|lint-issue}
      file: {file_path}
      line: {line_number}
      message: "{error message}"
```

On **success**: `next_action: task_complete`.
On **failure**: `status: error`, `next_action: requires_attention`, plus the extension fields. The `findings` array is best-effort: parse compiler errors, test failures, or lint output into structured entries. If parsing fails, include the raw `stderr`.

## Canonical invocations

The canonical argparse surface for the two entry-point scripts this skill registers: `inject_project_dir.py` and `assert_test_identifiers.py`. The plugin-doctor `missing-canonical-block` rule checks that this section is PRESENT, matching its heading only — the body is never read; `manage-invocation-invalid` derives its accept-set from a live `--help` walk rather than from this section. Consuming docs xref this section by name instead of restating the command inline. See [`pm-plugin-development:plugin-script-architecture` cross-skill-integration.md](../../../pm-plugin-development/skills/plugin-script-architecture/standards/cross-skill-integration.md) § "Script invocation in documentation".

### inject_project_dir — run

```bash
python3 .plan/execute-script.py plan-marshall:execute-task:inject_project_dir run \
  --command COMMAND --plan-id PLAN_ID [--use-worktree] [--worktree-materialized {true|false}]
```

`--worktree-materialized` carries the `prepare_execute`-persisted state resolved via `manage-status get-worktree-path` (`materialized` → `true`, `pending` → `false`); omitted means unknown and preserves the pre-flag pass-through. On a Bucket-B command with `--worktree-materialized false` the verb returns `status: error` with `error: worktree_not_materialized` instead of a `rewritten_command` — the caller refuses the dispatch.

### assert_test_identifiers — run

```bash
python3 .plan/execute-script.py plan-marshall:execute-task:assert_test_identifiers run \
  --identifiers-file IDENTIFIERS_FILE --log LOG
```
