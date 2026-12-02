envelope_version=1
sender_type=plan
sender_id=rb-lb-187-build-verdict-tie-degraded-reader
epic=live-blockers
kind=landing
created=2026-12-02T01:10:40Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-187-build-verdict-tie-degraded-reader
epic=live-blockers
pr=#2086
merge_state=merged
cleanup_owed=false
deliverables_total=5
deliverables_done=5
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2216
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

# Landing: PLAN-LB-187 — close the degraded-reader gap and the build-verdict-tie residue

PR [#2086](https://github.com/cuioss/plan-marshall/pull/2086), merge commit `9f4bd919d94a3d0f13fd7548584b9df1b8848342`.
Commits: `77d73ce3c` (implementation), `ef2903b28` (self-review round 1), `dd477c7b4` (self-review round 2), `b708d82ee` (CodeRabbit fixes).
guard: present (one R2 refusal, below).

## 1. Deliverables

Base sha `77b2b6d25`; head `b708d82ee`. Base-evidence marshalld logs: `bef7d505a44e455bb4f27c567eaf5997` (D1/D2/D3/D4 pin), `80e2e5dac9924d4fbb02b8ea64dae7ff` (D5 + D4 pin), `30405dabae894d0d8dc100633a83dd4e` (CodeRabbit review-fix probes). Every "test-first" line was seen failing at `77b2b6d25` in one of those runs.

- **D1 - MET.** `test_the_degraded_reader_requires_each_scopes_newest_row_to_be_green` (done and skipped) - order test-first, failing run `77b2b6d25` (bef7d50), passed `b708d82ee`. Controls: `test_the_degraded_reader_admits_a_same_scope_rerun_and_another_scope`, `test_a_module_scoped_green_gate_does_not_override_a_red_whole_tree_gate`, `test_a_green_whole_tree_gate_admits_beside_a_scoped_row` - order none. Commit `77d73ce3c`.
- **D2 - MET.** `test_an_unresolved_tree_is_never_the_same_tree` - test-first, `77b2b6d25` (bef7d50). Controls: `test_an_identical_replay_at_an_unresolved_tree_is_still_admitted`, `test_an_identical_replay_over_an_existing_consumption_is_admitted`, `test_a_different_refusal_code_at_the_same_tree_is_refused` - order none. The unresolved-tree replay also requires the whole completion unchanged (`test_an_unresolved_tree_replay_with_a_new_anchor_is_refused`, test-first, `77b2b6d25` log 30405dab). Commits `77d73ce3c`, `b708d82ee`.
- **D3 - MET.** `test_a_scoped_red_behind_a_newer_narrower_green_still_refuses` (test-first, bef7d50), `test_the_restamp_admits_a_red_superseded_by_a_later_green_of_the_same_arm` (test-first, bef7d50), `test_the_restamp_admits_a_green_row_whose_arm_cannot_be_read` (test-first, bef7d50), `test_the_restamp_supersedes_a_rerun_with_reordered_modules` (test-first, 30405dab). Control: `test_an_unreadable_arm_beside_a_green_status_admits` (order none, holds at base). Commits `77d73ce3c`, `b708d82ee`.
- **D4 - MET.** `test_the_phase6_restamp_refusal_list_names_every_table_code` (test-first, bef7d50/80e2e5d), `test_a_fresh_answer_admits_the_next_refusal` (order none, control; drives `cmd_halt_answer`), plus the same-tree/different-code and replay-over-consumption tests. Commit `77d73ce3c`.
- **D5 - MET.** `test_no_document_states_the_superseded_scope_or_tree_rules` (test-first, `77b2b6d25` log 80e2e5d). Commit `ef2903b28`/`dd477c7b4`.

Per-head test runs: `module-tests plan-marshall --filter test_mark_step_done_build_verdict` 81 passed at `b708d82ee`; `--filter mark_step` 178 passed; `quality-gate` green; `verify` green (job `e6aac0db4c9e4bbd97c561ce444acf50`, 930 s); CI verify green on `b708d82ee`.

## 2. Personas and skills

- D1/D2/D3: `persona-implementer`; skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`, `pm-plugin-development:plugin-architecture`.
- D4: `persona-module-tester`; skills `plan-marshall:ref-code-quality`, `pm-dev-python:pytest-testing`, `pm-plugin-development:plugin-architecture`.
- D5: `persona-documenter`; skills `plan-marshall:ref-code-quality`, `pm-documents:ref-documentation`, `pm-plugin-development:plugin-architecture`.
- Self-review rounds 1-2: `persona-code-reviewer`. Surface drift: none; `skills added: none`.

## 3. Hypotheses

- degraded shape admits a scoped green over another scope's red — CONFIRMED, `_cmd_mark_step.py:766-779,914` (pre-change).
- `None == None` treats an unresolved tree as the same tree — CONFIRMED, `_cmd_mark_step.py:1207-1211,1234` (pre-change).
- the re-stamp path is reachable with `gated_steps is None` — CONFIRMED: the build-gate-set check runs before the `is_restamp` handling in `cmd_mark_step_done`.
- test docstring `:1352-1357` and comment `:1429` repeat the false first-completion claim — CONFIRMED.
- three tests missing (same tree/other code, replay over existing consumption, two scoped bundles) — CONFIRMED; all three added.

## 4. Findings

- Self-review round 1: F1 unreadable carve-out now stated; F2 a pre-existing test definition an edit had merged was restored; F3/F4/F5 stale comments/docstrings/table rows updated; F6 mypy `-> Any`. All fixed at `ef2903b28`.
- Self-review round 2: pre-push link-instead-of-restate, `restamp_unreadable` rows, re-stamp arm-less carve-out prose, case-insensitive D5 pin. Fixed at `dd477c7b4`. Round 2 reported nothing else open.
- CodeRabbit (head `dd477c7b4`): (Major) unresolved-tree replay must require the whole completion unchanged; (Minor) module order in the scope identity. Both fixed at `b708d82ee`; threads `PRRT_kwDOQ3xasM6-Wvpv` and `PRRT_kwDOQ3xasM6-Wvpg` replied + resolved. Sourcery refused on quota (optional).

## 5. Reviewers

- coderabbit (required, `quota_limited`, `review_complete_after_handling`): reviewed `dd477c7b4`, 2 findings, both handled; no re-trigger posted for `b708d82ee` (done exemption). `review-gate --required-reviewer coderabbit --pr-number 2086` → `merge_allowed: true`, `all_handled`, `unresolved_review_threads: 0`, `review_body_findings_total: 0`.
- sourcery (optional): refused on a 7-day quota; not gating.

## 6. Operator questions

None asked. No free-text operator messages.

## 7. Rule check

- guard: present. One refusal recorded for this run: `2026-12-01T22:07:02Z R2` on `rm` of a base-evidence probe file (base-tree cleanup), session `ses_dcc799907ffe2u7g4i6yF0eXk0`; replaced with `git clean -f`, which the guard allowed. No other shell file operations, no `git grep`, no inline Python, no temp writes outside `.plan/temp/`.
- I opened the build `log_file` under `.plan/local/...` as the skill directs for reading a build result.
- Spec read: `spec_source=ledger_worktree`, no `spec_differ`.
- `executor-skew`: `not_applicable` (source checkout; executor 0.1.2216). Recorded, never asked.
- No model/effort switch during the run.

## 8. Build server

Setup preflight: `ready`. Every submitted build ran routed (`mechanism=daemon_longpoll`) - the two filtered `module-tests` runs, the four `quality-gate` runs, the three `verify` runs, and the base-evidence runs. Fallbacks: none. Killed jobs: none. No `degraded` results.

## 9. Residue

- The local `verify` initially failed on `test_target_tree_foundational_skill_freshness` (a fresh worktree never runs `generate-claude`, so `target/claude/*/.claude-plugin/plugin.json` is absent). Reproduced identically at the base sha `77b2b6d25` (job `bbf91905997c4141b1c092a67584e647`); not related to this change, and resolved once `target/claude` was generated locally. CI's `generate-check` precedes `verify`, which passed.
- Out of scope per the spec and still open: the trust-model residual (a leaf can call `halt answer`) and the concurrent status-write residual.
- `cleanup_owed=false`: both base worktrees removed clean, the plan worktree removed, the branch pruned local+remote, main at `9f4bd919`.
