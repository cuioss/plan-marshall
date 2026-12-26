envelope_version=1
sender_type=plan
sender_id=rb-lb-224-refire-waiver-has-its-own-route
epic=live-blockers
kind=landing
created=2026-12-26T00:36:43Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-224-refire-waiver-has-its-own-route
epic=live-blockers
pr=#2189
merge_state=merged
cleanup_owed=false
deliverables_total=3
deliverables_done=3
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

guard: present (resolve result)

Merge commit: 55a0732284bdde29faa686f37b921330b895acba. Merge head: 2376195ceb2e48ee5c44df64f4741a49a0af92e7.

## 1. Deliverables

Log names below are files under the main checkout's `.plan/local/plans/NO_PLAN/build-results/` (`plan-marshall/` for scoped runs, `default/` for full ones). The daemon job logs the PR body cites lived in the plan worktree and were removed with it. The place to check the evidence order later is the PR body's **Test evidence** section; the `mutation-after` runs below were made after the merge and are recorded only here.

RED = the `test-first` failing run: the two new test files, uncommitted, on source equal to origin/main 41260903e; 25 failed, 23 passed; `python-2026-12-25-210352.log`.

**D1, waiver verb: met** (fe72652b1, 8b645709d, 6401533ff)

| Done-when | Verdict | Test (`test_loop_back_waive_refire.py`) | order | Failing run |
|---|---|---|---|---|
| One call waives a step validated at an earlier head; only the waiver changes | met | `test_a_step_validated_at_an_earlier_head_is_waived_and_only_the_waiver_is_added` | test-first | RED |
| Close at an unvalidated head still refused with `close_head_not_validated` | met | `test_a_close_at_the_same_unvalidated_head_is_still_refused` | none (pin, passes before and after as the spec allows) | - |
| No `done` record refused | met | `test_a_step_with_no_done_record_is_refused` | test-first | RED |
| Mixed list refused whole | met | `test_a_list_is_waived_whole_or_not_at_all` | test-first | RED |
| Head not the full current SHA refused | met | `test_a_head_that_is_not_the_current_full_sha_is_refused` | test-first | RED |
| Unreadable HEAD refused | met | `test_an_unreadable_worktree_head_is_refused_not_assumed_current` | `missing`: test-first; `unresolvable`: mutation-after | RED; `python-2026-12-26-002550.log` at 55a073228 with the exception no longer caught |
| Blank rationale refused | met | `test_a_blank_rationale_is_refused` | test-first | RED |
| Repeated call idempotent | met | `test_a_repeated_call_is_idempotent` | test-first | RED |
| Status guard timeout reported, nothing written | met | `test_a_status_guard_that_times_out_is_reported_and_nothing_is_written` | test-first | RED |

**D2, merge gate names the verb: met** (13b5ab8b6, 783c74ec5, be3aa5d93, 6401533ff)

| Done-when | Verdict | Test | order | Failing run |
|---|---|---|---|---|
| The command the message names works; the gate admits at that head and refuses the next | met | `test_the_command_the_refusal_names_admits_this_head_and_no_later_one` (`test_pre_merge_gate_waiver_remedy.py`) | test-first | RED |
| The command runs as the gate's TOON output prints it | met | same test and `test_the_named_command_leaves_out_a_step_that_can_only_be_re_run` | mutation-after | `python-2026-12-26-002550.log` at 55a073228 with double quotes restored |
| The refusal names the new verb | met | `test_a_merge_candidate_newer_than_the_functional_review_head_refuses` (`test_lb55_merge_head_binding.py`) | mutation-after | `python-2026-12-26-003504.log` at 55a073228 with the old verb restored; 1 failed, 77 passed |

The mutation run in `python-2026-12-26-002550.log` had 3 failures, the expected ones, and 46 passes.

**D3, documentation: met** (a3d29c8a9, 8b645709d): `manage-status/SKILL.md` documents arguments, refusals, return fields and when to use the verb instead of a close. No test; checked by self-review.

Controls: matched controls exist for the edges. The check that a waiver leaves findings pending has no exact one-variable control (self-review nit, no change made).

Test runs per pushed PR head:

- 8b645709d: `module-tests` green, 36009 tests, `python-2026-12-25-214237.log`; `quality-gate` green. CI failed here, see section 4.
- 6401533ff: `verify` green, 36009 tests, `python-2026-12-25-220327.log`
- b1f537fec: `verify` green, 36009 tests, `python-2026-12-25-222904.log`
- 2376195ce (merge head): `verify` green, 36009 tests, `python-2026-12-25-230557.log`; CI green; merge-queue run 51866217200 green

## 2. Personas and skills

- D1, D2: persona-implementer, with persona-module-tester for the tests; ref-code-quality, python-core, plugin-script-architecture, pytest-testing.
- D3: persona-documenter; ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture.
- Self-review: one sub-agent with persona-code-reviewer, two rounds.
- skills added for surface drift: none.

## 3. Hypotheses

"A new verb name reaches the installed executor only after its regeneration": **confirmed for the embedded argument surface, with a limit.** Before the refresh, the worktree executor did not know `waive-refire`: a wrong flag fell through to the script's own argparse. After `worktree-executor-refresh` the executor itself answered `unknown_flag` with the accepted flags and listed the verb. The limit: in a source checkout an unrefreshed executor still dispatches a valid call, because it maps the checkout's script by path. `unknown_verb` was therefore not seen for this sub-verb. Observed at the executor's answers, not by reading its embedded table, so there is no `file:line`.

## 4. Findings

- Self-review round 1 (a3d29c8a9):
  - Commits lack the project trailer: declined, see section 7.
  - The printed command was escaped by the TOON output and could not be copied: fixed in be3aa5d93.
  - Docstring and doc were wrong for a plan with no worktree: fixed in 8b645709d.
  - The unresolvable-worktree branch was untested: fixed in 8b645709d. The real resolver stays stubbed in these tests.
  - Notation spelled out instead of the constant: fixed in be3aa5d93.
  - A `done` record with no `head_at_completion` can be waived although the dispatcher re-fires it: residue.
- Self-review round 2 (8b645709d): one nit, accepted without change. A reason containing an apostrophe breaks the single quotes when pasted; the call then fails visibly and writes nothing. Nothing open. No third round: later commits only typed two test helpers and merged main.
- Replaced assertion: `test_lb55_merge_head_binding.py:152` now expects the new verb. Not relaxed.
- CI at 8b645709d failed (run 51853377536): two mypy `no-any-return` errors in the new test helpers, no failing test. Fixed in 6401533ff.
- PR comments: two bot notices with nothing to act on (section 5).
- main moved twice during the PR (#2187, then #2190 and #2191). Each was merged and `verify` rerun. No overlap with this plan's files.

## 5. Reviewers

Code review was off for this plan by its Standing Constraints. The PR was created with `skip-bot-review`, no trigger was posted, and `review-gate` ran without `--required-reviewer`; it reported `merge_allowed: true` with 0 threads and 0 findings on the merge head.

| Reviewer | State | Head reviewed | Triggers |
|---|---|---|---|
| coderabbit (required) | skipped by label | none | none |
| sourcery (optional) | refused, monthly quota notice | none | none |

Standing review authorization: not used.

## 6. Operator questions

None asked. No free-text operator messages after the command that started the run.

## 7. Rule check

Not all kept. The guard log has no line for this run (its last entry is dated 2026-12-18), so this list comes from the run's own record:

- Shell file operations: one `ls -la`, one `grep -nE`, one `tail` on a build log, one `sed -i` on the new test file.
- Routed builds were waited on with background waits, and some build calls moved to the background, instead of being held in one call.
- The harness's task output files were read from `/tmp`, outside the repository root.
- After the last compaction the lane text was re-read only after the PR was open, not at once.
- Review fixes were edited and committed while a `quality-gate` was queued or running. That run was discarded as evidence and repeated.
- Commit trailer: all commits omit `Co-Authored-By: plan-marshall <noreply@cuioss.de>`, because this session's own instructions forbid attribution lines and override the project rule.
- Sub-agent: no rule breaks reported. The same agent was resumed for round 2. None killed.
- Spec read: `spec_source: ledger_worktree`, no `spec_differ`.
- executor-skew: `not_applicable` (source checkout).

## 8. Build server

- Setup preflight: `ready`; build-routing `auto`.
- 13 recorded builds, all `daemon_longpoll`; `in_process_fallback` 0; fallbacks none; killed jobs none.
- Failed builds: the first red-run attempt (a space in `--filter`, no test ran), the red run, one `quality-gate` (formatting, auto-fixed), and the two mutation runs.
- The running daemon reported itself stale (0.1.2311 binary). Left untouched.
- `model` and `effort` are `unknown` in the resolve result. The session names its model as claude-opus-5-6.

## 9. Residue

- The lane's split gate (`quality-gate` plus `module-tests`) does not type-check `test/`, and this project publishes no `test-compile`. A lane that uses the split passes locally and fails in CI on a test typing error, as happened here. Only `verify` covers it.
- `_cmd_mark_step.py:230-232` and `phase-6-finalize/SKILL.md:620` still name `loop-back close` as the only writer of the waiver. The spec forbids changing both files.
- A `done` record with no `head_at_completion` can be waived although the dispatcher re-fires that step anyway; `close --waive-refire` behaves the same.
- Harness installs were not synced and the main executor was not regenerated by this run.
