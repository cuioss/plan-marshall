# Landing Analysis: PLAN-LB-228 — a reset owed task runs again, and a waiver, an owed close and a recovered baseline rest on evidence

epic: live-blockers
workstream: WS-01
pr: #2202 (https://github.com/cuioss/plan-marshall/pull/2202)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-228.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2202 is merged: merge commit `5e227e105d516b79c7f55fcb91aff237cf8c2f99`, parent `59db361c5` (#2201). `git show --stat` reads 27 files, +2178/-335, against 22 declared: all 14 declared source files and 3 of the 8 declared test files are touched. Not declared: four source files (`_cmd_halt.py`, `_cmd_mark_step.py`, `_task_artifacts.py`, `_tasks_core.py`), one test fixture module and five new test files. PR checks: `verify / conclusion` SUCCESS, CodeRabbit and Sourcery SKIPPED. The PR holds 0 threads, 0 reviews and two bot notices without findings. The missing bot review is the operator's instruction for this plan and is not a gap.

`inbox landing-check` reports `complete: false` on `total_tokens` and `effort`, both `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own `git show --stat`.

**Halt-answer provenance:** none to read; a runbook lane has no halt store. The message records one operator question: after the third self-review round the operator chose to fix the three remaining small findings before the merge. Two of those fixes go beyond the spec (the `infeasible` refusal, the replaced malformed baseline).

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. A reset task is selectable again | shipped | `_reopen_last_step` and `cmd_update` in `_tasks_crud.py`, `cmd_next` in `_tasks_query.py`, `execution.md` § "Consume the triage return", `phase-5-execute/SKILL.md:1129-1130` (all re-read) |
| 2. A waiver rests on a recorded answer | shipped | `_waiver_answer`, `waive_refire_option` and `cmd_loop_back_waive_refire` in `_cmd_loop_back.py`, `_waiver_remedy` in `pre_merge_gate.py` (all re-read) |
| 3. The owed-close recipe is complete | shipped | `execution.md` § "The reversal check of an owed close", referenced from both closes (re-read) |
| 4. A recovered baseline cannot be too late | shipped | `plan_branch_start` and `recovery_baseline` in `_task_artifacts.py`, `_settle_baseline` in `_tasks_crud.py` (all re-read) |

All six Done-when clauses are met. Spec hypotheses: "the red-build path is the only reset" is refuted (the RETRY branches at `phase-5-execute/SKILL.md:1057` and `:1062` reset a task too, through the same call); the other three are confirmed.

## Three-Layer Analysis

Read and run on three layers by one read-only general-purpose agent for this landing alone, in scratch clones with a generated executor: 1223 tests of the changed area pass; the changed test files against the parent's code give 75 failures; 10 of 11 hand-made mutations are caught and the eleventh has no effect. The three printed waiver calls, the five recipe commands and the recovery command were run as printed. The orchestrator re-read the points marked so at `5e227e105`.

- **Verdict:** no blocker and no major from this change. One MAJOR that predates it (L3-1). Layer 2: 1 info. Layer 3: 4 minors, 2 infos.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L3-1 | 3 | major, older than this plan (#1769) | A fix task that is itself owed and whose build is red again stalls the phase. The reopened finding names that fix task as its owner and the task is not done, so the "All owned" branch skips triage and re-dispatches "so the owning fix task is scheduled and runs". Nothing resets the task: it is `in_progress`, owed and without an open step, so `next` passes over it. The no-progress check leaves owed tasks out, so it does not end the rounds either | `execution.md:349-350`, `_tasks_query.py` § `cmd_next`, `triage.md:250` (re-read); `next` null and `loop-exit-guard` `continue` with two owed tasks (run by the agent); that a run follows the prose this way is read, not run |
| L3-2 | 3 | minor | On a plan that commits directly on its base branch the branch start equals HEAD, so the recovery hides a committed reversal without a warning. Phase 5 always creates a feature branch, so a normal plan does not meet it | `_task_artifacts.py` § `plan_branch_start` (re-read; run by the agent) |
| L3-3 | 3 | minor, older | A well-formed baseline that names a missing commit has no way out: the close is refused, `--task-start-sha` refuses because a baseline exists, and a reset keeps it. Needs a pruned commit or another clone | `_tasks_crud.py` § `cmd_update`, `recorded_baseline` (re-read; run by the agent) |
| L3-4 | 3 | minor, older | A reset reopens the last step only, so an earlier `failed` step stays and the task closes as `failed` again. The spec asks for the last step | `_reopen_last_step` (re-read; run by the agent) |
| L3-5 | 3 | minor | The `task_start_state_unreadable` refusals name the cause and no command, and a shallow clone is reported as sharing no commit | `_task_artifacts.py` § `_references_naming_a_base_branch`, `plan_branch_start` (re-read) |
| L3-6 | 3 | info | The gate tells the run to offer one option, and an operator question needs two, so the run adds its own decline option. The decline route is documented | `pre_merge_gate.py` § `_waiver_remedy` (re-read) |
| L3-7 | 3 | info, older | `next` still answers "All tasks completed" while tasks are owed or failed. The spec limits the promise to pending tasks, and `loop-exit-guard` reports the owed ones | `_tasks_query.py` § `cmd_next` (re-read) |
| L2-1 | 2 | info | Three tests the PR body lists as pinning old behaviour fail on the parent, so they prove more than claimed | run by the agent |

**Closed by this landing:** the PLAN-LB-221 major L3-1 and its neighbour L3-2, the PLAN-LB-224 major L1-1 and L3-1, and the PLAN-LB-219 majors L3-1 and L3-2.

**Residues the lane reports**, all six confirmed: a reset `done` task logs no second `[OUTCOME]` or `[ARTIFACT]` line (info); the missing-commit baseline (L3-3); an old `blocked` record without baseline or finished step opens at HEAD (minor, records written before this change only); `phase-6-finalize/SKILL.md:620` names one waiver writer of two (info); the "Write path" row of `task-contract.md` omits the malformed baseline (info); `uv.lock` on main is older than `pyproject.toml`, so every local build rewrites it (minor, not from this plan).

**Not shown:** a live orchestrator following the documents; the gate's own command line past the merge lock; the full suite outside CI.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| ADR-019 | conforms | an unreadable repository state or halt is refused with its own code, never read as a clean answer |
| CLAUDE.md No duplication | conforms | the recipe is stated once, the option label is built by one function |
| CLAUDE.md Commit Trailer | deviates | not added, because the session's system instructions forbid attribution lines; disclosed by the lane |

## Metrics and Anomalies

- Tokens unknown. Four self-review rounds (the fourth at the operator's word), clear at `3c074806d`. 52 builds through the daemon, no fallback. One `verify` failed on an `ensurepip` error while a test helper created its environment, which is the known tool-environment race; it did not repeat.

## Collisions with plans in flight

- None.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2202; `landing`; `plan_marshall_plan_id`
- [x] epic.md: Decisions entry, the two closed Open Defects relocated to `history.md`, L3-1 recorded as a new Open Defect
- [x] inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- L3-1 is reported to the operator and staged by no plan (default profile).
- OWED: `/apply-changes`; the installed bundles do not carry this change yet.
