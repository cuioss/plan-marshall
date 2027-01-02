envelope_version=1
sender_type=plan
sender_id=rb-lb-239-main-checkout-stays-at-its-head
epic=live-blockers
kind=landing
created=2027-01-02T03:28:53Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-239-main-checkout-stays-at-its-head
epic=live-blockers
pr=#2236
merge_state=merged
cleanup_owed=false
deliverables_total=3
deliverables_done=3
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2371
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=2
review_body_findings_handled=2
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present

## 1. Deliverables

All three deliverables met; every Done-when test carries `order: test-first` and the failing run is recorded in the PR body's **Test evidence** section (where a later reader checks the order after the branch is gone).

- **D1 — Keep the main checkout at its head when two `switch-and-pull` calls meet** — **met**. Tests in `test/plan-marshall/workflow-integration-git/test_cmd_switch_and_pull_concurrent.py`: base-branch no checkout, branch/detached checkout, full-ref branch match, content-only timestamp, staged-only content, forced rollback every attempt, first-pull rollback repaired next attempt, failed pull reported once, confirmed mismatch retained, untouched pre-existing changes, unchanged two-call test in three modes. `order: test-first`; failing run commit `70d0e04df`, output `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2027-01-01-164628.log` (job `5754cf4e93ec421f82e7e1ba03a7dc2a`, 13 failed); passed at `711f5ab87`. Commits: `64b57c255` (D1), follow-up fixes `f09fa0457`, `7b5a3281a`, `16d0ff0e5`, `2c8ae19b3`.
- **D2 — Record a build as it ended when its output cannot be written** — **met**. Tests `test/plan-marshall/tools-script-executor/test_execute_script.py::test_unwritable_output_records_the_build_as_the_script_ended` (stdout/stderr/both × green/red), matched control `test_readable_output_records_the_build_as_today`, plus outcome masking tests. `order: test-first`; failing run commit `70d0e04df`, output `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2027-01-01-165641.log` (job `70b9371495ba40279b831b3384b18821`); passed at `711f5ab87`. Commits: `b9edcb0c3` (D2), follow-up fixes `16d0ff0e5`, `2c8ae19b3`, `711f5ab87`.
- **D3 — Make the texts true and remove the unused function** — **met**. Tests updated to exercise `_format_failure_detail` with the same inputs/expected texts; `order: test-first`; failing run commit `70d0e04df`, output `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2027-01-01-165641.log` (job `70b9371495ba40279b831b3384b18821`); passed at `711f5ab87`. Commit `a04f464bb` (D3).
- Per-head `module-tests` runs against pushed heads: `64b57c255` (job `3d7b853933bd4bdfa826ede6d4b4d5ac`), `a04f464bb` (job `42b42a5cd7da4fa882e84032c6503f3c`), `f09fa0457` (job `d6d6a8007a954431a8f610b340f5f9d5`), `7b5a3281a` (job `7f34567ec10d4ae6bd4a816dce35d2d3`), `16d0ff0e5` (job `667d389b61934ae48fe857f5d7007f37`), `2c8ae19b3` (job `4c988ee71b644478bbe0692f97302fa2`), `711f5ab87` (job `b1e25d64c0744f49b4efab4e4ec6ea66`). No `test-compile` canonical is published by this project.
- `verify` at `711f5ab87`: local success (job `d95f45a4162549b29d45158e118dfac0`); CI rerun success (run `53228868228`; first run failed only on unrelated flaky `test_build_queue_slot.py::test_an_exhausted_run_alone_wait_names_the_build_it_waited_for[True-False-no_parallel]`).

## 2. Personas and skills

- Persona applied: `plan-marshall:persona-implementer` for production edits and `plan-marshall:persona-code-reviewer` in the self-review sub-agent; test methodology from `pm-dev-python:pytest-testing` and `pm-plugin-development:plugin-script-architecture`; quality lenses from `plan-marshall:ref-code-quality` and `pm-dev-python:python-core`.
- Per deliverable declared skills (identical set for D1, D2, D3): `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`, `pm-plugin-development:plugin-script-architecture`. Skills added for surface drift: none (no undeclared module touched).
- Standing global skills: none declared in the spec.

## 3. Hypotheses

- D1 hypothesis (`index.lock` met by the pull without the checkout, repeat and message unchanged): **confirmed** — `test/plan-marshall/workflow-integration-git/test_cmd_switch_and_pull_concurrent.py:468` asserts `(checkout, pull) == (0, MAX_ATTEMPTS)` with the pull's own lock message and it passes.
- D2 hypothesis (Python flushes buffered streams at exit and sets exit code 120, so exit is not in `main`'s hand alone): **confirmed** — `marketplace/bundles/plan-marshall/skills/tools-script-executor/templates/execute-script.py.template:2425` (`_write_raw_stream`) and the unwritable-output tests show the call ends non-zero while the row and script log keep the script's own exit code.

## 4. Findings

- Self-review round 1: F1 stale worktree executor (regenerated via the worktree's own executor; now carries `_format_failure_detail` and `stream_write_failures`), F2 post-pull mismatch check ran before the `rc != 0` failure branch (moved after a successful pull; regression test added), F3 false test comment/docstrings corrected. Round 2: **nothing open**.
- PR review triage: CodeRabbit full-ref branch check, `diff.autoRefreshIndex=false` and `--cached` check, confirmed-mismatch retention, typed outcome keys and masked-key collision fixed (`16d0ff0e5`, `2c8ae19b3`, `711f5ab87`); Sourcery diff-error tri-state, branch-recheck test, write-error notice test, outcome-key masking, stdout-in-error-log test fixed (`16d0ff0e5`, `2c8ae19b3`, `711f5ab87`). Declined with stated reasons and resolved threads: embedded-secret boundary in `manage-logging` (outside Expected Surface, pinned by `test_logging.py:808`), rewriting old ledger rows (standing constraint forbids), typed gate fields not env copies, lock-free branch/pull race (spec forbids index lock), dirty-tree pre-existing changes (spec says succeed as today), 60s `run_git` default timeout, shutdown exit 120 (row/log keep script exit code and call ends non-zero). All review threads resolved; body findings 2/2 disposed (`coderabbit additional additional-1 — 2c8ae19b3`, `coderabbit additional additional-2 — 711f5ab87`).
- CI failure on `711f5ab87` first run was the unrelated flaky build-queue test; rerun green.

## 5. Reviewers

- `coderabbit` (required, `review_complete_after_handling=true`): triggered at PR creation on `7b5a3281a`, reviewed `7b5a3281a`, `16d0ff0e5`, `2c8ae19b3`; all inline threads resolved and all findings disposed; qualifying review on record so later heads needed no re-trigger.
- `sourcery` (optional, `quota_limited=true`): triggered on `7b5a3281a` and re-triggered on `16d0ff0e5`; reviewed `7b5a3281a`, `16d0ff0e5`, `2c8ae19b3`; inline threads resolved or answered with reasons; no quota refusal occurred.
- Standing review authorization not needed: the required reviewer's qualifying review and handled findings covered the review condition; final `review-gate` on `711f5ab87` reported `merge_allowed: true`, `all_handled`, 0 unresolved threads, 2/2 body findings handled.

## 6. Operator questions

None asked (no question-tool call). Free-text operator messages: none.

## 7. Rule check

- Guard: `present`; read `.plan/temp/guard.log`, no refusal line for this run's session; no unkept rule in the guarded surface.
- Own actions: no shell file operations; no direct test binaries or direct Python; all builds ran through the resolved `build` commands with default routing; no operator messages or model switches; no `python3 -c`, no `git grep`, no force-push, no stash/restore/rebase. Sub-agent re-dispatch: the first self-review dispatch returned a provider usage-limit error, one retry completed the review (recorded here; no work re-run besides the review). The worktree executor was regenerated through the worktree's own executor with cwd in the worktree after template edits, as the template-change constraint requires; the guard did not refuse it.
- Spec read: `spec_source: ledger_worktree`, no `spec_differ` marker.
- `executor-skew`: `not_applicable` (source checkout; executor `0.1.2371`), recorded without asking.

## 8. Build server

- Setup preflight: `ready` (project registered, version 1).
- Mechanism counts across all routed builds: `daemon_longpoll`: 23 completed; `in_process_fallback`: 0; killed/cancelled: 4 (`8e166694f9974c6c9132601173783094` queued failing-run job cancelled to unblock edits; `a8681902aa66463eb9100dc3480c2515` running verify cancelled after review fixes; `60bb331a2f574128af5acc4cb9cee3db` queued staged-check run cancelled; `e292027492b44212a5816549c7b40e81` running verify cancelled after a new review finding). Disposition for all four: `cancelled`.
- Fallbacks / retries: none (`degraded`, `executor_absent_from_worktree`, `launch-fault-retry`: none). No `runtime_stamp_reason` carried by resolve.

## 9. Residue

- No base worktree was created; the plan worktree was removed cleanly and the main checkout switched and pulled to the merge commit.
- Unrelated flaky CI test `test/plan-marshall/script-shared/test_build_queue_slot.py::test_an_exhausted_run_alone_wait_names_the_build_it_waited_for[True-False-no_parallel]` failed once on CI and passed on rerun; not changed by this plan.
- Declined review suggestions are recorded with reasons in section 4; no open blocking finding remains.
