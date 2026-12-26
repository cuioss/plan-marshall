# Landing Analysis: PLAN-LB-230 — a red fix task runs again, and its rounds have a limit

epic: live-blockers
workstream: WS-01
pr: #2206 (https://github.com/cuioss/plan-marshall/pull/2206)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-230.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2206 is merged: merge commit `f254fe477bcee204b2af3adac8b3719c6cf4f3dd`, parent `6a15481ce` (#2205). `git show --stat` reads 10 files, +924/-26, against 10 declared: all 6 declared source files are touched and none of the 4 declared test files. Not declared: `_tasks_rounds.py`, `marshal-json-reference.md` and two new test files; the message names each with its reason. PR checks: `verify / conclusion` SUCCESS, CodeRabbit and Sourcery SKIPPED. The PR holds 0 threads, 0 reviews and two bot notices without findings. The missing bot review is the operator's instruction for this plan and is not a gap.

`inbox landing-check` reports `complete: false` on `total_tokens` and `effort`, both `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own `git show --stat`.

**Halt-answer provenance:** none to read; a runbook lane has no halt store. The message records one operator question: after the third self-review round the operator chose to fix the open minor finding and run one more round.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. The round limit is real | shipped | `count_round`, `read_round_limit` in `_tasks_rounds.py`, `cmd_update` in `_tasks_crud.py`, `task-contract.md` § "Verification Rounds" (all re-read) |
| 2. The "All owned" branch runs its owner again | shipped as specified; the spec left one path without a limit (L1-1) | `execution.md:351-362`, `:403`, `:409-428`, `phase-5-execute/SKILL.md:1067-1069`, `:1129` (all re-read) |

All Done-when clauses are met. Spec hypotheses: "an existing route of `execution.md` reports a blocked fix task" is refuted by the lane, which added the section "Ending the rounds of a task"; the shared limit reader is confirmed; the executor skew is confirmed by the lane and was not checked here.

**Beyond the spec:** a failed task that owns no finding and has an open step is reset with the counted call; `failed` and `infeasible` owners end the rounds too; an empty queue is no clean exit while a task whose rounds ended holds the phase. The agent ran the first of these and found it safe: `next` returns the owner afterwards.

## Three-Layer Analysis

Read and run on three layers by one read-only general-purpose agent for this landing alone, in scratch clones: 109 tests of the two new files and 103 of the four declared files pass; the new files against the parent's code give 70 failures and 39 passes; 6 of 10 hand-made mutations are caught. All 6 script mutations are caught and all 4 document mutations survive, measured against five `manage-tasks` test files only. The orchestrator re-read the points marked so at `f254fe477`.

- **Verdict:** no blocker. Layer 1: one MAJOR, ordered by the spec. Layer 2: 1 minor. Layer 3: 5 minors, 2 infos.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L1-1 | 1 | major, ordered by the spec | An owner with an open step is dispatched and not reset, and only the reset counts a round, so its rounds have no limit. Route: the build of a fix task outlives the wrapper and is handed back as `running`; the task stays `in_progress`, not owed, with its step open; the build is red; the task runs again, uncounted. The no-progress check exempts exactly that hand-back. The spec orders it ("has an open step is dispatched as today and not reset") and did not see that this drops the count which the old text at least asked for. The PR names the path, not the effect | `execution.md:360`, `:255`, `phase-5-execute/SKILL.md:1123` (re-read); 6 rounds at limit 2 without a counter (run by the agent); that a run follows the prose this way is read, not run |
| L3-1 | 3 | minor | Two owners, one already blocked on entry: "reset nothing" leaves the other one owed without an open step. When the operator goes on without the blocked task, that other task is stalled as before, and the text does not mention it | `execution.md:352`, `:428` (re-read; states run by the agent) |
| L3-2 | 3 | minor, older weakness | `execute-task` tells the leaf to mark a failed verification task `blocked`, while step 11a says to leave the status. Such a task is not named in the work log when an owner ends the rounds, so after the owner recovers the queue reads as cleanly empty with that task never run again. The sweep at the end of the phase still runs | `execute-task/SKILL.md:518`, `phase-5-execute/SKILL.md:1067`, `execution.md:422-424` (re-read; states run by the agent) |
| L3-3 | 3 | minor | A refused counted call (unreadable limit or counter) has no branch: "Otherwise … re-dispatch" is the old stall | `execution.md:362` (re-read; refusal run by the agent) |
| L3-4 | 3 | minor | `execute-task` marks a task `blocked` after its own iterations, and such an owner ends the rounds with none counted, while the contract says a blocked task with a round left is reset | `execute-task/SKILL.md:218`, `execution.md:352`, `task-contract.md` § "Verification Rounds" (re-read) |
| L3-5 | 3 | minor, older, more reachable now | "No clean exit" is prose only: with a task blocked at its limit `loop-exit-guard` answers "clean exit permitted" and `manage-status transition` advances | `_tasks_query.py:480` (re-read); the transition was run by the agent |
| L2-1 | 2 | minor | The document tests check that phrases are present. Turning step 1 around, dropping the `limit_spent` stop or printing a wrong flag stays green | run by the agent |
| L3-6 | 3 | info | The counter is never cleared, so after the operator's uncounted reset the next red build blocks the task at once. The operator text does not say so, and `manage-tasks read` does not show the counter | `_tasks_rounds.py` § `count_round`, `_tasks_query.py` § `cmd_read` (re-read) |
| L3-7 | 3 | info | The limit is checked after the triage, so the last triage can create a fix task that stays `pending` beside its blocked verification task. The new section tells the operator | `execution.md:403`, `:415` (re-read) |

**Closed by this landing:** the PLAN-LB-228 major L3-1. An owed owner without an open step is reset, `next` returns it, and its rounds end at the limit.

**Residues the lane reports:** the uncounted paths (an owner with an open step is L1-1; a red final sweep, the two RETRY resets and a deferred triage stay uncounted, not examined further); a test that compares two digests of the live worktree and fails when a file changes during the run (not examined); the stale `uv.lock` on main (known since PLAN-LB-228).

**Not shown:** a live orchestrator following the documents; what finalize does with a task left `blocked`; the full suite outside CI.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| ADR-019 | conforms | an unreadable counter or limit is refused with its own code and nothing is written |
| CLAUDE.md No duplication | conforms | the rule is stated once in `task-contract.md`, the other documents link to it |
| CLAUDE.md Commit Trailer | deviates | not added, because the session's system instructions forbid attribution lines; disclosed by the lane |

## Metrics and Anomalies

- Tokens unknown. Four self-review rounds (the fourth at the operator's word); the last fixes (`0a8d7e702`) were not reviewed again, which the lane reports as `budget-exhausted`. 26 builds through the daemon by the lane's count, queue waits up to 28 minutes.

## Collisions with plans in flight

- None. PLAN-LB-229 shares no file.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2206; `landing`; `plan_marshall_plan_id`
- [x] epic.md: Decisions entry, the closed Open Defect relocated to `history.md`, L1-1 recorded as a new Open Defect
- [x] inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- L1-1, L2-1 and L3-1 to L3-6 are carried by PLAN-LB-231, staged on the operator's word. L3-7 needs no change.
- Installed: the registered bundle 0.1.2345 carries this change and PLAN-LB-228, and `manage-tasks update --help` through the executor of the main checkout shows the new option. The executor file itself is still the one of 2026-12-18. Sessions started before the install keep the old skill texts until they are restarted.
