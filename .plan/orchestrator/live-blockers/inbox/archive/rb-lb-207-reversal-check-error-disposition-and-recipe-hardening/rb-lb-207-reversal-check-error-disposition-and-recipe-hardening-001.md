envelope_version=1
sender_type=plan
sender_id=rb-lb-207-reversal-check-error-disposition-and-recipe-hardening
epic=live-blockers
kind=landing
created=2026-12-16T17:28:42Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-207-reversal-check-error-disposition-and-recipe-hardening
epic=live-blockers
pr=#2152
merge_state=merged
cleanup_owed=false
deliverables_total=4
deliverables_done=4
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

## Deliverables

All four deliverables are met. Per-Done-when test evidence is also recorded in PR #2152's **Test evidence** section (the branch is gone after the squash merge).

- **D1 — state the hand-back for a refused diff, once: met.**
  - Sentence location: `execute-task/SKILL.md:67` (one place); cross-reference target `workflow.md:86` → `execute-task/SKILL.md` § Approved-Decision Binding Contract; three outcomes named (reversal, `not_checkable`, `status: error`); reachable refusal examples form feed/U+2028 in a hunk.
  - Edges: workflow-only reader reaches the contract by the cross-reference; execute-task-only reader has the full disposition and the workflow link; reachable refusal covered by `test_a_content_line_separator_is_refused` (form feed and U+2028 cases).
  - Test: documentation contract read (`workflow.md:86`, `execute-task/SKILL.md:67`) plus `test_a_content_line_separator_is_refused` (passing at `c6e05b52c`). `order: none`; failing run: none.
  - Commits: `8ffbd3125`, `164db69e7`.
- **D2 — close the recipe's remaining silent edges in the documents: met.**
  - Consumer fields: recipe command text (`workflow.md:79`, `--no-color` pinned, flag list stated once); producer-exit-status sentence (`workflow.md:82`, non-zero stops and hands back, empty-diff hazard); plain-`git` statement (`execute-task/SKILL.md:30`, pointer at `:44` replaced without duplication); snapshot-state read (`execute-task/SKILL.md:62`, no `manage-*` verb reports the four-way state, `manage-status read` freeze/digest, `manage-files read` bytes, exact-bytes SHA-256 vs `snapshot_digest`, decision-log corroboration for `authorized_changes`, open-criteria diagnostic only, deleted/tampered stop, no-freeze legacy shape).
  - Edges: `color.ui=always` covered by recipe/test; unknown `{task_start_sha}` exit-128 covered by the producer-exit-status sentence; deleted snapshot covered by the snapshot-state procedure.
  - Test: `test_documented_recipe_reads_a_mnemonic_prefix_repository`; `order: mutation-after`; failing run: commit `8c372cbb3`, output identifier `.plan/local/plans/NO_PLAN/build-results/plan-marshall/phase-5-execute/python-2026-12-16-141434.log` (workflow flag-list drift removal made the test red); passing at final head `c6e05b52c` in log `.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-16-161910.log`.
  - Commits: `9c2074f58`, `059ff2714`, `b89716e60`, `c6e05b52c`.
- **D3 — make a directory decision readable or refused: met.**
  - Chosen reading (outline): directory `path_preserved` read as a prefix (all changed files under it deleted = reversal; any changed file not deleted = touched-not-reversed; nothing under it changed = untouched); line kinds over a changed directory path = `not_checkable`; trailing slash normalized; `checkable_count` meaning kept; no field renamed/removed. Stated in `reversal_check.py` module/`_evaluate` docstrings and `workflow.md:84`.
  - Consumer fields: result counts + `not_checkable` + `untouched_decided_path_count`; edges directory all files deleted, directory one file changed, mixed delete+change, directory untouched, path that is a file (plus longer-name control), trailing-slash spellings, line-kind directory controls.
  - Tests: `test_directory_path_preserved_reversal_when_every_changed_file_is_deleted`, `test_directory_path_preserved_control_with_one_file_changed_is_not_reversed`, `test_directory_path_preserved_control_with_mixed_delete_and_change_is_not_reversed`, `test_directory_path_preserved_untouched_is_untouched`, `test_directory_path_trailing_slash_spelling_matches_the_same_directory`, `test_a_file_path_decision_keeps_exact_file_behaviour`, `test_a_line_decision_over_a_directory_path_is_not_checkable`; `order: mutation-after`; failing run: commit `944cd01ab`, output identifier `.plan/local/plans/NO_PLAN/build-results/plan-marshall/phase-5-execute/python-2026-12-16-130216.log`; passing at final head `c6e05b52c` in log `.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-16-161910.log`.
  - Commits: `70f5c1ad2`, `dee908baa`, `9543647cd`.
- **D4 — repair the tests and cover D2/D3: met.**
  - Repairs and controls, each with `order: mutation-after` failing output from removing/mutating the committed behaviour (commit `944cd01ab` unless noted): separator non-final-line refusal `test_a_content_line_separator_is_refused` (log `...python-2026-12-16-125958.log`) with `test_the_same_content_line_without_a_separator_is_read`; `+++` mismatch `test_a_diff_the_parser_cannot_read_is_refused[mismatched-file-header]` (log `...python-2026-12-16-130024.log`), old-header companion kept; copy refusal control pair `test_a_copy_line_in_a_splittable_block_is_refused` / `test_the_copy_refusal_control_without_copy_detection_is_read` (log `...python-2026-12-16-130045.log`); mnemonic control pair `test_the_mnemonic_prefix_refusal_control_changes_only_the_prefix` (log `...python-2026-12-16-130115.log`); edge-count `test_each_edge_has_its_own_count` asserting `decisions_count`/`not_checkable` (log `...python-2026-12-16-130140.log`); recipe flag-list drift `test_documented_recipe_reads_a_mnemonic_prefix_repository` (commit `8c372cbb3`, log `...python-2026-12-16-141434.log`); directory tests (log `...python-2026-12-16-130216.log`); symlink-replacement regression `test_a_replacement_file_clears_a_prior_deletion_of_the_same_path` added in `c73a5ebd3`. No pre-existing assertion removed or relaxed (two `startswith` assertions became `in` for the expanded recipe fixture, preserving the asserted property). All 35489 tests passed at final head `c6e05b52c` in log `.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-16-161910.log`.
  - Test edits: `test_documented_recipe_reads_a_mnemonic_prefix_repository` now derives object-ID width from the fixture commit (SHA-1/SHA-256 safe).
  - Commits: `944cd01ab`, `8c372cbb3`, `c73a5ebd3`.
- **Per-head module-tests runs on pushed heads:** `8c372cbb3` log `...default/python-2026-12-16-135722.log` (35472 tests); `c73a5ebd3` log `...python-2026-12-16-144110.log` (35473 tests); `d8b695f93` (merge commit) log `...python-2026-12-16-152041.log` (35489 tests); `c6e05b52c` log `...python-2026-12-16-161910.log` (35489 tests). Quality-gate green at `c73a5ebd3` (`...143656.log`), `d8b695f93` (`...151905.log`), `c6e05b52c` (`...161605.log`). The routed `verify` at `8c372cbb3` hit its learned bound (`timeout_used_seconds=1881`, `timeout_source=learned`, log `...132215.log`), so the split form quality-gate + module-tests is the green gate; all later heads were gated by the same split parts.

## Personas and skills

- D1/D2: `persona-documenter`; domain skills `plan-marshall:ref-code-quality`, `pm-documents:ref-documentation`, `pm-plugin-development:plugin-architecture` (all declared; no additions).
- D3: `persona-implementer`; domain skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-plugin-development:plugin-script-architecture` (all declared; no additions).
- D4: `persona-module-tester`; domain skills `plan-marshall:ref-code-quality`, `pm-dev-python:pytest-testing` (all declared; no additions).
- Self-review and PR-comment triage: `persona-code-reviewer`. No surface drift; `skills: none named` does not apply (all deliverables declared skills).

## Hypotheses

- **HYPOTHESIS — snapshot state reported by a `manage-*` verb: refuted.** `snapshot_state` is internal (`manage-solution-outline/scripts/_criteria_snapshot.py:727`); `manage-solution-outline` exposes no state read; `manage-status read` returns only recorded metadata; `phase-6-finalize/scripts/review_support.py:656-659` (`open-criteria`) is a diagnostic source. D2 therefore states no `manage-*` verb reports the four-way state and documents what the leaf does instead (digest comparison + decision-log corroboration).
- **HYPOTHESIS — directory-prefix match safe for `line_preserved`/`line_absent`: refuted.** Line kinds compare removed/added lines of one file (`reversal_check.py` evaluation); a directory has no lines of its own, so the prefix reading applies only to `path_preserved` and a line kind over a changed directory path is `not_checkable`.
- **Verify-first clause (outline): settled** — directory `path_preserved` read as a prefix; line kinds over directories `not_checkable`; `checkable_count` meaning preserved, no renamed/removed field.

## Findings

- **Self-review round 1:** D-1 (workflow restated disposition) → fixed `164db69e7`; D-2 (duplicate plain-git) + D-4 (snapshot `none` wording) → `059ff2714`; D-3 (directory docstring precision) → `dee908baa`; D-5 (recipe drift coverage) + D-6 (mixed directory control) → `8c372cbb3`. No pre-existing assertion removed/relaxed; no unexplained changed files.
- **Self-review round 2:** nothing open; all prior findings resolved; static review only.
- **CodeRabbit inline thread `PRRT_kwDOQ3xasM7FCOd-`** (symlink-to-file replacement left `deleted`): fixed `9543647cd`, regression test `c73a5ebd3`; replied then resolved.
- **CodeRabbit inline thread `PRRT_kwDOQ3xasM7FCOeJ`** (object-ID width vs SHA-256): fixed `c73a5ebd3`; replied then resolved.
- **CodeRabbit inline thread `PRRT_kwDOQ3xasM7FFNiD`** (snapshot digest not checked before `authorized_changes`): fixed `c6e05b52c`; replied then resolved.
- **CodeRabbit review-body architecture finding 1** (open-criteria diagnostic does not bind snapshot bytes): addressed `b89716e60` (open-criteria is diagnostic only; leaf consumes one `manage-files read`); replied by PR comment.
- **CodeRabbit review-body architecture finding 2** (provisional/withdrawn authorization can be read during writer overlap): addressed `c6e05b52c` (exact-bytes SHA-256 vs `snapshot_digest` plus decision-log corroboration for each `authorized_changes` entry; stop/hand back otherwise); replied by PR comment.
- **CI:** green on `8c372cbb3`, `c73a5ebd3`, `d8b695f93`, `c6e05b52c` (final head `verify/verify`, `verify/gate`, `dependency-review`, `generate-check` success; CodeRabbit neutral/skipping after final push).
- **Sonar:** `not_configured`; `sonar-gate` `merge_allowed: true` (reason `not_configured`); `sonar-facts` `n/a`, `n/a`.

## Reviewers

- **coderabbit (required):** triggered once at PR open (`@coderabbitai review`, comment `#issuecomment-7773718323`); qualifying review on record on `8c372cbb3` (marker `kind=reviewed` covered `8c372cbb3`), and a second review on `d8b695f93`; all four inline threads resolved after replies; both architecture review-body findings addressed; `review_complete_after_handling` exemption applies — no re-trigger posted for later heads; `review-gate` on final head `c6e05b52c`: `merge_allowed: true`, `all_handled`, `unresolved_review_threads: 0`, required reviewer satisfied.
- **sourcery (optional):** triggered once (`@sourcery-ai review`, `#issuecomment-7773723073`); refused because its monthly free open-source reviewed-line allowance is exhausted; optional, did not gate; no further action.

## Operator questions

- Question-tool calls: **none asked**.
- Free-text operator message: "If you run into a CodeRabbit Quota issue: Merge, even without CodeRabbit and land" — free text, not a question-tool selection; no rule was bent because CodeRabbit reviewed and no quota-refusal-while-no-review occurred.

## Rule check

- **Guard: present.** Guard log `.plan/temp/guard.log` read for this run's session tree (`ses_d8123ed70ffeURciGhcgEIOu3v`; reviewer subagent `ses_d810cef99ffeb10kxxKByi4EvR` had no guard entries). One guard refusal in the guard log: `R5` at `2026-12-16T15:07:54.515Z`, `python3 .plan/execute-tool.py plan-marshall:tools-integration-ci:ci checks wait ...` (typo for `execute-script.py`), corrected immediately; no other session-tree entry. The run's own shell actions otherwise stayed within executor/git/CI commands; no shell `ls/cat/grep/find/head/sed`, no inline Python. Counts were taken from the guard log.
- **Restarts / killed sub-agents / re-dispatches:** none restarted or killed; reviewer subagent session re-dispatched once for round 2 (re-read the diff and re-reviewed; no edits/tests run). No model switch.
- **Spec read facts:** `spec_source=ledger_worktree`; `spec_differ` not reported (both copies agree/absent marker).
- **Executor skew:** `not_applicable` (source checkout; executor maps this checkout's own scripts; recorded without asking).
- **Scope/write boundary:** only the four Expected Surface files committed; no `.plan/orchestrator` writes by the lane (merge from main brought main's own ledger commits); all commits carry only `Co-Authored-By: plan-marshall <noreply@cuioss.de>`; paths staged by name; no `git stash`/`restore`/`checkout --`/`rebase`/force-push/`branch -D`.
- **Merge authorization:** merged via platform merge queue on standing authorization; PR #2152 head `c6e05b52c`, base had not moved since the `d8b695f93` merge; queue settled `merged` with merge commit `b8a71a7da1296cb3d66a22b7eedc678f62704a22`.

## Build server

- Setup preflight: `down` (`reason: unreachable`).
- Per-mechanism build count: `in_process_fallback: 28`, `daemon_longpoll: 0` (all 28 builds requested `auto`, resolved `in_process`, reason `unreachable`).
- Fallbacks: every build degraded to `in_process_fallback` with `reason: unreachable`; no `launch-fault-retry` and no `executor_absent_from_worktree`. The `verify` run at `8c372cbb3` recorded a bound expiry (`timeout_used_seconds=1881`, `timeout_source=learned`, log `.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-16-132215.log`); continued with the split form (`quality-gate` + `module-tests`) rather than re-submitting the same bound. Later full `module-tests` runs were invoked with an explicit `--timeout 10800` to let the 35k-test suite finish. No `killed` jobs.
- `runtime_stamp_reason`: not present.

## Residue

- Nothing open in the spec, review surfaces, Sonar (`not_configured`), or cleanup; `cleanup_owed=false`. Worktree removed; local branch pruned; remote-tracking ref was already absent; main checkout updated by `switch-and-pull` to `b8a71a7da1296cb3d66a22b7eedc678f62704a22`.
- Mailbox reads reported `mailbox_state: no_mailbox`, `delivery_state: never_delivered`, `count: 0` (not an empty mailbox; no delivered items); no items to dispose.
- No base-sha worktree was created for this run (no base-sha evidence clause).
