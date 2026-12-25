# Landing Analysis: PLAN-LB-221 — A task cannot be closed past the owed-verification hold and the reversal gate

epic: live-blockers
workstream: WS-01
pr: #2185 (https://github.com/cuioss/plan-marshall/pull/2185)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-221.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2185 is merged: merge commit `841bee26add862b6c724b6146dbf4e3e4081b1a7`, parent `41260903e` (#2184). `git show --stat` reads 15 files, +539/-66, against 6 declared: all 6 were touched, and the lane lists the other 9 with a reason each (a help text, three tests that used the same bypass, four documents that closed a task before verification, one new test for D3). PR checks: `verify / conclusion` SUCCESS, CodeRabbit and Sourcery SKIPPED by the `skip-bot-review` label. `review-gate --pr-number 2185` re-read after the merge: 0 threads, 0 body findings, `merge_allowed: true`. The missing bot review is the operator's instruction for this batch and is not a gap.

`inbox landing-check` reports `complete: false` on `total_tokens`, `model` and `effort`, all `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own `git show --stat`.

**Halt-answer provenance:** none to read; a runbook lane has no halt store and the message records no operator question.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Refuse `update --status done` | shipped | `_refuse_close_through_update` and the early return in `cmd_update`, before any field is applied or written (`_tasks_crud.py:763-804`, re-read) |
| 2. Correct the setup tests | shipped | the record is written directly; assertions kept, one strengthened (leaf) |
| 3. Correct the documents | shipped, with one incomplete sentence | both bypass texts are gone, the tier is resolved before the close; the owed clause at `phase-5-execute/SKILL.md:1130` names no fresh verdict (L3-2) |

Spec hypothesis: confirmed by the lane.

## Three-Layer Analysis

Read on three layers by one read-only `execution-context-level-5` leaf for this landing alone, which ran no build and no test. The orchestrator re-read the cited code at `2cb2f4928` (same content as the merge for these files) and ran the shipped `next` on throwaway task files for L3-1.

- **Dispatch:** one leaf; reason: a refusal on the close path can leave a task that nothing closes.
- **Verdict:** no blocker. One major that PREDATES this plan, and four minors. No task state was found that only `update --status done` could leave.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| **L3-1** | 3 | **major, predates the plan** | An owed task whose handed-back build is red and gets a fix task cannot be run again by the documented route. The text says to reset it to `pending`; its steps stay terminal, so after the fix task `next` selects it, finds no open step and answers `next: null`, "All tasks completed". Every pending task ordered after it is hidden too, and `phase-5-execute` treats the null as fatal drift. Way out today: `add-step`, or a repeated `finalize-step` by hand | `execution.md:391` and `phase-5-execute/SKILL.md:1129` (re-read), `_tasks_query.py:233-303` (re-read); reproduced: task 1 owed, reset, all steps done, and task 3 pending gives `next=None`; with one open step in task 1 it gives `next=1` |
| L3-2 | 3 | minor | The sentence added after the last review round tells the orchestrator to repeat the last step with `--verification-complete` and names no fresh reversal verdict. Triage has written to the decision log by then, so the call is refused with `reversal_decisions_changed`. One refused call; the message names the remedy | `phase-5-execute/SKILL.md:1130`, `_cmd_step.py:663-668` (re-read) |
| L1-1 | 1 | minor | The hold can still be passed at step level: `finalize-step` on an owed task with neither owed flag closes it and drops the marker; only the reversal gate applies. No documented route does this, and the spec forbade changing `_cmd_step.py`, so the spec's title promises more than its deliverables | `_cmd_step.py:516-536`, `:686-694` (re-read) |
| L3-3 | 3 | minor | The closing call printed by the refusal does not close the task when several steps are open or a step has failed, and does not mention `--verification-owed` for a task whose build is owed but not marked yet | `_tasks_crud.py:775-788` (re-read) |
| L2-1 | 2 | minor | The control of the document test proves only that the phrase occurs once, and several changed texts have no test | `test_task_close_doc_contract.py` (leaf) |
| L3-4 | 3 | info | The new tier table has no row for a task without a build or for a `resolve` that returns an error | `execute-task/SKILL.md:123` (leaf) |

Confirmed by the leaf: every other close route ends in a close (one step, several, all terminal, owed with `--verification-complete`, a planned failure, a task without commands); other spellings of the status are refused; eight further unchanged documents neither close early nor name the bypass.

**Not shown by reading:** the lane's run results; whether a script outside manage-tasks writes a TASK status; whether further unchanged documents finalize every step before verification.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| ADR-019 | conforms | a status outside the known set writes nothing |
| spec: `_cmd_step.py` and `execution.md` unchanged | conforms | neither is among the 15 files |
| CLAUDE.md Commit Trailer | deviates | not added, because the session's system instructions forbid attribution lines; disclosed by the lane |
| lane: ask the operator when round 3 still lists findings | deviates | the run fixed one nit and merged without asking; disclosed as `budget-exhausted`. That unreviewed fix is L3-2 |

## Metrics and Anomalies

- Tokens unknown. Three self-review rounds, not clear at round 3 (see above); full `verify` green at the merge head (lane, 35982 tests).

## Collisions with plans in flight

- None. PLAN-LB-226 changes `_freshness_crosscheck.py` in the same skill and shares no file.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2185; `landing`; `plan_marshall_plan_id`
- [x] epic.md Decisions entry and an Open Defects entry for L3-1; inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- L3-1 is reported to the operator and staged by no plan (default profile). A fix has to reopen the task's last step when it is reset for a new run, or make `next` select an owed task that was reset; L3-2 sits on the neighbouring line and fits the same plan.
- Outdated since this plan and #2181: the comment at `_cmd_step.py:700-703` and the `--verification-complete` help text.
- OWED: `/apply-changes`.
