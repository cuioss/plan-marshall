envelope_version=1
sender_type=plan
sender_id=rb-lb-215-manifest-and-status-correctness-leftovers
epic=live-blockers
kind=landing
created=2026-12-17T03:37:30Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-215-manifest-and-status-correctness-leftovers
epic=live-blockers
pr=#2154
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

guard: present

# PLAN-LB-215 landing report — manifest, status and executor-refresh correctness leftovers

## 1. Deliverables

Test evidence for every line below is in PR #2154 body § **Test evidence** (the branch has been removed, so the PR body is the lasting record).

1. **Met** — D1 keep Maven module identity and routed e2e step. Tests: `test_routed_e2e_prefilter.py::test_routed_e2e_step_kept_when_footprint_lacks_e2e_role`, `::test_routed_e2e_step_kept_on_empty_footprint`, `::test_routed_non_e2e_gated_step_is_still_prefiltered`, `::test_task_that_keeps_its_command_records_no_routed_step`, and `test_compose_execution_tier_resolve.py::TestResolveCommandTierUsesCanonicalIdentity`. Order: **test-first**; failing run `f4a0b80f7` logs `python-2026-12-16-153855.log` (4 failed) / `python-2026-12-16-153921.log` (3 failed). Commit `d860231df`.
2. **Met** — D2 compile/test-compile orchestrator handback. Tests: `test_compile_test_compile_handback.py` (7 tests) and `test_compose_execution_tier_orchestrator.py::TestBuildPhaseCanonicalHandback` (6 rewritten tests). Order: **test-first**; failing run `6d43788fb` logs `python-2026-12-16-155002.log` (6 failed) / `python-2026-12-16-154942.log` (3 failed). Commit `2aea30d28`.
3. **Met** — D3 criteria identity token normalised on both sides. Tests: `test_criteria_identity_token.py` (21 tests, including `test_decorated_spelling_names_the_plain_identity`, `test_double_hyphen_inside_a_word_is_not_a_single_hyphen`, `test_separator_only_identity_never_matches`, `test_plain_spelling_is_unchanged`). Order: **test-first**; failing run `226310b88` log `python-2026-12-16-155746.log` (12 failed). Commit `439663de3`.
4. **Met** — D4 accepted scope bound to reviewed head. Tests: `test_lb204_accepted_scope.py` (`test_an_acceptance_with_the_checkout_detached_at_the_reviewed_head_is_allowed`, `test_an_acceptance_with_an_unreadable_checkout_head_is_refused`, `test_an_acceptance_with_a_raising_checkout_head_read_is_refused`, plus existing close cases). Order: **test-first**; failing run `8625c7305` log `python-2026-12-16-160232.log` (3 failed). Commit `468bd733b`.
5. **Met** — D5 fail closed on unreadable supersede row / re-stamp reads every own row. Tests: `test_mark_step_done_build_verdict_unreadable.py` (17 tests rewritten/new, including `test_a_different_arm_whole_tree_success_does_not_clear_an_unreadable_row`, `test_a_same_arm_whole_tree_success_clears_an_unreadable_row`, `test_every_row_unreadable_refuses`, `test_the_whole_tree_restamp_reads_every_own_row`). Order: **test-first**; failing run `ce14463d5` log `python-2026-12-16-160825.log` (6 failed). Commit `f46b31137`.
6. **Met** — D6 byte-identical executor regeneration reported as produced; cache fallback narrowed. Tests: `test_prepare_execute_execute_core.py::TestIdenticalRegenerationOutcome` (5 tests, including `test_identical_regeneration_reports_produced_and_skips_the_cache_fallback`, `test_identical_bytes_without_the_unchanged_declaration_is_wrote_nothing`, `test_absent_executor_with_an_identical_result_stays_not_produced`, `test_detached_consumer_reuse_accepts_an_identical_cache_regeneration`). Order: **test-first**; failing run `0b663a02c` log `python-2026-12-16-161707.log` (2 failed). Commit `e0ad7697a`.
7. **Met** — D7 executor refresh effect observable. Tests: `test_lane_worktree_executor.py::test_the_refresh_makes_the_branch_added_notation_resolve_through_the_worktree_executor` with matched no-refresh control `::test_a_branch_added_notation_does_not_resolve_without_the_refresh`. Order: **none** (test-only deliverable for existing behaviour; no failing output captured). Commit `a2a93c3cc`.
8. **Met** — D8 record `answered_by` and gate on it; seam hypothesis refuted and re-scoped as the spec requires (record declared source, report gate cannot enforce it, never guess). Tests: `test_halt_answered_by.py` (10 tests: `test_answer_records_unknown_when_the_seam_cannot_distinguish`, `test_main_context_answer_is_admitted_without_a_warning`, `test_unknown_context_answer_is_admitted_with_an_unenforceable_flag`, `test_leaf_sourced_answer_is_refused`, `test_legacy_answer_without_the_field_reads_as_unknown_never_main`, `test_unreadable_answer_context_is_refused`). Order: **test-first**; failing run `2f45de3e7` log `python-2026-12-16-164956.log` (8 failed). Commit `ee05adfff` (typing fix `e9c76c2a6`).

Resolved build commands publish no `test-compile`; per-head `module-tests` and full `verify` runs against pushed heads: `d860231df` 1083; `2aea30d28` 1091; `439663de3` 1112; `468bd733b` 1241; `f46b31137` 1246; `e0ad7697a` 588; `a2a93c3cc` 590; `ee05adfff` 1256; `e9c76c2a6` verify 35536; review-fix heads `e132f674f`/`f6c1ef652` 1128/1264/591, `b736d6d9b` 35562/1265, `aa6a136f1` 35570/1134/1267, `6d6fffcbe` 35573/1137/1267, `8c455d273` 35573, `0cce39cae` 35583, `2f8d6f5fb` verify 35617.

## 2. Personas and skills

- Setup/cleanup/landing: lane skill only.
- Implement: `persona-implementer` for D1-D6 and D8; `persona-module-tester` for D7.
- Build gate: lane skill only.
- Self-review rounds 1-6 and PR-comment triage: `persona-code-reviewer`.
- Per deliverable skills: D1-D6 and D8 `plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture`; D7 `plan-marshall:ref-code-quality, pm-dev-python:pytest-testing`. `skills added: none`.

## 3. Hypotheses

- D2 hypothesis "a routed compile can be given the same orchestrator handback as other builds without a new engine verb" — **confirmed** at `manage-execution-manifest.py:1215`, `_manifest_rules.py:1087`, `_manifest_core.py:471`, `_cmd_client_build.py:418-473`.
- D8 hypothesis "the platform-runtime seam distinguishes a leaf from the main context" — **refuted** at `marketplace/bundles/plan-marshall/skills/platform-runtime/scripts/`: 28 operations including `runtime-info` carry no dispatch context; env reads are harness/session/model only; `sub_agent_identity` reads only the PreToolUse hook payload. Re-scoped per spec.
- Test-home hypothesis — **confirmed**: new files `test_routed_e2e_prefilter.py`, `test_criteria_identity_token.py`, `test_halt_answered_by.py` created; other tests edited in the named observed homes.
- Verify-first clause — satisfied: each defect was reproduced by failing tests before code (`order: test-first`), except D7 which is test-only (`order: none`).

## 4. Findings

- **Self-review round 1** — D1 not met (`-pl a,b`/nested selector passed as one module; fixed `e132f674f` + `bab064806`), D8 not met (landing audit absent; fixed `e132f674f`), stale docs/tests F3-F6 fixed `e132f674f`/`bab064806`; F7/F8 refuted.
- **Self-review round 2** — all deliverables met; minor docs/test cleanup fixed `b736d6d9b` (D4 raising-read test, D5 wording, role reference).
- **Self-review round 3** — E1 multi-goal Maven selector precedence and E2-E5 doc cleanups fixed `932decfc9` + `aa6a136f1`.
- **Self-review round 4** — E1 multi-goal `-pl` precedence fixed `b2d000eef` + `6d6fffcbe`; minor docs fixed.
- **Self-review round 5** — no functional defects; routed-e2e pre-filter doc drift fixed `8c455d273`.
- **Self-review round 6** — all eight deliverables met, no remaining findings; `self-review: clear`.
- **PR #2154 initial CodeRabbit inline (5) + review-body**: duplicated canonical-role docs fixed `e132f674f`; multi-module/nested `-pl` fixed `e132f674f`/`bab064806`; routed e2e rejected by build-verdict footprint check fixed `e132f674f`; arm-token fallback picked `-pl` value fixed `e132f674f`; in-process routing row lacked `command_args` fixed `e132f674f`; outside-diff close warning forwarding fixed `e132f674f`; architecture two-write task/manifest handoff answered with stated reason (pre-existing architectural residue outside this leftovers plan).
- **Later CodeRabbit inline findings** — empty explicit selector fail closed, multi-module all `per_task` bound, routed e2e runtime skip marker, Maven option grammar arm recovery, SKILL fast-path list, shared `_VALUE_TAKING_OPTIONS` `-c` arity, Step 11b routed exemption and repeat-yield guard, best-effort rollback wording, canonical-role parametrization guard, refresh reason forwarding: all fixed in `85b74d088`, `e717af06c`, `f9af4af95`, `a76f5bf0b`, `127d162bd`, `0cce39cae`; architecture routed integration drop, Maven path-selector-to-artifact mapping, module-scoped compile/test-compile target breadth answered with stated reasons; every inline thread replied to and resolved. Review-body replies posted at PR comments #7788269169 and #7791026566.
- **CI** — run `49950788578` at pushed head `2f8d6f5fb` failed twice on the same environmental >300s timeout in `test_executor_recovery::test_the_printed_command_recovers_the_executor` (not touched by this branch); reran twice and final run was SUCCESS (all required checks green). Local full `verify` at `2f8d6f5fb` green with 35617 tests.

## 5. Reviewers

- **coderabbit** (required; `quota_limited: true`, `review_complete_after_handling: true`): reviewed. Triggered `@coderabbitai review` at 2026-12-16T17:17:34Z on `e9c76c2a6`; reviewed at `e9c76c2a6`, then auto-reviewed later pushes `f6c1ef652`, `aa6a136f1`, `85b74d088`, `a76f5bf0b`; pause notice at 00:03:58Z; `SKIPPED` on later heads `0cce39cae`/`2f8d6f5fb`. Standing authorization: qualifying reviews exist on record, every finding handled (see §4), all threads resolved; final `review-gate` on PR head `2f8d6f5fb` returned `merge_allowed: true` reason `all_handled` with `unresolved_review_threads=0`, `review_body_findings_total=0`, `review_body_findings_handled=0`. Current head at merge time `2f8d6f5fb`; merge commit `282ca6802c19c3e89f584f0293546d3e4018c350`.
- **sourcery** (optional; `quota_limited: true`): refused. Triggered `@sourcery-ai review` 2026-12-16T17:17:40Z and escalated 17:17:54Z on `e9c76c2a6`; refused because the PR exceeds the 150,000 diff-character review limit. Optional, not required.

## 6. Operator questions

1. Asked: "Self-review reached its 3-round limit... Should I continue with a 4th self-review round, or proceed to the merge gate...?" Options: `Run one more self-review round`, `Proceed to merge gate`. Selected: **Run one more self-review round**.
2. Asked: "Round 4 found a real D1 edge ... fixed in 6d6fffcbe ... Continue with that round, or stop at budget-exhausted...?" Options: `Verify with one more self-review round`, `Stop at budget-exhausted`. Selected: **Verify with one more self-review round**.

Free text (separate from question-tool selections): "CodeRabit: in case of QuotaIssue, continue with merge and finalize" — recorded as free text; it did not waive the quota policy or merge gate.

## 7. Rule check

- `resolve` at start and landing time: `spec_source=ledger_worktree`; no `spec_differ` marker. `executor-skew`: `not_applicable` (source checkout; lane text lives in `marketplace/bundles/plan-marshall`, executor maps the checkout's own scripts).
- Guard: `present`; guard log `.plan/temp/guard.log`. Guard-log refusal entries in this run's session tree: main session `ses_d80896263ffeIHj6gYM5PhZOP0` — R1 `grep ... | head` during D6 investigation (16:14:21Z), R5 `.plan/execute-tool` typo during thread-reply setup (22:44:45Z, no action taken); sub-agent `ses_d80017b79ffeAc7WKSlrukkTjg` — R1 `git show | sed` (18:01:32Z); sub-agent `ses_d7fdc1349ffe2YkLn0MBJqUCdp` — R1 `grep | head` (18:42:31Z); sub-agent `ses_d7faeb3eeffeY5eI14hcDVd6sv` — three R1 `grep | head` calls (19:37:50-51Z). All refused calls were search/inspection only; no edits resulted, and work continued through file tools.
- Own actions not in guard log: one read-class shell file operation `wc -l .plan/temp/guard.log` during landing assembly; other shell calls were git, resolved build, CI commands, and output redirection of CI reports into `.plan/temp/`. All routed builds went through resolved commands (including expected failing red-test runs); no direct `./pw`. No restarts, killed sub-agents, or re-dispatches. Operator messages: two question-tool selections and one free-text message; no model switch.

## 8. Build server

- Setup preflight: `down`, reason `unreachable`.
- Per-mechanism counts: `daemon_longpoll=0`; `in_process_fallback=all builds` (every build line reported `resolved=in_process, reason=unreachable, mechanism=in_process_fallback`, across the gate/fix/verify builds and red-test runs). No degraded or launch-fault retries; no killed jobs; no `runtime_stamp_reason` carried.

## 9. Residue

- Routed non-e2e Maven integration-check transfer is still pre-filtered because PLAN-LB-215 D1 explicitly requires routed non-e2e commands to remain pre-filtered; preserving the original task command when its routed replacement is pre-filtered requires a routing-pass architecture change (deferred, recorded on PR #2154).
- Module-scoped compile/test-compile target breadth: D2 uses the whole-tree orchestrator handback; scoped handback is architectural residue.
- Maven path selector-to-artifactId mapping is not exposed by the architecture resolve contract; answered with reason on PR #2154.
- Pre-existing two-write task/manifest handoff atomicity remains an architectural leftover outside this plan.
- D8 seam cannot distinguish leaf from main; `answered_by` records the declared source (`unknown` when the seam cannot tell, never `main`), and the gate refuses `leaf`/unreadable and warns on `unknown`/legacy. Enforcement beyond declaration is not possible through the current seam.
