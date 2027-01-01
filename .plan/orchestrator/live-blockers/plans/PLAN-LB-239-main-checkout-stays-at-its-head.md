# PLAN-LB-239: The main checkout stays at its head when two plans finish together, and a build is recorded as it ended

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-239.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

The leftovers of PLAN-LB-238 (#2234) in one plan.

Two plans that finish at the same moment both call `switch-and-pull` on the main checkout. The checkout can then stand at the new commit with the
files of the old one staged, and both calls report success. The next pull is refused, a harness sync would install the old state, and a commit
would take the landed change back. The cause is the `git checkout` of the base branch, which also runs when that branch is checked out already: it
writes the old tree back beside the fast-forward of the other call, and nothing looks at the files after the pull.

When the output of a build call cannot be written, because its reader is gone, the disk is full or the output is closed, the executor records the
failed write as the result of the build: a green build gets a red row, or no row at all. The same gate must then run again.

Three texts on the build records no longer hold, and one function is called by its tests only.

## Deliverables

1. Keep the main checkout at its head when two calls of `switch-and-pull` meet.
   (a) `git checkout {base}` runs only when another branch, or none, is checked out. This is read again before each attempt, because the other
   call may have switched the branch in the meantime.
   (b) No success while the tracked files differ from the head, when they did not differ before the first attempt. Such a state counts as another
   git process being in the way: the pair is repeated within the existing limit, and when the difference is still there at the end the call
   reports `pull_failed` with a message that says the head is new and the files are not. The verb changes nothing to put it right, because it
   cannot know whose files they are. The comparison goes by content, before and after: a file whose time stamp alone changed is no difference. It
   takes no lock on the index. Untracked files do not count.
   (c) The description of the verb says what it does now: when it checks out, and the new cause of `pull_failed`.
   Three existing tests count a checkout that no longer runs, because they start on the base branch:
   `test_uncommitted_changes_that_stop_the_pull_are_reported_after_one_attempt_and_kept`,
   `test_a_changed_lock_named_file_that_stops_the_pull_is_reported_after_one_attempt` and
   `test_a_real_index_lock_on_the_checkout_is_repeated_to_the_limit`. In these three only the expected counts of checkout and pull change.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Record a build as it ended, also when its output cannot be written. The exit code of the script, its output for the records and the build row
   come from the script alone. A failure to write to the standard output or to the error output of the caller changes none of them, in either
   stream and in both together. The caller still learns of it: the call ends with an exit code other than 0, and when the error output can be
   written it names the failure. A script that cannot be started is recorded as today.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Make the texts true and remove the unused function.
   (a) The entry on `outcome` in the skill of the change ledger and two places in the description of `build_record` call `outcome` verbatim. They
   say instead that in `outcome` and `command` the value of `--env` is masked and everything else is as the wrapper reported it. The description of
   the log format says that the output fields of an error entry are masked in the same way.
   (b) `_derive_failure_detail` goes. The last steps it shares with `emit_dispatch_failure_work_log`, shortening and putting the text on one line,
   exist once, in what that function uses. The tests of the removed function test that instead, with the same inputs and the same expected texts.
   Comments and descriptions that name the function name its successor.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer

Done when: on a checkout that stands on the base branch `switch-and-pull` runs no `git checkout`, and from another branch it runs one and ends on the base branch; when the old content is put back and staged after each successful pull, the call ends with `pull_failed` after the limit of attempts, and the staged files are left as they are; when that happens after the first pull only and the files are right again at the next attempt, the call succeeds; a tree whose files have new time stamps and unchanged content is pulled as a clean one, and the same rollback in it is reported too; a tree that held changes before the call and is pulled without touching them succeeds as today; the existing test of two calls started together passes unchanged in its three forms; a green build call whose standard output, whose error output, or both cannot be written leaves one row with `success` and exit code 0 and one script log entry, a red one leaves one row with its own exit code, and each of these calls ends with an exit code other than 0; the same calls with a readable output behave as today; no text in the change ledger skill or its core module calls `outcome` verbatim; no file names `_derive_failure_detail`; every existing test passes unchanged except the three that deliverable 1 names and those of the removed function; each test of a changed behaviour fails without the change and has a matched control that differs in the one variable.

## Standing Constraints

- `switch-and-pull` never resets, restores or stashes anything. Changes the operator holds in the checkout stay, and are reported as today.
- The limit of attempts, the waits between them and the set of `error_type` values do not change.
- No value of `--env` enters a ledger row, the script log or the work log. What the caller sees stays byte for byte what the script wrote.
- The check that closes a build-gated step does not change, and rows that are already in a ledger are not rewritten.
- The executor is generated. A change of its template needs a regenerated executor in the worktree before it can be shown to work, and the other
  checkouts get it with their next regeneration.
- A test of the race must not rest on chance: the rollback is brought about on purpose, by a stand-in for the second call.
- Not part of this plan: the review reader of the runbook lane (L3-1 of `landings/PLAN-LB-238.md`, closed there with its reason), and L3-3, L3-5
  and L2-2 of that record.
- When one of these texts contradicts an existing test that is not named here, the run stops at that point and says so in its report instead of
  changing the test silently.
- The whole `verify` runs green before the pull request is opened. When it reaches the limit of the build server, the split form of the lane takes
  its place.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

The code was read on main at `70d0e04df`. "Run" means that the orchestrator ran the functions of main, or a patched copy outside the repository,
with a control; no build and no test suite was run.

- OBSERVED: `_checkout_and_pull` runs `git checkout {base}` in every attempt and returns success as soon as the pull exits 0; nothing reads the
  files afterwards — read at `marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/_cmd_switch_and_pull.py`
  § `_checkout_and_pull`.
- OBSERVED: two calls at once left the head new and 150 old files staged, both with `success`, in 1 of 193 rounds; the checkout alone beside a
  fast-forward did so in 10 of 1383, a second fast-forward in 0 of 1166, the fast-forward alone in 0 of 1398 — run on throwaway repositories.
- OBSERVED: a patched copy with (a) and (b) of deliverable 1 reports the forced rollback after 5 attempts and about 4 seconds, where main says
  `success`; it pulls a tree with new time stamps, switches from another branch, and 325 rounds of two calls all succeeded with a clean tree — run.
  The copy read the branch with `git symbolic-ref --short -q HEAD` and the files with `git diff --quiet HEAD --`.
- OBSERVED: the existing read before the first attempt, `git diff-index --quiet HEAD --`, goes by the recorded file state and not by content, so a
  file with a new time stamp can read as changed — read at the same file § `_tree_changed`.
- HYPOTHESIS: without the checkout, the pull meets a present `index.lock` with git's own sentence for it, so that the repeat and the message of the
  third named test stay as they are — confirm/refute at
  `test/plan-marshall/workflow-integration-git/test_cmd_switch_and_pull_concurrent.py` (verify-at-outline).
- OBSERVED: the output is written inside the `try` around the start of the script, and its handler sets exit code 1 and prints to the error output
  without a guard — read at `marketplace/bundles/plan-marshall/skills/tools-script-executor/templates/execute-script.py.template` § `main`.
- OBSERVED: a green build with a full or closed standard output leaves a row with `error` and exit code 1; with a full error output it leaves no row
  and no script log entry; a red build with exit code 3 and a full standard output is recorded with exit code 1; with readable outputs all are
  recorded right — run through the rendered executor.
- HYPOTHESIS: Python writes what is left in its own buffers once more when it ends and then sets exit code 120, so the exit code of such a call is
  not in the hand of `main` alone — confirm/refute at the executor template § `_write_raw_stream` (verify-at-outline).
- OBSERVED: `_derive_failure_detail` has no caller in the template, and `emit_dispatch_failure_work_log` repeats its last steps — searched, and read
  at the executor template. Its tests are in `test/plan-marshall/tools-script-executor/test_execute_script.py`.
- OBSERVED: the three texts of deliverable 3 (a) — read at `marketplace/bundles/plan-marshall/skills/manage-change-ledger/SKILL.md` § Entry Shapes,
  `marketplace/bundles/plan-marshall/skills/manage-change-ledger/scripts/_ledger_core.py` § `build_record` and
  `marketplace/bundles/plan-marshall/skills/manage-logging/standards/log-format.md`.
- Verify-first clause: show the forced rollback that ends in `success`, the checkout on the base branch, and the wrong or missing row for each
  unreadable output with a failing test before changing the code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/_cmd_switch_and_pull.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-git/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/tools-script-executor/templates/execute-script.py.template`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-change-ledger/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-change-ledger/scripts/_ledger_core.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-logging/standards/log-format.md`
- OBSERVED: `test/plan-marshall/workflow-integration-git/test_cmd_switch_and_pull_concurrent.py`
- HYPOTHESIS: `test/plan-marshall/workflow-integration-git/test_cmd_switch_and_pull_switch_core.py`
- OBSERVED: `test/plan-marshall/tools-script-executor/test_execute_script.py`
- HYPOTHESIS: `test/plan-marshall/tools-script-executor/test_executor_integration.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none. No other plan of this epic is staged or running.
- Adjacent to: the callers of `switch-and-pull` in the finalize phase, the runbook lane and the steward, which read its `status` and need no change.
- Order: 1 first, because it removes the one defect that can take a landed change back; 2 and 3 share the executor template and go in this order.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-239-main-checkout-stays-at-its-head.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
