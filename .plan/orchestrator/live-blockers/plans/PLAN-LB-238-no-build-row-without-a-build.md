# PLAN-LB-238: No build row without a build, and the leftovers of the `--env` masking

epic: live-blockers
workstream: WS-02

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-238.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

The leftovers of PLAN-LB-237 (#2232) in one plan.

A build call with a misspelled script name, such as `pyproject-build` for `pyproject_build`, writes a red build row for the current tree although
nothing was built. The check that closes a build-gated step reads that row and refuses the step; after a misspelled `module-tests {bundle}` no
later green build clears it. After this plan such a call writes no row, as the documentation of the ledger already says.

The masking of `--env` goes too far in one place and not far enough in others. It rewrites the error output that the caller sees, so that
`--env CI=1` turns "line 1 of 10" into "line `***` of `***`0", and three spellings still leave a value in the records.

The review reader of the runbook lane can read an acknowledgement although a refusal stands behind it, when backtick runs of different lengths
cross a line break.

## Deliverables

1. Write no build row for a call whose script name is unknown. The call is refused as today: same exit code, same message, one entry in the script
   log with the values of `--env` masked. The change ledger stays untouched. Calls whose script exists keep their row, also when the wrapper
   refuses them (`invalid_env`, `daemon_required`) or the build is red.
   One existing test asks for the row and is wrong: `test_an_unknown_script_name_in_a_build_class_records_the_masked_ledger_and_log`. It changes
   to ask for no row and for the masked log entry.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Mask the value of `--env` in the records only, there completely, and with one walk over the arguments.
   (a) The error output of a script reaches the caller byte for byte. In the script log and in the work log of a plan the value is replaced where
   it stands as a word of its own or behind its name, not inside another word or number: with `CI=1`, "10" and "a.py:11" keep their digits.
   (b) These spellings are masked too: a word directly after `--env` that begins with a dash and holds a `=` or a space, whether the argument
   parser takes it as the value (`--env "-T=S3CR3T CI=1"`) or refuses the call (`--env -T=S3CR3T`); and an `--env` that stands where the text of
   `--command-args` is missing (`--command-args --env T=S3CR3T` and `--command-args --env=T=S3CR3T`). In doubt the word is masked. A real text for
   `--command-args` stays as it is, also when it begins with `--env ` and is one argument.
   (c) `mask_env_args` and `_env_secret_values` walk the arguments in the same way in two copies. One walk serves both, so that a spelling cannot
   be known to one and unknown to the other.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Close the gap of the review reader. When it looks for the code span around a comment mark within one line, it starts at the first backtick run
   that stands at or behind the point it has read up to, also when an earlier step went past that point. Text that Markdown shows is then not
   taken for a comment, and the sentence in it counts. The cost stays as it is now: it does not grow with the number of comments times the number
   of backtick runs, neither over many lines nor within one line.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer

Done when: a call of `plan-marshall:build-pyproject:pyproject-build run --command-args quality-gate` through the real executor ends with exit code 1 and the message it gives today, adds no line to the change ledger, and leaves one script log entry; with `--env "TOKEN=S3CR3T CI=true"` that entry holds `TOKEN=***` and `CI=***` and not `S3CR3T`; when a green gate row for the tree stands in the ledger, the check of a build-gated step says the same after such a call as before it, for a misspelled `quality-gate` and for a misspelled `module-tests plan-marshall`; a red build, a call refused with `invalid_env` and one refused with `daemon_required` still write their row; a script that writes "line 1 of 10, exit 1; a.py:11" to its error output and is called with `--env CI=1` gives the caller exactly this text, and the script log keeps "10" and "a.py:11"; a script that writes `failed TOKEN=S3CR3T` and one that writes `S3CR3T` alone leave no `S3CR3T` in the script log and in the work log; each spelling of deliverable 2 (b) leaves no `S3CR3T` in the ledger and in the script log; `--command-args "verify --env A=1"` and `--command-args "--env A=1"` are recorded as they are; the arguments that the called script receives are unchanged in all cases; only one function walks the arguments for `--env`; the text of the last claim below discharges nothing, and its two controls answer as today; the number of backtick runs that are looked at grows no faster than the length of the text, for many comments over many lines and for many in one line, shown by counting and not by the clock; every existing test passes unchanged except the one that deliverable 1 names; each test of a changed behaviour fails without the change and has a matched control that differs in the one variable.

## Standing Constraints

- No value of `--env` enters a ledger row, the script log, the work log, a result or a message of the executor or the build wrappers. What a build
  itself prints is not covered; the API reference says so already.
- Nothing that the review reader refuses today may pass after deliverable 3.
- The check that closes a build-gated step does not change. The wrong row is prevented, not read around.
- Rows that are already in a ledger are not rewritten or removed.
- Not part of this plan: the other minors in `landings/PLAN-LB-237.md` (L3-2, L3-7, L3-8 and the infos on the reader).
- The executor is generated. A change of its template needs a regenerated executor in the worktree before it can be shown to work, and the other
  checkouts get it with their next regeneration.
- When one of these texts contradicts an existing test that is not named here, the run stops at that point and says so in its report instead of
  changing the test silently.
- The whole `verify` runs green before the pull request is opened. When it reaches the limit of the build server, the split form of the lane takes
  its place.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

The code was read on main at `e02beac45`. "Run" means that the orchestrator ran the functions of main with a control; no build and no test suite
was run.

- OBSERVED: before it refuses an unknown script name, the executor writes a build row when the skill is a build tool and the subcommand is `run` —
  read at `marketplace/bundles/plan-marshall/skills/tools-script-executor/templates/execute-script.py.template` § `main`, the branch before
  `handle_invalid_notation`, which logs the call itself.
- OBSERVED: the documentation asks for a row only after a build that ran — read at
  `marketplace/bundles/plan-marshall/skills/manage-change-ledger/SKILL.md` § Entry Shapes and in the head of the executor template. Neither text
  needs a change.
- OBSERVED: with such a row the check refuses the step: `build_verdict_not_success` for a gate call, `build_verdict_unreadable` for a scoped
  `module-tests`, the latter also after later green rows — run with controls on
  `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py` § `_build_verdict_at_head`.
- OBSERVED: one test asks for the row, and no other test calls a build tool with an unknown script name — searched, and read at
  `test/plan-marshall/tools-script-executor/test_executor_env_masking.py`.
- OBSERVED: the masked error output is what the caller, the script log and the work log get — read at the executor template § `main`
  (`stderr_capture`); the replacement goes over the whole text — run, and read at
  `marketplace/bundles/plan-marshall/skills/manage-logging/scripts/plan_logging.py` § `mask_env_text`.
- OBSERVED: all four spellings of deliverable 2 (b) stay unmasked, the plain spelling is masked, and `--command-args "--env A=1 x"` stays as it
  is — run on `marketplace/bundles/plan-marshall/skills/manage-logging/scripts/plan_logging.py` § `mask_env_args`.
- HYPOTHESIS: the text for `--command-args` is missing exactly when the next argument is `--env` or begins with `--env=`; the argument parser takes
  a word that begins with a dash and holds a space as a value unless the part before its `=` is a known option — confirm/refute at
  `marketplace/bundles/plan-marshall/skills/build-pyproject/scripts/pyproject_build.py` with the real parser (verify-at-outline).
- OBSERVED: the reader keeps its position in the backtick runs of a line and never moves it back (`line_run_index`), although the point it has read
  up to can lie before it — read at `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py` § `_without_html_comments`.
- OBSERVED: with the position set to the start of the line before each search the text below is refused — run on
  `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`. This form alone looks at the runs of one line again for each
  comment in it, so it does not meet the cost clause for many comments in one line.
- OBSERVED: `_acknowledgement_end` finds an acknowledgement in the first text and must not; it finds none in the second and finds it in the third —
  run on `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`. The texts as Python strings:

  ```python
  crafted = 'Still applies.\nAddressed in commit abcdef1.\n-->``\n````<!---->x``b`-->````py`<!---->` x <!-- that is not correct --> `'
  control_refused = 'Still applies.\nAddressed in commit abcdef1.\n x `<!-- that is not correct -->` x'
  control_read = 'Addressed in commit abcdef1.'
  ```

- Verify-first clause: show the row of the misspelled call, the changed error output, each unmasked spelling and the acknowledgement in the crafted
  text with a failing test before changing the code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/tools-script-executor/templates/execute-script.py.template`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-logging/scripts/plan_logging.py`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-logging/standards/log-format.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`
- OBSERVED: `test/plan-marshall/tools-script-executor/test_executor_env_masking.py`
- HYPOTHESIS: `test/plan-marshall/manage-logging/test_logging.py`
- HYPOTHESIS: `test/plan-marshall/manage-status/test_mark_step_done_build_verdict_profile.py`
- OBSERVED: `test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_stated_concerns.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none. No other plan of this epic is staged or running.
- Adjacent to: the check of the build-gated steps, which stays as it is, and the merge gate of the plan lifecycle, which has its own reader.
- Order: 1 first, because it removes the one defect that can block a finished step; 2 and 3 stand alone.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-238-no-build-row-without-a-build.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
