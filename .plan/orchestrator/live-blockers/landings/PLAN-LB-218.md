# Landing Analysis: PLAN-LB-218 — Both review steps' tests read the shared rubric, and a retired self-review step id migrates onto both review steps again

epic: live-blockers
workstream: WS-01
pr: #2157 (https://github.com/cuioss/plan-marshall/pull/2157)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-218.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2157 is `merged` through the CI abstraction: merge commit `5f3341698ca9d9039e88b60cc6061a6256c34cda`, parent `01ab1ee06` (the #2159 ledger land), head branch `fix/lb-218-review-rubric-test-reads-and-retired-self-review-migration`. `git show --stat` reads 9 files, +1009/-41, against 4 declared: three declared files were touched, `test_sync_defaults.py` was not (the D2 tests went into a new sibling module, `test_sync_defaults_retired_review_step.py`), and six files beyond the declared set are explained by the deliverables: `manage-config/SKILL.md` (documents the table), `workflow/functional-review.md` (the D1 body edit the spec's Dependencies section permits), `plugin-doctor/references/rule-catalog.md` and `test_analyze_shim_marker.py` (the SHIM marker recall figures), the new D2 test module and the shared `_review_contract_scanners.py`. The lane's progress file (`.plan/temp/rb-lb-218-…/progress.md`) matches the message: D1 `6af19fd33` (tests `1277e3db4`), D2 `342ec15ef` (tests `11a80c0ff`), figures `b8176c019`, review fixes through `d5de1df02`, merge queue run `50020860118`. `review-gate --pr-number 2157` re-read at the merged PR: 0 unresolved threads, 0 body findings, `review_body_findings_handled_complete: true`, `merge_allowed: true`, `reason: all_handled`. The guard-log line the message cites (`.plan/temp/guard.log:1350`, `rule=R5`, `python3 .plan/execute-tool … ci checks wait --pr-number 2157`, 2026-12-17T08:11:31Z, a mistyped executor path) reads exactly as stated. It is a runbook-lane message from harness `opencode`, model `deepseek-v4.1-flash/high`, effort `high`.

`inbox landing-check` reports `complete: false` on `total_tokens` alone, `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured` (neither side supplied), so the declared-versus-realized comparison above is the orchestrator's own `git show --stat`. The message gives the shim test path as `test/plan-marshall/plugin-doctor/`; the diff stat abbreviates it and the leaf reads `test/pm-plugin-development/plugin-doctor/` (a narrative path slip, not a footprint defect).

**Halt-answer provenance:** none to read. A runbook lane has no halt store. The lane's two operator questions were question-tool selections (re-enqueue the dequeued head, then enqueue the final head), not halt answers, and the message records no halted step. Nothing is flagged.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Make each review step's contract test read the shared rubric | shipped-modified, objective partly unmet | the tests read the rubric, pin the only-place sentence (`test_functional_review_contract.py:519`, leaf: the control flips on the one variable) and fail loudly on an absent or renamed section. The step body still restates rubric § 2's weakened-test rules and the detector does not catch it (L2-1, re-read), and the edit that cited the rubric deleted a record it still claims to carry (L2-2, re-read) |
| 2. Migrate a retired `pre-submission-self-review` step id onto both review steps | shipped-modified | `RETIRED_STEP_KEY_EXPANSIONS` (a companion table, chosen over extending the one-to-one table) expands the bare and the prefixed retired form onto functional-review then code-review at the retired key's position (`_cmd_sync_defaults.py:149-164`, re-read); the retired entry's `lane` is carried, a present canonical keeps its own position and knob block, the pass is idempotent (leaf). The lane drops part of the historical behaviour and states which (the PR body): two consequences are L3-1 and L3-2 |

## Three-Layer Analysis

The landing was read on three layers by one read-only `execution-context-level-5` leaf, dispatched for this landing alone as the dispatch rule requires for every full ship. The orchestrator re-read the points marked "re-read" at the checkout HEAD `d8a83ed53` (it differs from the merge only by the two later plans' files, none of them touching these); every other point is an unverified lead. The reading is by reading: no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing, dispatched together with the 216 and 217 leaves — reason: the change spans a config-migration script, a shared test scanner, a workflow document and three test modules whose statements must agree with the code.
- **Verdict:** layer 1 findings (1 minor, infos); layer 2 findings (**2 majors**, 6 minors, infos); layer 3 findings (**0 majors**, 4 minors, infos). No blocker. Both layer-2 majors are deliverable-1 defects: the step body keeps restating the rubric, and one record was lost.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | Every spec premise holds at the parent: the only-place sentence is at `review-rubric.md:10`, the blocking labels at `:35` and `:56`, the migration and its test were deleted at `f5d661d87`, the table at `_cmd_sync_defaults.py:60-63` maps one id to one id | checked | confirms | `review-rubric.md:10`, `:35`, `:56`, `_cmd_sync_defaults.py:60-63` (leaf) |
| L1-2 | The spec hypothesis that the blocking line reads as a distinguishing clause holds only for bold-labelled bullets: rubric § 2 bullets 1 and 2 carry no bold label, so their "clause" is the whole first sentence, which is matching prose by wording, the thing the spec asked the outline to avoid | checked | refutes | `_review_contract_scanners.py:294` (leaf) |

**Layer 1 verdict:** findings — 1 minor. Layer-1 verdicts are not persisted onto the spec: it is archived in this same reconciliation.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `_review_contract_scanners.py`, `workflow/functional-review.md` | the real-body tests fail before the rewrite and pass after, and the citing-body versus citing-plus-bullet controls differ in one variable (`test_functional_review_contract.py:538`, `:557`, leaf). **L2-1** `functional-review.md:302` still states "A declared removal is accepted, and an undeclared one blocks until an operator accepts it", "Both key the accepted set by what the entry NAMES" and "A declaration without a count decides a removal only", and `:300` states the four-case loss rule and "raises each as a `weakened_test` blocking finding"; `review-rubric.md:42` carries the same sentences (re-read both). The detector's clause for that bullet is only the bold label "weakened existing test", which these passages never use, so the restatement passes every test (leaf); the lane reports D1 met. **L2-2** the rewrite of `:91` keeps the sentence "this document records … the rejection of `verify-first` (operator decision on PLAN-LB-70 D3e)", but the diff deletes the only text that recorded it ("`verify-first` … is not a path, because it would record a pre-fix evidence run as a second acceptance route"), and a search of the phase-6-finalize skill tree finds it nowhere else (re-read): a false self-report in a document readers act on, and an operator decision lost from the tree. **L2-3** operational details the rubric does not carry were dropped from the same bullets (`criteria-authorize` refuses an empty decision and a criterion the snapshot did not freeze, the next `run_validate` stops reporting the criterion, `--decision-type` defaults to `rewrite`, a delta round may carry retired-row grades forward) while the narrative says details were retained (leaf; the diff re-read shows the deletions) | `functional-review.md` explained as the D1 edit | partly |
| 2 | `_cmd_sync_defaults.py:149-164` (re-read) | end-to-end tests drive `cmd_sync_defaults` with a real write and re-read, the bare case reaches materialization, re-runs are idempotent, controls differ in the retired key alone (leaf). **L2-4** only canonical-before-retired order is tested; retired-before-existing-canonical and non-dict retired entries have no test (leaf). **L2-5** `test_sync_defaults_refuses_an_unreadable_config_without_writing` exercises only the existing JSON refusal and passes with D2 removed (leaf) | the new sibling module, `manage-config/SKILL.md`, `rule-catalog.md` and `test_analyze_shim_marker.py` explained | partly |

**Layer 2 verdict:** findings — 2 majors (L2-1, L2-2), 4 minors (L2-3 to L2-5 and the detector's paraphrase gap L2-6), infos. L2-6: the "partial restatement" control is not partial (its input equals the extracted clause with the backticks and `(§ 4)` stripped), the lane's own `:91` paraphrase passes because it carries no extracted clause, and a rubric rewording can silently shrink the clause set because the tests assert only that it is non-empty (`test_functional_review_contract.py:573`, `:541`, `_review_contract_scanners.py:302`, leaf). Not shown by reading: the failing-run claims (`test-first`) and the shim recall figures (29 anchors, 4 detected) need a harness run.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `_cmd_sync_defaults.py:152` (re-read) | a retired entry that is not a dict (`"off"`, null, a list), or a retired entry disabled by the step-owned `self_review: never` with no lane | the carried knob block becomes `{}` and both canonicals are added, then materialization fills the effective lane (`standard`); the discarded value is not reported, so an operator opt-out is reversed toward more review, and under ADR-019 an unread value is replaced rather than refused. The historical report listed the dropped params; the PR states the drop (leaf) | minor |
| L3-2 | `_cmd_sync_defaults.py:217-231` (re-read) | a retired id in `removed_steps` while a pre-fix `sync-defaults` deep-merge had already seeded both successors | the removal is dropped ("dropped: successor already present"), discarding recorded operator intent that a machine back-fill cannot be told apart from; the one-to-one rename path does not filter present successors, so the two tables apply different policies (leaf) | minor |
| L3-3 | `_review_contract_scanners.py:299` (leaf) | a legitimate passage of a step body that mentions "frozen record" or "unrequested change" beside "blocking" or "advisory" | the bold labels become two-word clauses and the detector flags the passage as a restatement; the rewrite of `:91` avoided exactly this | minor |
| L3-4 | `_cmd_sync_defaults.py:202` (leaf) | a self-review id inside `plan.phase-5-execute.verification_steps` | the expansion and the `removed_steps` rewrite run on that map too, so a finalize id could land in the verification map; the pre-existing rename row has the same shape and no reachable config is shown | info |

**Layer 3 not shown by reading:** whether an invalid carried lane value never persists (the leaf says `_repair_step_lanes` runs after the migration at `:933`/`:942` and removes and reports it, so the dropped `VALID_LANE_OVERRIDE` check is covered; not re-read).

**Layer 3 verdict:** findings — 0 majors, 3 minors, 1 info. Confirmed by the leaf and not re-read: the SHIM(A) lines match the sibling marker (`_cmd_sync_defaults.py:74-77`), and the remove-when trigger is an operator fact the tree cannot observe, as the spec concedes.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md | current state only, no timestamps | conforms | the additions use no "now"/"no longer"/"again" wording (leaf) |
| CLAUDE.md | no duplication | deviates | `functional-review.md:300-302` copies rubric § 2 sentences verbatim (L2-1, re-read); the only-place test is duplicated in both contract modules (leaf) |
| spec standing constraint | a step body cites the rubric and never restates a rule the rubric owns | deviates | `functional-review.md:92` (infeasible grading), `:293`/`:300`, `:302` (L2-1; `:92` and `:300`/`:302` re-read) |
| spec standing constraint | a test is never deleted to make the change pass | conforms | the diff only adds tests (leaf) |
| pm-dev-python:pytest-testing | a test fails when the behaviour is removed | deviates | L2-5 (leaf) |
| pm-dev-python:pytest-testing | a matched control differs in one variable | conforms | the new controls (leaf); the "partial restatement" control is not partial (L2-6) |
| ADR-019 | an unobserved value is unknown and fails closed | deviates | L3-1 (re-read) |
| SHIM(A) marker contract | owner, floor, remove-when | conforms | `_cmd_sync_defaults.py:74-77` (leaf) |

## Metrics and Anomalies

- Tokens: `unknown` (harness measured none).
- Self-review ran three rounds, clear at round 3. CodeRabbit (required) refused on quota at first (the lane waited the standing 90 minutes and re-triggered), then reviewed `bec2d64ea` and auto-reviewed `67908d18f`; five inline threads and the architecture findings were handled, one minor observation (reconcile backfill of an off-lane migrated candidate into an already-composed manifest) was declined with a stated reason. Sourcery refused (quota). The merge rested on a qualifying handled review.
- CI `verify` failed `test-compile` once on `test_sync_defaults_retired_review_step.py:60` (a return-any typing error, fixed in `bec2d64ea`), and the first merge-queue run dequeued the PR on `test_executor_recovery::test_the_printed_command_recovers_the_executor` (over 300 s, not touched by this branch); the operator chose "Re-enqueue same head" and the final merge-group run succeeded. The fourth landing hit by that test (211, 215, 216, 218).
- Build server `down` (`unreachable`); every build ran through the in-process fallback (42 builds). One server restart at 2026-12-17T09:29:50Z, resumed from the progress file.
- Lane process: one guard-logged R5 (a typo, corrected at once); own read-class shell calls not guard-logged (three `tail` log reads and one `wc -l`). `executor-skew` `not_applicable`.
- `/apply-changes` is owed (bundle source changed).

## Collisions with plans in flight

- PLAN-LB-216 and PLAN-LB-217 share no file with this plan's merge diff (re-read file lists).

## Reconciliation Actions

- [x] row `status` → `shipped`; `pr` 2157; `landing`; `plan_marshall_plan_id` `lb-218-review-rubric-test-reads-and-retired-self-review-migration`
- [x] epic.md: one Decisions entry for the 216, 217 and 218 round
- [x] inbox message archived; row and spec moved to the archive directories
- [x] resume anchor updated; `queue-view.md` regenerated

## Follow-Ups

- **Reported to the operator and NOT staged** (default profile): the two layer-2 majors L2-1 and L2-2 (deliverable 1's objective is not fully met and one operator decision record was lost), the minors L2-3 to L2-6 and L3-1 to L3-3, the info points. L2-2 is the one with a cheap, bounded fix: restore the rejected `verify-first` record, or drop the sentence that claims it.
- The minors on `_cmd_sync_defaults.py`, `_review_contract_scanners.py` and `functional-review.md` would join the next reusable leftover plan on the operator's word.
- OWED: `/apply-changes` for 207, 211, 212, 214, 215, 216, 217 and 218.
