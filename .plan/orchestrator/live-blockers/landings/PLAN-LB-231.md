# Landing Analysis: PLAN-LB-231 — leftovers of planning and execution, and the residue of a test run

epic: live-blockers
workstream: WS-01
pr: #2215 (https://github.com/cuioss/plan-marshall/pull/2215)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-231.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2215 is merged through the merge queue: merge commit `7c078c214714951a07436d2ce7df8f1709efbda4`, parent `68c2e3fe7` (#2213). The merge holds 68 files, +5881/-481, against 42 declared. Not declared: ten source and document files (`manage-solution-outline/SKILL.md` and `manage-solution-outline.py`, `_cmd_lifecycle.py`, `_cmd_pre_commit_verify_freshness.py`, `_freshness_crosscheck.py`, `detect-change-type.md`, `phase-5-execute/standards/workflow.md`, `plan-orchestrator/SKILL.md` and `workflow/orchestrate.md`, `planning-compliance.md`), `test/conftest.py` and other test files. Each source file belongs to a deliverable. PR checks: `verify / conclusion`, `verify / verify`, `verify / gate`, dependency review and generate check SUCCESS; CodeRabbit and Sourcery SKIPPED. `review-gate` reads 0 threads and 0 findings. The missing bot review is the operator's instruction for this plan and is not a gap.

`inbox landing-check` reports `complete: false` on `total_tokens`, `model` and `effort`, all `unknown`: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own.

**Halt-answer provenance:** none to read; a runbook lane has no halt store. The message records one operator question: a changed `uv.lock` in the main checkout was discarded on the operator's selection; it was identical to the merged one.

## Deliverable Fidelity vs Spec

The lane reports 8 of 8 implemented and counts 4 as done (D1, D2, D3, D5), because D4, D6, D7 and D8 each have a test that was never seen failing.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Every round of a fix task is counted | shipped with a gap (L2-1): one document still has the leaf set `blocked` | `execution.md:354-367`, `:422-446`, `_tasks_query.py:167` (leaf); the gap re-read |
| 2. A blocked task holds the phase | shipped | `_tasks_query.py:449`, `:474-491`, `_cmd_lifecycle.py:1816-1819` (leaf); the two refusal codes re-read |
| 3. A planned failure is accepted only for the planned tests | shipped, as document rules | `breaking-refactor-task-split.md:45-52`, `triage.md:88-90` (leaf) |
| 4. An owed close and stuck records | shipped | `_cmd_step.py:113-134`, `_task_artifacts.py:178-228` (leaf) |
| 5. A test run leaves nothing behind | shipped | `_target_tree_generation.py` (re-read), `test_close_reads_own_repository.py` (leaf) |
| 6. An envelope is recovered without a new compose | shipped | `_tasks_crud.py:229-286` (leaf) |
| 7. Lists and dependencies are read completely | shipped, with one reader effect (L3-2) | `_plan_parsing.py:392-447` (leaf), `epic_spec_parser.py:1085-1120` (re-read) |
| 8. Free text is safe in the shell | shipped in part (L2-2): the check covers eight documents | `test_shell_safe_free_text.py:41-50` (leaf); the open places re-read |

Spec hypotheses: that `infeasible` can record the operator's decision is confirmed; that Dependabot's `uv` ecosystem takes the cooldown keys cannot be shown by reading.

## Three-Layer Analysis

Read on three layers by one read-only leaf (level 5) for this landing alone. No build and no test was run. The orchestrator re-read the points marked so at `7c078c214`; the others are leads.

- **Verdict:** no blocker, no major. Six minors and one info; L2-1 and L3-1 are one gap, seen from the spec and from the documents.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L2-1 / L3-1 | 1 to 3 | minor | The base contract of the leaf still prints `manage-tasks update … --status blocked` after the last failed iteration. A leaf that follows it blocks the task with no round counted, and the operator is asked before any retry. Low likelihood: the leaf has the right rule in `execute-task/SKILL.md` and reaches this text only by its link. The run stops visibly and nothing is lost, so this is no major. The spec did not name the place | `ref-workflow-architecture/standards/execute-task-skills.md:207-212` (re-read) |
| L3-3 | 3 | minor | The sweep that should find such a place matches prose only, not a printed command, and is green while the line above exists | `test_owned_failure_rounds.py:128-131` (re-read) |
| L3-2 | 3 | minor | A dependency without a separator on a line directly below other text, or in a table row, reads as no dependency; before it read as unreadable. Low likelihood, the template writes `- Depends on:` | `epic_spec_parser.py:1098-1100`, `:1109-1120` (re-read) |
| L3-4 | 3 | minor, tests only | The lock around the shared generation is released although a surviving grandchild may still write. Very low likelihood | `_target_tree_generation.py:118-138` (re-read) |
| L3-5 | 3 | minor | The reference list of refusals that are never resolved automatically lacks the two new codes | `phase-handshake.md:82` against `_cmd_lifecycle.py:71-84` (re-read) |
| L2-2 | 2 | minor | Three commands still put free text in double quotes, so a backtick in an error text is run by the shell | `phase-5-execute/SKILL.md:305`, `:1521`, `execute-task/SKILL.md:256` (re-read; the leaf named two of the three) |
| L3-6 | 3 | info | A note nested below `- Command:` or the last metadata bullet joins its value; an import error at collection counts as a complete planned failure, as the spec asks; two leftover phrases on `infeasible` | `_plan_parsing.py:382-385`, `breaking-refactor-task-split.md:45-46`, `execute-task/SKILL.md:50-51` (leaf) |

**Closed by this landing:** the PLAN-LB-230 major L1-1 (the rounds of a fix task with an open step had no limit) and its findings L2-1 and L3-1 to L3-6, except the one place in L2-1 / L3-1 above.

**Residues the lane reports:** the detector of L2-2; the parser check skips optional groups, the second member of alternatives, and three scripts; the continuation line of L3-2; deliverable 3 lives in documents only.

**Not shown:** that each test of D4, D6, D7 and D8 fails without its change; that a full run in a fresh worktree leaves `git status` clean; a live orchestrator following the documents.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| ADR-019 | conforms for unreadable records, deviates in L3-2 | `_invariants.py:1285-1322` (leaf); `epic_spec_parser.py:1098-1120` (re-read) |
| CLAUDE.md No duplication | conforms | the quoting rule and the planned-failure conditions have one home each |
| Shell-safe free text | deviates in L2-2 | see above |
| CLAUDE.md Hard Rules | deviates, disclosed by the lane | one `git grep`, one `git log -L`, several by sub-agents; the `git restore` of `uv.lock` was the operator's selection |

## Metrics and Anomalies

- Tokens unknown. Three self-review rounds, the last with nothing open. About 45 builds by the lane's count, queue waits 5 to 12 minutes, five context compactions.

## Collisions with plans in flight

- PLAN-LB-232, not predicted by the gate: both plans changed the two bounds in `test/plan-marshall/script-shared/test_conftest_loader_contract.py`, and neither spec declares the file. Main has 0.08 and 0.13, the branch of 232 had 0.07 and 0.12 at `0f2e71845`. `git merge-tree` shows this one conflict and no other. The run of 232 resolves it by the ratio measured on the merged tree.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2215; `landing`; `plan_marshall_plan_id`
- [x] epic.md: Decisions entry, the closed Open Defect relocated to `history.md`, no new Open Defect
- [x] inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- No plan is staged for the minors. They join the next plan that works on the same files, on the operator's word.
- `/apply-changes` is owed by the operator for this landing and for #2214, then a restart of the sessions started before it.
