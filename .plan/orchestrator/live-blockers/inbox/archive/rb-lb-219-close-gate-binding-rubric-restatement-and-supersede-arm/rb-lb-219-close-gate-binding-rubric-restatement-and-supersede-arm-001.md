envelope_version=1
sender_type=plan
sender_id=rb-lb-219-close-gate-binding-rubric-restatement-and-supersede-arm
epic=live-blockers
kind=landing
created=2026-12-18T02:16:22Z
revision=1
amended=2026-12-18T02:17:37Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-219-close-gate-binding-rubric-restatement-and-supersede-arm
epic=live-blockers
pr=#2163
merge_state=merged
cleanup_owed=false
deliverables_total=8
deliverables_done=8
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2266
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

# Landing report — PLAN-LB-219

PR #2163 merged into `main` as `8e9afd56b84a6d239b0c048f7ddd0ef2b299a765`. Branch `fix/lb-219-close-gate-binding-rubric-restatement-and-supersede-arm` was removed locally and on the remote, the worktree was removed without force from a clean status, and `main` was switched and pulled to the merge commit.

## 1. Deliverables

Per-deliverable tests, base-sha evidence and PR-body cross-references are in the PR body's **Test evidence** section.

- **D1 — met as written.** `order: test-first`; tests include `test_a_forged_verdict_record_is_refused_as_untrusted`, `test_a_reversal_record_paired_with_clean_fields_is_refused`, `test_supplied_verdict_from_another_tree_refuses_as_stale`, `test_a_supplied_record_over_a_different_diff_digest_refuses_as_stale`, `test_a_fabricated_clean_record_over_a_reversing_live_diff_is_refused`, `test_a_non_empty_diff_captured_before_a_later_edit_is_refused`, `test_a_stale_record_diff_over_a_reverted_tree_is_refused`, `test_empty_diff_over_a_changed_tree_is_refused`, `test_diff_missing_an_untracked_file_is_refused`, `test_verdict_out_writes_the_emitted_record`; failing run at `d8a83ed53` output `plan-marshall/python-2026-12-17-194522.log`; commit `fdf4a06ad` (review follow-ups `f862fa891`, `7c68cd74e`, `435045df8`, `585aaf032`).
- **D2 — met as written.** `order: test-first`; tests include `test_a_plan_with_no_approved_decisions_closes_with_verdict_none`, `test_an_approved_decision_omitted_from_the_document_refuses`, `test_a_substituted_approved_decision_check_is_refused_as_mismatch`, `test_tampered_or_deleted_snapshot_stops_the_close_never_records_none`, `test_unreadable_authority_is_refused_as_unobserved`; failing run at `d8a83ed53` output `plan-marshall/python-2026-12-17-194522.log`; commit `fdf4a06ad` (follow-ups `f862fa891`, `7e3562889`, `585aaf032`).
- **D3 — met as written.** `order: test-first`; tests include `test_owed_close_after_a_build_rewrite_carries_a_fresh_verdict_and_closes`, `test_a_baseline_less_already_open_task_states_the_recovery_and_the_update_records_it`, `test_a_baseline_less_task_with_approved_decisions_states_the_exact_recovery`, `test_an_explicit_baseline_with_opening_status_is_applied_not_auto_captured`, `test_execution_and_workflow_docs_name_the_owed_close_flags_and_baseline_rollout`; failing run at `d8a83ed53` output `plan-marshall/python-2026-12-17-194522.log`; commit `fdf4a06ad` (`cf6b13182` follow-up, doc producer update `585aaf032`).
- **D4 — met as written.** `order: test-first`; tests in `test_worktree_digest.py` cover initialized unmodified/modified, empty uninitialized, non-empty without `.git` failing closed, changed gitlink and deleted submodule; failing run at `d8a83ed53` output `plan-marshall/python-2026-12-17-194637.log` (`assert first is not None`); commit `cd4a22d50` (`61f893f4b` follow-up).
- **D5 — met as written.** `order: test-first` (base-sha `d8a83ed53`); tests `test_functional_review_body_contains_no_verbatim_rubric_section_2_sentence`, `test_scanner_extracts_whole_sentence_clause_from_unlabelled_rubric_bullets`, `test_every_blocking_line_bullet_contributes_a_non_empty_clause`, `test_the_unlabelled_restatement_detector_flags_a_copy_and_passes_a_citation`; failing run at `d8a83ed53` output `plan-marshall/python-2026-12-17-194522.log`; commit `6308d2c30` (`17f70398c` follow-up).
- **D6 — met as written.** `order: test-first`; tests `test_verify_first_rejection_sentence_is_restored_in_rubric_section_2`, `test_functional_review_body_cites_the_rubric_for_both_operator_decision_records`, `test_every_operator_decision_record_the_body_names_is_present_in_the_file_it_points_at`; failing run at `d8a83ed53` output `plan-marshall/python-2026-12-17-194522.log`; commit `6308d2c30` (`17f70398c` follow-up).
- **D7 — met as written.** `order: test-first`; tests include `test_a_plain_verify_success_does_not_clear_a_profile_specific_unreadable_row`, `test_a_same_arm_profile_success_clears_the_profile_specific_unreadable_row`, `test_a_different_profile_does_not_clear_an_unreadable_row`, `test_a_different_define_argument_does_not_clear_an_unreadable_row`, `test_a_same_arm_define_success_clears_the_define_specific_unreadable_row`, `test_repeated_define_arguments_keep_effective_order`, `test_a_goal_difference_in_the_unreadable_arm_does_not_clear`, `test_different_goals_with_the_same_profile_do_not_clear_an_unreadable_maven_row`, `test_a_maven_resume_option_spelled_with_equals_does_not_clear`, `test_a_gradle_module_scoped_run_with_a_profile_flag_does_not_clear`, `test_readable_row_supersession_is_not_affected_by_the_arm_widening`; failing run at `d8a83ed53` output `plan-marshall/python-2026-12-17-194725.log`; commit `5b11183d8` (follow-ups `95d5b639e`, `a54996ef6`, `435045df8`, `585aaf032`).
- **D8 — met as written.** `order: none`; measured cause was fixture setup cold surface derivation plus 40 MB copytree: before `plan-marshall/python-2026-12-17-190456.log` (setup 22.69s, call 1.93s, pytest 87.53s), after `plan-marshall/python-2026-12-17-193609.log` (setup 0.85s, call 0.77s); assertions unchanged; commit `f70f8ce44`.

Per-head runs: `module-tests plan-marshall` at `33a2ae829` — 30699 passed (`plan-marshall/python-2026-12-17-234352.log`); full `verify` at `585aaf032` — 35784 tests passed (`default/python-2026-12-18-012527.log`); CI `verify` green on `585aaf032` (run `50200990523`); merge-group run `50204535513` success.

## 2. Personas and skills

- **Personas applied:** setup/merge orchestration — plan-orchestrator lane; D1–D4 and D7 — implementer; D5–D6 — documenter; D8 — module-tester.
- **Per-deliverable domain skills (from resolve):** D1/D2 — `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-plugin-development:plugin-script-architecture`; D3 — `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-documents:ref-documentation`; D4 — `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`; D5/D6 — `plan-marshall:ref-code-quality`, `pm-documents:ref-documentation`, `pm-dev-python:pytest-testing`; D7 — `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`; D8 — `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`.
- **Skills added:** none.

## 3. Hypotheses

- **D1 free-flag close and independent digest:** confirmed at base (`manage-tasks/scripts/_cmd_step.py:299-341`, `phase-5-execute/scripts/reversal_check.py:1046,1059`) and fixed in `fdf4a06ad`; review follow-ups bind the live diff and emit records only on `--verdict-out` (`7c68cd74e`, `435045df8`, `585aaf032`).
- **D2 empty decisions return `none` without an authority comparison:** confirmed at base (`reversal_check.py:1021`, `_cmd_step.py:299-341`), fixed in `fdf4a06ad` with `criteria-decisions` authority comparison, snapshot tamper/delete stops and unreadable authority refusal.
- **D3 owed close carried no fresh verdict and baseline-less tasks had no recovery:** confirmed at `plan-marshall/workflow/execution.md:443`, `phase-5-execute/standards/workflow.md:82`, `_cmd_step.py:253,321`; fixed in `fdf4a06ad` with fresh-record owed close, exact baseline recovery message and `update --task-start-sha`.
- **D4 uninitialized empty submodule directory made the digest `None`:** confirmed by the red base test at `d8a83ed53` (`assert None is not None`) and `worktree_digest.py:131-137`; fixed with empty-directory gitlink token and fail-closed non-empty handling (`cd4a22d50`).
- **D5 functional-review body restated rubric section 2; scanner clause was the bold label alone:** confirmed at `functional-review.md:300-302` (base) / `review-rubric.md:42` and `_review_contract_scanners.py:280-302`; fixed in `6308d2c30`/`17f70398c`.
- **D6 verify-first rejection sentence deleted at `5f3341698`; restored from `01ab1ee06`:** confirmed; D4c reading is carried at `review-rubric.md:42`; fixed in `6308d2c30`.
- **D7 arm read as first positional token; old token-level pin at test lines 475–491:** confirmed at base (`_cmd_mark_step.py:619-663`), fixed in `5b11183d8`/`95d5b639e` with whole-arm scope/profile/define/goals identity and fail-closed unknown flags.
- **D8 timeout hypothesis (full executor regeneration or whole-tree command):** refuted as stated; confirmed cause is the fixture's cold surface derivation and 40 MB copytree in `test/plan-marshall/tools-script-executor/test_executor_recovery.py`, fixed by `PM_SURFACE_BUDGET_SECONDS=0` and hardlink fallback (`f70f8ce44`).

## 4. Findings

- **Self-review round 1:** 2 blocking + 4 advisory (unkeyed digest provenance, stale non-empty diff accepted, confirmed-reading trim, duplicate D4c sentence, doc drift, stale fixture field). Fixed stale diff/live digest/authority re-evaluation and advisories in `a54996ef6`/`61f893f4b`/`d8dbd3103`; unkeyed-provenance claim declined as design/trust boundary, mitigated by live-diff binding and authority re-evaluation.
- **Self-review round 2:** 3 advisories (stale clean-tree diff, baseline-less message hidden by authority recompute, verdict word not consistency-checked) — fixed in `d8dbd3103`, `7e3562889`, `a28f8788d`, `33a2ae829`.
- **Self-review round 3:** 2 advisories (reversal + `not_checkable` status guard; bare check live-diff strictness vs stdout record) — fixed in `7c68cd74e` (narrowed guard; bare check emits no record) and `435045df8` (round-3 notification findings).
- **CodeRabbit inline findings:** initial review — `PRRC_kwDOQ3xasM8AAAABKCvsOA`, `KCvsRA`, `KCvsVQ`, `KCvsWg`, `KCvsbQ`, `KCvseQ`, `KCvshQ`, `KCvsjg` fixed in `f03df3e0d`; `KCvsUQ` declined with stated reason (deterministic digest is an integrity binding, not cryptographic producer proof; leaf/operator trust boundary); `KCvsYg` declined with stated reason (prose-only decisions remain leaf-owned per D2; close validates against current authority and stamps validated close-time digest). Second review — `KDfmlQ`, `KDfmmA`, `KDfmog`, `KDfmqQ` fixed in `a54996ef6`; review-body nitpick addressed in `f03df3e0d`/`a54996ef6`. Third review — `KEWbpw`, `KEWbsQ`, `KEWbug` fixed in `435045df8`. Fourth review on `435045df8` — `KFHIUQ` fixed in `585aaf032` (`git ls-files --full-name -z -- :/` from a subdirectory); `KFHIWw` fixed in `585aaf032` (decision ids reject commas/surrounding whitespace so `--confirmed-reading` can name every accepted id); `KFHIYQ` fixed in `585aaf032` (TOON uniform arrays fall back for multi-line string cells so echoed verdict records round-trip); `KFHIaA` fixed in `585aaf032` (documented diff recipe replaced by `reversal_check diff` producer using `worktree_digest._DIFF_FLAGS` at runtime); review-body nitpick added `test_different_goals_with_the_same_profile_do_not_clear_an_unreadable_maven_row` in `585aaf032`.
- **CI:** `verify` failed on `33a2ae829` at test-compile (`test_invariants.py` mypy errors from a shadowed `base` variable); fixed in `7c68cd74e`; CI green on `7c68cd74e`, `435045df8` and `585aaf032`. Post-fix targeted runs: reversal_check 137, mark_step unreadable 39, toon_parser 102, toon_round_trip 41, finalize-step 66 passed; quality-gate green at `585aaf032` (`default/python-2026-12-18-012349.log`); full `verify` green at `585aaf032` (35784 tests, `default/python-2026-12-18-012527.log`).

## 5. Reviewers

- **Required — CodeRabbit (`managed`, quota-limited):** triggered with `@coderabbitai review`; reviewed heads `cf6b13182`, `4546c2720`, `7c68cd74e`, `435045df8` (final review on `435045df8` at `2026-12-18T00:54:55Z` with 4 inline findings + 1 review-body nitpick; all handled in `585aaf032`), `review_complete_after_handling: true` exempted later pushes from re-triggering; all 17 inline threads resolved and replies naming fix commits or stated reasons. Final `review-gate` on the merge head: `merge_allowed: true`, `reason: all_handled`, `unresolved_review_threads: 0`, `review_body_findings_total: 0`, `review_body_findings_handled: 0`.
- **Optional — Sourcery:** triggered twice (`@sourcery-ai review`); refused both times because the PR exceeds its 150,000 diff-character review limit; optional and non-gating.

## 6. Operator questions

None asked; no free-text operator messages.

## 7. Rule check

- **Guard:** `guard: present`; guard log `.plan/temp/guard.log`. The run's own session `ses_d7aa3455ffferQk9S3IJpxeUyn` has 14 recorded guard refusals: 11 R1 shell-pipeline refusals (`grep ... | head`, `ci comments ... | head`), 2 R2 file-operation refusals during the base-worktree evidence flow (`cp` into the base tree, `rm` of its ownership marker), and 1 R5 direct `execute-tool` call; every intended action was re-run through the executor, dedicated tools or approved workflow after refusal. No shell file operations were kept, no build bypassed the executor, and no test was deleted; the rewritten pin tests carry `REWRITTEN (PLAN-LB-219 D7)` with the stated reason.
- **Spec read:** `spec_source: ledger_worktree`, no `spec_differ` marker; `executor-skew: not_applicable` (source checkout; executor `0.1.2266` maps the checkout's own scripts).
- **Session continuity:** no harness process restart and no killed sub-agent; one context compaction occurred and the run continued with the same worktree/PR state. No sub-agent re-dispatch changed a recorded result.
- **Build server:** `down` (`reason: unreachable`); every build in this run used `in_process_fallback` (mechanism count: `daemon_longpoll` 0, `in_process_fallback` all builds), with the per-build `[BUILD-SERVER] resolved build ... mechanism=in_process_fallback` lines; directory-only serialization was used when the daemon was unreachable and there were no killed jobs. Setup/landing resolves reported `build_server: down`, `build_server_reason: unreachable`; landing-time resolve reported `executor_in_worktree: absent` (`worktree_not_created`) because the worktree had already been removed by cleanup.
- **Runtime stamp:** landing-time `resolve` reported `harness: opencode`, `model: deepseek-v4.1-flash/high`, `effort: high`, `plugin_version: 0.1`, `executor_version: 0.1.2266`; no model/effort switch occurred during the run.

## 8. Build server and landing evidence

- Build server state at landing-time resolve: `down (unreachable)`; all local builds were `in_process_fallback` with `reason=unreachable`, including the final `quality-gate` (`default/python-2026-12-18-012349.log`) and `verify` (`default/python-2026-12-18-012527.log`).
- Merge evidence: PR #2163, merge commit `8e9afd56b84a6d239b0c048f7ddd0ef2b299a765`, merge group run `50204535513` success; worktree removed, local and remote feature refs pruned, main switched and pulled to the merge commit, tree clean.

## 9. Residue

`orchestrator inbox landing-check` on the filed message reports `complete: false` with `missing_keys: [total_tokens]` because the completeness checker treats `total_tokens=unknown` as unsupplied; no token total was measured in this runbook-lane run, and section 8's contract requires `unknown` for an unmeasured required key rather than a fabricated count. All required checks and review threads are handled; the merged PR includes the review follow-up commit `585aaf032`; the optional Sourcery limit and the declined design-boundary review findings remain documented above with reasons.
