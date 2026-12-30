envelope_version=1
sender_type=plan
sender_id=rb-lb-236-build-environment-reaches-maven-and-gradle
epic=live-blockers
kind=landing
created=2026-12-30T13:05:48Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-236-build-environment-reaches-maven-and-gradle
epic=live-blockers
pr=#2230
merge_state=merged
cleanup_owed=false
deliverables_total=3
deliverables_done=3
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2360
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present

## 1. Deliverables

All 3 deliverables meet the Done-when as written; evidence is in PR #2230 body § Test evidence and the logs below.

- Done-when (D2 — reading `--env` whole; order `test-first`): **met**.
  - Tests: `test_build_env_option.py::test_quoted_value_with_spaces_is_kept_whole` (control `test_simple_value_without_spaces_control`), `test_repeated_env_flags_all_count_and_later_name_wins` (control `test_single_env_flag_control`), `test_invalid_env_refuses_before_any_build_in_every_mode` (3 defects × 3 modes; control `test_valid_env_control_starts_the_build`), `test_describe_command_reads_quoted_env_with_the_same_reader`, `test_unquoted_space_value_falls_back_to_the_old_duration_key`, `test_unreadable_env_is_described_without_an_exception`.
  - Failing run: commit `78f0c1758856`, output identifier `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-29-234916.log` (12 failed, 5 passed). Passed at `f356749a8`, output identifier `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-30-000823.log` (17 passed).
- Done-when (D1 — shared `--env` and in-process route for Maven and Gradle; order `test-first`): **met**.
  - Tests: `test_build_env_tools.py::test_build_env_parser_keeps_quoted_and_repeated_occurrences` (control `test_build_env_parser_simple_control`), `test_build_env_invalid_is_refused_for_every_tool`, `test_build_env_auto_runs_in_process_and_names_the_reason`, `test_build_env_daemon_is_refused_and_starts_no_build` (control `test_build_env_without_env_flag_still_routes`), `test_build_env_no_parallel_reaches_the_lock` (flagged/control), `test_build_env_value_with_spaces_reaches_the_started_process` (through the worktree executor), `test_build_env_daemon_refuses_before_the_started_process` (through the worktree executor), `test_build_env_reaches_the_script_through_the_executor`, and `test_maven_run.py::test_build_env_maven_zero_test_guard_still_sees_the_result`.
  - Failing run: commit `f356749a8`, output identifier `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-30-010642.log` (23 failed, 33 passed). Passed at `7251d3d59`, output identifier `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-30-012624.log` (56 passed); executor-path tests added in `c1f40e0e7` (74 focused tests passed, log `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-30-065027.log`).
- Done-when (D3 — `env_not_applied`; order `test-first`): **met**.
  - Tests: `test_build_env_not_applied.py::test_build_env_not_applied_list_belongs_to_the_build_tool_config`, `test_build_env_not_applied_reports_maven_names_for_every_routed_status` (success/error/killed/running × TOON/JSON), `test_build_env_not_applied_reports_gradle_names`, `test_build_env_not_applied_presence_control` (no variables/empty/one variable), `test_build_env_not_applied_is_absent_in_process`, `test_build_env_not_applied_keeps_a_newline_in_a_name_from_breaking_toon`, `test_the_server_baseline_env_list_is_unchanged`.
  - Failing run: commit `7251d3d59`, output identifier `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-30-020439.log`. Passed at `4f1cfd0f6`, output identifier `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-30-021229.log` (15 passed); later review fixes revalidated in full module-tests below.
- Commits: `f356749a8` (D2), `7251d3d59` (D1), `4f1cfd0f6` (D3), test/typing follow-ups `5bb9ce9c6`, `20121f164`, `16acd1d5c`, `64c160229`, review/doc follow-ups `c1f40e0e7`, `7f14767da`, `bdc85d429`, base merge `c429f4c51`; merged as `6ba33f20d`.
- Per-head test runs against pushed heads:
  - `20121f164`: full module-tests passed, 38334 executed, `.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-30-055515.log`.
  - `c1f40e0e7`: full module-tests failed on unrelated timing flake `test_run_alone_processes.py::test_no_other_build_runs_beside_a_flagged_one` (passes alone, log `.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-30-070315.log`); CI run `52698991357` failed only unrelated timing flakes in `test_cancel_a_single_build.py`; test-compile passed (`.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-30-065956.log`).
  - `16acd1d5c`: full module-tests failed on our new harness-guard finding R5 (fixed in `64c160229`); test-compile passed (`.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-30-081016.log`).
  - `64c160229`: full module-tests passed, 38337 executed, `.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-30-084545.log`; test-compile passed (`.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-30-084504.log`).
  - `7f14767da`: full module-tests passed, 38337 executed, `.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-30-095318.log`.
  - `c429f4c51` (base merge): full module-tests passed, 38417 executed, `.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-30-105508.log`; test-compile passed (`.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-30-105411.log`).
  - `bdc85d429` (final head): full module-tests passed, 38418 executed, `.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-30-120752.log`; test-compile passed (log job `0570f12e7768420db054e19ef9e693c2`); CI run `52746532872` verify passed.

## 2. Personas and skills

- Persona applied for all three deliverables: `persona-implementer` (spec `Persona: implementer`).
- D1/D3 skills loaded as standards: `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`, `pm-plugin-development:plugin-script-architecture`, `pm-plugin-development:plugin-architecture`. D2 skills: the same four without `plugin-architecture`. Test authoring followed `pm-dev-python:pytest-testing` and `pm-dev-python:python-core`.
- Surface drift: `_build_shared.py` and `_build_result.py` were touched although the spec's Expected Surface did not name them — both are Python build-framework modules already covered by the loaded `pm-dev-python:python-core` and `pm-plugin-development:plugin-script-architecture` standards; `skills added: none (existing python/plugin standards applied), reason: required to carry env_not_applied/env_not_applied_hint through every result branch and type it in DirectCommandResult`. `build-npm/SKILL.md` and `build-pyproject/SKILL.md` were updated for doc accuracy.

## 3. Hypotheses

- H1 (shared `--env` move breaks no other `add_run_subparser` user): **confirmed** — `test/plan-marshall/manage-tasks/test_freshness_notation_crosscheck.py:1115-1157` derives the expected flag map from the shared parser plus npm/pyproject extras; `test/plan-marshall/script-shared/test_build_cli.py:129-160` calls `add_run_subparser` with defaults.
- H2 (freshness check needs only a changed comment): **confirmed** — `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py:501-539` already strips `--env` and `_MULTI_TOKEN_VALUE_FLAGS`; `func:`input` field path is read at lines ~1101. After CodeRabbit review the flag map is derived from parser declarations (`_derive_executor_run_flags`, lines 517-530) instead of a literal, preserving the same behaviour.
- H3 (one routed branch covers terminal, running and killed results): **confirmed** — `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py:2070-2082` is the single `if routed is not None:` branch where `env_not_applied`/`env_not_applied_hint` are attached; `_build_shared.cmd_run_common` carries them through every formatter branch.

## 4. Findings

- Self-review round 1 findings (all fixed, none left open): stale worktree executor (refreshed; executor-path tests added); missing `mypy(test)` coverage in the split verification (test-compile run and green); progress-file count/citation errors (corrected); `build-npm/SKILL.md` doc drift (fixed); legacy `_variant` fallback untested (test added); `_variant` docstring overclaim (narrowed); test naming/Gradle env-var/executor probes (fixed). A second sub-agent round was **not** re-dispatched after the fixes — process deviation, recorded under Rule check.
- PR #2230 comments: CodeRabbit review on `c1f40e0e7` left 3 inline minor findings: freshness registry (answered, then actually derived in `7f14767da`; bot acknowledged Addressed and thread resolved), env cleanup mirror in test (`16acd1d5c`), all-tool test roster mirror (`16acd1d5c`); review on `c429f4c51` left 2 inline minor findings: TOON newline injection and duplicated env field list (both fixed in `bdc85d429`; replies and resolutions recorded). Final `review-gate --required-reviewer coderabbit`: `merge_allowed: true`, `unresolved_review_threads: 0`, `review_body_findings_total: 0`, `review_body_findings_handled: 0`, `all_handled`.
- CI failures: `c1f40e0e7` run failed only unrelated timing flakes in `test_cancel_a_single_build.py` (2 tests); local module-tests on `c1f40e0e7` failed only unrelated timing flake `test_run_alone_processes.py` (passes alone, log `707b0316…`); `16acd1d5c` failed our own R5 guard (fixed in `64c160229`); routed `verify` on `20121f164` hit the daemon's 1800s supervisory bound (timeout) and was replaced by split parts (`quality-gate`, `test-compile`, `module-tests`) all green. Final CI run `52746532872` on `bdc85d429` passed.
- Sourcery (optional) refused review on monthly quota; non-gating.

## 5. Reviewers

- `coderabbit` (required): triggered on `20121f164`; quota refusal observed (rate limit, 33 min notice, refused at 06:21Z). Qualifying review on record for `c1f40e0e7` (COMMENTED, marker `final_review_risk_coverage` `kind=reviewed`, `coveredCommitId=c1f40e0e7`) and later review coverage names `c429f4c51`; all 5 inline findings handled (3 in the first review, 2 in the merge-head review), all threads resolved, review body findings 0/0. **Standing review authorization:** `review_complete_after_handling=true`, so later heads raised no re-trigger obligation; the review on record is the qualifying review, and every finding was fixed or answered in a pushed commit. Re-trigger history: initial trigger 06:21Z → rate-limit refusal; an extra trigger at 07:36Z after the qualifying review had already landed returned “Already reviewed the last commit”; review on `c429f4c51` found two minors fixed in `bdc85d429`.
- `sourcery` (optional): triggered on `20121f164`; refused on monthly free allowance; not gating. No wait/re-trigger policy applies to an optional bot.

## 6. Operator questions

- None asked; no free-text operator messages. (No question tool call was needed: the merge gate passed on the recorded evidence.)

## 7. Rule check

- Guard: `guard: present` on this harness. `.plan/temp/guard.log` has **1 refusal** in this run’s session `ses_d3bdf254bffe0ioZhh0JxrGeYT`: `R5` for the accidental shell command `python3 .plan/execute-tool` (typo for `execute-script.py`); corrected immediately with a proper executor call. No other guard refusal lines exist for this session; the run used the executor for scripts, resolved build commands for builds, and the CI abstraction for all PR/CI operations.
- Spec read: `spec_source: ledger_worktree`; no `spec_differ` marker was reported (worktree copy and main copy agreed).
- `executor-skew`: `not_applicable` (source checkout; executor version `0.1.2360`), recorded; worktree executor was refreshed after the bundle change (`executor_regenerated: true`).
- Self-review process deviation: round 1 findings were fixed, but the second sub-agent confirmation round was not re-dispatched before the PR merge; all findings are recorded above and are closed.
- Shell discipline: one command per shell call throughout (no chains, loops, heredocs, pipes or inline Python); file reads/searches through file tools; temp files only under `.plan/temp/`; repository edits only in the worktree; all CI/PR actions via the CI abstraction; all commits carry the resolved `Co-Authored-By: plan-marshall <noreply@cuioss.de>` trailer; PR body carries no attribution.
- Build discipline: every build went through the resolved `build` commands; no direct wrapper/test-lint interpreter calls; default routing `auto` used for every build; no `--execution-mode` flag was passed.

## 8. Build server

- Setup preflight (worktree): **ready**, registered.
- Per-mechanism build count: **`daemon_longpoll`: 38 submissions** (red/green test iterations, quality-gate/test-compile/module-tests, full verify attempts, targeted filters); **`in_process_fallback`: 0**.
- Fallbacks: **none** — no `degraded` result, no launch-fault retry, no `--execution-mode in_process` build, no `killed` job. One routed `verify` hit the daemon’s 1800 s supervisory bound (`status: timeout`, job `1d068445…` / `b11145f6…` attempt); per section 4 the split parts were run instead: `quality-gate` (`.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-30-120434.log`), `test-compile`, and `module-tests` (`.plan/local/plans/NO_PLAN/build-results/default/python-2026-12-30-120752.log`, 38418 executed) were green on the final head.
- `runtime_stamp_reason`: none — every runtime-stamp field was read (`harness=opencode`, `model=deepseek-v4.1-flash/high`, `effort=high`, `plugin_version=0.1`, `executor_version=0.1.2360`).

## 9. Residue

- Optional `sourcery` review is unavailable until the monthly quota resets (optional, non-gating).
- Second self-review confirmation round was not re-dispatched after round-1 fixes (recorded under Rule check); no open findings remain.
- No base-evidence worktree exists and `cleanup_owed=false`; the plan worktree was clean and removed, local/remote branch pruned, and main switched/pulled to `6ba33f20d79485825c52880fc2522c7fdbb2eb41`.
