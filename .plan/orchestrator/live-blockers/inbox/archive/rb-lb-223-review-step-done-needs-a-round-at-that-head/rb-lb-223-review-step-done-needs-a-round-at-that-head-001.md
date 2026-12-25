envelope_version=1
sender_type=plan
sender_id=rb-lb-223-review-step-done-needs-a-round-at-that-head
epic=live-blockers
kind=landing
created=2026-12-25T18:53:41Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-223-review-step-done-needs-a-round-at-that-head
epic=live-blockers
pr=#2182
merge_state=merged
cleanup_owed=false
deliverables_total=3
deliverables_done=0
total_tokens=unknown
harness=claude
model=unknown
effort=unknown
plugin_version=0.1
executor_version=0.1.2304
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present (as `resolve` reports it; see section 7 for what that did and did not enforce)

Merge commit: 47ca0fa648651a63b454fe07bf5e4ba204934403. Merged head: 069fe272e.

**Why `deliverables_done=0`:** all three deliverables are implemented and every behaviour clause of the Done-when is met. The spec has one Done-when for the whole plan, and its last clause, "each new test fails without the change", is not met as written. The lane counts only fully met deliverables, so none counts. The open part is test evidence, not behaviour.

## 1. Deliverables

Red runs: A = `test_mark_step_done_review_round.py` at cf59ff61a, job 4b2feff481a4481d8acc7ca128899a89 (27 failed, 10 passed). B = `test_review_support.py` at 15e397112, job eafd7ac307b34055874f5711866c3699 (11 failed, 44 passed). The same table is in the "Test evidence" section of PR #2182, which is where to check the order now that the branch is gone.

- No `done` without a closing round of that kind at that head, for a first completion, a re-stamp or a forced write: met. order: test-first, A. Tests: `test_a_round_at_an_earlier_head_is_refused_naming_both_heads`, `test_a_non_closing_round_at_the_claimed_head_is_refused`, `test_a_done_record_is_not_re_stamped_at_a_head_without_a_round`, `test_force_does_not_waive_the_round`. Commit bf00ab80e (D2).
- The refusal names both heads and leaves the status byte-identical: met. order: test-first, A. Same tests. bf00ab80e (D2).
- A closing round at the claimed head is accepted for both kinds: met. order: none (it is the control and passes before the change). Test: `test_a_closing_round_at_the_claimed_head_is_accepted`. bf00ab80e (D2).
- A call without a verifier answer never leaves a closing record: met. order: test-first, B. Test: `test_a_call_without_a_verifier_answer_replaces_a_closing_round_with_a_non_closing_one`. 0763e6b89 (D1). Limit: if the status record cannot be written, the earlier record stays and the answer says `round_recorded: false`.
- An unreadable or absent record is refused: met. order: test-first, A. Tests: `test_a_record_with_an_unreadable_field_is_refused_as_unobserved`, `test_a_store_of_the_wrong_shape_is_refused_as_unobserved`, `test_no_recorded_round_is_refused_and_names_the_next_round_as_the_remedy`. bf00ab80e (D2).
- `loop-back close` still closes, and no `mark-step-done` flag reaches the exemption: met. order: test-first, A. Tests: `test_the_operator_close_records_done_without_a_closing_round`, `test_no_command_line_reaches_the_close_exemption`. bf00ab80e, documented in 080352dc8 (D3).
- Every other step and outcome behaves as before: met. order: none (unchanged-behaviour pins). Tests: `test_another_outcome_needs_no_round`, `test_another_step_and_another_phase_need_no_round`.
- Each edge has a test, each new test fails without the change and has a matched control: **not met as written**. The 10 cases that passed in A are controls and unchanged-behaviour pins, which pass before the change by design. The tests added during self-review have order: none, with no red run captured: `test_the_prefixed_step_name_rests_on_the_same_round`, `test_validating_an_unknown_plan_creates_no_plan_directory`, `test_a_grading_that_raises_leaves_no_closing_round_behind`.

Test runs on pushed heads:

- 069fe272e (merged head): `verify` green, 35836 tests, job e81413460e04462fb391fd30686ea88a; phase-6-finalize module tests green, 2269 run, job 81782cda4e1749be93dade1d88bb58d6.
- 080352dc8: manage-status 1320 passed (job 7e11543e11824be0bcd8bb6fcd50a976); phase-6-finalize 2265 passed, 2 failed (job d367d0c7852e4a1c986feed46903a94d), both `test_loop_back_commit_re_fires_the_review`.
- 81645606e and 595c43e04 were pushed before the PR existed and had no completed test run of their own.

## 2. Personas and skills

- D1 and D2: persona-implementer for code, persona-module-tester for tests. D3: persona-documenter for the SKILL.md section. Self-review: persona-code-reviewer.
- D1 skills: ref-code-quality, python-core, plugin-script-architecture. D2: ref-code-quality, python-core, pytest-testing. D3: ref-code-quality, ref-documentation, pytest-testing.
- skills added: none. Global skills: none declared.

## 3. Hypotheses

- `loop-back close` reaches the shared completion writer: confirmed, `_cmd_loop_back.py:1009-1026`. That file was not edited; the exemption is recognised by the call's route.
- Existing tests that record a review step `done` directly need a recorded round: confirmed by the run at 080352dc8. One test needed it, `test_loop_back_commit_re_fires_the_review` in `test_loop_back_outcome_outcome.py`. Setup only, assertions unchanged (81645606e).
- `_review_round_tie.py` and `test_mark_step_done_review_round.py` as final names: kept.
- Verify-first clause: the unearned stamp was reproduced by run A before any production change.

## 4. Findings

Self-review, three rounds. Round 3 was clear.

- Round 1, F1 (medium): `validate` records the head checked out when it runs, not the head the author read. Wording corrected; the behaviour is residue.
- Round 1, F2 (medium/low): the review workflow documents do not say what to do on a refusal. Residue.
- Round 1, F3 to F6 (low): one documentation sentence, one docstring, one help text and test controls. Fixed in 6b7e91bd6; one help text elsewhere is residue.
- Round 1, F7: `validate` with an unknown plan id created an empty plan directory. Introduced by this change, fixed in 6b7e91bd6.
- Round 2, L1 (low): a grading that raised left an earlier closing round in place. Fixed in 069fe272e.
- Round 2, L2 to L4 (low): two absolute sentences and two missing byte checks. Fixed in 069fe272e.
- Round 3: one optional docstring wording note, a preference, not taken.

Local quality gate: failed twice, once on a mypy argument type (fixed in c1f2a8443) and once on formatting of the new test file (77e98fc2c). CI: green on 069fe272e and on merge-group run 51829643085. PR comments: two bot notices, no finding.

## 5. Reviewers

The spec's Standing Constraints exclude code review for this plan. The PR was created with `skip-bot-review`, no reviewer was triggered, and `review-gate` ran without `--required-reviewer`: `merge_allowed: true`, `all_handled`.

- coderabbit (required by project configuration, waived by the spec): no review, skipped by the label. Never triggered.
- sourcery (optional): no review. Its notice says the monthly free allowance is used up until 1 January 2027. Never triggered.
- Standing review authorization: not used.

## 6. Operator questions

None asked. No free-text operator message during the run.

## 7. Rule check

Not all kept.

- **Commit trailer:** no commit carries the resolved `Co-Authored-By` trailer. A harness system instruction in this session forbids attribution lines in commits and overrides the project rule.
- **Shell file operations:** 12 read-class calls (`grep`, `sed -n`, `tail`), one `test -e`, and one `tee -a` heredoc append to a test file inside the worktree.
- **Staging by name:** 6b7e91bd6 used `git commit -a`. Its file list was checked: only the four intended files.
- **Backgrounded builds:** the phase-6-finalize run and the `verify` submission went to the background, `verify` because the harness moved the call. Both were re-attached by job id with bounded waits.
- **Sub-agent, round 1:** read one plugin standards file outside the repository root (`persona-code-reviewer/standards/adversarial-refute.md` in the plugin cache).
- **Sub-agent, rounds 2 and 3:** loaded persona-code-reviewer through the Skill tool, as briefed, which serves it from the plugin cache; three `git log -1 -L` commands that show file content.
- **Guard:** no log line for this run (the last entry is dated 18 December), and no tool call was refused. The breaks above were not refused either, so an empty log is not evidence that the rules were kept.
- **Spec read:** `spec_source: ledger_worktree`, no `spec_differ`. **executor-skew:** `not_applicable` (source checkout).
- **Restarts:** several context compactions, with the lane text re-read and `resolve` re-run after them. No sub-agent was killed. Round 1 used one sub-agent; rounds 2 and 3 used a second one, resumed for round 3.
- **Mailbox:** read at setup, before self-review and before the enqueue. `no_mailbox` each time, so there was nothing to handle.

## 8. Build server

- Preflight at setup: `ready`. Builds: `daemon_longpoll` 10, `in_process_fallback` 0. Fallbacks: none. Killed jobs: none.
- One of the 10 was a rejected `--filter` argument and ran no tests.
- Queue time was up to about 18 minutes per job (`verify` waited 1072 s and ran 625 s).
- Runtime stamp: `resolve` returned `unknown` for model and effort and gave no reason. The harness environment names `claude-opus-5-6` for the closing part of the run.

## 9. Residue

- **Start-head comparison:** a commit that lands between the code review reading the diff and `validate` running is recorded as the reviewed head, and re-validating old files at a new head also records a closing round. The fix is a start-head comparison in `phase-6-finalize/workflow/code-review.md`.
- **Workflow documents:** the code-review and functional-review workflows do not describe the `review_round_*` refusals or `round_recorded: false`. The refusal message names the remedy.
- **Incomplete documentation outside this plan's surface:** the `validate` section and scripts table in `phase-6-finalize/SKILL.md`, comments in `_criteria_snapshot.py` and `_status_core.py` that name only the digests, and the `--head-at-completion` and `--force` help in `manage-status.py`.
- **`skipped` on a review step** is not tied to a round; the spec leaves other outcomes unchanged.
- **Plans already in finalize** have no recorded round. Their next review round writes one, as the spec intends.
- **Harness sync:** this run did not sync the installed plugin copies, so the check takes effect after the next sync.
