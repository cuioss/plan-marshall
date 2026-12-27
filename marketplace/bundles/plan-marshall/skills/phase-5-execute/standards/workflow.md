# Plan Execute Workflow

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Execution Pattern

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                      DUMB TASK RUNNER                                    │
│                                                                          │
│      ┌──────────────────────────────────────────────────────────┐       │
│      │                                                          │       │
│      │  1. LOCATE    →  Find current task via manage-tasks      │       │
│      │       │                                                  │       │
│      │       ▼                                                  │       │
│      │  2. EXECUTE   →  Run checklist items (delegate as       │       │
│      │       │           specified in item text)                │       │
│      │       ▼                                                  │       │
│      │  3. UPDATE    →  Mark items [x], call update-progress   │       │
│      │       │                                                  │       │
│      │       ▼                                                  │       │
│      │  4. NEXT      →  Move to next task or phase             │       │
│      │                                                          │       │
│      └──────────────────────────────────────────────────────────┘       │
│                                                                          │
│  NO BUSINESS LOGIC - just sequential execution of checklists.            │
└─────────────────────────────────────────────────────────────────────────┘
```

## Phases Handled

| Phase | Typical Tasks |
|-------|---------------|
| execute | Code implementation, test creation, build verification |
| finalize | Quality checks, commit, PR creation, completion |

## Task Execution

### Reading Tasks

```text
Skill: plan-marshall:manage-tasks
operation: next
plan_id: {plan_id}

Returns next task with status pending or in_progress
```

Immediately after `manage-tasks next` resolves a task, emit the canonical per-task start `[STEP]` work-log entry. Substitute `{N}` with the task number, `{title}` with the resolved task title, and `{profile}` with the task's profile (`implementation` | `module_testing` | `verification`):

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[STEP] (plan-marshall:phase-5-execute) Executing task {N}: {title} — profile={profile}"
```

### Executing Checklist Items

For each `- [ ]` item:
1. **Parse** - Understand what action is needed
2. **Delegate** - If item specifies agent/skill/command, invoke it. When a worktree is active, every delegated `Task:` invocation (and any other subagent dispatch that accepts a free-form prompt) MUST include the worktree path in the prompt — the prompt MUST begin with the Worktree Header defined in `standards/operations.md` (see the "Worktree Header Protocol" section at the top of that file for the exact template). Skip the header only when no worktree is active.
3. **Execute** - Perform the action
4. **Update** - Mark item `[x]` via manage-tasks script

### Approved-Decision Binding

An operator-approved outline decision is binding through execute. The binding rule, what a leaf does when it believes the decision is wrong, and where the approved decisions are read from are stated once in [`execute-task/SKILL.md`](../../execute-task/SKILL.md) § "Approved-Decision Binding Contract" — read it before executing a task, and do not restate it here.

#### Reversal Check

`phase-5-execute/scripts/reversal_check.py` reports a task diff that undoes an approved decision. It is a deterministic script: the same decisions and the same diff always yield the same verdict. Its invocation and argument surface are the `reversal_check — check` entry in [`phase-5-execute/SKILL.md`](../SKILL.md) § Canonical invocations.

The approved-decision binding rule — which approved decisions the leaf enumerates, the coverage the document must reach, where each of the three sources is read from, the recorded `check` a `criteria-authorize` entry may carry, the verdict the closing `finalize-step` records (`status`, `reversal_count`, `not_checkable`) and the refusal it raises without one, the hand-back disposition on each outcome (a reported reversal, a `not_checkable` decision, or a `status: error`), and the reading a `not_checkable` decision requires — is stated in [`execute-task/SKILL.md`](../../execute-task/SKILL.md) § "Approved-Decision Binding Contract". This section states the check's own invocation, inputs and output.

The leaf produces the diff at the moment it runs the check through the script's `diff` producer, which runs `git diff` with the pinned flag tuple owned by `worktree_digest._DIFF_FLAGS`: path prefixes pinned so a local `diff.mnemonicPrefix` or `diff.noprefix` cannot change the header shape, `--no-color` pinned so `color.ui=always` cannot change the line shape, and `--ignore-submodules=none` pinned so submodule changes stay in the diff, so the recipe cannot drift from the flags the check compares against:

```bash
python3 .plan/execute-script.py plan-marshall:phase-5-execute:reversal_check diff \
  --base-ref {task_start_sha} --repo-root {repo_root} --output {diff_file}
```

Read `task_start_sha` from the task record with `manage-files read --plan-id {plan_id} --file tasks/TASK-{n}.json`; that call returns the file's raw JSON, not a `status:` TOON, so read the field from the raw content rather than applying the exit-code convention to it. The baseline is captured on the task's first transition to `in_progress`, and `manage-tasks next` returns a pending task without changing its status — so if the task is still pending, move it to `in_progress` before your first edit, or the first `finalize-step` captures the baseline after the edit and the diff omits it. An already-opened task that carries no baseline is recovered first, as "Baseline-less rollout" below states; `HEAD` never stands in for `{task_start_sha}`, because a diff against it omits every change the task has committed. A single-operand diff omits untracked files, so stage each new path with `git add -N -- <path>` first. Check the producer's own exit status before running the check: a non-zero exit stops the task and hands back, and the producer writes `{diff_file}` only after a successful diff, so a failed diff is never read as a clean verdict with every decision untouched.

**Baseline-less rollout.** The close of an already-opened task that carries no `task_start_sha`, a malformed one, or one that names no commit of the repository, is refused as `reversal_verdict_unobserved`. The commit the task started from is not recorded anywhere, so its baseline is the start of the plan's branch, which no task of the plan precedes: the merge base with the plan's base branch, printed by `git -C {worktree} merge-base HEAD origin/{base_branch}` (`base_branch` is the field of the plan's `references.json`; name the local branch where the repository has no `origin`). Record it with `python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks update --plan-id {plan_id} --task-number {n} --task-start-sha <start-commit-sha>`; the refusal's message prints the same command with that commit filled in. Resetting such a task to `pending`, reopening or blocking it records the same commit in the same call. The diff then also carries what the plan's other tasks changed, so a reversal it reports may be the work of one of them. The call never replaces a well-formed baseline whose commit exists, and it refuses a commit that would hide a change — [`manage-tasks/SKILL.md`](../../manage-tasks/SKILL.md) § "Error Responses" lists the codes. The closing check then runs against the recorded baseline. The reversal check emits its verdict record for the close, and the orchestrator's owed close after any gate-rewritten files are committed passes the fresh record the same way:

```bash
python3 .plan/execute-script.py plan-marshall:phase-5-execute:reversal_check check \
  --decisions {decisions_file} --diff {diff_file} --base-ref {task_start_sha} \
  --repo-root {worktree} --verdict-out {verdict_file}
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks finalize-step \
  --plan-id {plan_id} --task-number {n} --step {last} --outcome done \
  --verification-complete --reversal-verdict-file {verdict_file}
```

The `--decisions` document is `{"decisions": [...]}`: each entry carries an `id`, a prose `statement`, and an optional `check` of `{"kind": ..., "path": ..., "value": ...}`. An `id` is unique, free of control characters, commas and surrounding whitespace, so every accepted decision can be named in the trimmed, comma-separated `--confirmed-reading` input. `kind` is `line_preserved` (removing a line containing `value` from `path`), `line_absent` (adding such a line) or `path_preserved` (deleting `path`); `value` applies to the two line kinds. The optional `check` on a `criteria-authorize` snapshot entry has the same shape and is validated at authorize time; `manage-solution-outline` `criteria-decisions` returns the snapshot's recorded entries as decision records (`decisions[]`) the leaf writes into this document. A decision `path` is the repository-relative path as Git writes it; a leading `./` and a trailing `/` are normalized away, and a spelling that normalizes to no key (`.`, a leading `/`, a doubled `/`, or a `.`/`..` segment) is `not_checkable` and never read as untouched. A `path` matching a changed file is that file whatever other paths share their prefix; a `line_preserved` or `line_absent` decision over a directory path is `not_checkable` — a directory has no lines of its own. A `path_preserved` decision over a directory at the base is decided from the WHOLE directory the base tree holds under it: with `--base-ref {task_start_sha}` (and `--repo-root`, default the current directory) the check reads the base file list with `git ls-tree` and reports a reversal only when every file the directory holds at the base is deleted (including a directory replaced by a file of the same name); deleting some of them is touched-not-reversed, and changing nothing under it leaves it untouched. A base that cannot be read — no `--base-ref`, a revision that is not a well-formed object id, or a failed `git ls-tree` — leaves the directory decision `not_checkable`, never a pass.

The script refuses a diff it cannot read — the script's module docstring § *The diff* enumerates every refused shape — and prints `status: error` on stdout, exiting 0 (the exit-code convention's exit-0 error path), so preserve that stdout envelope and never branch on the exit code. The disposition for that `status: error` is stated in [`execute-task/SKILL.md`](../../execute-task/SKILL.md) § "Approved-Decision Binding Contract". Its success output carries `verdict` (`none`, `clean`, `reversal` or `not_checkable` — the word the closing `finalize-step` records), an integrity-digested `verdict_record` when `--verdict-out` is supplied (written to that path for the close; the bare check emits no record), the `worktree_digest` of the evaluated state when `--base-ref` is supplied, and counts every edge it reports: `decisions_count`, `checkable_count`, `untouched_decided_path_count` (the decisions whose decided path the diff does not touch), `touched_not_reversed_count` (the decisions whose decided path the diff changes without reversing), `not_checkable`, `not_checkable_count`, `reversal_count`, the `findings`, and `decision_verdicts` (the per-decision verdict and its stated reason). The check reports and never reverts anything itself.

### Progress Update

After each step completion except the last open one, whose call closes the task after verification (see [`execute-task/SKILL.md`](../../execute-task/SKILL.md) § "Step: Resolve the Execution Tier"):
```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks finalize-step \
  --plan-id {plan_id} \
  --task-number {task_number} \
  --step {step_number} \
  --outcome done \
  [--reversal-verdict-file PATH]
```

The task-closing call carries the recorded reversal verdict fields (`status`, `reversal_count`, `not_checkable`, the confirmed-reading ids and the check's `worktree_digest`) — see the closing-step contract in [`execute-task/SKILL.md`](../../execute-task/SKILL.md) § "Approved-Decision Binding Contract".

### Task Completion Emission ([STEP] + [ARTIFACT])

After all steps of a task are complete and verification has passed, but **before** the orchestrator calls `manage-tasks next` to advance to the following task, two work-log entries exist for the task. They have different owners, and the split is the point:

**Guard-before-report ordering.** The guard observations run BEFORE the completion report, and the report consumes their outcome — but each report is bound ONLY to the guards that actually settle before it:

- **Per-task emission** (below) is preceded by the per-task guards: the per-task verify verdict artifact (the executed canonical's success result), the Step 6.5 scope-creep guard, and the artifact channel's own working-tree observation (the `task_start_sha` diff plus the untracked-file walk that produces the `[ARTIFACT]` lines — an observation of uncommitted state, scoped to this task's baseline). A task whose per-task guards have not cleared reports `pending`, never green.
- **End-of-phase report** (SKILL.md Step 11b/11c emissions and the Step 12 transition) is additionally preceded by the end-of-phase gate: the full clean-tree observation and the whole-bundle `verify` over the settled tree. That gate runs ONCE at the queue tail, after all tasks — it therefore cannot have settled before any per-task emission, and no per-task claim may borrow it. The `[STEP]` completion line records that the checklist settled, while the green claim stays bound to the verdict artifact on a clean tree (phase-5-execute SKILL.md Step 11b green-report binding; `canonical_verify.md` § "Fail-closed green-report binding").

**The approved-decision reversal guard (§ Reversal Check) is enforced by the closing `finalize-step`.** The leaf runs the check after the task's last edit and records its verdict on the closing call; the step stores the verdict and refuses to close without a current one (missing, stale, unobserved, decisions changed, a rejection, a check error, or an unconfirmed `not_checkable` decision), with the refusal codes stated in [`execute-task/SKILL.md`](../../execute-task/SKILL.md) § "Approved-Decision Binding Contract".

1. **Per-task completion `[STEP]`** — exactly one line summarizing the task, emitted by the orchestrator. Substitute `{N}` with the task number, `{title}` with the task title, `{steps_done}` with the count of finalized steps, and `{steps_total}` with the task's total step count:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level INFO --message "[STEP] (plan-marshall:phase-5-execute) Completed task {N}: {title} — {steps_done}/{steps_total} steps"
   ```

2. **One `[ARTIFACT]` per changed path** — emitted by `manage-tasks finalize-step` itself, from the same task-closing branch that emits `[OUTCOME]`. **The orchestrator emits nothing here**: a caller-side emission is lost whenever an execution-context is re-dispatched before it fires, which is the same reason `[OUTCOME]` moved into the script. Together these entries let a plan-level audit reconstruct both the per-task progression and the file-system effects each task produced.

**Baseline SHA**: `task_start_sha` is written by `manage-tasks` on the first transition of a task into `in_progress` — the implicit flip inside `finalize-step`, and the explicit `update --status in_progress`. The capture is idempotent, so a re-entry cannot move the base forward. An opened task that carries none gets the start of the plan's branch instead (§ "Reversal Check" → "Baseline-less rollout"), and a task carrying no baseline emits no artifact line rather than deriving one from a guessed base.

**Diff computation**: the script compares the recorded baseline against the **working tree**, plus the untracked-file walk:

```text
git -C {checkout_root} diff --name-status -M {task_start_sha}
git -C {checkout_root} ls-files --others --exclude-standard
```

⛔ The second operand is deliberately absent — a `{task_start_sha} HEAD` comparison is EMPTY for the whole window this channel covers, because a task's edits are uncommitted until the per-deliverable chain-tail commit. The untracked walk is needed for the same reason at one remove: a file the task created is untracked and appears in neither form until it is staged.

⚠ Commits fire at the per-deliverable chain tail, so two tasks of the same deliverable share one base and the later task's artifact list is a **superset** — it re-reports the files of the task that preceded it. That is a property of a SHA base under per-deliverable commits, and it is stated rather than hidden.

Each `diff --name-status` line has the shape `{status}\t{path}` (or `{status}\t{old_path}\t{new_path}` for renames/copies) and maps to exactly one `[ARTIFACT]` message:

| Status code | Message shape |
|-------------|---------------|
| `A`, `M` | `[ARTIFACT] (plan-marshall:phase-5-execute:{task_number}) Wrote {relative_path}` |
| `D` | `[ARTIFACT] (plan-marshall:phase-5-execute:{task_number}) Deleted {relative_path}` |
| `R*` (rename, any similarity score) | `[ARTIFACT] (plan-marshall:phase-5-execute:{task_number}) Renamed {old_path} -> {new_path}` |
| `C*` (copy) | Treat as `A` for `{new_path}` — emit a single `Wrote` entry |

An untracked path maps to `Wrote` — it is a file the task created. Rename entries produce **exactly one** `Renamed` message — never a delete entry for the old path plus a write entry for the new path. This keeps the audit trail unambiguous about the operation's intent.

Paths are **worktree-relative** (as git emits them). If the diff is empty (no paths changed), the script emits **nothing** — an empty artifact list is a valid outcome (for example, a pre-implemented task or a verification-profile task that legitimately modified no files). The absence of artifact entries in the work log is itself meaningful signal, and the `finalize-step` result echoes `artifact_lines` — the count the script emitted.

The mapping above is implemented by `manage-tasks/scripts/_task_artifacts.py`; `manage-tasks/SKILL.md` § "Script-Level `[OUTCOME]` + `[ARTIFACT]` Emission" carries the script-side contract.

**Caller-format exception**: The `(plan-marshall:phase-5-execute:{task_number})` caller prefix deliberately uses a three-segment form (`bundle:skill:task_number`) rather than the usual two-segment `(bundle:skill)` convention documented in [manage-logging log-format.md](../../manage-logging/standards/log-format.md). The trailing `:{task_number}` segment is an approved extension specific to artifact emission so a log reader can attribute each file change to the exact task that produced it without cross-referencing timestamps against task transitions. The third segment in this exception is always a **numeric task id** — this is distinct from other skills that already carry a third segment of a different kind (e.g., `(plan-marshall:phase-6-finalize:record-metrics)` where the third segment names a sub-topic within the skill). No other skill may emit the three-segment `bundle:skill:{numeric}` form; the numeric-tail shape is reserved for `plan-marshall:phase-5-execute` artifact entries.

## Manifest-Driven Step Selection

The set of Phase 5 verification steps that fire — and whether the entire execute loop runs at all — is **not** chosen at runtime by per-task heuristics or per-standard skip rules. Instead, `phase-4-plan` Step 8b composes a per-plan **execution manifest** (`manage-execution-manifest compose`) that names exactly which built-in verification steps belong to this plan, plus a single `early_terminate` flag for analysis-only plans with no affected files.

`phase-5-execute` is a **dumb manifest executor**:

1. **At phase entry (Step 2)**, read the manifest via `manage-execution-manifest read`.
2. **If `phase_5.early_terminate == true`** — log the decision and transition directly to `phase-6-finalize`, skipping every task and the entire verification loop. This handles analysis-only plans surgically without ever entering the execute loop.
3. **Otherwise** — execute tasks sequentially as documented in `Task Execution` above. The verification step list (`quality-gate`, `module-tests`, `coverage`, etc.) consumed by Step 11b "Final Quality Sweep" comes from `phase_5.verification_steps`.
4. **If `phase_5.verification_steps` is empty** (e.g., docs-only plans where the manifest composer dropped all verification steps) — Step 11b fires no quality sweep at all. The phase still completes normally; absence of a sweep is a valid manifest-driven outcome.
5. **If `phase_5.verification_steps` is non-empty** — Step 11b appends exactly **one** canonical `quality-gate` invocation as the end-of-phase sweep, regardless of whether `quality-gate` already appears in the list. This is the single source of "did the phase end clean?" signal.

**Per-doc skip logic is forbidden in this skill's standards.** The single parameterized built-in step doc (`canonical_verify.md`) carries no embedded skip rules — every "should this step run" decision is encoded in `manage-execution-manifest`'s six-row decision matrix (plus the `_apply_canonical_verify_inactive` footprint pre-filter) and flows into the manifest's `verification_steps` list. If a step appears in the manifest, it runs; if it does not, it does not.

The `manage-execution-manifest` skill's [decision-rules.md](../../manage-execution-manifest/standards/decision-rules.md) is the authoritative table for which step combinations fire under which inputs.

## Phase Transition

When all tasks in phase complete:

1. **Transition the phase**:
   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-status:manage-status transition --plan-id {plan_id} --completed {phase}
   ```

   **Step-level exception to the exit-code convention above**: a refused transition can exit `1` with its refusal payload on stdout, so the stop-and-return-stderr rule does NOT apply to this call — read the stdout TOON on ANY exit code and branch on its `status`. On any non-`success` result the phase did NOT advance: apply the [refused-transition halt rule](../../ref-workflow-architecture/standards/phase-lifecycle.md#refused-transition-halt-rule) — emit the `[ERROR]` work-log line carrying the refusal payload verbatim and return it as this leaf's structured error payload. Items 2 and 3 below do not apply.

2. **Auto-transition** to next phase on a `status: success` transition only:
   - execute → finalize
   - finalize → complete

3. **No user prompt** for a successful transition — a refused one stops

## Auto-Continue Rules

**Continue without prompting**:
- Task completion
- Phase transition that returned `status: success`
- Routine operations

**Stop and prompt when**:
- Error blocks progress
- A phase transition was refused (any non-`success` result)
- Multiple valid approaches exist
- User explicitly requested confirmation

## Deterministic Exit Clause (Envelope-Group Read)

The execute-loop's continue-vs-yield decision is **pre-computed at plan time** by phase-4-plan's bin-packer (`manage-tasks pack-envelopes`) — no per-task heuristics, no intuition-based yield, and crucially NO runtime cost decision. **Harness reality (the WHY):** a running subagent cannot measure its own context-window usage mid-turn, so a runtime `remaining_budget` comparand has no source; only the orchestrator sees post-return `<usage>`. The bin-packer therefore groups tasks (in `depends_on` order, accumulating each task's `predicted_cost_tokens` under `per_envelope_budget_tokens`) and stamps each task with an `envelope_id`. The executor only READS that grouping. The clause is:

> **If the next pending task's `envelope_id` equals the assigned group: continue to it. Else (different envelope, or queue empty): yield.**

This is a pure equality check over the `envelope_id` surfaced on the `manage-tasks next` result dict — NO cost summing, NO threshold read, NO `remaining_budget`, NO self-measurement. The orchestrator dispatches exactly `envelope_count` (from the manifest) phase-5-execute envelopes, one per group, passing each its assigned `envelope_id`. The clause runs once after each task completes — between the closing `manage-tasks finalize-step` call (which fires the canonical `[OUTCOME]`) and the next `manage-tasks next` call. There is no intermediate decision point and no runtime budget read.

**Envelope-group model** (replaces the prior per-task budget accounting): the budget was applied ONCE at plan time by the bin-packer; the executor runs only the tasks whose `envelope_id` matches its assigned group. `per_envelope_budget_tokens` is a PLAN-TIME input to the packer (deliverable 3/4), not a runtime comparand. There is no `manage-config get` of any budget key inside the loop.

### Terminal outcomes (cross-reference)

The envelope-group read governs continue-vs-yield only; every exit from the loop is still one of the three terminal outcomes documented in `SKILL.md` § "Forbidden: agent-initiated checkpoints" and `phase-5-execute` § "Loop-to-completion contract", plus the `budget_yield` group-exhausted yield:

1. All pending tasks complete and the phase transitions to `6-finalize`.
2. A fatal error captured via the **Error Handling** section (including the pending-task drift error).
3. A triage-driven `blocked` outcome that the skill itself acknowledges via `manage-tasks` status updates.
4. **`budget_yield` (group-exhausted)** — the next pending task's `envelope_id` differs from the assigned group after completing ≥1 task. The executor logs a `budget_yield` decision (naming the assigned and next `envelope_id`) and returns a wrapped terminal TOON carrying `budget_yield: true` with `tasks_remaining > 0` — never the bare `task_complete` echo. The orchestrator classifies this as `termination_cause: budget_yield` and re-dispatches the next envelope group.
5. **`verification_handback` (prescribed orchestrator-tier build hand-back)** — the leaf hands back a step outside its runnable slice, or the daemon handed a `running` status back. The return carries `verification_handback: true` beside a non-empty `pending_verify_steps[]` whose ids the manifest composed; the orchestrator runs those steps through `await-long-running`, and classifies the return as `termination_cause: verification_handback` when no non-owed task stalled in the same dispatch (see `plan-marshall/workflow/execution.md` § "B7" for that condition).

When the clause says "yield", the agent exits via one of the two sanctioned yield paths above — a wrapped, logged terminal return — NOT a partial-completion checkpoint (that path is explicitly forbidden). The orchestrator re-dispatches the next `envelope_id` group; the in-flight task's state is already persisted by `manage-tasks finalize-step` so resumption is lossless.

**Audit diagnostic ledger**: when investigating throughput or calibration questions, compare each envelope's per-dispatch ACTUAL tokens (the orchestrator's post-return `<usage>`) against the SUM of `predicted_cost_tokens` for the tasks in that envelope — a systematic over/under-prediction is the signal that the `cost_size_token_table` magnitudes need recalibration. The orchestrator owns that feedback loop because only it sees the post-return token counts.

## Pre-Implemented Work

Before executing, check if deliverables already exist:
1. Verify files/components exist
2. Check acceptance criteria met
3. If pre-implemented: Still mark progress, then skip to next task
