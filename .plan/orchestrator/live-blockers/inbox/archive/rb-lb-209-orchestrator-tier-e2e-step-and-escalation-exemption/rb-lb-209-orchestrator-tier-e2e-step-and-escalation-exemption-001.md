envelope_version=1
sender_type=plan
sender_id=rb-lb-209-orchestrator-tier-e2e-step-and-escalation-exemption
epic=live-blockers
kind=landing
created=2026-12-15T23:41:18Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-209-orchestrator-tier-e2e-step-and-escalation-exemption
epic=live-blockers
pr=#2142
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

All four deliverables were fully met. The PR body's **Test evidence** section is the durable place to check each order after the branch is gone.

- **D1** — Compose a step for an orchestrator-tier command the existing steps do not cover.
  - changed-args e2e command composes matching `verify:e2e` beside plain module-tests, same command twice appends one step, re-compose restores `verify:e2e` from `verification.routed_commands`, multi-profile and unresolved-project-canonical commands stay with the task: **met**; test `TestOrchestratorCommandArgsComposeMatchingStep` (`test_e2e_command_beside_module_tests_step_appends_e2e_step`, `test_profile_alone_derives_the_same_e2e_step`, `test_same_e2e_command_twice_across_tasks_appends_one_step`, `test_recompose_restores_the_routed_e2e_step_from_task_metadata`, `test_multi_profile_command_that_no_single_step_covers_stays_with_the_task`, `test_unresolved_project_canonical_stays_with_the_task`) and `TestResolveCommandTierUsesCanonicalIdentity::test_profile_only_e2e_command_resolves_the_profile_canonical`; order `test-first`; failing runs `df3aad40bb2129748bda40938a32f05390058fd1` `/home/oliver/git/plan-marshall/.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-15-163705.log`, `021693d23` `.../python-2026-12-15-203003.log`, `5b51daeb8` `.../python-2026-12-15-221506.log`; commits `d86b5b6ec`, `c933d5c2f`, `4a3c49bbc`.
  - module-restricted verify whose canonical maps to the verb-only step stays with task (and re-compose tier-change/resolution-failure restore path): **met**; `TestOrchestratorCommandArgsComposeMatchingStep::test_module_restricted_verify_stays_with_the_task`, `::test_recompose_tier_change_restores_the_recorded_command`, `::test_recompose_resolution_failure_restores_the_recorded_command`, `TestResolveCommandTierUsesCanonicalIdentity::test_profile_only_e2e_command_resolves_the_profile_canonical`; order `test-first`; failing runs `0011dc92d` `.../python-2026-12-15-181100.log`, `.../180854.log`, `5b51daeb8` `.../python-2026-12-15-221506.log`; commits `3b76a5d5b`, `4a3c49bbc`.
  - unclassifiable changed args stay with task: **met**; `test_changed_args_without_a_derivable_canonical_stay_with_the_task`; order `test-first`; failing run `df3aad40bb2129748bda40938a32f05390058fd1` `.../python-2026-12-15-163705.log`; commit `d86b5b6ec`.
  - plain `verify` unchanged; raw-shell and `compile`/`test-compile` carve-outs unchanged: **met**; matched controls `test_plain_verify_control_keeps_the_module_tests_mapping`, `TestRouteUnmappedOrchestratorVerbs::test_raw_shell_command_stays_per_task_untouched`, `TestBuildPhaseCanonicalCarveOut::test_compile_kept_with_task_not_routed`, `::test_test_compile_kept_with_task_not_routed`; order `none` (controls).
- **D2** — Exempt a pending operator escalation from the no-progress reclassification.
  - escalation beside no stalled task stays `voluntary_checkpoint` (`classification_reason: pending_operator_escalation`): **met**; `TestPendingOperatorEscalationIsProgressNeutral::test_escalation_alone_stays_voluntary_checkpoint`; order `test-first`; failing run `df3aad40bb2129748bda40938a32f05390058fd1` `.../python-2026-12-15-163901.log`; commit `54f083eac`.
  - escalation beside stalled neighbour stays `error`; no-question escalation not exempt; no-escalation control unchanged: **met**; `::test_escalation_beside_a_stalled_neighbour_stays_error`, `::test_an_escalation_without_a_question_is_not_exempt` (order `test-first`, failing run `df3aad40b...` `.../163901.log`), `::test_no_escalation_control_is_still_error` (order `none`, matched control); commit `54f083eac`.
  - owed-hold scoping and CLI flags: **met**; `::test_escalation_beside_an_owed_task_is_not_credited` (order `test-first`, failing run `0011dc92d` `.../python-2026-12-15-181004.log`), `::test_cli_accepts_the_escalation_flags` (order `test-first`, failing run `df3aad40b...` `.../163901.log`); commit `42b033ea6`.
- **D3** — State both behaviours in the documents once: **met**; `execution.md` exemption paragraph + hand-back cross-reference, `manage-execution-manifest/SKILL.md` composed e2e step beside kept-command kinds, plus `decision-rules.md`, `manage-tasks/SKILL.md`, `phase-4-plan/SKILL.md`, `phase-5-execute/SKILL.md`; order `none`; commits `918e645d3`, `b32680480`, `3fc6e1f9f`, `4a3c49bbc`.
- **D4** — Matched-control tests: **met**; all tests above, including multi-profile/unresolved/re-compose controls; no new termination cause was added so the closed-set cause-list assertion was not owed; order `test-first`; failing logs listed above; commit `0011dc92d`, updated in `3b76a5d5b`, `c933d5c2f`, `4a3c49bbc`. One pre-existing assertion was rewritten with the reason stated in the test comment: `TestTheUnchangedArms::test_a_stale_stamp_is_cleared_when_the_tier_moves_back_to_per_task` now expects the recorded command restored to `verification.commands` instead of dropped, because routed-command provenance preserves the source across tier transitions.
- **Per-head test runs:** full `module-tests` green at pushed heads `3fc6e1f9f` (35400 tests, log `.../python-2026-12-15-182548.log`), `c933d5c2f` (35417, `.../203723.log`), `5b51daeb8` (35417, `.../212933.log`), `4a3c49bbc` (35421, `.../222816.log`); `verify` green at `4a3c49bbc` (35421, `.../230104.log`); `quality-gate` green at `4a3c49bbc` (`.../222549.log`). Earlier heads had targeted `module-tests` filters recorded in the progress file (`d86b5b6ec`/`54f083eac`/`3b76a5d5b`/`42b033ea6`/`4f6b3b729` code, logs 163705–221506 series).

## Personas and skills

- D1: persona `persona-implementer`; declared skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-plugin-development:plugin-script-architecture`.
- D2: persona `persona-implementer`; same declared skills.
- D3: persona `persona-documenter`; declared skills `plan-marshall:ref-code-quality`, `pm-documents:ref-documentation`, `pm-plugin-development:plugin-architecture`.
- D4: persona `persona-module-tester`; declared skills `plan-marshall:ref-code-quality`, `pm-dev-python:pytest-testing`.
- Self-review and PR-comment triage: `persona-code-reviewer`.
- `skills added: none` — supporting files remained in the named modules; no previously unnamed module was touched.

## Hypotheses

- D1 hypothesis (no new canonical needed): **confirmed** — `e2e` is already in `_CANONICAL_TO_ROLE` (`_manifest_core.py:471-478`), `ALL_CANONICAL_COMMANDS` (`_extension_constants.py:31-46`), and `PROFILE_PATTERNS` (`_extension_constants.py:120-178`).
- D2 hypothesis (pending escalation recognised from an orchestrator-passed flag like `--verification-handback`): **confirmed** — loop-exit-guard predicate/inputs in `_tasks_query.py:489-500` and `manage-tasks.py:479-494`, evaluating-call contract in `execution.md:259-265`.
- D3 verify-first clause settled at outline: the return stays `voluntary_checkpoint` with an exemption flag; no new termination cause; closed cause list unchanged.

## Findings

- self-review round 1: found module-restricted verify dropped, escalation credit missing owed-hold guard, profile-only tier resolve used verb, and stale docs/comments; all fixed in `3b76a5d5b`, `42b033ea6`, `b32680480`, `4f6b3b729`; round 2 found three low doc/comment drifts, fixed in `3fc6e1f9f`; round 3: nothing open.
- CodeRabbit inline `inline-1` (minor: module-restricted commands run as whole-tree steps): answered with stated reason — D1 contract requires composing `verify:e2e` for `verify -Pe2e -pl web-e2e -am`; verb-only-collision restricted commands stay with the task (`3b76a5d5b`); thread resolved.
- CodeRabbit inline `inline-2` (major: canonical step lost on re-compose): fixed in `c933d5c2f` via `verification.routed_commands`; follow-up on tier-change/resolution-failure loss fixed in `4a3c49bbc`; tests added; threads resolved.
- CodeRabbit inline `inline-3` (major: multi-profile profile collapse): fixed in `4a3c49bbc` — canonical derived only when every active profile maps to one canonical; test added; thread resolved.
- CodeRabbit inline `inline-4` (minor: routing to unresolved project canonical skips run): fixed in `4a3c49bbc` — project-level resolution check before substitution; test added; thread resolved.
- CI: green on final head `4a3c49bbc` (verify workflow 1681s; all required checks success).
- Sourcery: optional bot, quota-refused (free OSS lines exhausted); non-gating.

## Reviewers

- `coderabbit` (required, quota-limited, `review_complete_after_handling=true`): triggered `2026-12-15T18:40:56Z` on `3fc6e1f9f` → refused on quota; waited 90 minutes per quota policy (next trigger not before `2026-12-15T20:10:49Z`), re-triggered `2026-12-15T20:12:05Z` → reviewed head `3fc6e1f9f` (qualifying marker `kind=reviewed`); auto-reviewed `5b51daeb8` at `22:09:16Z`; all findings fixed or answered; later head `4a3c49bbc` covered by the qualifying review + `review_complete_after_handling` exemption, no re-trigger posted.
- `sourcery` (optional, quota-limited): triggered `18:41:06Z` → refused quota; re-triggered `21:56:02Z` → refused quota; non-gating.

## Operator questions

none asked.

## Rule check

- guard: present. Read `.plan/temp/guard.log`: no line names this run's session tree or `lb-209`; no guard refusal recorded for this run.
- Own-action accounting: one read-class shell file operation (`wc -l` on `manage-execution-manifest/SKILL.md`); no shell file listing/reading commands otherwise; builds: 41 total, all recorded below; operator messages: none.
- Restarts: one server restart during the run; lane text re-read in full at `2026-12-15T21:19:00+01:00` and recorded in progress. Killed sub-agents: none. Self-review sub-agent re-dispatched for rounds 2 and 3 (same session); re-ran diff review only.
- `spec_source: ledger_worktree`; no `spec_differ` marker.
- `executor-skew`: `not_applicable` (source checkout); answered, recorded, not asked.

## Build server

- Setup preflight: `down` (`reason: unreachable`).
- Builds: 41 total, all mechanism `in_process_fallback` (requested `auto`, resolved `in_process`, reason `unreachable`; daemon unreachable throughout).
- Fallbacks/retries: every build degraded to in-process (reason `unreachable`); retries: quality-gate auto-format retries (3), quality-gate 330s bound-expiry retry (1, log `python-2026-12-15-165221.log`), module-tests 1428s bound-expiry retry (1, log `python-2026-12-15-170530.log`), verify 1428s bound-expiry then split-form quality-gate + module-tests green (1, log `python-2026-12-15-210321.log`); killed jobs: none.
- `runtime_stamp_reason`: absent.

## Residue

none. Worktree removed, local/remote branch refs pruned, main checkout updated to merge commit `11137cc577f328bf38c1659b52cbf7095c88b410`.
