# PLAN-LB-237: Three tests stop failing by chance, and the value of `--env` stays out of the records

epic: live-blockers
workstream: WS-02

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-237.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

The leftovers of two landed plans, PLAN-LB-235 (#2229) and PLAN-LB-236 (#2230), in one plan.

Three tests of the build server fail by chance on a loaded machine and can turn the required check of any pull request red; two of
them did so on #2230. The build server is right in all three cases, the tests read too early or give too little time.

The option `--env` is the place where a caller would pass a secret to a build. No output shows its value, but the executor writes it
in clear text into the change ledger and, when a call fails, into the script log. After this plan both hold the names only.

Beside that, an empty `--env` no longer keeps a build away from the build server, a value that is not valid UTF-8 no longer ends a build
with an internal error, and the review reader of the runbook lane closes two gaps: a stated concern passes in one layout, and a crafted
comment makes the merge gate slow.

## Deliverables

1. Make three tests independent of the speed of the machine, without a change to the build server.
   Two of them are in `test_cancel_a_single_build.py`. `test_a_cancel_of_a_build_that_is_not_open_changes_nothing` waits until the job
   record says `success` and then reads the audit line; `test_a_cancelled_build_adds_nothing_to_the_learned_times` waits until the record
   no longer says `running` and then reads the learned duration. The server writes the record first, then the audit line, then the
   duration. Each test has to wait for the thing it reads. Where a test shows that something does NOT appear, it waits for a later sign
   that the server is done with the job, not for a fixed time.
   The third is the control `control-neither` of `test_no_other_build_runs_beside_a_flagged_one` in `test_run_alone_processes.py`: the first
   build runs for one second and the second must start within it. There the first build has to stay until the second has started. The
   cases with a flag keep their meaning: a build that must not overlap must not be made to wait for the other.
   Look through the other tests that use `_real_server.py` for the same order of waiting and reading, and correct what is found the same
   way.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: module-tester
2. Keep the values of `--env` out of what the executor records. In the `args` of a change ledger row and in the `args` of a script log
   entry each pair stands as `NAME=***`: for a build that succeeded, one that failed, a call that was refused and a call with an unknown
   script name; for `--env VALUE` and `--env=VALUE`; for every occurrence of the option. A value that cannot be read as pairs is replaced
   as a whole. The build itself gets the values unchanged.
   Nothing else in `args` changes, and the text given to `--command-args` stays as it is, also when it contains `--env`. The readers of the
   ledger give the same answer for a masked row as for the row they got before, and they still read old rows.
   The text on secrets in the change ledger says that the value of `--env` is not kept, and why the reason given there for the build
   command does not hold for it: the value is not in the build log.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture, pm-plugin-development:plugin-architecture
   - Persona: implementer
3. Settle three edges of `--env`. An option that holds no pair, because it is empty or only spaces, counts as not given: the build is
   routed as without it, `daemon` does not refuse it, and it is described as the same build. This is what a caller gets who passes an
   unset shell variable. An option that holds a pair beside an empty one still counts.
   Describing a command never raises, also when a value holds bytes that are not valid UTF-8. The key of every value that can be described
   today stays as it is.
   The API reference says that a backslash is read as in a shell, so a value with a backslash, such as a Windows path, is quoted; and that
   the value is not recorded.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture, pm-plugin-development:plugin-architecture
   - Persona: implementer
4. Close two gaps in the review reader of the runbook lane.
   (a) A line that holds only an HTML comment ends the statement above it only where Markdown shows two blocks. It does not when the lines
   directly above it, without a blank line between them, begin with an HTML tag: Markdown reads an HTML block up to the next blank line, so
   `</details>`, a sentence with `not`, a comment line and an acknowledgement are shown as one run. Such an acknowledgement discharges
   nothing. With a blank line under the closing tag the comment line ends the statement as today. In doubt it ends nothing.
   (b) The cost of finding an acknowledgement no longer grows with the number of comment lines times the length of the text: the elements
   above the comment lines are read in one pass, and only when the comment holds an acknowledgement at all. The answers stay the same.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer

Done when: the two tests of the cancel module pass when the server's writes of the audit line and of the learned duration are held back for a second, and the old form of each fails under the same delay; the control case of the run-alone module passes when the second build starts two seconds late, and the old form fails under the same delay; the cases with a flag still fail when the run-alone rule is taken away; no fixed sleep stands in for a wait in the three tests; after a build with `--env "TOKEN=S3CR3T CI=true"` through the real executor the change ledger holds `TOKEN=***` and `CI=***` and nowhere `S3CR3T`; the same holds for the ledger and the script log of a red build, of a call refused with `invalid_env`, of one refused in the mode `daemon` and of one with an unknown script name, and for `--env=TOKEN=S3CR3T` and two options; the build process sees `S3CR3T`; a call without `--env` and one whose `--command-args` contains `--env A=1` leave the same `args` as before; the freshness reader and the reader of the build arm answer the same for a row with the masked and with the plain value, and for a row without the field `command_args`; `--env ""` and `--env "  "` are given to the server in the mode `auto` like the call without the option, and a call with `--env "" --env A=1` runs in process; describing a submitted command whose `--env` holds an invalid byte returns a description and raises nothing, and the keys of the pairs in the existing tests are unchanged; the acknowledgement below a closed `<details>` block, a sentence with `not` directly under it and a comment line discharges nothing, while the same text with a blank line under the block discharges as today; for a crafted comment with an unfinished tag above many comment lines the number of times the text above is read does not grow with the number of comment lines, shown by counting and not by the clock; every existing test of the review reader passes unchanged; each test of a changed behaviour fails without the change and has a matched control that differs in the one variable.

## Standing Constraints

- The build server does not change. Deliverable 1 changes tests and test helpers only.
- No value of `--env` enters a result, a log line, a ledger row or an error message.
- Only the value of the option is masked. A word that a caller forgets to quote is a separate argument and is not covered; the documentation
  of the option already says how to quote.
- Old records are not rewritten. This plan does not read them for values and prints none.
- In doubt the merge is refused: nothing that the review reader refuses today may pass after deliverable 4.
- Not part of this plan: a value that begins with a dash and is refused by the argument parser; the scope that `MAVEN_ARGS` in `--env` gives a
  build in the eyes of the freshness check; the other minors in `landings/PLAN-LB-235.md` (L1-1, L3-3 to L3-6).
- The executor is generated. A change of its template needs a regenerated executor in the worktree before it can be shown to work, and the
  other checkouts get it with their next regeneration.
- The whole `verify` runs green before the pull request is opened. When it reaches the limit of the build server, the split form of the lane
  takes its place.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

The code was read on main at `897b2e3d5`. "Run" means that the orchestrator ran the merged functions with a control; no build and no test suite
was run.

- OBSERVED: the server stores the result, then the audit line, then the duration — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py` § the end of `_execute` (`_store_result`,
  `_audit_job_fate`, `_record_duration`).
- OBSERVED: both tests of the cancel module failed in CI run 52698991357 of #2230 with an empty audit reading and an empty estimate — read in
  its log, and at `test/plan-marshall/build-server/test_cancel_a_single_build.py`.
- OBSERVED: the control case failed locally with a second build that started 1.6 seconds after the first, which runs for one second — read in
  the log of the PLAN-LB-236 run, and at `test/plan-marshall/build-server/test_run_alone_processes.py`.
- OBSERVED: the executor joins its arguments unchanged into the ledger row — read at
  `marketplace/bundles/plan-marshall/skills/tools-script-executor/templates/execute-script.py.template` § `_append_build_ledger_record`.
- OBSERVED: three calls of `log_script_execution` pass the arguments on, in `handle_invalid_notation`, before a refused start and after the
  script; the entry holds them when the exit code is not 0 — read at the same template and at
  `marketplace/bundles/plan-marshall/skills/manage-logging/scripts/plan_logging.py` § `log_script_execution`.
- OBSERVED: no reader needs a value of `--env`. The freshness check strips the option and the `KEY=VALUE` words after it from old rows and
  prefers the field `command_args` — read at `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py` §
  `_row_payload_tokens`, `_MULTI_TOKEN_VALUE_FLAGS` and `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py` §
  `_row_with_routing_payload`.
- OBSERVED: `--env ""` gives an empty set of pairs that counts as given, because the routing asks for `is not None` — run, and read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py` § `cmd_run`.
- OBSERVED: describing a command with an invalid byte in `--env` raises `UnicodeEncodeError` where the digest is made — run, and read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_protocol.py` § `_variant`.
- OBSERVED: the acknowledgement under a closed HTML block is read although `not` stands in its run; without the comment line it is not read —
  run on `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py` § `_acknowledgement_end`.
- OBSERVED: a crafted comment of 1000, 2000 and 3000 characters takes 0.02, 0.16 and 0.41 seconds, a plain one at most 0.003 — run on the same
  function; § `_ends_inside_an_element` reads the whole text above again for each comment line.
- HYPOTHESIS: a blank line is no longer visible in the text the review reader works on, because every run of whitespace with a line break
  becomes one line break; the mark that `_indented_comment_lines` uses shows a way to carry the fact over — confirm/refute at
  `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py` § `_own_lines`, `_indented_comment_lines`
  (verify-at-outline).
- HYPOTHESIS: no other place stores the arguments of a build call that carries `--env`; such a build is never given to the server, so its journal
  does not hold it — confirm/refute at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py` § `cmd_run` and
  `marketplace/bundles/plan-marshall/skills/manage-logging/scripts/plan_logging.py` (verify-at-outline).
- Verify-first clause: show each of the three chance failures with a delay before changing the test, and the stored value with a failing test
  before changing the executor template.

## Expected Surface

- OBSERVED: `test/plan-marshall/build-server/test_cancel_a_single_build.py`
- OBSERVED: `test/plan-marshall/build-server/test_run_alone_processes.py`
- HYPOTHESIS: `test/plan-marshall/build-server/_real_server.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/tools-script-executor/templates/execute-script.py.template`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-change-ledger/scripts/_ledger_core.py`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-logging/scripts/plan_logging.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_protocol.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/extension-api/standards/build-api-reference.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`
- OBSERVED: `test/plan-marshall/tools-script-executor/test_execute_script.py`
- HYPOTHESIS: `test/plan-marshall/manage-tasks/test_freshness_notation_crosscheck.py`
- OBSERVED: `test/plan-marshall/build-server/test_build_env_option.py`
- OBSERVED: `test/plan-marshall/build-server/test_build_env_tools.py`
- OBSERVED: `test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_stated_concerns.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none. No other plan of this epic is staged or running.
- Adjacent to: the build server, which stays as it is, and the merge gate of the plan lifecycle, which has its own reader.
- Order: 1 first, so that the chance failures do not disturb the runs of the others; 2, 3 and 4 stand alone.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-237-chance-failures-and-env-values.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
