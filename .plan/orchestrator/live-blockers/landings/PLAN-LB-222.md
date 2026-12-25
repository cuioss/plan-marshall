# Landing Analysis: PLAN-LB-222 — A handed-back build whose only failures are the planned ones closes the owed task

epic: live-blockers
workstream: WS-02
pr: #2181 (https://github.com/cuioss/plan-marshall/pull/2181)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-222.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2181 is `merged` through the CI abstraction: merge commit `a2200156b1bd3885cdc960b9a727b2a6520662bb`, parent `22edc40f6`. `git show --stat` reads 4 files, +270/-9, against 3 declared: all 3 were touched, plus `manage-tasks/SKILL.md` (one sentence that the change made false; declared by the lane, and correct). PR checks: `verify / conclusion` SUCCESS, CodeRabbit and Sourcery SKIPPED by the `skip-bot-review` label. `review-gate --pr-number 2181` re-read after the merge: 0 threads, 0 body findings, `merge_allowed: true`. The missing bot review is the operator's instruction for this batch and is not a gap.

`inbox landing-check` reports `complete: false` on `total_tokens`, `model` and `effort`, all `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The session states its model as claude-opus-5-6. The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own `git show --stat`.

**Halt-answer provenance:** none to read; a runbook lane has no halt store and the message records no operator question.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Apply the exception when the orchestrator evaluates a handed-back build | shipped | the `error` row tests the cited conditions before triage and names the close (`execution.md:444`, re-read); procedure at `:458-473` (re-read). Neighbouring passages corrected at `:395`, `:433`, `:443`, `:454` |
| 2. The exception's section names both evaluators and denies a green gate | shipped | `breaking-refactor-task-split.md` § (c), "Who evaluates them" and "A build closed this way is not a green gate" (re-read); the three conditions are unchanged |
| 3. Pin the contract with a test | shipped, with weak controls | `test_owed_build_planned_failure.py` (re-read): the document pins and the two behaviour tests can fail; the 23 `…_losing_one_element_is_reported` controls cannot (L2-1) |

Spec hypotheses: H1 (the deadlock) confirmed. H2 (`errors[]` is the failing set) refuted in part by the lane, and the procedure reads the raw test log instead.

## Three-Layer Analysis

Read on three layers by one read-only `execution-context-level-5` leaf for this landing alone. By reading: no build, no test run, no write. Points marked "re-read" were read again by the orchestrator at `47ca0fa64`; every other point is an unverified lead.

- **Dispatch:** one leaf; reason: the change is a procedure whose every step must agree with the scripts it drives.
- **Verdict:** no blocker, no major. Layer 1: 1 minor. Layer 2: 2 minors. Layer 3: 3 minors.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L1-1 | 1 | minor | The reported deadlock is gone for named test failures and remains for a break that names no test. Input: the implementation removes a symbol a test imports at module top, or changes a Java signature so the tests no longer compile. Such a failure has no test identity, so the row triages and the dependent test task stays blocked. The spec ordered this edge; it is remaining scope, not an implementation error | `execution.md:444`, `_pyproject_cmd_parse.py:614-625` (re-read) |
| L2-1 | 2 | minor | The 23 removal controls delete a phrase with `str.replace` and assert it is missing. They also pass when the document never had it, so they guard the helper and not the documents. The lane's "each new test has a matched control: met" is overstated | `test_owed_build_planned_failure.py`, three parametrised controls (re-read) |
| L2-2 | 2 | minor | No test pins the three boundary conditions, on which the edges "outside the set", "missing edge" and "missing test task" rest. Deleting a condition leaves the file green | `_SECTION_ELEMENTS` (re-read) |
| L3-1 | 3 | minor | A build that stopped early counts as a complete failing set. Input: a multi-module Maven reactor whose first module fails only on planned tests; no `--fail-at-end`, so later modules never run, and the task closes. Bounded by the test task's own run and the end-of-phase gate. The leaf's half has the same gap | `execution.md:462`, `_maven_cmd_discover.py:1284-1291` (re-read) |
| L3-2 | 3 | minor | Triage is told to spare the planned tests only when it runs for another owed task of the same build. With one owed task, the planned failures plus one regression, nothing says which failures are planned, so triage may create a fix task for tests the blocked test task owns | `execution.md:463` (re-read); the triage input table has no field for it (`verification-feedback.md:29-36`, re-read) |
| L3-3 | 3 | minor, pre-existing | The leaf's own rule "a red narrow unit is a failure of this gate: fix it before going further" has no planned-failure exception, so a leaf that runs the pinned tests as narrow units tries to repair them and never reaches the hand-back | `execute-task/SKILL.md:325` region (re-read) |

Confirmed: the owed close as written succeeds (`_cmd_step.py`, re-read); the decision-log line does change what a stored verdict is bound to (`_approved_decisions_digest`, re-read); a red build cannot satisfy the end-of-phase gate (leaf).

**Effect on PLAN-LB-219 L3-1** (the owed-close recipe names no source for `{decisions_file}` and omits `--confirmed-reading`): the new close always needs a fresh check, so it meets that gap more often than the `success` row. An approved decision without a recorded check is refused with `reversal_not_checkable_unconfirmed` until the check is re-run with the flag; decisions kept only in prose drop out silently (leaf). This raises the weight of the open grading question on L3-1.

**Not shown by reading:** whether a triage run really duplicates the planned work, or honours a hint that has no declared field.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| CLAUDE.md Documentation Standards | conforms | conditions are cited, not restated |
| CLAUDE.md Commit Trailer | deviates | not added, because the session's system instructions forbid attribution lines; disclosed by the lane |
| ADR-019 | deviates | modules the build never ran are not treated as unobserved (L3-1) |
| pytest-testing, a test can fail for the reason it names | deviates | L2-1 |
| spec: conditions not widened, close script unchanged | conforms | no script file touched |

## Metrics and Anomalies

- Tokens unknown. Three self-review rounds, all findings handled; full `verify` green on the merge head (lane, 35818 tests).
- Build queue waits up to 1484 s, because several sessions were building.
- Lane process: 14 read-only shell file reads and one skipped lane re-read, disclosed.
- One setup error on the first test run in a fresh worktree (`Text file busy` on the `.pyprojectx` Python), which did not recur; likely two test workers bootstrapping `./pw` at once (lane, unverified).

## Collisions with plans in flight

- `manage-tasks/SKILL.md` was not declared and is also changed by the running PLAN-LB-221, in the same file but another passage. One shared file; 221 merges `main` before its own merge.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2181; `landing`; `plan_marshall_plan_id`
- [x] epic.md Decisions entry; inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- Nothing staged (default profile). L1-1, L3-1, L3-2 and L3-3 are one theme, the planned-failure exception, and would be one small plan on the operator's word.
- The script help at `manage-tasks.py:335-339`, `:350` and the comment at `_cmd_step.py:511-512` still say the close follows a green build (minor; 221 is open in that area).
- OWED: `/apply-changes`.
