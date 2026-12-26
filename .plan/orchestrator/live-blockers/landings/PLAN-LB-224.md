# Landing Analysis: PLAN-LB-224 — the re-fire waiver has its own route

epic: live-blockers
workstream: WS-01
pr: #2189 (https://github.com/cuioss/plan-marshall/pull/2189)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-224.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2189 is merged: merge commit `55a0732284bdde29faa686f37b921330b895acba`, parent `4f764c64b` (#2191). `git show --stat` reads 9 files, +895/-19, against 7 declared: all seven were touched (the hypothesised test file under its proposed name), plus `test_refire_waiver_readers.py` (the second writer is named there) and the new `test_pre_merge_gate_waiver_remedy.py`. `_cmd_mark_step.py` is unchanged, as the spec demands. PR checks: `verify / conclusion` SUCCESS, CodeRabbit and Sourcery SKIPPED by the `skip-bot-review` label. `review-gate --pr-number 2189` re-read after the merge: 0 threads, 0 body findings, `merge_allowed: true`. The missing bot review is the operator's instruction for this batch and is not a gap.

`inbox landing-check` reports `complete: false` on `total_tokens`, `model` and `effort`, all `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own `git show --stat`.

**Halt-answer provenance:** none to read; a runbook lane has no halt store and the message records no operator question.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. A waiver verb that closes nothing | shipped | `loop-back waive-refire`, `_cmd_loop_back.py` § `cmd_loop_back_waive_refire`, § `_record_operator_waivers` (re-read) |
| 2. The merge gate names the verb | shipped | `pre_merge_gate.py` § `_waiver_remedy`, `branch-cleanup.md` (re-read) |
| 3. Document the verb | shipped | `manage-status/SKILL.md` § loop-back waive-refire (re-read) |

Spec hypothesis: confirmed with a limit. In a source checkout an executor that was not regenerated still dispatches a valid call; only its argument check lacks the new verb.

## Three-Layer Analysis

Read on three layers by one read-only `execution-context-level-5` leaf for this landing alone. By reading: no build, no test run, no write. The orchestrator re-read the verb, the close, the gate's refusal, the merge authorization's check and the push gate at `16affe78c`.

- **Verdict:** no blocker, one major (a gap in the spec, not a deviation from it), 5 minors, 1 info.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L1-1 | 1 | major | The verb takes no proof that the operator answered. Any non-blank `--rationale` at the current head waives every named `done` review there, and the log then says "Operator waived". `merge-authorization grant` demands the selected option and `--build-verdict-override` a recorded answer. `loop-back close --waive-refire` asks for as little, but only at the head its closed step was validated at. Three texts forbid use without the operator's answer; nothing enforces it. The spec asked only for documentation | `_cmd_loop_back.py` § `cmd_loop_back_waive_refire`, `_cmd_merge_authorization.py:158-213` (re-read) |
| L3-1 | 3 | minor | The printed command runs with its literal `{rationale}` and is stored as the reason. Makes L1-1 easier to reach | `pre_merge_gate.py` § `_waiver_remedy`, the blank check (re-read) |
| L3-2 | 3 | minor | A worktree directory that exists and has lost its `.git` is read as the main checkout's HEAD, against the docstring. The gate's own head read has the same weakness | `_cmd_loop_back.py` § `_worktree_head`; `git_head` itself by the leaf |
| L3-3 | 3 | minor | With one waivable and one not waivable step the message offers the waiver as a full alternative; the next merge call refuses again for the other step | `pre_merge_gate.py` § `_waiver_remedy` (re-read) |
| L3-4 | 3 | minor | The message says "re-run this merge", `branch-cleanup.md` says to re-enter the barrier; followed literally the merge meets `merge_lock_not_held`. Older wording | leaf |
| L3-5 | 3 | minor | A waived `pre-push-quality-gate` is still refused by the push gate, which never reads a waiver. Older reader gap | `_push_gate.py` § `head_gate_refusal` (re-read) |
| L3-6 | 3 | info | A decision line that failed to be written is not written by a repeated call, because the waiver is unchanged then. The basis stays on the record | `_cmd_loop_back.py` (re-read) |

Confirmed by the leaf: a waiver is recorded only for `done` steps at the full current head, all steps or none; the gate honours it only at an equal head; `loop-back close` keeps its review-round exemption and its behaviour; the head check `close_head_not_validated` is untouched.

**Not shown by reading:** the lane's run results; the HEAD resolution end to end, because every test that calls the verb replaces the plan-context resolver (disclosed by the lane).

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| ADR-019 | conforms | an unreadable HEAD is refused as `worktree_head_unreadable` |
| CLAUDE.md Commit Trailer | deviates | not added, because the session's system instructions forbid attribution lines; disclosed by the lane |

## Metrics and Anomalies

- Tokens unknown. Two self-review rounds. One CI failure on the way (two mypy errors in test helpers): the lane's split gate does not type-check `test/`, only `verify` does. PLAN-LB-227 met the same.

## Collisions with plans in flight

- None.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2189; `landing`; `plan_marshall_plan_id`
- [x] epic.md Decisions entry; Open Defects entry for L1-1; inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- L1-1 is put to the operator. Fix direction: demand the operator's selected option, as `merge-authorization grant` does, and refuse the unreplaced placeholder (L3-1). Nothing staged (default profile).
- Disclosed residue: `_cmd_mark_step.py:230-232` and `phase-6-finalize/SKILL.md:620` name `loop-back close` as the only writer of the waiver.
- OWED: `/apply-changes`.
