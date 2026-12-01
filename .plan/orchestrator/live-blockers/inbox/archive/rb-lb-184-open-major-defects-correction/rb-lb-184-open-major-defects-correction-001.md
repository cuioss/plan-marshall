envelope_version=1
sender_type=plan
sender_id=rb-lb-184-open-major-defects-correction
epic=live-blockers
kind=landing
created=2026-12-01T04:32:24Z
revision=1
amended=2026-12-01T04:32:51Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-184-open-major-defects-correction
epic=live-blockers
pr=#2077
merge_state=merged
cleanup_owed=false
deliverables_total=8
deliverables_done=8
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2216
steps=setup:done,implement:done,build-gate:done,self-review:budget-exhausted,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=19
review_body_findings_handled=19
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

PLAN-LB-184 landed as PR #2077, merged by the merge queue at `be59e6a75e0e1c49f00ac04e722c8fab6c245626` (merge-group run `46572454232`, success).
guard: present (two refusals in this run's session, recorded in §7).

Two footnotes on the facts fence, so neither gap reads as a silent one:

- **`total_tokens` is `unknown`, and `inbox landing-check` reports it missing.** The runbook lane carries no metrics recorder, so no phase total exists to sum, and the checker rejects `unknown` at `total_tokens` as a failed read. The lane text prescribes `total_tokens=unknown` for exactly this state; the mismatch is between the lane template and the checker's measured-subset contract, and it is reported rather than papered over with a fabricated `0`.
- **`steps` carries `self-review:budget-exhausted`.** The lane's vocabulary has only `clear` and `budget-exhausted`, and `clear` is forbidden while a finding is open. Round 2 closed findings 1–8 and 10 and left finding 9 recorded as a low residual (see §4); the three-round limit was not reached, so the marker says "a finding remained", not "the budget ran out".
- **The realized footprint is 51 paths**, read from `git diff --name-only --no-renames acef39242 be59e6a75`: 32 under `marketplace/bundles/plan-marshall/skills/` and 19 under `test/plan-marshall/`. The `landing-check` call supplied no declared/realized path lists, so it reported `surface_delta: unmeasured` rather than comparing; this sentence is where the footprint is stated instead. The spec's Expected Surface is a hint, not a fence: the companion minors ride in files the deliverables already edit, as the spec's standing constraint allows.

## 1. Deliverables

Every Done-when is met. Every evidence order is `mutation-after`: the base tree `lb-184-open-major-defects-correction-base` was materialised detached at `acef39242`, the branch's committed test file was checked into it, and the new assertions ran against the unmodified source; the base tree was then returned to its tracked state with file tools, its owner marker removed, and the tree removed cleanly (`cleanup_owed=false`).

| D | Done-when (met) | Test(s) | Order | Failing run (commit · output) | Commit(s) |
|---|---|---|---|---|---|
| 1 | another plan's green row after this plan's red build then an edit is refused; a red `quality-gate` then a green `module-tests` at one tree is refused for the gate arm; the published label without a recorded operator answer is refused; a newer red narrower arm refuses; a newest row with an unreadable arm refuses | `test_the_restamp_ignores_another_plans_newest_gate_row`, `test_a_green_narrower_arm_does_not_override_a_red_gate_row`, `test_the_published_label_alone_does_not_mint_an_override`, `test_an_override_on_a_green_verdict_waives_nothing_and_records_nothing`, `test_a_newer_red_narrower_arm_refuses_a_green_gate_row`, `test_a_newer_row_with_an_unreadable_arm_refuses` | mutation-after | `acef39242` · `job-logs/2ca77205ed894db38dc8ddcb44543d12.log` | `a15089285`, `73881b786`, `e76f0dc27` |
| 2 | a grant naming ids A does not admit a merge whose unanswered foreign set is outside A; the full set admits; the merge record lists the ids | `test_a_grant_covering_the_required_ids_is_admissible`, `test_a_grant_not_covering_one_required_id_is_inadmissible`, `test_a_grant_naming_no_ids_does_not_cover_a_required_set` | mutation-after | `acef39242` · `job-logs/05bcc6c11c3649a6baecbec20b2480d6.log` | `365d695c5`, `73881b786` |
| 3 | no configured `max_wait_iterations`: tenth wait admitted, eleventh refused with the wait-exhaustion grant remedy; a configured value still overrides; the wait-budget contract test is updated and green | `test_the_wait_default_is_ten_wherever_it_is_stated`, `test_the_wait_refusal_default_matches_the_config_default`, `test_the_branch_c_cause_follows_the_target`, plus the ten-round test's default assertion | mutation-after | `acef39242` · `job-logs/89c32a67cc0348b1bd67241211521609.log` | `bea990e24` |
| 4 | the dispatch names a leaf document with no write step; a test fails if it names `condense.md` again or the leaf carries a write verb; `handle-open-leaf.md` frontmatter and return contract match | `TestCondenseLeafSplit::test_the_leaf_document_exists_and_carries_no_write_step`, `::test_the_dispatch_names_the_leaf_document_and_not_the_verb_document`, `::test_both_leaf_documents_declare_the_dispatch_target_contract` | mutation-after | `acef39242` · `job-logs/9dba92495f9a4adb95669a9ef40b7d36.log` | `513d13940` |
| 5 | each listed behaviour fixed with a test, or a non-reproducing lead recorded; documents agree on the refusal list and the recovery rule | the seven `TestArchivePlanCorrectnessMinors` cases plus `test_the_charter_retry_takes_the_queue_guard`, `test_a_charter_move_failure_on_restore_keeps_the_completed_moves`, `test_a_failed_charter_move_is_counted_as_skipped`, and the kept-spec-move assertion on the refused rollback | mutation-after | `acef39242` · `job-logs/5ee2ca31ee5344c0b4211888bbebeef8.log` | `06527f73c`, `73881b786`, `e76f0dc27`, `0ee6578e3` |
| 6 | a fixture whose only non-passing rows are configured bots does not return `needs_triage`; a merge-state value outside the listed set is refused | `test_a_bot_only_red_run_is_not_needs_triage`, `test_an_unlisted_merge_state_is_refused`, `test_the_precondition_reads_a_bot_only_red_run_as_success` | mutation-after | `acef39242` · `job-logs/2c00add993ba412787c4116bad8c50c7.log` | `01743a3a3`, `73881b786` |
| 7 | a symlinked and an unlistable `.github/workflows` each yield `undecidable` with the cause named; the cap check runs before the supplement is built | `test_a_symlinked_workflow_directory_is_undecidable`, `test_an_unlistable_workflow_directory_is_undecidable`, `test_the_combined_cap_runs_before_the_status_line_supplement_is_built` | mutation-after | `acef39242` · `job-logs/e5ca07bb472648c89c8ef3f02ab94a5f.log` | `ff1ab52fd`, `73881b786` |
| 8 | the stale sentence agrees with the code; the no-literal-opt-in delegation shape reproduces (test red on base, green after) | `test_a_delegating_workflow_without_the_literal_opt_in_builds_every_path` | mutation-after | `acef39242` · `job-logs/751973181485450fb096c7c4e94f10de.log` | `802802f1d` |

Per-head test runs against pushed heads: `module-tests` filter runs green on the content that became `e76f0dc27` (`test_mark_step_done_build_verdict` 47, `TestArchivePlanCorrectnessMinors` 14), `25347de3a` (`test_orchestrator_dispatch_workflow_pin` 26) and `0ee6578e3` (`TestArchivePlanCorrectnessMinors` 14, `TestCondenseLeafSplit` 3); full `verify` green at `73881b786`, `7edb8c041`, `7623d86a5`, `25347de3a` and `0ee6578e3` (the final head: 34,771 tests, compile + lint + test, `job-logs/e1156cddf74f49899ae19889047d6f23.log`). The documented parallel target-generation flake (`test_target_tree_foundational_skill_freshness.py`, `plugin.json missing for: plan-marshall`) was absent from every green run.

## 2. Personas and skills

`persona-implementer` for all eight deliverables. Declared domain skills, applied per deliverable: `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`, `pm-plugin-development:plugin-architecture`. `persona-code-reviewer` for the two self-review rounds and for triaging every PR comment. Skills added for surface drift: none.

## 3. Hypotheses

- D1, override provenance is two CLI strings checked against a closed label and each other — **confirmed** (base) `_cmd_mark_step.py:727-805` `_override_provenance_refusal`.
- D1, the re-stamp reads the tree only and a later green narrower arm is admitted — **confirmed** (base) `_build_verdict_at_head:611, :659`.
- D2, the barrier reads an authorization by plan, head and gap class only — **confirmed** (base) `pre_merge_gate.py` `_read_merge_authorization`, `_participation_verdict`.
- D3, the default of 3 is stated beyond the three finalize sites — **confirmed** at `manage-config/SKILL.md:810`, `manage-config/standards/data-model.md:928`, `marshall-steward/references/wizard-flow.md`, `_config_defaults.py:1264`.
- D4, `condense.md` dispatches the Phase A leaf with the verb document — **confirmed** (base) `condense.md:42`.
- D5, the cited archive-plan and ledger defects are as the landing described — **confirmed** for the dry-run charter under-report, the rollback misreport, the unchecked conflict rollback, the restore crash and the already-archived retry guard; the remainder was doc drift, fixed as the refusal/recovery prose.
- D6, a bot-only red run returns `needs_triage` and the precondition counts bot contexts — **confirmed** (the verify path threaded `final_status=failure` with an empty evaluated failing set; the precondition forwarded the bot rows).
- D7, the symlinked-directory and unreadable-directory reads — **confirmed** at `runbook_lane.py:1322-1334`, `:1357-1364` (the cites had drifted slightly), and the supplement was built before the combined cap.
- D8, a caller that delegates with `uses:` and carries no literal opt-in takes the architecture branch — **confirmed with a test checkout**; the classifier now reads a job-level `uses:` delegation as the unheld-rule shape and builds every path, naming the delegation. A step-level `- uses:` action is not a delegation.

## 4. Findings

- **Self-review round 1:** two majors (the archive/row resurrection window; the absent-workflows regression) and several wording/strength gaps — all fixed in `73881b786`.
- **Self-review round 2:** findings 1–8 and 10 closed. **Finding 9 (open, recorded):** the build-verdict override is tied to an answer recorded by `halt answer`, but a leaf can itself call `halt answer`, so the provenance is not unforgeable. That is the mechanism the spec names; it is a trust-model residual, not a change the Done-when asks for, so no code changed. It is the reason `steps` carries `budget-exhausted`.
- **CodeRabbit, first pass (head `7623d86a5`):** 15 inline + 2 outside-diff findings. 14 inline and both outside-diff fixed (`49c646ebb`, `7623d86a5`, `e76f0dc27`); 1 inline **declined** with reason: a global loop-back target/cause pairing would mischarge the `6-finalize` fix rounds of every non-automatic-review source, so the Branch C pairing stays enforced at its own site, which now passes `--loop-back-cause {fix|await}`.
- **CodeRabbit, second pass (head `7623d86a5`):** 4 new inline threads (unreadable build row dropped → false green; failed rollback dropped a completed spec move; charter retry read stale membership; unreadable condense section overwritten) + 2 outside-diff (a `move_failed` charter counted as moved; a failed charter move on restore dropped the completed pair moves) — all fixed in `e76f0dc27`.
- **CodeRabbit, third pass (head `25347de3a`):** 4 new inline threads (restore charter failure not recorded as a charter entry; leaf repeating the verb's return-shape literal; restore after an interrupted MOVE duplicating the narrative; generation block close ordering) — all fixed in `0ee6578e3`.
- **Sourcery:** refused — the diff exceeds its 150k-character cap. It is optional and was not re-routed.

## 5. Reviewers

- **coderabbit (required):** reviewed. Quantifying reviews at `73881b786` and `7623d86a5`; later passes at `7623d86a5` and `25347de3a`; final `review-gate` read on the merge head `0ee6578e3` with `review_complete_after_handling: true`. Trigger history: the standard `@coderabbitai review` on PR create and after each pushed round; no escalated trigger was needed. Every finding is handled as §4 records.
- **sourcery (optional):** refused (size cap), as above.

## 6. Operator questions

none asked. The spec's open design fork (D3's wait default) was already decided by the operator on 2026-11-30 in the staged spec, and no rule needed to bend.

## 7. Rule check

- **Guard:** present. This run's session (`ses_dd24d800effedzAxYTYpsTPMyS`) has exactly two guard-log refusals: a `cp` of the committed base test file into the base tree (R2, 2026-11-30T19:02:27Z) — the copy was then made with the file tools; and `ls -la … | head -60` (R1, 2026-12-01T04:29:27Z) — refused, and the same directory was read with the file tools. Nothing else was filed for this session.
- **Shell file operations:** the only two issued were those refused above; no successful `cat`/`ls`/`grep`/`find`/`head`/`sed` use.
- **Git:** no staging-all (every `git add` named explicit paths), no `stash`, `restore`, `checkout -- <path>`, `rebase` or forced push.
- **Boundaries:** all source, test and doc edits were made inside the plan worktree; `.plan/` writes were the progress file, the `prepare-comment`-returned body slot and this landing, all under the sanctioned paths.
- **Executor only:** every script through `.plan/execute-script.py`, every build through the resolved `build` map, every CI action through `ci`; no direct `gh`, `glab`, `./pw`, `pytest`, `ruff`, `mypy`, `python3 -c` or `sleep`.
- **Spec read:** `spec_source: ledger_worktree`; no `spec_differ` was reported.
- **Executor skew:** `not_applicable` — a source checkout whose executor maps its own scripts; recorded, not asked.
- **Model/effort:** `deepseek-v4.1-flash/high` throughout; no switch.

## 8. Build server

Setup preflight `ready`. Every build in this session routed `daemon_longpoll` (serialization `daemon-scheduled`): ten builds, closing with the five targeted `module-tests` filter runs, two `quality-gate` runs and three `verify` runs. `in_process_fallback`: none. Fallbacks/retries: none recorded (no `degraded`, no `executor_absent_from_worktree`, no `launch-fault-retry`). Killed jobs: none.

## 9. Residue

- **Finding 9** (the override provenance is mintable by a leaf that calls `halt answer`) stays open as the recorded trust-model residual; it is the one item behind `self-review:budget-exhausted`.
- **`total_tokens=unknown`** makes `inbox landing-check` report the landing incomplete on that key; there is no metrics recorder in this lane, so no total exists to report.
- **Sourcery** did not review (size cap); it is optional, so the merge gate is unaffected.
- **Two guard refusals** (§7) are recorded as the run's own rule-check items.
