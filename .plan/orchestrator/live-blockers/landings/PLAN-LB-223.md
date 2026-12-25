# Landing Analysis: PLAN-LB-223 — A review step is recorded done only for a head a closing review round examined

epic: live-blockers
workstream: WS-01
pr: #2182 (https://github.com/cuioss/plan-marshall/pull/2182)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-223.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2182 is `merged` through the CI abstraction: merge commit `47ca0fa648651a63b454fe07bf5e4ba204934403`, parent `a2200156b` (#2181). `git show --stat` reads 7 files, +805/-4, against 6 declared: all 6 were touched, plus `test_loop_back_outcome_outcome.py` (8 lines of setup, which the spec's second hypothesis allowed). PR checks: `verify / conclusion` SUCCESS, CodeRabbit and Sourcery SKIPPED by the `skip-bot-review` label. `review-gate --pr-number 2182` re-read after the merge: 0 threads, 0 body findings, `merge_allowed: true`. The missing bot review is the operator's instruction for this batch and is not a gap.

`inbox landing-check` reports `complete: false` on `total_tokens`, `model` and `effort`, all `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The harness environment names claude-opus-5-6. The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own `git show --stat`.

**`deliverables_done=0` is a counting effect, not missing work.** All three deliverables are implemented and wired (re-read). The spec carries one Done-when for the whole plan, and its last clause asks that every new test fails without the change and has a matched control; a control passes before the change by definition, so the clause cannot be met as written. That is a spec defect of the orchestrator (L1-1), and the lane was right to report it.

**Halt-answer provenance:** none to read; a runbook lane has no halt store and the message records no operator question.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Record the round | shipped | `run_validate` records kind, head, `may_close` and digest for every call, in a `finally`, with the head read before grading (`review_support.py:424-475`, re-read); `round_recorded`, `round_head`, `round_record_error` in the answer |
| 2. Require the round | shipped | `_review_round_tie.py` with four refusal codes, called from one place before any write (`_cmd_mark_step.py:2066-2072`, re-read); `--force` does not waive it |
| 3. Keep the operator's close working | shipped | `is_operator_close` needs the override facts and a namespace without `func` (re-read); `cmd_loop_back_close` builds such a namespace (`_cmd_loop_back.py:1009-1026`, re-read) and is the only in-process caller in `marketplace/bundles` (searched by the orchestrator); documented in `manage-status/SKILL.md` |

Spec hypotheses: both confirmed.

## Three-Layer Analysis

Read on three layers by one read-only `execution-context-level-5` leaf for this landing alone. By reading: no build, no test run, no write. Points marked "re-read" were read again by the orchestrator at `47ca0fa64`; every other point is an unverified lead.

- **Dispatch:** one leaf; reason: a new refusal on the finalize path can block every plan, so each normal route to the stamp had to be traced.
- **Verdict:** no blocker, no major. Layer 1: 1 minor. Layer 2: 2 minors. Layer 3: 2 minors, 2 infos. No normal finalize path was found that the check blocks for good.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L1-1 | 1 | minor | The Done-when clause "each new test fails without the change and has a matched control" contradicts itself: a control must pass before the change | spec, Done-when |
| L2-1 | 2 | minor | The write-failure edge is tested only with an absent `status.json`; the arm where `record_integrity` returns false (lock timeout, failed write) has no test | `test_review_support.py` § `test_a_round_that_could_not_be_recorded_is_reported` (re-read) |
| L2-2 | 2 | minor | `_graded_head` is not tested for a plan without a worktree or for a symlinked root; both work by reading | `test_review_support.py` (leaf) |
| L3-1 | 3 | minor | A plan without a worktree whose `.plan/local` sits in a subdirectory of the git repository records every round at head `unknown`, so `done` is always refused and only `loop-back close` ends the review. Whether that layout is supported is not shown by reading | `review_support.py:424-440` (re-read) |
| L3-2 | 3 | minor | The review workflows mark earlier findings `taken_into_account` before the `mark-step-done` call that can now be refused, so a refusal leaves them resolved with no `done` recorded. The order is older than this change; the refusal is a new way to reach it | `code-review.md:473-515` (re-read), `functional-review.md:503-517` (leaf) |
| L3-3 | 3 | info | When a record write fails, an older closing record at the same head survives a later non-closing round and still admits `done`; `round_recorded: false` is published and no workflow document reads it | `review_support.py:453-475` (re-read) |
| L3-4 | 3 | info | The recorded digest has no reader; the refusal checks kind, head and `may_close` | `_review_round_tie.py` (re-read) |

Confirmed by the leaf: recorded and claimed heads have the same form; `validate` runs before the stamp in both workflows; a commit between the two leads to another round and not to a dead end; the item 5f re-stamp does not reach the review steps; `record_integrity` merges named keys under the lock (re-read), so freeze, seal and round do not overwrite each other.

**Not shown by reading:** every run result. The leaf could not search the whole repository; the orchestrator did, and only the two review workflow documents contain a `--step` stamp of a review step.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| ADR-019 | conforms | absent, unreadable and unknown records, and a missing claimed head, are all refused |
| CLAUDE.md Documentation Standards | conforms | `manage-status/SKILL.md`, "Review-round tie" |
| CLAUDE.md Commit Trailer | deviates | not added, because the session's system instructions forbid attribution lines; disclosed by the lane |
| spec: build-verdict tie unchanged, own module, one call site | conforms | diff re-read |

## Metrics and Anomalies

- Tokens unknown. Three self-review rounds, clear at round 3; full `verify` green on the merge head (lane, 35836 tests).
- Lane process: 12 shell reads, one heredoc append in its own worktree and one `git commit -a` whose file list was checked, all disclosed.
- Sourcery's monthly free allowance is used up until 1 January 2027 (its own notice, as relayed by the lane).

## Collisions with plans in flight

- None. PLAN-LB-224 shared only `manage-status/SKILL.md` and was not started; its spec now names the exemption it must not break.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2182; `landing`; `plan_marshall_plan_id`
- [x] epic.md Decisions entry; inbox message archived; row and spec archived; view and anchor updated
- [x] PLAN-LB-224 spec: constraint on the `loop-back close` route added, the overlap note updated

## Follow-Ups

- Nothing staged (default profile). Known residue of the lane, all minor: a commit that lands between reading the diff and `validate` is recorded as the reviewed head; the two review workflow documents do not describe the `review_round_*` refusals or `round_recorded: false`; some help texts and comments outside the surface name only the digests; `skipped` on a review step is not tied to a round.
- The self-contradicting Done-when clause (L1-1) is in the specs of 220 to 227; it is corrected in the staged ones (224 to 227) with this reconciliation.
- OWED: `/apply-changes`; until it runs the installed copies do not carry the check.
