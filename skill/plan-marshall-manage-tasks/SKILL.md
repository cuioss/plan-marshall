---
name: plan-marshall-manage-tasks
description: Manage implementation tasks with sequential sub-steps within a plan
mode: script-executor
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: plan-marshall
  skill: manage-tasks
---

# Manage Tasks Skill

Manage implementation tasks with sequential sub-steps within a plan. Each task references deliverables from the solution document and contains ordered steps for execution.

## Enforcement

> **Base contract**: See [manage-contract.md](../ref-workflow-architecture/standards/manage-contract.md) for shared enforcement rules, TOON output format, and error response patterns.

**Skill-specific constraints:**
- Do not bypass dependency checking unless explicitly using `--ignore-deps`
- Task numbering is sequential and immutable (TASK-001, TASK-002, etc.)
- Adding a task uses the three-step path-allocate pattern: `prepare-add` → write TOON file → `commit-add`. No multi-line content is marshalled through the shell boundary.
- Step finalization requires explicit `--outcome` (done, skipped, or failed)

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Storage Location

Tasks are stored in the plan directory:

```text
{plan_dir}/tasks/
  TASK-001.json
  TASK-002.json
  TASK-003.json
```

**Filename format**: `TASK-{NNN}.json` (task type is stored in the JSON `type` field)

---

## File Format (Summary)

Tasks are stored as `TASK-{NNN}.json`. Key fields for quick reference:

| Field | Type | Description |
|-------|------|-------------|
| `title` | string | Task title |
| `status` | enum | `pending`, `in_progress`, `done`, `blocked`, `infeasible` |
| `domain` | string | Task domain (e.g., java, javascript) |
| `profile` | string | Workflow profile (`implementation`, `module_testing`, `integration_testing`, `quality`, `verification`) |
| `skills` | list | Pre-resolved domain skills (`{bundle}:{skill}` format) |
| `origin` | string | Task origin: `plan`, `fix`, `sonar`, `pr`, `lint`, `security`, `documentation` |
| `deliverable` | int | Referenced deliverable number (1:1 constraint) |
| `steps` | array | Ordered file-path targets with status |

See [standards/task-contract.md](standards/task-contract.md) for the complete field specification, status model, dependency format, skills inheritance, and optimization workflow.

---

## Operations

Script: `plan-marshall:manage-tasks:manage-tasks`

| Command | Parameters | Description |
|---------|------------|-------------|
| `prepare-add` | `--plan-id [--slot]` | Allocate a scratch path under `<plan>/work/pending-tasks/` (Step 1 of add flow) |
| `commit-add` | `--plan-id [--slot]` | Read the prepared TOON file, validate, create TASK-NNN.json, delete scratch (Step 3 of add flow) |
| `batch-add` | `--plan-id (--tasks-file PATH \| --tasks-json JSON \| stdin)` | Atomically create N tasks from a JSON array. Preferred form is `--tasks-file PATH` pointing at a staged plan-relative file (e.g. `work/tasks-batch.json`); `--tasks-json` and stdin remain available for trivial payloads. The two flags are mutually exclusive. All-or-nothing semantics: if any entry fails validation, no `TASK-NNN.json` is written. |
| `update` | `--plan-id --task-number [--title] [--description] [--depends-on] [--status] [--count-verification-round] [--domain] [--profile] [--skills] [--deliverable] [--task-start-sha] [--cost-size] [--predicted-cost-tokens] [--envelope-id]` | Update task metadata. `--status done` is refused with `task_close_requires_finalize_step` and nothing is written, the call's other fields included: only the closing `finalize-step` closes a task, because it carries the verification-owed hold and the reversal-verdict gate — see "Finalize-step verification-owed flag contract" below. `--status pending` reopens every failed step, and the last step of a task with no open one, and returns them as `reopened_steps` (the last of them also as `reopened_step`) — see [`standards/task-contract.md`](standards/task-contract.md) § "Task State Machine". `--count-verification-round` makes that reset count a verification round, and sets the task `blocked` instead when its rounds are spent — see [`standards/task-contract.md`](standards/task-contract.md) § "Verification Rounds". `--status pending`, `in_progress` or `blocked` on a task that has run before and carries no baseline records the start of the plan's branch as well, and is refused with `task_start_state_unreadable` when that cannot be read. `--task-start-sha <start-commit-sha>` is the recovery of an already-opened task that carries no baseline: it records the start of the plan's branch, `git merge-base HEAD origin/{base_branch}`, and stores the full commit id. It never overwrites a well-formed baseline whose commit exists — one that names no commit of the repository counts as missing, for this call and for the status changes above — and it refuses a commit that does not exist, is not an ancestor of `HEAD` or is later than the branch start, and a repository state it cannot read — each with its own code (§ "Error Responses"), the call's other fields included. The procedure is [`phase-5-execute/standards/workflow.md`](../phase-5-execute/standards/workflow.md) § "Reversal Check" → "Baseline-less rollout". The three cost-field flags are the refresh path for the T-shirt cost mechanism — they persist `cost_size` (`XS`/`S`/`M`/`L`/`XL`/`XXL`), `predicted_cost_tokens` (non-negative int), and `envelope_id` (1-based positive int) onto the task record, mirroring the read shape surfaced by `next` and `get`. The `derive-cost-size` / `pack-envelopes` compute verbs stay pure; this verb is where their output lands on disk. `commit-add` stamps the same three fields at creation. An `--envelope-id` above the manifest's `phase_5.envelope_count` raises that number to the id — the one-line rewrite `commit-add` uses for a trailing envelope, with no other change to the manifest — and the result carries `envelope_assignment` (`envelope_id`, `manifest_updated`, `manifest_reason`, and on a raise `previous_envelope_count` and `envelope_count`); the task keeps its id when the number could not be raised. |
| `remove` | `--plan-id --task-number` | Remove a task |
| `list` | `--plan-id [--status] [--deliverable] [--ready] [--domain] [--profile]` | List all tasks; `--domain` / `--profile` filter the result set |
| `read` | `--plan-id --task-number` | Read single task details |
| `exists` | `--plan-id --task-number` | Boolean presence probe — returns `status: success exists: true\|false`, never errors on absence (use instead of `read` for existence checks) |
| `next` | `--plan-id [--include-context] [--ignore-deps]` | Get next pending task/step |
| `next-tasks` | `--plan-id` | Get all tasks ready for parallel execution |
| `finalize-step` | `--plan-id --task-number --step --outcome [--reason] [--outcome-task-title] [--outcome-step-count] [--outcome-caller] [--verification-owed] [--verification-complete] [--reversal-verdict-file PATH]` | Complete step with outcome (done/skipped/failed). The closing call reads the reversal check's integrity-digested verdict record (`--reversal-verdict-file`), records its fields (`status`, `reversal_count`, `not_checkable`, `verdict_digest`) on the task record, and refuses to close without a record produced by the check after the task's last edit (`reversal_verdict_missing`, `reversal_verdict_stale`, `reversal_verdict_unobserved`, `reversal_verdict_untrusted`, `reversal_decision_omitted`, `reversal_decision_mismatch`, `reversal_decisions_changed`, `reversal_verdict_reversal`, `reversal_verdict_error`, `reversal_not_checkable_unconfirmed`). When the call closes a task as `done`, the script emits one canonical `[OUTCOME] ({caller}) Completed TASK-NNN: {title} ({M} steps)` work-log line plus one `[ARTIFACT]` line per changed path — see "Script-Level [OUTCOME] + [ARTIFACT] Emission" below for both contracts, the overrides, and the `task_start_sha` baseline the artifact diff is taken against. A task whose verification is owed to the orchestrator tier stays open instead — see "Finalize-step profile branch" below. |
| `add-step` | `--plan-id --task-number --target --intent [--after]` | Add step to task |
| `update-step` | `--plan-id --task-number --step-number --intent --reason [--finding-id]` | Update step intent and reason (e.g., to record a triage finding reference) |
| `remove-step` | `--plan-id --task-number --step` | Remove step from task |
| `rename-path` | `--plan-id --old-path --new-path [--include-completed]` | Record path rename and rewrite step targets. By default only unfinished work is rewritten — a `done` task is skipped whole, and elsewhere only `pending` steps are touched — so a finished task's record stays a faithful account of the paths it edited. `--include-completed` lifts both guards, for the case that default cannot serve: an upstream rename landing mid-plan, where the path a completed step names no longer exists, so leaving it alone strands the task on a dead path that `declared_set_closure` then flags with no sanctioned way to correct it. Returns `rewritten_completed_count` and, per entry, BOTH the `step_status` and the `task_status` the record carried BEFORE the rewrite, so an edit to finished work is visible in the result rather than merely inferable from the flag. Both statuses are reported, and the count treats an entry as finished work when EITHER is finished, because either guard alone can be the one lifted — a done task whose step rows still read `pending` is finished work just as much as a done step is |
| `qgate-mechanical-checks` | `--plan-id [--no-emit]` | Run the deterministic Q-Gate checks for phase-4-plan Step 8: coverage, skill-resolution, acyclic, files-exist, keyword-drift, structural-token-drift, plus the two CLOSURE checks — declared-set-closure and declared-scope-reconciliation. The first six ask whether each declared thing is well-formed and resolves; the closure pair asks whether the declared SET is complete, which none of the others can see. Pure regex + graph + filesystem; no LLM dispatch. Each failure becomes a Q-Gate finding under `--source qgate` so phase-4-plan's existing aggregate consumes it. Returns `total_failed`, per-check counts, a `population` block reporting what each population-publishing check actually scanned (with `population_complete`), and an `ambiguous` flag the caller uses to decide whether the LLM q-gate-validation dispatch still needs to fire — `ambiguous` flips on an unparseable outline OR an incomplete population, since a zero over an unscanned set is not a verdict. The block covers **three** checks, not only the two closure ones: `acyclic` publishes alongside them because it also loses records before it measures — a task number it cannot use is dropped from the graph, and two records claiming one number collapse to a single node — so its `duplicate_task_numbers` / `unusable_task_numbers` / `nodes_indexed` are what keep a "no cycle" from being a verdict over a shortened node set. Also returns `qgate_persist_failed` (bool) and `qgate_persist_failures` (list of `{title, message}`) — a persist the Q-Gate primitive rejected means the check failed but its finding never reached the store, so the caller MUST fail loudly on `qgate_persist_failed: true` rather than trusting `total_failed` alone. Alongside `findings_emitted` (newly appended records only) returns `reobserved_count` — how many persists re-detected an already-resolved finding and kept its recorded resolution (the primitive's `kept` outcome) — and `still_detected_but_fixed_count` — how many of those kept records carry the `fixed` resolution. An unchanged-plan re-run therefore reports `findings_emitted` zero with the re-observed counts stating what it re-saw, instead of a bare zero that reads as "nothing detected"; the kept resolutions are untouched. |
| `loop-exit-guard` | `--plan-id [--consumed-tokens N] [--completed-tasks-delta N] [--pending-verify-steps "ids"] [--verification-handback] [--operator-escalation] [--operator-escalation-questions N] [--provisional-cause CAUSE]` | Script-level enforcement of the phase-5-execute "unfinished > 0 → must continue" invariant. The predicate is the union of `pending` AND `in_progress` tasks. Emits `status: continue` (with `pending_count`, `pending_ids`, `in_progress_count`, `in_progress_ids`, `owed_count`, `owed_ids`, `done_count`) when EITHER bucket is non-empty — the non-success status forces the orchestrator to re-dispatch the execution-context. Emits `status: blocked` (with `blocked_count`, `blocked_ids` beside the other fields) while a task is `blocked`, whatever the two buckets hold: the phase is held and nothing is dispatched. Emits `status: success` (with `pending_count`, `in_progress_count` and `owed_count` zero; `done_count` carries the completed total) only when BOTH unfinished counts are zero. `owed_count`/`owed_ids` name the `in_progress` tasks held open by `verification_owed: true`; they still block the clean exit. `done_count` is the delta's source: the orchestrator subtracts the previous iteration's figure. Supplying any predicate input switches the verb into the deterministic B7 no-progress evaluation and adds `predicate_*`, `verification_handback_valid`, `verification_handback_unknown_steps`, `operator_escalation_valid`, `classification` and `classification_reason`; the evaluation needs BOTH measurements, and one without the other returns `status: error, error: no_progress_not_decidable`. See "Loop-Exit Guard" below for both contracts. |
| `pre-commit-verify-freshness` | `--plan-id` | Script-level enforcement that the current working-tree state has been observed by a successful build before any pre-commit transition — but only where a build was necessary at all. Consults the command-free `build-decision` verdict first, then queries the unified change-ledger for a `kind=build` entry with `status == success` whose `worktree_sha` matches the recomputed working-tree currency hash, and finally cross-checks the matching rows on two dimensions — their notations against the build notations this project's architecture resolves, and the canonical + scope they recorded against the blast radius of the change. Emits `status: exempt` (verdict `not_necessary` — no build was owed, so the gate returns BEFORE the ledger scan with the verdict's own `reason` forwarded verbatim; nothing about the tree was examined), `status: fresh` (one or more matching successful build entries citable on BOTH dimensions and covering the change, alone or between them — `notation_cross_check` and `scope_cross_check` say whether each was audited or merely undetermined, and the record names every row the verdict rests on and every candidate's recorded scope), `status: stale` (no successful build matches the current working-tree sha, or every one that does names a build this project never runs, or the ones that do fall short of the change alone and combined — carrying a `reason` that names WHICH route: `worktree_mutated`, `build_tree_unrecorded`, `build_error`, `build_timeout`, `build_killed`, `build_indeterminate`, `worktree_root_mismatch`, `worktree_rewritten_by_build`, `worktree_root_unreadable`, `worktree_dispatch_hash_unreadable`, `notation_unrelated`, `notation_absent`, `build_scope_narrow`, `build_scope_unreadable_for_whole_tree_change`, or `no_row_both_attributable_and_adequate`, since the routes need different remedies and a `killed` build must never be blind-retried), or `status: undecidable` (no positive proof — `no_registry` when the ledger is absent/empty, `head_unresolvable` when the working-tree sha cannot be computed). Fail-closed contract: exactly `exempt` and `fresh` permit transition, and they permit on different bases — read the member, never the absence of a refusal. See "Pre-Commit Verify Freshness" below for the contract. |

### Loop-Exit Guard (`loop-exit-guard`)

`loop-exit-guard` is the script-level enforcement of the phase-5-execute
dispatch loop's "unfinished > 0 → must continue" invariant. The predicate
is the union of two unfinished terminal-state buckets: `pending` (task
never started) AND `in_progress` (task started but not finalized — e.g.,
the dispatch that began it terminated mid-flight). The orchestrator
(`plan-marshall:plan-marshall:execution.md`) consults this verb on every
loop-exit decision before classifying a dispatch as a clean exit; the
phase-5-execute SKILL.md § Step 12a (Pending-tasks transition guard) is a
thin pointer to this verb — the authoritative unfinished-count is here,
not in skill prose.

**Blocking states (resumability):**

| Status | Blocks clean exit? |
|--------|--------------------|
| `pending` | Yes — task never started |
| `in_progress` | Yes — task started but not finalized (mid-flight) |
| `done` | No — terminal success |
| `failed` | No — terminal failure |
| `blocked` | Yes, under its own answer — the verification rounds have ended and the operator decides |
| `infeasible` | No — terminal explicit-triage outcome (deliverable cannot be built as scoped) |

Both `pending` and `in_progress` are unfinished terminal states by the
broadened predicate. Either non-empty bucket forces `status: continue`,
unless a task is `blocked`: that answer comes first.

**TOON return contract:**

Every branch emits every count/id field so callers can
read each axis without conditional presence checks:

```toon
status: continue | blocked | success
plan_id: {plan_id}
pending_count: N
pending_ids[N]: [task_numbers]
in_progress_count: M
in_progress_ids[M]: [task_numbers]
owed_count: K
owed_ids[K]: [task_numbers]
blocked_count: B
blocked_ids[B]: [task_numbers]
done_count: D
message: "..."
```

- `status: continue` with `pending_count > 0` OR `in_progress_count > 0` —
  at least one unfinished task remains. The orchestrator MUST re-dispatch
  the execution-context and MUST NOT classify the return as
  `clean_exit_queue_empty`. The `message` field names which axis was
  non-empty so the orchestrator's log surfaces the reason.
- `status: blocked` with `blocked_count > 0` — a task named in `blocked_ids`
  is `blocked`, whatever the two buckets hold. It is not `continue`, because
  a dispatch would run nothing for the task, and it is not `success`,
  because the phase does not end beside it. The orchestrator applies
  [`execution.md`](../plan-marshall/workflow/execution.md) § "Ending the
  rounds of a task": the operator runs the task again
  (`update --status pending`) or records that the work goes on without it
  (`update --status infeasible`), and either call ends the answer.
- `status: success` with `pending_count: 0`, `in_progress_count: 0` AND
  `blocked_count: 0` — queue empty by the broadened predicate, clean exit
  permitted unless a pending finding is still owned by a `failed` or
  `infeasible` task (the same section). The boundary-call fence there may
  then record `termination-cause == clean_exit_queue_empty`.
- `owed_count` / `owed_ids` — the subset of the `in_progress` bucket held
  open by `verification_owed: true` (waiting on an orchestrator-tier build).
  They are reported separately, but they are NOT removed from the blocking
  bucket: an owed task still forces `status: continue`, because the build it
  waits on has not reported. The split exists for the no-progress predicate
  below, which must not count a task the workflow itself is holding open.
- `done_count` — the `done` count from the same queue walk. It is the source
  of `completed_tasks_delta`: the orchestrator snapshots it per iteration and
  subtracts the previous snapshot, so the delta and the queue state can never
  disagree about which tasks completed.

**No-progress mode (B7).** Entered for a return provisionally classified
`voluntary_checkpoint`, and for a return that carries a hand-back pair (passed
with `--provisional-cause voluntary_checkpoint`); every other return keeps its
own cause and is not evaluated. Passing any predicate input — `--consumed-tokens`,
`--completed-tasks-delta`, `--pending-verify-steps`, `--verification-handback`,
`--operator-escalation` or `--operator-escalation-questions` —
switches the verb into the deterministic B7 evaluation the orchestrator runs
after a dispatch returns and before `record-dispatch-boundary`. The evaluation
needs BOTH `--consumed-tokens` and `--completed-tasks-delta`; a call that
supplies one without the other returns `status: error` with
`error: no_progress_not_decidable` and no classification, and carries the queue
verdict separately as `queue_status` (`continue` | `blocked` | `success`) — `status: error`
in that result never means the queue is empty. The result
then also carries:

```toon
predicate_in_progress_count: {in_progress_count - owed_count}
predicate_completed_tasks_delta: {D}
predicate_consumed_tokens: {X}
predicate_holds: {true|false}
verification_handback_valid: {true|false}
verification_handback_unknown_steps[N]: [step_ids]
operator_escalation_valid: {true|false}
classification: {error|verification_handback|voluntary_checkpoint|<provisional cause>}
classification_reason: {...}
```

The predicate is `predicate_in_progress_count > 0 AND
predicate_completed_tasks_delta == 0 AND predicate_consumed_tokens > 50000`
— stated once, with its exemptions, in `plan-marshall/workflow/execution.md`
§ "B7 — voluntary_checkpoint no-progress reclassification". The predicate is
consulted for its two qualifying returns — a return provisionally classified
`voluntary_checkpoint` and one that hands a build back: the
owed-task subtraction keeps the handed-back task out of `predicate_in_progress_count`;
a `running` hand-back, whose task stays `in_progress` without the owed hold, is credited
to the return's own marker when no owed task is in flight; a FURTHER non-owed task that
stalled in the same dispatch is still classified `error`;
and a hand-back naming a step id outside the manifest's composed
`phase_5.verification_steps` exempts nothing. The verb reports
`verification_handback_unknown_steps[]` — the named ids the manifest does not
carry — so a rejected hand-back is observable rather than inferred.
`--operator-escalation` beside a positive `--operator-escalation-questions`
is progress-neutral on the scoped terms stated in
`plan-marshall/workflow/execution.md` § "B7 — voluntary_checkpoint
no-progress reclassification"; the verb reports `operator_escalation_valid`
and `classification_reason: pending_operator_escalation` when that exemption
holds.
`classification` is the cause to record.

**Rationale:** before this verb, the loop-exit decision was driven by the
dispatched agent's terminal payload, which the agent could echo verbatim
(e.g. `task_complete`) without the orchestrator distinguishing "one task
done out of three" from "the queue is empty". Moving the decision to a
script-level read of disk state — the same `get_all_tasks` machinery as
`list --status pending` — closes the control-flow gap. The original
predicate considered only `pending`, which left a residual seam: a task
that flipped to `in_progress` and was abandoned mid-dispatch would leave
the queue "empty by the pending bucket" while the task itself was still
unfinished. Broadening the predicate to `pending OR in_progress` closes
that residual seam.

### Finalize-step verification-owed flag contract

`finalize-step` closes a task `done` when its last step is terminal, the
reversal-verdict gate admits the close (a verdict recorded after the task's
last edit — see `execute-task/SKILL.md` § "Approved-Decision Binding
Contract"), and the verification-owed hold does not apply. A task whose
verification is owed to the orchestrator tier MUST NOT read `done` before its
test run starts: the leaf cannot reap that build, so closing it would leave a
verification failure with no task to reopen. The hold triggers only on the
explicit `--verification-owed` flag on the closing call; the profile name alone
never triggers it, and the script never resolves tiers itself:

- When every step is terminal with no failure AND the closing call passes
  `--verification-owed` AND the call does NOT carry
  `--verification-complete`, the task keeps `in_progress` with the
  `verification_owed: true` marker instead of flipping to `done`. No
  `[OUTCOME]` / `[ARTIFACT]` lines fire — they belong to the real close.
  The result reads `task_complete: false`, `task_status: in_progress`,
  `verification_owed: true`. Without `--verification-owed` the same close
  reads `done`, whatever the task profile, once the reversal-verdict gate
  admits it.
- A task that already carries the marker closes as `done` only through
  `--verification-complete`. A call that would close it as `done` without
  that flag is refused with `verification_owed_close_requires_complete`,
  writes nothing and names the call that closes it. Repeating the call with
  `--verification-owed` keeps the hold, and `--outcome failed` still records
  a failed step.
- A failed step closes `failed` as before — the failure path is unchanged,
  and triage owns the task from there.
- The orchestrator closes each owed task after its orchestrator-tier build
  reports green via `finalize-step --step {last} --outcome done
  --verification-complete`, which flips the task to `done`, clears the
  marker, and fires the deferred `[OUTCOME]` / `[ARTIFACT]` emission. On a
  red build the existing `verification-feedback` triage owns the task — it
  stays `in_progress` and owed until the triage resets it for a fix or closes
  it — unless the planned-failure exception holds, in which case the
  orchestrator makes the same close (see `plan-marshall/workflow/execution.md`
  § "Closing an owed task on a planned failure").
- Reopening an owed task for new work is `add-step` (a new actionable step
  makes `next` select it again). Repeating its verification after a fix is
  `update --status pending`, which reopens its last step and every failed
  one (see [`standards/task-contract.md`](standards/task-contract.md) § "Task
  State Machine"); a reset that starts a verification round (§ "Verification Rounds"
  there) adds `--count-verification-round`. A bare `update --status in_progress` on an all-terminal owed task
  changes nothing actionable.
- **A task stamped `verification.owed_rung: deferred` closes WITHOUT
  `--verification-owed`.** Compose stamps that field whenever a deliverable's
  measured test build exceeds the per-task limit, because that
  deliverable's rung is deferred to its chain tail (see
  `manage-execution-manifest/SKILL.md` § "Deliverable chain-tail rung
  deferral"). The leaf honours the stamp — it runs its narrow units inline and
  closes per-task — and the hold fires only on the chain-tail task, which
  carries `verification.owed_rung: chain_tail`. The rule is enforced here as
  well as stated: `finalize-step` IGNORES `--verification-owed` on a `deferred`
  task, closes it `done`, and reports `owed_rung_deferred_dropped: true`, so a
  leaf that passes the flag anyway cannot stall the task on a build it never
  requested.

`next` skips verification-owed tasks that have no pending or in_progress
step — they are waiting on a build, not on the leaf — while an owed task
that gained a step via `add-step` is selectable again. An UNMARKED
all-terminal `in_progress` task is still selected (and reads as queue
drift), so the misclassification signal is preserved. The owed state counts
toward the `in_progress` bucket of `loop-exit-guard`, so the queue cannot
read clean while verification is outstanding.

### Pre-Commit Verify Freshness (`pre-commit-verify-freshness`)

`pre-commit-verify-freshness` is the script-level enforcement of the
necessary-vs-sufficient gap between `loop-exit-guard` (queue-empty proof) and
the pre-push state (worktree-actually-verified proof). `loop-exit-guard`
answers a structurally narrower question ("is the task queue empty?") than
what the pre-commit gate needs ("has the codebase actually been verified
against its current on-disk state?"). This verb closes the gap by querying the
unified change-ledger for a `kind=build` entry with `status == success` whose
`worktree_sha` matches the recomputed working-tree currency hash. The two
guards are complementary, not redundant: queue-emptiness and verify-freshness
must BOTH be true before any pre-commit transition.

The gap this closes: the orchestrator can dispatch `push` against a tree
that no successful build has observed if the loop-exit guard is the only gate
checked.

**Question answered:** *given that a build was necessary at all*, does a
successful `kind=build` ledger entry exist that was stamped against the CURRENT
working-tree state?

The necessity half is never re-derived here. The gate consults the single
build/no-build authority through the **command-free** verdict — it asks the
plan-wide "does anything in this footprint need a build?" question with no
canonical command, and MUST NOT pick a representative one. A `not_necessary`
verdict short-circuits to `exempt` carrying the verdict's own `reason` verbatim,
because no `kind=build` entry could ever legally be stamped for a footprint that
needs no build, so demanding one is an impossible demand rather than a gate. A
`build` verdict falls through to the ledger scan unchanged. The verdict's
predicate is owned by
[`doc/adr/004`](../../../../../../doc/adr/004-The_file-to-build_contract_is_owned_by_build-system_extensions_not_languagecontent_domains.adoc)
§ "Amendment: `build-decision` is the sole build/no-build authority" — it is not
restated here.

The `worktree_sha` is the working-tree currency hash (staged + unstaged +
untracked-not-ignored), NOT the committed `HEAD`. This is deliberate: at
gate time the plan's edits are still uncommitted, so a `HEAD`-based primitive
would match trivially regardless of any uncommitted change between build and
gate (a false-positive `fresh`). Folding the uncommitted state into the sha
means an edit after a clean-tree build changes the sha, and the gate correctly
reports `stale`.

**The hash is computed against the tree the wrapped build ran in, and the row
says which tree that was.** The executor's dispatch boundary resolves that root —
from the `--project-dir` the wrapper builds in, or else through the same shared
plan-context resolver this gate resolves (`resolve_plan_context`, on the plan the
wrapper's own `--plan-id` reads) — and hashes it, so the writer and the reader
describe ONE tree. `--audit-plan-id` is attribution only:
it names the plan a row is FILED under and never the tree. A plan-less dispatch
records the tree it was dispatched from, or the `--project-dir` it names. The row
carries `worktree_root` (the root it hashed) and `worktree_sha_at_dispatch` (the
same root's hash captured BEFORE the build ran), and this gate matches on all
three facts: the currency hash, the recorded root and the dispatch/completion
hash pair. A row hashed against another root is a green for another tree
(`worktree_root_mismatch`); a row whose two hashes differ describes a build that
rewrote the tree while it ran, or that a concurrent edit slipped inside, so its
green is about the rewritten tree rather than the one it started from
(`worktree_rewritten_by_build` — commit the rewrite and re-run).

**Absent and null say different things, and the gate reads the pair by
PRESENCE.** A row that carries no such KEY recorded nothing about the tree — the
legacy shape, matched on its completion hash with no mismatch claim — while a row
whose key is PRESENT with `null` (or with anything but a non-empty string)
records a capture that FAILED, which never matches: a fact nobody could
establish cannot be shown to describe this tree. The two dimensions are judged
SEPARATELY, so a row carrying only one key is matched on the completion hash for
the dimension it does not record.

The ledger query's **primary predicate** filters on `kind`, `status`, and
`worktree_sha` only — never `exit_code` or `plan_id` — so it stays
tier-agnostic: an orchestrator-driven global-tier build recorded under the
`NO_PLAN` sentinel satisfies the gate exactly as a plan-scoped build does.
Requiring `status == success` rather than
`exit_code == 0` is load-bearing: the build wrapper exits 0 on timeout (the
outcome lives in its stdout TOON, not the exit code), so an exit-code
predicate would launder a build that never finished into a false `fresh`. A
row lacking `status` never matches — the gate fails closed to `stale` — and
neither does a row carrying the boundary-derived `unknown` (an exit-0 dispatch
whose stdout payload the boundary could not read), so an unreadable build report
fails closed exactly as a missing one does. The
`kind=build` entry is stamped by the executor dispatch boundary after every
build-class invocation that runs to completion. See
[`../manage-change-ledger/SKILL.md`](../manage-change-ledger/SKILL.md) for the
ledger API (entry schema, `query` verb, and the `kind=build` writer) — the
ledger query semantics are not inline-copied here.

#### The notation cross-check

A row matching the primary predicate proves a row EXISTS; it does not prove the
row is evidence of a build **this project performs**. The gate has been
satisfied by a row naming a package-manager build the project has no module
for — the verdict was right, the evidence did not support it, and nothing in
the output said so. A gate that is right for the wrong reason produces no
failure to learn from, so it can stay wrong indefinitely.

Every row that clears the primary predicate is therefore cross-checked against
the build notations this project's architecture actually resolves to
(`manage-architecture`'s `resolve_project_build_notations`, which classifies
every module's resolved command map). The comparison target is the
**architecture**, deliberately not the ledger: comparing ledger rows against
other ledger rows would let a polluted ledger corroborate itself. The check
stays build-TOOL-agnostic — a Maven/Gradle/npm build satisfies the gate whenever
the architecture resolves that notation for this project — and it stays
plan-agnostic, because the notation set is the union over every module rather
than a per-plan subset.

The verdict is three-valued and is **never** collapsed to two:

| `notation_cross_check` | Meaning | Gate effect |
|---|---|---|
| `corroborated` | The row's notation is one the architecture resolves | `fresh` |
| `refuted` | The architecture resolved a non-empty set and **no** candidate row's notation is in it — including the case where no candidate carries a `notation` at all | `stale` (`notation_unrelated` / `notation_absent`) |
| `unverified` | The notation set could not be established | `fresh`, with the inability stated in the record |

The split fail-direction is deliberate. A **refutation is positive knowledge**
("the architecture resolves pyproject and nothing else; this row says npm"), so
it fails closed — that is the defect class the gate exists to close, and
admitting it with a warning would leave the false-green in place while merely
annotating it. An **inability to resolve is the absence of knowledge**, so it
passes with `notation_cross_check: unverified` and a
`notation_cross_check_reason` in the record: failing closed there would block
every legitimate pre-commit transition in a tree whose architecture has not been
discovered — a project mid-onboarding, a fresh clone, a fixture tree — none of
which is evidence of anything wrong, and the primary predicate has already been
satisfied at that point. `unverified` is a stated sentinel, never a quiet
`corroborated`, so "passed uncross-checked" stays legible to a reader (ADR-015).

The three inabilities behind `unverified` are named apart for the same reason,
even though all three pass the gate identically — the distinction is for the
reader asking why nothing ever corroborates, and it has different owners:

| `notation_cross_check_reason` | What it means | Who owns it |
|---|---|---|
| `architecture_resolver_unimportable` | The resolver module could not be imported at all | **This check is broken.** A deployment or `PYTHONPATH` fault; it will report `unverified` on every row forever, so it is not a quiet pass but a silent outage. |
| `architecture_resolution_failed` | The resolver was reached and raised while running | The architecture query — a crawl that failed against this tree. |
| `architecture_resolved_no_build_notations` | The resolver ran and found no build notation anywhere | Nobody: the ordinary un-crawled or greenfield project. This is the legitimately quiet case. |

⛔ An empty resolved set is an **inability**, never a refutation. Reading it as
"this project builds with nothing" would refuse every real build row the ledger
holds — a false-red manufactured from an absence of data.

Every candidate row is examined, not just the first match. A project that
legitimately builds with several notations can carry an unrelated row ahead of a
related one in ledger file order, and a first-match return would refuse evidence
two lines further down.

**A doc-only carve-out is refused**, and the refusal is recorded in the shipped
source (`_freshness_crosscheck` module docstring) rather than only in a run
report, because an unexplained absence invites its re-introduction. Markdown
under the bundle tree **is a build input in this repository** — tests read and
assert on the bodies of bundle documents — so a doc-only freshness exemption
would hand back `fresh` for a tree whose tests were never run against it, which
is this very defect class re-entering through the exemption. Build necessity is
in any case owned by the `build-decision` authority the gate consults first, not
by a suffix list here.

#### The scope cross-check

Attribution answers *"was this row written by a build of this project?"*. It
cannot answer *"did that build cover this change?"*, and the two are not the same
question: **every `pyproject_build` invocation carries the identical notation**,
so a zero-test `compile` and a whole-tree `verify` are indistinguishable on the
attribution dimension alone.

That gap produced its own false-green. At worktree sha `858061bc` the ledger held
three `kind=build` rows for the SAME tree — a whole-tree `module-tests` that
TIMED OUT, a module-scoped `module-tests` that FAILED, and a single-directory
573-test run that SUCCEEDED. The gate returned `fresh` on the third and reported
its evidence `corroborated`.

The scope needed to catch that was already in the substrate: every row records
`args` (the executor argv, with `--env` values masked as `NAME=***`) and `outcome`
(the wrapper's own stdout TOON). This is
a gap in the PREDICATE, not in the data. Each candidate row is therefore also
compared on **blast radius**:

| Side | Source | What it yields |
|---|---|---|
| The row | `args`, at `--command-args` | The canonical it ran and its blast radius. Which positionals are scope depends on the row's own `notation`: a pyproject row takes the non-flag tokens that follow the canonical (its positionals are modules), an npm/Maven/Gradle row takes only a KNOWN scope-bearing flag's value (maven `-pl` / `--projects`, npm `--workspace`) because its positionals are goals, tasks or scripts. A known non-narrowing companion (`-am` / `--also-make`) is ignored. No scope tokens AND no unread flag means whole-tree. The Gradle submodule shape is the one positional exception: a `:module:`-prefixed task list — one task or several — reads as the narrow scoped row it was, its scope being the subproject path derived from the task tokens; a payload whose derivation is empty (`: :`) is unreadable, never whole-tree. npm keeps the drop, so a `:`-prefixed script name still yields its `--workspace` scope. Two positionals under any other notation, and any OTHER flag (a declared gate's Maven profile excepted, see below), make the row unreadable, never whole-tree |
| The row | `outcome.tests_run` + `outcome.tests_population` | Whether it MEASURED that it executed zero tests and, for a Maven profile row, whether it measured its tests at all |
| The change | the live plan footprint via `_test_scope_divergence.resolve_test_scope`, with the registered targets and the bundle modules from the shared helpers `_test_scope_targets.resolve_registered_targets` and `resolve_bundle_modules` | The module set a scoped run must cover, and whether only a whole-tree run will do |

The registered targets have one derivation, the shared helper named above; the
gate carries no enumeration of its own. **Only a bundle module can be covered by
a module-scoped row.** A footprint that names a test tree that is no bundle, or
reaches a module through the declared source-to-test mapping
(`SOURCE_TO_TEST_TARGET`), is reported by the resolver as whole-tree, so a row
scoped to that tree is refused exactly as a narrower one is and only a
whole-tree test row covers the change. **Narrow units are never an input to the
coverage dimension.** The gate calls the resolver without its test-directory
set and reads `scoped_modules` and `divergence_possible` only, never
`narrow_units`. A row scoped to a narrow unit — one test directory or one test
file of a module — does not contain the change's module set, so it is adequate
for no required analysis.

`args` is the scope source rather than `command` because it is *our* argv shape,
uniform across build tools: the canonical and its scope always follow
`--command-args`. `command` is the wrapper's own resolved line, so its shape is
build-tool-specific — `mvn -pl mod verify` carries the module in a flag that
*precedes* the goal, and a generic reader scanning for the first canonical token
would see `verify` with nothing after it and conclude *whole-tree*. That is the
false-green direction, so `command` is **not** used as a fallback: a row whose
`args` carries no `--command-args` is reported undetermined rather than guessed
at.

A flag inside `args` is resolved the same conservative way, because the ledger
joins its argv WITHOUT quoting and the boundary between the command's own
arguments and the executor's is therefore gone. A known scope-bearing flag
contributes its value to the scope. Every other flag makes the row **unreadable**
— the `-k foo` of a test filter and the `--timeout 900` of the executor are
indistinguishable there, and either read as "no scope" would assert whole-tree
over a run that may have been narrowed. There are two exceptions. The first is a
flag known NOT to narrow the run — maven's `-am` / `--also-make`, which only adds
the selected modules' dependencies and is always emitted beside `-pl`: ignoring it
cannot widen a claim, so the row stays readable and its `-pl` scope is still judged.
A neutral flag with NO scope of any kind (`package -am`) is unreadable instead,
because nothing selected the modules. The second is a Maven profile activation
(`verify -Ppre-commit`) in a row whose `args` declare `--canonical quality-gate`,
the form a Maven project's gate resolves to: the row reads as its own canonical
(`verify`), and without that declaration it stays unreadable. `parse_row_scope`
in `scripts/_freshness_crosscheck.py` states the exact terms.

An unreadable row contributes no coverage and is never labelled whole-tree; the
inability is recorded, and no requirement is credited to it. It also does not
certify a **whole-tree** change: there the gate refuses
(`build_scope_unreadable_for_whole_tree_change`) rather than pass on a row nobody
could place, while the same row still passes a change whose blast radius it could
plausibly cover.

**What the change requires is DERIVED, not fixed.** A non-empty footprint
requires the `test` analysis unconditionally (markdown under the bundle tree is a
build input — the same reasoning that refuses the doc-only carve-out above), and
additionally requires `compile` + `lint` only when the footprint contains a `.py`
path. Whether a scoped row suffices is `resolve_test_scope`'s
`divergence_possible` verbatim — the single existing authority on whether a
scoped run could pass while a whole-tree run fails. So the gate demands a
whole-tree `verify` only of a change whose blast radius is whole-tree, and
demands no type-check at all of a change that altered no source.

| `scope_cross_check` | Meaning | Gate effect |
|---|---|---|
| `covered` | Every required analysis was performed by a candidate row at a scope adequate for the change — by one row alone, or by several rows between them (§ "Joint selection" states the rule) | `fresh` |
| `narrow` | The readable rows fall short of the change, alone and combined: at least one required analysis was shown by no row at an adequate scope | `stale` (`build_scope_narrow`) |
| `undetermined` | The comparison could not be performed on one side or the other | `fresh`, with the inability stated in the record — EXCEPT a whole-tree change whose candidate rows carry unreadable scope, which is `stale` (`build_scope_unreadable_for_whole_tree_change`) |

The split fail-direction is the same one the attribution dimension takes, for the
same reason: only a positive refutation fails closed, with two exceptions — the
whole-tree one named in the table above, and a Maven profile row whose test count
is unmeasured, which gets no test credit. `row_scopes` publishes what
each candidate actually recorded (`'{canonical} {scope}: {covered|refusal}'`), so
a refusal names *which* row falls short alone and *how*. Each line judges its row
by itself, so a row that contributes to a covering set still carries its own
refusal token there — the token says the row does not cover the change alone,
which stays true. `missing_analyses` names what the rows lack *together*: the
required analyses no citable row performed at an adequate scope.

The `undetermined` reasons are named apart, again because they have different
owners:

| `scope_cross_check_reason` | What it means | Who owns it |
|---|---|---|
| `analysis_vocabulary_unimportable` | The canonical→analyses map (`_build_examined`) could not be imported | **This check is broken** — a deployment or `PYTHONPATH` fault, not a quiet pass. |
| `required_coverage_unknown` | The live footprint or the registered-target set could not be resolved | The plan state — a worktree not yet materialised, or an unreadable marketplace root. |
| `build_scope_unreadable` | No candidate row can be read for scope: none carries a usable `--command-args`, or every canonical it names is outside the vocabulary, or a row carries a flag that is neither a known scope-bearing one (`-pl`/`--projects`, `--workspace`) nor one of the two exceptions stated above | The producer when no row carries `--command-args` (something wrote rows the dispatch boundary would not have written); otherwise the argv's lost quoting, which is why an unknown flag is unreadable rather than guessed at. An unknown CANONICAL shares this token because both are inabilities, but only an unreadable row reaches the whole-tree refusal: a row whose scope is readable and adequate stays an inability that passes. |

`build_scope_unreadable_for_whole_tree_change` is NOT in this vocabulary: it is a
JOINT reason, one the selection takes when these unreadable rows meet a change that
needs whole-tree coverage, and the scope verdict itself stays `undetermined`. It is
listed with the other `stale` reasons below.

⛔ An unresolvable footprint is an **inability**, never an empty one. Rendering it
as "the change requires nothing" would make every row cover it, re-opening the
exact false-green this dimension closes.

#### Joint selection

The two dimensions are reported separately and **never folded**, but selection
across them is **joint**. Per-dimension
selection is what let the 573-test directory row be cited as `corroborated`: it
was perfectly attributable, and nothing asked whether it covered the change.

**The evidence is one row, or a union of rows.** A citable row that covers the
change alone is the whole evidence — the first such row in ledger file order.
When there is none, the citable rows are combined, and the change is covered when
**every required analysis is performed by at least one citable row at a scope
adequate for the change**: whole-tree when the change's blast radius is
whole-tree, otherwise a scope containing the change's module set. A gate that
runs `quality-gate` and `module-tests` as separate whole-tree builds therefore
covers a `.py` footprint exactly as one `verify` does. The rows the verdict rests
on are chosen deterministically — per required analysis, the first adequate
citable row in ledger file order — and the record names them.

Three bounds keep the union from crediting what was not done:

- **Scope is judged per analysis and never pooled.** A module-scoped lint run and
  a whole-tree test run do not add up to whole-tree lint. Each analysis needs its
  own row at an adequate scope, and two narrow rows never combine into a wide one.
- **A row lends only what it did.** A row that measured zero tests lends no test
  coverage, and neither does a Maven profile row whose test count is unmeasured,
  because a profile can switch the tests off; a row whose `args` cannot be read,
  or whose canonical is outside the vocabulary, lends nothing.
- **The union is taken at one worktree sha only.** Every candidate carries the
  CURRENT sha — that is the primary predicate — and no row at another sha can
  join. A sha names a tree, so a row at a different sha is evidence about a
  different tree. The case that makes this bite is an auto-fixing `quality-gate`:
  a run that rewrites files moves the tree, so the builds on either side of that
  rewrite carry different shas, and a lint verdict on one tree says nothing about
  the other. The remedy is to run the gate again on the settled tree, where a run
  that rewrites nothing leaves the sha where the following builds will find it.

Where no citable rows cover the change although neither dimension refused — the
attributable rows fall short AND every row that would close the gap was
unattributable — nothing is citable. That state carries its own reason,
`no_row_both_attributable_and_adequate`, rather than borrowing either
dimension's: a reader told `build_scope_narrow` there would go looking for a
refusal the coverage check never made. The one state that reaches the same
"neither dimension refused" shape but carries a different reason is a whole-tree
change against rows whose scope is unreadable: there the coverage dimension
reports `undetermined` and the joint selection refuses with
`build_scope_unreadable_for_whole_tree_change` (see § "The scope cross-check").

**Return statuses (fail-closed contract):**

The vocabulary has **four** members. Exactly two permit — `exempt` and `fresh` —
and they permit on **structurally different bases**: `fresh` asserts that a build
was observed against this exact working tree, while `exempt` asserts only that no
build was owed and **nothing was examined**. They are separate members rather than
one token plus a side field, because the token is what every consumer branches on:
sharing it would let a consumer admit an unexamined tree while reading only the
value it already read. Per ADR-019 obligation 3 the evidence-absent state carries
its own member and is never promoted into the clean one; ADR-009 rejects the
alternative — keeping the shared token and reporting the basis alongside it —
because the machine-readable verdict would be unchanged.

⛔ A consumer branches on the **member**. A predicate of the shape "not `stale`
and not `undecidable`" admits any member the gate later gains, which is the
fail-open ADR-009 forbids; and a consumer that permits on `exempt` MUST record
that it did, so its outcome record stays distinguishable from one that permitted
on observed evidence.

- `status: exempt`, `reason: <verdict reason>` — the command-free `build-decision`
  verdict is `not_necessary` for the plan's live footprint, so no build was
  required and no `kind=build` ledger entry could exist. The gate short-circuits
  BEFORE the ledger scan and forwards the verdict's own `reason` text
  verbatim; the gate invents no exemption vocabulary of its own. Because it
  returns before the scan, the return carries **no** `worktree_sha`, no
  `matched_*` evidence fields, and no `ledger_path` — the absence of those keys is
  itself the record that nothing was examined.
- `status: fresh` — one or more `kind=build` entries with `status == success` and
  a matching `worktree_sha` exist, and each describes THIS tree (its recorded
  `worktree_root` matches, and its dispatch and completion hashes agree; the two
  keys are judged SEPARATELY, so a row carrying no such key is read on its
  completion hash alone with no claim either way, while a key PRESENT as `null` —
  a failed capture — is unreadable), AND the
  survivors are citable on BOTH cross-check dimensions
  as § "Joint selection" defines, so the gate is permitted to pass. Tree identity
  is the third admission step, taken before either cross-check dimension. The record
  **names its evidence**: `worktree_sha`, `contributing_rows` (every row the
  verdict rests on, in ledger order — each entry carries `ledger_index`,
  `notation`, `plan_id`, `canonical`, `scope`, `analyses` and `timestamp_iso`,
  where `analyses` is what that row is credited with), `matched_notation`,
  `matched_entry_index` (the row's position among the ledger's *parsed* entries —
  `read_entries` skips blank lines, unparseable lines, and valid-JSON-non-object
  lines, so this is not a physical line number and a divergence between the two
  is not by itself evidence of corruption), `matched_plan_id`, `timestamp_iso`,
  `notation_cross_check` (`corroborated` or `unverified`), `scope_cross_check`
  (`covered` or `undetermined`), `expected_notations` (the resolved set),
  `row_scopes` (what each candidate recorded), `worktree_root`, and
  `ledger_path`. The four scalar fields `matched_notation`,
  `matched_entry_index`, `matched_plan_id` and `timestamp_iso` name the **first**
  entry of `contributing_rows`; when the verdict rests on a single row they name
  that row, exactly as before. A pass that a dimension could not audit
  additionally carries that dimension's `notation_cross_check_reason` /
  `scope_cross_check_reason`. Naming the rows is what converts a silent
  wrong-reason pass into a visible one, and it holds even where a cross-check
  itself could not run.
- `status: stale` — the ledger has entries but none is citable: either none is a
  successful build against the current working-tree sha, or a matching row
  describes another tree (a recorded root that is not this gate's, or a build
  that rewrote the tree it was building), or a build row recorded no tree at all,
  or every such build names a notation
  this project does not resolve, or such builds fall short of the change alone
  and combined, or the change needs whole-tree coverage and a candidate row's
  scope cannot be read, or the attributable rows fall short while the rows that
  would close the gap are unattributable. The gate
  MUST fail closed. Carries `worktree_sha`, `worktree_root`, `ledger_path`, and a
  **`reason` naming which route to `stale` was taken** — plus `refused_rows`
  (every row that tree identity rejected, each with the route it was rejected
  on, whenever the refusal is a tree-identity one) — and `observed_status`
  (the offending row's own build status) whenever a row carried a readable status
  string, and `notation_cross_check` / `scope_cross_check` /
  `expected_notations` / `candidate_notations` / `row_scopes` /
  `missing_analyses` on every cross-check route. `missing_analyses` is the sorted
  list of required analyses no citable row performed at an adequate scope; it is
  empty where what the change requires could not be derived, empty where the
  analysis vocabulary could not be imported, and empty on the
  whole-tree-unreadable route, where the refusal rests on a scope nobody could
  read rather than on an analysis nobody ran, so `scope_cross_check` says
  `undetermined` there too. `observed_status` is absent on `worktree_mutated` (no row
  was observed), on the `build_indeterminate` sub-case where the row carried no
  readable `status` at all, on every cross-check route (where every candidate
  was `success`, so reporting it would say nothing), and on
  `build_tree_unrecorded` when the newest row's status is not a readable string;
  supplying one where none was
  read would mean inventing it, so its absence is the honest answer and `reason`
  still separates the routes. On `build_tree_unrecorded` the field CAN be present
  — it is the newest row's own status, and that row is not about this sha, which
  is exactly what the reason says. The pass/fail behaviour is identical on every
  route; what differs is the remedy, and the gate must not assert a cause it did
  not establish:

  | `reason` | Ledger evidence | Remedy the caller owes |
  |---|---|---|
  | `worktree_mutated` | NO `kind=build` row of any status carries this sha | The tree really did move past every observed build — re-dispatch a build. |
  | `build_tree_unrecorded` | THIS PLAN's NEWEST `kind=build` row records NO hash at all, so it can never match a tree | Re-running reproduces the same unrecorded row. Establish whether the tree would not resolve (the plan's worktree metadata, or the resolver) or its currency hash could not be computed (an unresolvable HEAD), then re-dispatch. |
  | `build_error` | Latest row for this sha is `status: error` | The build ran and reported failures — fix them, then re-build. |
  | `build_timeout` | Latest row for this sha is `status: timeout` | The build exceeded its own outer budget; no verdict was reported. Not a code defect. Re-run, and diagnose the budget if it recurs. |
  | `build_killed` | Latest row for this sha is `status: killed` | Externally killed — **not flaky, do not blind-retry.** No budget fired and no verdict was reported. Establish why before re-running. |
  | `build_indeterminate` | Latest row for this sha is `status: unknown`, or a status outside the vocabulary | The outcome could not be read. It supports no conclusion either way; re-run to obtain a readable verdict. |
  | `worktree_root_mismatch` | Rows carry this sha and `status: success`, but each records a `worktree_root` that is NOT this gate's resolved root | The green describes another tree (two checkouts of the same content hash identically). Re-dispatch the build against this plan's tree; `refused_rows` names each rejected row and the root it recorded. |
  | `worktree_rewritten_by_build` | Rows carry this sha and `status: success`, but `worktree_sha_at_dispatch` differs from `worktree_sha` | The build changed the tree it was building (a formatter or generator rewrote files), so its success is about the rewritten tree. Commit the rewrite and re-run. |
  | `worktree_root_unreadable` | Rows carry this sha and `status: success` and the primary predicate matches, but each presents a `worktree_root` that is null, blank or otherwise not a non-empty string — a capture that FAILED; a writer that recorded nothing about the tree omits the key instead, and that absence is the legacy shape this gate ADMITS | The message names the plan, each refused row's LEDGER POSITION and notation, and the field `worktree_root`; `refused_rows` lists the same rows. Re-dispatch the build against this plan's tree; if a fresh row still records an unreadable root, the capture itself is failing, so fix the tree the build is dispatched against (the plan's worktree metadata, or the `--project-dir` it names). |
  | `worktree_dispatch_hash_unreadable` | A row presents `worktree_sha_at_dispatch` that is not a non-empty string | The row cannot be shown stable across the build. Re-dispatch. |
  | `notation_unrelated` | Successful rows carry this sha, but every notation they name is one the architecture does not resolve | The rows are evidence of some other project's build. Dispatch a real build of THIS project — and establish where the unrelated row came from before trusting the ledger again. |
  | `notation_absent` | Successful rows carry this sha, but **none** carries a usable `notation` — the key is missing, empty, or not a string | `build_record` always emits a non-empty `notation` for a dispatched build, so no such row came from the dispatch boundary. Something other than a build of this project is writing to the ledger; find it. |
  | `build_scope_narrow` | Successful, attributable rows carry this sha, but alone and combined they leave a required analysis uncovered — no row performed it, the rows that did were scoped too narrowly for the change, or the only test row measured zero tests or is a Maven profile row whose test count is unmeasured | Run the missing analysis — `missing_analyses` names it — at a scope adequate for this change. Do not re-run `verify` by reflex: an analysis a row already covers needs no second run. `row_scopes` names what each row actually ran. |
  | `no_row_both_attributable_and_adequate` | Neither dimension refused, yet the citable rows do not cover the change — the attributable rows fall short AND every row that would close the gap was unattributable | Both remedies at once: run the analyses `missing_analyses` names, AND establish where the unattributable row came from. |
  | `build_scope_unreadable_for_whole_tree_change` | The change needs whole-tree coverage and at least one candidate row's scope could not be read — a trailing flag puts the row's blast radius inside or outside the command's lost quoting, and nobody can say which | Dispatch a build whose recorded argv carries no flag after the canonical command (or only a known scope-bearing one), so the row's scope is readable. A row written by an executor that records `command_args` is readable this way already; for an older row whose unreadability comes from one of the executor's own flags, put that flag before `--command-args` (or drop it) and re-run so the row records the payload as its own field. The message names that remedy only when such a flag is actually present — a row broken by the build tool's own flag (`-k foo`) gets the generic re-run advice instead, because it has no executor flag to move. A Maven row that activates a profile without declaring the quality gate is readable once the gate is declared: the message says so, and the remedy is to dispatch the gate as the architecture resolves it, with `--canonical quality-gate` on the `run` call. `row_scopes` shows the rows as `unreadable`. |

  The two `notation_*` routes are mutually exclusive and `notation_unrelated`
  wins a mixed set: a candidate list holding one notation-less row and one
  unresolved-notation row reports `notation_unrelated`, because
  `candidate_notations` is non-empty. `notation_absent` therefore means *every*
  candidate lacked a notation, not *some* did — read `candidate_notations` to see
  which notations were actually present, and treat an empty list under
  `notation_unrelated` as impossible by construction.

  `worktree_mutated` is the only route on which the tree is known to have
  changed. On the `build_*` routes EXCEPT `build_tree_unrecorded` a build **was**
  observed against exactly this tree and did not produce a green — reporting
  those as a mutation would name a
  cause that did not occur, and prescribing the mutation remedy (re-dispatch) is
  precisely the blind retry a `killed` build forbids.
  `build_tree_unrecorded` is the other exception: nothing was observed against
  this tree, and nothing was recorded about any tree, so neither a mutation nor a
  build verdict may be claimed for it. On the two `notation_*`
  routes a green **was** recorded against this tree, but by something the
  architecture cannot attribute to this project, so the remedy is an
  investigation and not only a re-build. On `build_scope_narrow` greens were
  recorded by builds this project really does perform — between them they simply
  did not perform every analysis the change requires at a wide enough scope, so
  the remedy is to run what `missing_analyses` names and nothing else.
- `status: undecidable` — no positive freshness proof can be established. Two
  sub-reasons: (a) `reason: no_registry` — the change-ledger file is absent or
  empty; (b) `reason: head_unresolvable` — the working-tree sha cannot be
  computed (a non-git directory or a repo with no commit). Both sub-reasons
  MUST be treated as gate failure.

**Canonical invocation:**

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks \
  pre-commit-verify-freshness --plan-id {plan_id}
```

**Wired-in gates:** the dispatcher prose lives at:

- `phase-5-execute/SKILL.md` § Step 12a — Pending-tasks transition guard
  (now a co-equal gate alongside `loop-exit-guard`).
- `phase-6-finalize/SKILL.md` and `phase-6-finalize/standards/push.md`
  § "Freshness precondition" — fires BEFORE the clean-tree assertion of
  `push`.

Both gates permit on `exempt` and on `fresh`, and both fail closed on `stale` and
`undecidable`, emitting a `[BLOCKED]` work-log line that always carries the
`reason`, and carries the working-tree sha except on the
`undecidable` / `head_unresolvable` sub-case — where the sha is by definition
uncomputable, which is the very thing that reason reports, and `ledger_path` is
likewise absent. See the reason list above for which fields each route carries.
Both also **record which of the two permitting members
authorised them** — `basis=ledger-verified` for `fresh`, `basis=exempt-unscanned`
plus the gate's `reason` for `exempt` — in the outcome record they already emit
(`push`'s `mark-step-done --display-detail`, Step 12a's transition `[STATUS]`
line). Without that field the two records are byte-identical, and no reader can
recover whether the tree was observed or merely exempted. How `push` renders a
`fresh` basis that rests on two or more rows is owned by
`phase-6-finalize/standards/push.md` § "Mark Step Complete". The `--force`
orchestrator escape mirrors the existing pending-tasks-guard escape — deliberate,
log-recorded override for triage-driven aborts. Never invoked programmatically
from inside the loop.

**Algorithm (deterministic; no LLM dispatch):**

1. Consult the single build/no-build authority with NO canonical command
   (`should_execute_build(None, plan_id)` — the same verdict
   `manage-config build-decision --plan-id {plan_id}` returns without
   `--command`). That verdict has **three** values, and only one of them
   short-circuits this gate:

   - `not_necessary` — the positive answer that nothing here needs building.
     Return `exempt` and forward the verdict's `reason` verbatim. This is the
     ONLY value that short-circuits, and `exempt` is the ONLY status this step
     can produce: the ledger-scanned `fresh` is unreachable from here, because
     the short-circuit returns before step 4 ever reads a row.
   - `unknown` — the footprint is unresolvable, so there is no evidence either
     way. **Do NOT short-circuit to `exempt`.** Fall through to the ledger scan,
     which decides on real evidence and returns `stale` / `undecidable` when it
     finds none. Treating an unsubstantiated verdict as a positive one would let
     an unverified worktree pass the gate — exactly the fail-closed discipline
     ADR-009 requires.
   - `build` — fall through to the ledger-scan steps below.

   A verdict that cannot be obtained at all degrades to the fall-through path in
   the same fail-closed direction.
2. Resolve the worktree root through the ONE resolver (`resolve_plan_context`,
   the same call the executor's dispatch boundary hashes against); fall back to
   the current working directory only when the worktree is unresolvable.
3. Recompute the current working-tree sha (`compute_worktree_sha` — staged +
   unstaged + untracked-not-ignored). When it cannot be computed (non-git
   directory or a repo with no commit), return `undecidable` with
   `reason: head_unresolvable`.
4. Read the change-ledger entries. When the ledger file is absent or empty,
   return `undecidable` with `reason: no_registry`.
5. Collect **every** entry with `kind == build`, `status == success`, and
   `worktree_sha` equal to the current working-tree sha, in ledger file order.
   A row lacking `status` never matches (fail-closed for pre-existing rows).
   Then split those candidates on tree identity: a row whose recorded
   `worktree_root` differs from the resolved root, whose dispatch hash differs
   from its completion hash, or whose either key is present but unreadable is
   NOT citable, and its route is reported when no candidate survives (see the
   `stale` reason table). A row carrying no such key is matched on its
   completion hash alone.
6. No candidate → `stale`, with the route derived from what the ledger holds.
7. Candidates exist → cross-check them on **both** dimensions and select
   **jointly**. Per dimension, compute the set of candidates it admits — the rows
   it endorsed, or *every* row when it could not judge:

   - **Attribution.** Resolve this project's build-notation set from the
     architecture. The *attributable* rows are those whose `notation` is in that
     set (`notation_cross_check: corroborated`). When the set cannot be resolved
     the dimension judges nothing and admits **every** row, recording
     `notation_cross_check: unverified` with its reason. When the set resolved and
     no row is in it the dimension REFUTES, and no row is citable.
   - **Coverage.** Derive what the change needs to be covered (§ "The scope
     cross-check") and judge the rows against it by the rule § "Joint selection"
     states — one row alone, or several between them
     (`scope_cross_check: covered`). When the comparison could
     not be performed on either side the dimension judges nothing and admits
     **every** row, recording `scope_cross_check: undetermined` with its reason —
     EXCEPT a whole-tree change against rows whose own scope is unreadable, which
     the joint selection refuses (§ "The scope cross-check"). When the readable
     rows provably fall short alone and combined the dimension
     REFUSES (`scope_cross_check: narrow`), and no row is citable.

   The gate cites the rows § "Joint selection" selects from those attribution
   admits → `fresh`, naming them in `contributing_rows`. Nothing citable →
   `stale`, with the reason decided in this order:

   | Condition | `reason` |
   |---|---|
   | Attribution refuted | `notation_unrelated` (some candidate carried a notation) or `notation_absent` (none did) |
   | Coverage refused | `build_scope_narrow` |
   | Whole-tree change against a row whose scope is unreadable | `build_scope_unreadable_for_whole_tree_change` |
   | Neither refused, yet the rows attribution admits do not cover the change | `no_row_both_attributable_and_adequate` |

   ⛔ **Selection is joint, never per-dimension.** Letting attribution
   pick on its own is precisely how the 573-test single-directory row was cited as
   `corroborated` for a whole-tree change — perfectly attributable, and nothing
   asked whether it covered the change. See § "Joint selection".

   ⚠ **Step 7 costs a live architecture crawl, and the consuming site should
   budget for it.** The resolution runs the same crawl `architecture resolve`
   runs — memoized per process, but the gate is a one-shot process, so the memo
   never carries between invocations and each of the gate's two wiring points
   (phase-5 Step 12a, phase-6 `push`) pays it once. It shells out: `git` on every
   project, plus each build tool's own discovery verbs on a Maven/Gradle/npm one
   (`crawl_all_modules` documents `help:all-profiles dependency:tree` per Maven
   module). Measured on this repository — Python-only — the first crawl took
   roughly 1 to 5 seconds, across four independent measurements in different
   sessions and filesystem-cache states; the spread is the honest answer and a
   point estimate would not be. No figure exists for a Maven, Gradle or npm
   project, so treat that range as a floor there rather than an estimate. Two
   properties bound the cost: it is paid only on the path where the primary
   predicate ALREADY matched (a `stale` refusal never crawls), and the
   short-circuit ahead of it means a footprint needing no build never reaches
   Step 4, let alone Step 7.

The algorithm never raises uncaught exceptions on a degenerate input, but it
does **not** refuse on all of them, and the difference matters more than the
absence of a crash:

| Degenerate input | Outcome | Why |
|---|---|---|
| Ledger absent or empty | `undecidable` / `no_registry` | No evidence exists at all. |
| Working-tree sha uncomputable | `undecidable` / `head_unresolvable` | The primitive the whole gate compares on is undefined. |
| Worktree unresolvable | **Not a refusal.** `WorktreeResolutionError` is caught and the root falls back to the process cwd; the sha and the ledger scan proceed against *that* tree | Keeps the gate answering for a plan running against the main checkout instead of crashing. ⚠ It means the gate can answer about a tree other than the one the caller had in mind, which is a real limitation and is recorded rather than papered over. A row that names the root it hashed makes the mismatch legible (`worktree_root_mismatch`) instead of invisible. |
| Row records another root | `stale` / `worktree_root_mismatch` | The green is about that root, not this one. `refused_rows` names the row and the root it recorded. |
| Row's dispatch hash differs from its completion hash | `stale` / `worktree_rewritten_by_build` | The build changed the tree under itself, so its green is about the rewritten tree. |
| Row's `worktree_root` / `worktree_sha_at_dispatch` present but unreadable | `stale` / `worktree_root_unreadable` or `worktree_dispatch_hash_unreadable` | A key present as `null` — a capture that FAILED — or as any non-string cannot be shown to describe this tree: fail closed. Only an ABSENT key is read on the completion hash alone. |
| Status metadata missing | Irrelevant | The gate does not read it — the worktree root resolves through `resolve_plan_context`, and `status.metadata.worktree_path` is a decoy the tests pin as ignored. |
| Architecture unresolvable | **Not a refusal on this dimension.** Attribution records `notation_cross_check: unverified` with the inability named and admits every candidate; the verdict is then whatever the coverage dimension leaves | An inability to *audit* evidence the primary predicate already accepted. Failing closed would refuse every transition in an un-crawled tree on strictly less evidence than the primary predicate supplied — see § "The notation cross-check". An unjudged dimension abstains; it does not overrule the other one's refusal. |
| Coverage underivable | **Not a refusal on this dimension.** Coverage records `scope_cross_check: undetermined` with the inability named and admits every candidate; the verdict is then whatever attribution leaves | The mirror of the row above, for the same reason and with the same abstention semantics — see § "The scope cross-check". |

⛔ "The gate never raises" must never be read as "the gate always refuses on bad
input" — the `Outcome` column above is the authority on which inputs refuse.

### Script-Level `[OUTCOME]` + `[ARTIFACT]` Emission (`finalize-step`)

The task-closing `finalize-step` call owns **two** work-log channels, and both
are script-emitted under the same contract: a caller-side emission is lost
whenever the caller envelope is re-fired and its working context is discarded
before the line is written, so neither channel may depend on an agent
remembering to emit it. `[OUTCOME]` is documented first; `[ARTIFACT]` follows
under "The `[ARTIFACT]` channel" below.

When a `finalize-step --outcome done` call closes the targeted task (i.e. all
steps are `done` AND no step is `failed` AND the reversal-verdict gate admits
the close — see `execute-task/SKILL.md` § "Approved-Decision Binding
Contract"), the script emits exactly one canonical work-log entry **before
returning**:

```text
[OUTCOME] (plan-marshall:phase-5-execute) Completed TASK-NNN: {task_title} ({M} steps)
```

This emission is **unconditional and lives inside the script boundary** — it
fires for every task completion regardless of which orchestrator dispatched
the closing call. The emission lives inside the script boundary so it fires for every task completion
regardless of which orchestrator dispatched the closing call — a caller-side emission
is lost whenever the caller envelope is re-fired and its working context is discarded
before the `[OUTCOME]` line can be written.

**Defaults** (used when the optional overrides below are omitted):

| Field | Default |
|-------|---------|
| `caller` | `plan-marshall:phase-5-execute` |
| `task_title` | The `title` field of the task on disk |
| `step_count` | `len(task.steps)` |

**Optional overrides** (rarely needed; mainly for tests and non-default callers):

| Flag | Effect |
|------|--------|
| `--outcome-task-title TEXT` | Override `{task_title}` in the rendered line. |
| `--outcome-step-count N` | Override `{M}` (the step count) in the rendered line. |
| `--outcome-caller BUNDLE:SKILL` | Override the `({caller})` marker in the rendered line. |

The emission only fires for the *task-closing* call (the final step that
flips the task to `done`). It does NOT fire for `--outcome skipped`,
`--outcome failed`, or for intermediate `--outcome done` calls that leave the
task `in_progress`. Caller-side `[OUTCOME]` emissions in skills MUST NOT
duplicate this line — the script-level guard is the single source of truth.

#### The `[ARTIFACT]` channel

The same task-closing branch emits one `[ARTIFACT]` line per file the task
changed, immediately after the `[OUTCOME]` line:

```text
[ARTIFACT] (plan-marshall:phase-5-execute:{task_number}) Wrote {path}
[ARTIFACT] (plan-marshall:phase-5-execute:{task_number}) Deleted {path}
[ARTIFACT] (plan-marshall:phase-5-execute:{task_number}) Renamed {old} -> {new}
```

The three-segment caller prefix and the status-code mapping are owned by
[`phase-5-execute/standards/workflow.md`](../phase-5-execute/standards/workflow.md)
§ "Task Completion Emission ([STEP] + [ARTIFACT])"; the script implements that
mapping and does not restate it. An empty diff emits nothing — an empty artifact
list is a valid outcome, and its absence from the log is itself the signal. The
`finalize-step` result echoes `artifact_lines` — the count the script emitted.

⛔ That count is a plain int and is NOT a fired-vs-not discriminator: it reads
`0` for an empty diff (the measured zero), for a task carrying no
`task_start_sha`, for a failed `git diff`, and for any `finalize-step` call that
did not close the task. Reading a `0` as "the channel fired and found nothing" is
the measured-zero-versus-unmeasured conflation this bundle removes elsewhere;
distinguishing the four would need a tri-state field, which `_cmd_step.py` does
not have.

**The diff base is `task_start_sha`, and `manage-tasks` writes it.** The field
is captured on the FIRST transition of a task into `in_progress` — the implicit
flip inside `finalize-step`, and the explicit `update --status in_progress` —
and the capture is idempotent, so a re-entry cannot move the base forward and
shrink the artifact list. On a task that has run before and carries none, the
baseline is the start of the plan's branch: `update --status` records it when it
resets, reopens or blocks the task, and `update --task-start-sha` records it by
hand (see [`standards/task-contract.md`](standards/task-contract.md)
§ "Artifact-Baseline Field"). A task carrying no baseline emits nothing rather
than deriving a list from a guessed base.

⚠ **Two boundaries a reader must know.** Commits fire at the per-deliverable
chain tail, so two tasks of the SAME deliverable share one base and the later
task's artifact list is a SUPERSET — it re-reports the files of the task that
preceded it. And the diff is taken against the WORKING TREE (`git diff {base}`,
plus the untracked-file walk), not against `HEAD`: a task's edits are
uncommitted at the moment it closes, so a `{base}..HEAD` comparison would see
nothing at all.

### Add Flow — Three-Step Path-Allocate Pattern

Adding a task uses the same path-allocate pattern as every other content-passing
surface in the bundle. The script allocates a scratch path; the main context
writes the TOON definition directly with its native Write/Edit tools; a second
subcommand reads the file, validates it, creates `TASK-NNN.json`, and deletes
the scratch. No multi-line content ever crosses the shell boundary.

```bash
# Step 1: script allocates a scratch path under <plan>/work/pending-tasks/
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks \
  prepare-add --plan-id {plan_id}
# → returns {path: /abs/.../work/pending-tasks/default.toon}

# Step 2: main context writes the TOON task definition to that path with Write/Edit.
# (No shell marshalling, no escaped \n. The Write tool does the work.)

# Step 3: script reads the file, validates it, and creates the task
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks \
  commit-add --plan-id {plan_id}
# → returns {status: success, file: TASK-003.json, ...}
```

**Concurrent adds**: pass `--slot <name>` to `prepare-add` and `commit-add` to
run multiple pending tasks side-by-side. Slot names must match
`[a-z0-9][a-z0-9-]{0,63}`. Omitting `--slot` uses the reserved slot `default`.

**TOON file format** (written to the path returned by `prepare-add`):

```toon
title: My Task Title
deliverable: 1
domain: plan-marshall-plugin-dev
profile: implementation
origin: plan
description: |
  Multi-line task description here.
  Can include any characters.

skills:
  - pm-plugin-development:plugin-maintain
  - pm-plugin-development:plugin-architecture

steps:
  - marketplace/bundles/plan-marshall/skills/manage-tasks/SKILL.md (write-replace)
  - marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_core.py (write-replace)
  - test/plan-marshall/manage-tasks/test_manage_tasks_crud.py (write-new)

depends_on: none

verification:
  commands:
    - python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --command-args "quality-gate plan-marshall"
  criteria: Quality gate passes with no findings
  manual: false
```

**Required fields**: `title`, `deliverable`, `domain`, `profile`, `skills`, `steps`

**Optional fields**: `description`, `depends_on`, `verification`, `origin` (default: plan)

**Field values**:
- `deliverable`: Single positive integer (one deliverable per task, 1:1 constraint)
- `domain`: Domain from references.json (e.g., `java`, `javascript`, `plan-marshall-plugin-dev`)
- `profile`: Profile key from marshal.json. Standard profiles: `implementation`, `module_testing`, `integration_testing`, `quality`, `verification`, `standalone`
- `skills`: Array of `bundle:skill` format strings
- `steps`: Array of repo-relative file paths, each carrying a required trailing `(intent)` marker — `path/to/file.ext (intent)`, where intent is one of `read`, `write-new`, `write-replace`, `delete`. A step without the marker, or one that is not a file path, is rejected.
- `depends_on`: `none` or task references like `TASK-1, TASK-2`
- `origin`: `plan` (from task-plan), `fix` (from verify), `sonar`, `pr`, `lint`, `security`, or `documentation`

**List field forms**: structural parsing is delegated to the canonical
`plan-marshall:ref-toon-format` parser. The two row-based shapes are
interchangeable on every list field; the uniform-array shape is `steps` only:

| Form | Shape | Accepted for |
|------|-------|--------------|
| Bare block | `key:` followed by `  - item` rows | `steps`, `skills`, `verification.commands` |
| Length-declared | `key[2]:` followed by the same `  - item` rows | `steps`, `skills`, `verification.commands` |
| Uniform array | `steps[2]{target,intent}:` followed by CSV rows `path,intent` | `steps` only |

The uniform-array shape is scoped to `steps` because it is a shape for rows of
FIELDS: `serialize_toon` emits it only for a list of dicts, and `steps` is the
only list field whose items are dicts (`{target, intent}`). `skills` and
`verification.commands` are lists of plain strings, so the serializer never
writes them that way and the reader coerces each of their rows with `str()`.
A hand-written `skills[2]{name}:` block is therefore **not** rejected — each row
is stringified into a value like `"{'name': 'x'}"`, which is silent corruption
rather than an error. Write those two fields in one of the row-based forms.

Round-tripping is unaffected: `parse_stdin_task(serialize_toon(task))`
reproduces `steps`, `skills` and `verification.commands` without loss, because
the serializer writes each field in the shape that field accepts.

**Outer quotes**: do not hand-quote `steps` or `verification.commands` items.
Those two fields are guarded; `skills` is not, for the reason below. Under a
guarded field an outer-quoted item is accepted only when `serialize_toon` could
have produced that quote, which takes BOTH of:

- **Header provenance** — the item sits under the length-declared `key[N]:`
  header. The serializer never writes a bare `key:` header, so a quote under one
  cannot be its, whatever the value contains.
- **Value provenance** — the value is one the serializer is obliged to quote.
  `value_needs_quoting` in `plan-marshall:ref-toon-format` is the authority on
  that; it is not re-derived here, and it covers more than the obvious cases
  (a value containing `:` or the table separator, an embedded `"`, a leading
  `#`, a bare `true` / `false` / `null`, and others).

An accepted item is unquoted automatically. Under a guarded field everything
else is rejected: an outer quote on a value that needed none, and — regardless
of the value — any outer quote under a bare `key:` header. Note the consequence
of the two conjuncts together: an item accepted verbatim under `steps[1]:` is
rejected byte-for-byte identical under `steps:`.

`skills` carries no such guard because the value conjunct cannot discriminate
there: every valid skill is `bundle:skill`, so every valid value contains `:`
and is one `value_needs_quoting` reports on. The rule would reduce to its header
conjunct and reject `skills:` + `- "bundle:skill"` — a hand-written form that
quotes precisely because the notation carries a colon. A quoted `skills` item is
unquoted in either header form; the unquoted form shown above is still the one
to write.

### List/Next Filters

| Parameter | Description |
|-----------|-------------|
| `--deliverable` | Filter by deliverable number |
| `--ready` | Only tasks with satisfied dependencies |
| `--ignore-deps` | (next only) Ignore dependency constraints |

---

## Quick Examples

### Add a task

```bash
# Step 1: allocate scratch path
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks \
  prepare-add --plan-id my-feature

# Step 2: Write tool writes TOON content to the returned path, e.g.:
#   title: Update misc agents to TOON
#   deliverable: 1
#   domain: plan-marshall-plugin-dev
#   profile: implementation
#   skills:
#     - pm-plugin-development:plugin-maintain
#   description: Migrate miscellaneous agents from JSON to TOON output format.
#   steps:
#     - marketplace/bundles/plan-marshall/agents/execution-context.md (write-replace)
#     - marketplace/bundles/plan-marshall/skills/ref-toon-format/SKILL.md (write-replace)
#   verification:
#     commands:
#       - python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --command-args "quality-gate plan-marshall"
#     criteria: Quality gate passes with no findings

# Step 3: commit
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks \
  commit-add --plan-id my-feature
```

### Add a task with dependencies

Same three-step flow. The TOON definition written in Step 2 simply adds:

```toon
depends_on: TASK-1, TASK-2
```

### Concurrent adds with slots

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks \
  prepare-add --plan-id my-feature --slot impl

python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks \
  prepare-add --plan-id my-feature --slot tests

# ... Write TOON to both returned paths ...

python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks \
  commit-add --plan-id my-feature --slot impl

python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks \
  commit-add --plan-id my-feature --slot tests
```

### Atomic batch add (many tasks in one call)

`batch-add` accepts a JSON array of task records and atomically appends every
task in a single invocation. It is the recommended path when the caller already
has a structured task plan (e.g. `phase-4-plan` creating multiple tasks per
deliverable) and would otherwise run N×(`prepare-add` + Write + `commit-add`).

Semantics:

- **All-or-nothing**: every entry is validated before any file is written. On
  any validation failure the whole batch is rejected and no `TASK-NNN.json`
  file is created.
- **Sequential numbering**: numbers are assigned starting at the next
  available slot at call time and increment in array order.
- **Empty array** (`"[]"`) is a documented no-op that returns
  `tasks_created: 0`.
- The JSON array shape is documented in
  `standards/task-contract.md` § "Atomic Batch Insertion (`batch-add`)".

**Canonical form — `--tasks-file PATH` (path-allocate flow)**: stage the JSON
array under the plan's `work/` tree via `manage-files write`, then point
`batch-add` at the staged file. This keeps large batches off the shell
argument boundary, makes the input auditable as a plan artifact, and is the
form used by `phase-4-plan`:

```bash
# Step 1: stage the JSON array as a plan-relative file under work/
python3 .plan/execute-script.py plan-marshall:manage-files:manage-files \
  write --plan-id my-feature --file work/tasks-batch.json \
  --content '[{"title":"Task A","deliverable":1,"domain":"java","profile":"implementation","skills":[],"steps":[{"target":"src/main/java/A.java","intent":"write-replace"}]},{"title":"Task B","deliverable":1,"domain":"java","profile":"module_testing","skills":[],"steps":[{"target":"src/test/java/ATest.java","intent":"write-new"}],"depends_on":["TASK-1"]}]'

# Step 2: persist the batch atomically by pointing batch-add at the staged file
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks batch-add \
  --plan-id my-feature \
  --tasks-file .plan/local/plans/my-feature/work/tasks-batch.json
```

**Secondary form — inline `--tasks-json` (trivial payloads only)**: provide
the array directly on the command line. This form is mutually exclusive with
`--tasks-file` and is intended for small, hand-written payloads where the
shell escaping cost is negligible. Phase-4-plan does NOT use this form.

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks batch-add \
  --plan-id my-feature \
  --tasks-json '[{"title":"Task A","deliverable":1,"domain":"java","profile":"implementation","skills":[],"steps":[{"target":"src/main/java/A.java","intent":"write-replace"}]}]'
```

The batch path replaces the per-task `prepare-add` + Write + `commit-add`
sequence in callers that produce many tasks at once. Single ad-hoc adds may
keep using the path-allocate flow.

### Probe whether a task exists (boolean — never errors on absence)

Use `exists` instead of `read` whenever the call is a presence check rather
than a data fetch. `read` returns exit code 1 (with an error TOON record)
when the task is absent — every such call shows up as a `[ERROR]` row in
`script-execution.log`, even when the caller intended to handle absence.
`exists` returns `status: success exists: true|false` for any task number,
so absence stays silent.

```bash
# Probe — always returns status: success
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks exists \
  --plan-id my-feature \
  --task-number 7
# → status: success
#   plan_id: my-feature
#   task: 7
#   exists: true|false
```

Pair `exists` with `read` when the caller needs the task body only after
confirming presence — the two-call pattern keeps the failure logs clean
without changing observable behavior.

### Get next task/step (respects dependencies)

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks next \
  --plan-id my-feature
```

### List ready tasks only

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks list \
  --plan-id my-feature \
  --ready
```

### Finalize step (mark done, skipped, or failed)

```bash
# Mark step as done
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks finalize-step \
  --plan-id my-feature \
  --task-number 2 \
  --step 3 \
  --outcome done

# Skip step with reason
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks finalize-step \
  --plan-id my-feature \
  --task-number 2 \
  --step 3 \
  --outcome skipped \
  --reason "File already exists"

# Mark step as failed with reason
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks finalize-step \
  --plan-id my-feature \
  --task-number 2 \
  --step 3 \
  --outcome failed \
  --reason "Verification failed: test suite has 3 failures"
```

---

## Integration

### Producers

| Client | Operation | Purpose |
|--------|-----------|---------|
| `phase-4-plan` | `prepare-add`, `commit-add`, `update` | Create tasks from deliverables; `update` stamps the derived cost fields (`--cost-size` / `--predicted-cost-tokens` at Step 6, `--envelope-id` at Step 7a) |
| `phase-5-execute` | `update`, `finalize-step` | Update task/step status during execution |
| Q-Gate iteration | `prepare-add`, `commit-add` | Create fix tasks from verification findings |

### Consumers

| Client | Operation | Purpose |
|--------|-----------|---------|
| `phase-5-execute` | `next`, `next-tasks`, `read` | Retrieve tasks for execution |
| `phase-6-finalize` | `list` | Query task completion for PR summary |
| Task executors | `read`, `finalize-step` | Read task details and mark steps done |

### With phase-4-plan dispatch

The `phase-4-plan` task-planning dispatch creates tasks during plan refinement using the three-step flow:

```bash
# Step 1
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks \
  prepare-add --plan-id {plan_id}

# Step 2: Write TOON definition to the returned path via the Write tool
#   title: {task_title}
#   deliverable: {deliverable_number}
#   domain: {domain}
#   profile: {profile}
#   steps:
#     - {step1_path} ({step1_intent})
#     - {step2_path} ({step2_intent})
#   depends_on: none
#
# Each {stepN_path} is a repo-relative file path and each {stepN_intent} is one
# of read / write-new / write-replace / delete — the trailing marker is required.

# Step 3
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks \
  commit-add --plan-id {plan_id}
```

### With plan-execute

Plan-execute iterates through tasks:
```text
LOOP:
  1. manage-tasks next --plan-id {plan_id}
  2. IF no next: DONE
  3. SPAWN implement agent
  4. CONTINUE
```

### With implement-agent

Implement agents execute steps:
```text
1. manage-tasks read --plan-id {plan_id} --task-number {N}
2. FOR EACH step but the last open one: execute → finalize-step --outcome done|failed
3. EXECUTE the last step, RUN verification
4. CLOSE the task: finalize-step on the last step
```

The tier that decides how the closing call is made is resolved before it — see [`../execute-task/SKILL.md`](../execute-task/SKILL.md) § "Step: Resolve the Execution Tier".

---

## Deliverable-to-Task Relationship

Tasks reference deliverables from `solution_outline.md` using the `deliverable` field in stdin.

**Constraint**: Each task maps to exactly **one** deliverable (the `deliverable` field is a single integer, not a list). However, one deliverable can produce multiple tasks.

| Pattern | Description | Example |
|---------|-------------|---------|
| Simple | One task per deliverable | TASK-1 has `deliverable: 1`, TASK-2 has `deliverable: 2` |
| Multi-profile | One deliverable, multiple tasks | TASK-1 (implementation) and TASK-2 (module_testing) both have `deliverable: 1` |

**Multi-profile pattern**: When a deliverable needs both implementation and testing, phase-4-plan creates separate tasks per profile. Each task gets its own skill set and executor.

---

## Dependency Management

Tasks can depend on other tasks using the `depends_on` field in stdin:

```yaml
# Task 3 waits for Task 1 and Task 2 to complete
depends_on: TASK-1, TASK-2

# No dependencies
depends_on: none
```

**Dependency enforcement**:
- `next` command only returns tasks with satisfied dependencies
- Use `--ignore-deps` to bypass dependency checking
- Use `--ready` filter to list only ready tasks

**Blocked output**: When tasks are blocked by dependencies, `next` returns:

```toon
next: null
blocked_tasks[2]{number,title,waiting_for}:
1,Write tests,TASK-3
2,Deploy,TASK-3, TASK-4
```

---

## Status Model

**Task Status**: `pending` → `in_progress` → `done` | `failed` (or `blocked` | `infeasible`)

**Step Status**: `pending` → `in_progress` → `done` | `skipped` | `failed`

---

## Verification

The `verification` field is optional. When present:
- `commands`: List of shell commands to run after implementation (copied verbatim from deliverable's Verification field by phase-4-plan)
- `criteria`: Human-readable success criteria
- `manual`: If `true`, verification requires human judgment (automated commands may still run but results need review)

If a deliverable has no Verification section, the task is created without `verification`.

---

## Canonical invocations

The canonical argparse surface for `manage-tasks.py`. The plugin-doctor `missing-canonical-block` rule checks that this section is PRESENT,
matching its heading only — the body is never read; `manage-invocation-invalid` derives
its accept-set from a live `--help` walk rather than from this section. Consuming skills xref this section by
name (e.g., "see `manage-tasks` Canonical invocations → `finalize-step`") instead
of restating the command inline.

### prepare-add

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks prepare-add \
  --plan-id PLAN_ID [--slot SLOT]
```

### commit-add

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks commit-add \
  --plan-id PLAN_ID [--slot SLOT]
```

Every created task is assigned to an execution envelope at creation: it joins the current live envelope (the lowest envelope that still has `pending` / `in_progress` work — the envelope whose pending tasks the new task blocks), or opens a new trailing envelope one past the highest stamped id when no envelope is live, raising the manifest envelope count to cover it. The derived cost fields (`cost_size`, `predicted_cost_tokens`) are stamped alongside the `envelope_id` from the task's own signals, so a post-packing fix task reads back routable immediately. The returned `task` block carries all three fields plus an `envelope_assignment` block (`envelope_id`, `opens_trailing`, `manifest_updated`, `manifest_reason`).

### batch-add

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks batch-add \
  --plan-id PLAN_ID \
  [--tasks-json JSON | --tasks-file PATH]
```

`--tasks-json` and `--tasks-file` are mutually exclusive. When neither flag is
supplied the array is read from stdin.

### update

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks update \
  --plan-id PLAN_ID --task-number N \
  [--title TEXT] [--description TEXT] [--depends-on REFS ...] \
  [--status {pending|in_progress|blocked|infeasible}] [--count-verification-round] \
  [--domain DOMAIN] [--profile PROFILE] [--skills CSV] [--deliverable N] \
  [--task-start-sha SHA] \
  [--cost-size {XS|S|M|L|XL|XXL}] [--predicted-cost-tokens N] [--envelope-id N]
```

The `--cost-size` / `--predicted-cost-tokens` / `--envelope-id` flags are the refresh
write path for the cost-sizing fields. The pure compute verbs `derive-cost-size` and
`pack-envelopes` never mutate task records (their unit tests assert purity); their
output is persisted onto the task record by this `update` verb. (`commit-add` stamps the
same three fields at creation via the at-creation assignment rule.) The persisted values
round-trip back out through `next` and `get` (`cost_size`, `predicted_cost_tokens`, `envelope_id`).
Validation: `--cost-size` must be one of `XS`/`S`/`M`/`L`/`XL`/`XXL`; `--predicted-cost-tokens` must be
non-negative; `--envelope-id` must be a positive (1-based) integer. Each flag is independent —
supply only the field(s) being written. phase-4-plan Step 6 calls this verb to stamp the
derived cost, and Step 7a calls it to stamp the packed `envelope_id`. The size vocabulary,
signal weights, and size→token mapping are owned by the central rubric — see
[`../phase-4-plan/standards/cost-sizing.md`](../phase-4-plan/standards/cost-sizing.md) and the
Cost-Sizing Fields section of [`standards/task-contract.md`](standards/task-contract.md).

### remove

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks remove \
  --plan-id PLAN_ID --task-number N
```

### list

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks list \
  --plan-id PLAN_ID \
  [--status {pending|in_progress|done|blocked|infeasible|all}] \
  [--deliverable N] [--ready] [--domain DOMAIN] [--profile PROFILE]
```

`--domain` and `--profile` are filter dimensions on `list` — there is no separate
`tasks-by-domain` / `tasks-by-profile` subcommand.

### read

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks read \
  --plan-id PLAN_ID --task-number N
```

`get` is an accepted alias for `read` (same handler). The returned `task` block carries the `envelope_id` stamped at creation (as `next` already surfaces it), so a task created through `commit-add` on a packed plan reads a non-null `envelope_id` back from `get`.

### exists

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks exists \
  --plan-id PLAN_ID --task-number N
```

### next

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks next \
  --plan-id PLAN_ID \
  [--include-context] [--ignore-deps]
```

A `pending` task with no open step cannot run, so `next` passes over it. When nothing else can run, the answer is `next: null` with `tasks_without_open_step`, one `{number, title, way_out}` row per such task; `way_out` is the call that makes the task runnable (`update --status pending`, or `add-step` for a task without steps). `blocked_tasks` is reported beside it when both exist. `All tasks completed` is never answered while a task is `pending`.

The `next` block surfaces three plan-time cost-sizing fields when they are present on the resolved task record — `cost_size` (T-shirt label `XS`/`S`/`M`/`L`/`XL`/`XXL`), `predicted_cost_tokens` (predicted token magnitude), and `envelope_id` (bin-packer group identifier). They appear as `null` only on tasks created by a path that does not assign them (notably `batch-add`, and tasks created before sizing ran). Among runnable pending tasks a fix task (`origin: fix`) is returned ahead of the pending deliverable tasks whose verification it blocks; number order is preserved within each class, and an `in_progress` task still preempts everything. These fields are an integration surface only; the size label vocabulary, signal weights, and size→token mapping are owned by the central rubric — see [`../phase-4-plan/standards/cost-sizing.md`](../phase-4-plan/standards/cost-sizing.md) and the Cost-Sizing Fields section of [`standards/task-contract.md`](standards/task-contract.md). The phase-5-execute budget-bounded task loop consumes `envelope_id` to run only its assigned envelope group.

### next-tasks

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks next-tasks \
  --plan-id PLAN_ID
```

`ready_tasks` holds only tasks that can run. A `pending` task with no open step is listed in `tasks_without_open_step` instead, with the row `next` reports for it.

### finalize-step

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks finalize-step \
  --plan-id PLAN_ID --task-number N --step N \
  --outcome {done|skipped|failed} \
  [--reason TEXT] \
  [--outcome-task-title TEXT] [--outcome-step-count N] [--outcome-caller TEXT] \
  [--verification-owed] [--verification-complete] \
  [--reversal-verdict-file PATH]
```

The closing call records the reversal verdict and refuses a close whose verdict is missing, stale, a reversal, a check error, or a `not_checkable` decision not recorded as confirmed by reading; the refusal codes and the verdict contract are stated in [`../execute-task/SKILL.md`](../execute-task/SKILL.md) § "Approved-Decision Binding Contract".

### add-step

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks add-step \
  --plan-id PLAN_ID --task-number N --target TEXT --intent INTENT [--after N]
```

### update-step

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks update-step \
  --plan-id PLAN_ID --task-number N --step-number M \
  --intent INTENT --reason TEXT [--finding-id FINDING_ID]
```

### remove-step

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks remove-step \
  --plan-id PLAN_ID --task-number N --step N
```

### rename-path

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks rename-path \
  --plan-id PLAN_ID --old-path PATH --new-path PATH [--include-completed]
```

### qgate-mechanical-checks

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks qgate-mechanical-checks \
  --plan-id PLAN_ID [--no-emit]
```

### pre-commit-verify-freshness

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks pre-commit-verify-freshness \
  --plan-id PLAN_ID
```

### pack-envelopes

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks pack-envelopes \
  --plan-id PLAN_ID --per-envelope-budget-tokens N
```

Deterministically packs the plan's tasks (number order) into budget-bounded execution **envelope groups** under `--per-envelope-budget-tokens`, assigning each task a 1-based `envelope_id`. The packer is a pure Next-Fit-in-task-order bin-packer (`scripts/_tasks_envelope.py`): it sums each task's pre-stamped `predicted_cost_tokens` (from `derive-cost-size`) and never re-derives a cost — the size→token mapping is owned by the central rubric, see [`../phase-4-plan/standards/cost-sizing.md`](../phase-4-plan/standards/cost-sizing.md). A task whose cost alone exceeds the budget lands alone in its envelope (the rubric's "~1 per envelope" XL case). The budget is config-sourced from `plan.phase-5-execute.per_envelope_budget_tokens` by the caller. The output carries `assignments_table` (one `{number, predicted_cost_tokens, envelope_id}` row per task in execution order) and `envelopes_table` (one `{envelope_id, task_count, total_cost_tokens}` row per envelope). The phase-5-execute budget-bounded task loop consumes each task's `envelope_id` to run only its assigned envelope group.

---

## Error Responses

> See [manage-contract.md](../ref-workflow-architecture/standards/manage-contract.md) for the standard error response format.

| Error Code | Cause |
|------------|-------|
| `invalid_plan_id` | plan_id format invalid |
| `task_not_found` | Task number doesn't exist |
| `step_not_found` | Step number doesn't exist in task |
| `invalid_content` | TOON content parsing failed or missing required fields |
| `missing_required` | Required field missing (title, deliverable, domain, profile, skills, steps) |
| `circular_dependency` | Task dependency creates a cycle (detected during `next`) |
| `invalid_outcome` | Step outcome not `done`, `skipped`, or `failed` |
| `task_close_requires_finalize_step` | `update` was asked to set a task `done`; only the closing `finalize-step` does. The message names the call for each open step, or the reset when a step failed |
| `verification_owed_close_requires_complete` | `finalize-step` would close a verification-owed task as `done` without `--verification-complete` |
| `task_infeasible_is_terminal` | `update --status` with another status, or `finalize-step`, on an `infeasible` task; a replacement task carries the work |
| `task_start_sha_not_found` | `--task-start-sha` names no commit in the repository |
| `task_start_sha_not_ancestor` | `--task-start-sha` names a commit that is not an ancestor of `HEAD` |
| `task_start_sha_after_branch_start` | `--task-start-sha` names a commit later than the start of the plan's branch, so the reversal check would miss what was committed in between |
| `task_start_state_unreadable` | `--task-start-sha`, or `--status` on a task that has run before, and the state its baseline is read from cannot be read: `references.json` or its `base_branch`, the base branch itself, or the repository, which is also what tells whether a stored baseline's commit exists |
| `verification_round_requires_reset`, `verification_rounds_unreadable`, `verification_round_limit_unreadable` | `--count-verification-round` cannot count a round; the causes are in [`standards/task-contract.md`](standards/task-contract.md) § "Verification Rounds" |
| `plan_dir_not_found` | Plan directory doesn't exist |

---

## Related

- `manage-solution-outline` — Source of deliverables that tasks reference
- `manage-status` — Plan lifecycle tracking; phase transitions gate task execution
- `manage-config` — Skill domain resolution for task profiles
- `manage-findings` — Q-Gate findings may trigger fix tasks during execution

