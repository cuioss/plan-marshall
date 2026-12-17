envelope_version=1
sender_type=plan
sender_id=rb-lb-217-reversal-check-verdict-record-and-recorded-decision-checks
epic=live-blockers
kind=landing
created=2026-12-17T14:00:49Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-217-reversal-check-verdict-record-and-recorded-decision-checks
epic=live-blockers
pr=#2160
merge_state=merged
cleanup_owed=false
deliverables_total=5
deliverables_done=5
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

guard: present

# Landing: PLAN-LB-217 — reversal-check verdict record and recorded decision checks

PR #2160 merged through the merge queue; merge commit `d8a83ed536a8f010b8daa8105a03c62626e7bbb4`. Final head `a962f00e8bdccb9ff09cedd4993a31a40405bb67`. Build server preflight `down` (`unreachable`); every build ran `in_process_fallback` (45 builds, no daemon route, no killed jobs, no launch-fault retries); one quality-gate hit the 330s learned floor and passed on retry with `--timeout 2157`. No `runtime_stamp_reason` was carried.

## 1. Deliverables

The PR body's **Test evidence** section carries the same per-Done-when lines for a later reader once the branch is gone.

- **D1 — Record the check's verdict at the closing `finalize-step` and refuse without one:** met. Order `test-first`; failing run `5f3341698ca9d9039e88b60cc6061a6256c34cda`, output `plan-marshall/manage-tasks/python-2026-12-17-111355.log` (10 failed). Tests: `test_clean_reversal_verdict_is_recorded_and_closes_the_task`, `test_reversal_verdict_refuses_to_close_and_hands_the_task_back`, `test_not_checkable_verdict_closes_only_when_confirmed_by_reading`, `test_closing_without_any_recorded_verdict_refuses`, `test_a_verdict_recorded_before_a_later_edit_refuses_as_stale`, `test_task_of_a_plan_with_no_approved_decisions_closes_with_verdict_none`, `test_error_verdict_refuses_to_close`, `test_a_verdict_with_an_unobserved_worktree_state_refuses_fail_closed`, `test_worktree_state_digest_changes_after_an_edit_and_matches_the_unchanged_control`, `test_supplied_verdict_from_another_tree_refuses_as_stale`, `test_a_recorded_verdict_is_stale_when_approved_decisions_change`. Commits `470aa7054` (initial), `6d8cc6eee`, `60e958f38`, `82de99578`, `a962f00e8`.
- **D2 — Accept a recorded `check` on an approved decision:** met. Order `test-first`; failing run `5f3341698` outputs `plan-marshall/manage-solution-outline/python-2026-12-17-111323.log` (12 failed) and `plan-marshall/phase-5-execute/python-2026-12-17-111303.log` (16 failed). Tests: `test_main_criteria_authorize_records_check_on_snapshot_entry`, `test_main_criteria_authorize_malformed_check_refuses_and_writes_nothing`, `test_main_criteria_decisions_records_check_and_leaves_unrecorded_decision_without_check`, `test_main_criteria_decisions_reads_a_snapshot_predating_the_field_as_no_check`, `test_main_criteria_authorize_on_tampered_snapshot_stops_and_leaves_bytes_unchanged`, `test_main_criteria_decisions_refuses_a_tampered_snapshot_and_an_unreadable_one`, `test_a_recorded_check_is_checkable_and_an_unrecorded_decision_is_not_checkable`. Commits `6833da6f0`, `6d8cc6eee`, `60e958f38`, `82de99578`, `a962f00e8`.
- **D3 — State the new contract once and cover it with tests:** met. Order `test-first`; docs verified by reading `execute-task/SKILL.md` § Approved-Decision Binding Contract, `phase-5-execute/standards/workflow.md` § Reversal Check, and `manage-tasks/SKILL.md`; the added tests and matched controls are those named under D1, D2 and D4, failing in the same base runs. Rewritten assertion (`test_a_finalize_on_an_already_open_baseline_less_task_stamps_no_late_baseline`) and rewritten directory tests carry stated reasons; no pre-existing assertion was deleted. Commits `dfb98a89e`, `6d8cc6eee`, `60e958f38`, `82de99578`, `a962f00e8`.
- **D4 — Decide a directory `path_preserved` reversal from the whole directory:** met. Order `test-first`; failing run `5f3341698` output `plan-marshall/phase-5-execute/python-2026-12-17-111303.log` (16 failed). Tests: `test_directory_path_preserved_reversal_when_every_base_file_is_deleted`, `test_one_deleted_file_of_a_directory_that_keeps_others_is_touched_not_reversed`, `test_directory_path_preserved_control_with_one_file_changed_is_not_reversed`, `test_directory_path_preserved_control_with_mixed_delete_and_change_is_not_reversed`, `test_directory_path_preserved_untouched_is_untouched`, `test_directory_path_trailing_slash_spelling_matches_the_same_directory`, `test_spellings_that_normalize_to_no_key_are_not_checkable`, `test_directory_whose_base_contents_cannot_be_read_is_not_checkable`, `test_a_directory_replaced_by_a_file_of_the_same_name_is_a_reversal`, `test_verdict_word_for_no_decisions_clean_and_not_checkable`, `test_a_directory_with_an_added_file_and_no_base_is_not_checkable`, `test_base_tree_lookup_is_root_relative_from_a_subdirectory`. Commits `de3397067`, `6d8cc6eee`, `60e958f38`, `82de99578`, `a962f00e8`.
- **D5 — Give the snapshot digest comparison a sanctioned verb:** met. Order `test-first`; failing run `5f3341698` output `plan-marshall/manage-solution-outline/python-2026-12-17-111323.log` (12 failed). Tests: `test_main_criteria_state_reports_frozen_when_digest_matches`, `test_main_criteria_state_reports_tampered_when_bytes_differ`, `test_main_criteria_state_reports_present_when_no_freeze_recorded`, `test_main_criteria_state_reports_deleted_when_frozen_file_is_gone`, `test_main_criteria_state_reports_none_when_no_snapshot_and_no_freeze`, `test_main_criteria_state_unparseable_snapshot_is_a_read_failure_not_legacy`; every state test exercises the digest comparison with a tampered control. Commits `6833da6f0`, `a843230aa`, `60e958f38`, `82de99578`, `a962f00e8`.

Per-head whole-tree `module-tests` runs against pushed heads: `a843230aa2dc6ec4cdfdca8c1cc364c3f3edbac9` (35643 tests, `default/python-2026-12-17-100500.log`), `60e958f38d5414359aa0ae9513fa9caf70016985` (35649, `default/python-2026-12-17-104605.log`), `82de9957818eaba159cd8da776668982025e69d5` (35652, `default/python-2026-12-17-115628.log`), `3987b563d7bf0a55436b6c0504992ff18999bfd3` (35726, `default/python-2026-12-17-122639.log`), `a962f00e8bdccb9ff09cedd4993a31a40405bb67` (35727, `default/python-2026-12-17-130352.log`). The earlier deliverable heads `470aa7054`, `6833da6f0`, `dfb98a89e`, `de3397067` were pushed without a separate whole-tree run (focused module tests ran on the same tree content before each commit). Final quality-gate green at the `a962f00e8` content: `default/python-2026-12-17-125944.log`.

## 2. Personas and skills

- D1: persona `persona-implementer`; domain skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-plugin-development:plugin-script-architecture`.
- D2: persona `persona-implementer`; domain skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-plugin-development:plugin-script-architecture`.
- D3: persona `persona-module-tester` (loaded at close; standards applied from `plan-marshall:ref-code-quality`, `pm-documents:ref-documentation`, `pm-dev-python:pytest-testing`).
- D4: persona `persona-implementer`; domain skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`.
- D5: persona `persona-implementer`; domain skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-plugin-development:plugin-script-architecture`.
- Skills added for surface drift: `pm-plugin-development:plugin-script-architecture` already loaded covers the new shared modules `script-shared/scripts/decision_check.py` and `script-shared/scripts/worktree_digest.py`, added so the check shape and worktree digest have one declaration across skills; the SKILL doc updates for `manage-tasks`, `manage-solution-outline` and `phase-5-execute` are the same plugin-development surface. Skills loaded late for D3 (module-tester, ref-documentation, pytest-testing) were applied as standards at close rather than before the first D3 edit; recorded under rule check.

## 3. Hypotheses

- D1 `manage-tasks finalize-step` can store and read a verdict beside its existing record — **confirmed**, task record is a free-form JSON dict persisted by `_cmd_step.py:73-187`.
- D4 base tree file list under a directory is readable by `git ls-tree` in the leaf's context — **confirmed**, implemented in `reversal_check.py` `_BaseTree` via `git ls-tree --full-tree --literal-pathspecs`.
- D2 `criteria-authorize` and the decision log can carry an extra field without a schema migration — **confirmed**, `authorized_changes` entries are plain dicts at `_criteria_snapshot.py:2179-2188`; snapshot schema unchanged.
- D2/D5 `review_support open-criteria` already carries the five-way snapshot state as the sanctioned read — **refuted**, `review_support.py:443-450,656-659` returns `source` values `snapshot`/`none`/`frozen_tampered`/`frozen_deleted`/`review_dropped`/`review_closed`; new `manage-solution-outline` `criteria-state` supplies the five-way state (`frozen`, `present`, `tampered`, `deleted`, `none`) and the exact-bytes digest comparison.

## 4. Findings

- Self-review round 1 (sub-agent `ses_d7c7a060dffeE2E8610wjYhn22`, persona-code-reviewer lenses): D1 unobserved-digest fail-open, D2 criteria-decisions tamper/unreadable bypass, D3 false contract sentences and control gaps, D4 missing `not_checkable_count` and no-key/pathspec edges, D5 comparison-mutation controls — all fixed in `6d8cc6eee` and pushed.
- Self-review round 2: refusal-code lists omitted `reversal_verdict_unobserved`, four D5 tests still lacked a comparison-mutation control, dot-segment docstrings, unreadable snapshot raise in criteria-decisions — all fixed in `60e958f38` and pushed.
- Self-review round 3: nothing open; two non-blocking hygiene preferences (redundant check branch in `reversal_check._evaluate`, duplicate state classifier between `snapshot_state` and `criteria_state`) reported and left as low residue. `self-review: clear`.
- CodeRabbit round 1 (11 inline findings on `60e958f38`): fixed in `82de99578` (single snapshot-bytes read, one-line TOON statement, shared verdict vocabulary, check-time worktree digest binding, submodule digest, surrogateescape decode, FIFO/symlink handling, unreadable untracked returns None, `--full-tree`, no-base created directory, test digest asserts). Every thread replied and resolved.
- CodeRabbit round 2 (7 inline findings on `3987b563d`): six fixed in `a962f00e8` (error verdict recorded before digest gate; approved-decision digest binding on reuse; created path replacing a directory without base; repo toplevel normalization; length-prefixed digest records; observed submodule deletion). The stale-patch-vs-worktree-window thread was answered with a stated reason (the `--diff` file is a fixed deterministic input contract; closing the pre-check diff-generation window by generating the diff inside the check is residue) and resolved.
- Sourcery (optional) refused on quota at 11:03 and on PR size quota at 12:36; non-gating.
- `review-gate --pr-number 2160 --required-reviewer coderabbit` at `a962f00e8`: `unresolved_review_threads: 0`, `review_body_findings_total: 0`, `review_body_findings_handled: 0`, `merge_allowed: true`, `all_handled`.

## 5. Reviewers

- `coderabbit` (required): reviewed `60e958f38` (11 threads) and `3987b563d` (7 threads; second qualifying review marker on the summary comment covers `3987b563d`); on `a962f00e8` the check is NEUTRAL/skipping under `review_complete_after_handling` with a qualifying review on record. Triggered at PR creation 11:03Z with `@coderabbitai review`; no quota wait. Standing review authorization: qualifying review covered `3987b563d`, current head `a962f00e8`; every finding handled — 18 inline threads replied and resolved, 0 open; `review-gate` required-reviewer check `merge_allowed: true`.
- `sourcery` (optional): triggered 11:03Z with `@sourcery-ai review` and re-triggered 12:36Z after the base merge; refused both times on monthly reviewed-line quota / PR diff-size quota; never gating.

## 6. Operator questions

No `question` tool call was made and none was needed. Free-text operator messages: `continue` (a continuation prompt after a tool/guard error; not a decision or selection).

## 7. Rule check

- **Guard:** `guard: present` on this harness; guard log `.plan/temp/guard.log`. This run's session tree `ses_d7caa80b3ffe31f4w7cy4uCNeE` has 8 refusal lines: line 1351 (R5 `python3 -c "print(1)"` probe) and lines 1352–1358 (7 R2 `cp` attempts copying test files into the base worktree before switching to the Read/Write sub-agent copy). Every refusal was corrected by the file tools; no workaround was attempted after a refusal. No guard line exists for the Read/Write subagents.
- Own actions not guarded that broke a shell/file rule: `wc -l` (one read-class shell call during initial exploration) and `tail -n 80` on one build log (one read-class shell call) — reported as own rule breaks; `printenv OPENCODE_SESSION_ID` read the session id from the environment to attribute the guard log. No other shell file operations; shell one-command-per-call kept. Sub-agents (`ses_d7c8a978effeYT0V7cvxbTTjNa`, `ses_d7c593c8cffeHHs17te1KNJgMV`, `ses_d7c7a4813ffeGrsmQr2vz6rHlV`, `ses_d7c49ff3affeFuWOUrZE3hSmjm`, self-review `ses_d7c7a060dffeE2E8610wjYhn22`) used Read/Write only for copy/restore and read-only review; no killed sub-agents, no server restarts; self-review was re-dispatched twice on the same session (rounds 2 and 3), copy/restore were dispatched once each for the two base-evidence rounds.
- **Spec read:** `spec_source: ledger_worktree`, `spec_differ` absent (the two copies were not observed to differ). **Executor-skew:** `not_applicable` (source checkout; `executor_version 0.1.2266`).
- **Process deviations:** `build-classify` was run after the initial local builds (verdict `buildable`, source `ci-workflow`, delegated reusable workflow); the earlier four pushed deliverable heads (`470aa7054`, `6833da6f0`, `dfb98a89e`, `de3397067`) lacked a separate whole-tree module-tests run (focused module tests ran before each commit); D3's declared documentation/test personas and skills were loaded at close rather than before its first edit.

## 8. Build server

- Preflight at setup: `down` (`unreachable`); state recorded as `build_server: down`.
- Mechanism counts: `in_process_fallback: 45` (no `daemon_longpoll` build ran; the daemon stayed unreachable for the streak).
- Fallbacks: every build reported `requested=auto, resolved=in_process, reason=unreachable, mechanism=in_process_fallback`; the quality-gate that exceeded the 330s learned floor reported `timeout` with `timeout_used_seconds: 330`, `timeout_source: floor`, then passed with `--timeout 2157`. No killed job.

## 9. Residue

- CodeRabbit's stale-diff-window thread (an edit between the leaf's `git diff` generation and the reversal check's digest observation) was answered with a stated reason and left for a follow-up: the check still takes `--diff` as its fixed input; binding diff generation and digest in one check-owned observation changes the PLAN-LB-206/207 input contract.
- Low hygiene preferences from self-review round 3 (redundant unreachable check branch in `reversal_check._evaluate`; duplicate snapshot-state classification between `snapshot_state` and `criteria_state`) remain.
- Rollout note: tasks already `in_progress` with no recorded `task_start_sha` now fail closed as `reversal_verdict_unobserved` at close; the verification-owed green-build handback must supply a fresh verdict (with its `worktree_digest`) for the final worktree before `--verification-complete`.
- Per-head whole-tree test gap on the first four deliverable heads noted in section 1.
