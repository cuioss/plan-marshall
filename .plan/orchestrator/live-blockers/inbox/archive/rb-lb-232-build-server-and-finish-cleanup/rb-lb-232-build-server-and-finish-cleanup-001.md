envelope_version=1
sender_type=plan
sender_id=rb-lb-232-build-server-and-finish-cleanup
epic=live-blockers
kind=landing
created=2026-12-27T22:45:50Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-232-build-server-and-finish-cleanup
epic=live-blockers
pr=#2218
merge_state=merged
cleanup_owed=false
deliverables_total=8
deliverables_done=6
total_tokens=unknown
harness=claude
model=unknown
effort=unknown
plugin_version=0.1
executor_version=0.1.2350
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present

Merge commit `b3d4516783ebbef2e71d4b492f66bc42df97675c` (PR #2218, merge queue, `settle: merged`). Merged head `5bfb13f72`. Worktree removed, branch pruned locally and on the remote, main checkout at the merge commit.

The order of every test below can be checked later in the PR body's **Test evidence** section. That section was written at head `5ffcb372b`; the three later commits (`6c9cf30bf`, `e41a749de`, `5bfb13f72`) and their evidence are only in this message. The PR body also still says the loader-contract bound was retuned to 7–12 %; the merge of `main` replaced that with `main`'s 8–13 %.

## 1. Deliverables

Counted as fully met: D2, D3, D4, D6, D7, D8. Not fully met as written: D1 and D5 (one Done-when each with evidence of order `none`). All behaviour of all eight deliverables is implemented and merged.

- **D1 — an unrecordable job holds up no build.** Met, except Done-when 1b.
  - `test_unstorable_job_records.py` (8 cases) — order `test-first`; failing run `026d2abf7`, log `290562cb5fc84c06aebdd635b3c975bb.log`; fix `9f1033549`.
  - `test_the_child_of_a_job_passes_over_an_earlier_build_that_only_waits[child]`, `test_a_daemon_start_drops_the_job_records_of_the_previous_daemon[start]` — order `mutation-after`; log `eb61dcdcb75342d4ac65528d38a0fd76.log`.
  - Done-when 1b (a later build after a refused status) — pin `a73856363`, order `none`: **not met as written**.
  - Review fixes: record_result `None` treated as stored — `test-first`, `4070c57c9` → `18fdfa461`.
- **D2 — old job records removed after seven days.** Met. `test_job_record_retention.py` — `test-first`; failing run `7f5cef0bc`, log `6a4173bbaa6944a2a8aafb593b1111dd.log`; fix `7da48b04e`.
- **D3 — `--working-dir`/`--env` in the history key, queue-view promises tested.** Met.
  - `test_build_estimate_variants.py` — `test-first`; failing run `50a5d6f0a`, log `218a635d17954382bffb9f0a6fcc44f7.log`; fix `76dfb5529`.
  - `test_queue_view_promises.py` (4 promises) — `mutation-after`; log `ab87e602d49d41ae978f935db8d6a298.log`.
  - In-process variant — `test-first`, `db53e9387` → `9a2322ba9`, `9080bd9da`.
- **D4 — clean stop and upgrade of a busy server.** Met.
  - `test_stop_ends_the_builds.py`, `test_upgrade_of_a_busy_server.py`, `test_upgrade_refusal.py`, `test_shutdown_of_the_jobs.py` — `test-first`; failing run `5ba01faf3`, log `b546f7c62f8b4cb8b35b92a4ed1731d0.log`; `test_reconcile_daemon_busy_upgrade.py` failing run `bc405b49f`, log `d441922d911b4f8c96f7960bd362dd11.log`; fix `8b485dd80`.
  - `test_control_script_states.py` (3 states) — `mutation-after`; log `c59e062e89b94b1b801b4542548f6f2c.log`.
  - Review fixes, all `test-first`: kill grace cancelled by a stop `17dce2856` → `cf76eb3ba`; upgrade of a stopping daemon `0b1a39193` → `44faeb4db`; late-cancelled job answers its client `da0c877b8` → `ba586fbb2`; stop window `27576d156` → `ef7e022c0`; stopping-daemon client reaction `b3bf72a5e` → `9a2322ba9`; stop/drain spare a foreign pid `d5b2184b4` → `51b55f1ca`; upgrade identity re-check `6bfe48ad9` → `855164325`; reconcile after a killed old server `0c2f5150f` (log `5d85104e98c6472791f987241a4a9f21.log`) → `0f2e71845`.
- **D5 — no build killed only because the machine is busy.** Not fully met as written.
  - `test_build_limit_twice_learned.py` — `test-first`; failing run `4d4a1a8f8`; fix `9a2322ba9`.
  - `test_server_limit_above_the_build.py`, `test_cmd_run_states_the_limit_of_the_build_to_the_server` — `test-first`; failing run `a569d198a`; fix `9a2322ba9`. The relation test over four limits has no matched control.
  - Adjusted expectations in `test_build_execute.py`, `test_build_timeout_truthfulness.py`, `test_queue_view_stages.py` (`abf3207db`) — order `none`: **not met as written**.
  - "A build that really hangs is reported by the build itself" is shown at unit level only.
- **D6 — dead build recognised by pid and start time; docs; flaky lock test.** Met.
  - `test_reused_pid_records.py` (7 tests) — `test-first`; failing run `40719de1d`; fix `9080bd9da`. The red run had D5 source edits in the tree.
  - `test_two_plan_less_builds_of_one_directory_do_not_overlap` — `mutation-after`; logs `python-2026-12-27-152836.log`, `python-2026-12-27-151702.log`; `2fc5bd86b`.
  - Docs `7a3056a39`, `51b55f1ca`, `63fe58978`, `ec639f965`.
- **D7 — merge exactly the checked commit; finish beside another plan.** Met.
  - `test_pre_merge_gate_pr_head.py`, `test_*_merge_candidate_head.py` — `test-first`; failing run `c7dc6ed60`; fix `8cd55609e`.
  - `test_no_waiver_is_offered_beside_a_step_that_can_only_be_re_run` — `test-first`; failing run `a07ac8547`; fix `8cd55609e`.
  - `test_branch_cleanup_stop_records_failed.py` — `test-first`; failing run `1a81de9a6`; fix `acef32322`; 29 stop sites `e51a1d416` → `2acfaf339`. The merge-step record is a document contract.
  - `test_cmd_switch_and_pull_concurrent.py` — `test-first`; failing run `1c31d975d`; fix `4dbd456cf`; flaky case `7fc5bb0a0` → `28b8e7a2b`; `.lock` file-name marker `a52c8c377` → `22888c580`; dirty-tree-at-pull case `mutation-after` (`435fe60129b94f7f861ddf37067bc4e6.log`).
  - Found by CI after the PR: a git with no pull setting words the collision differently. `test_two_calls_started_together_on_one_checkout_both_succeed[rebase|merge|not-configured]` — `test-first`; failing run `e41a749de`, log `1279e3c618f045059ca6397a753e1bd3.log`; fix `5bfb13f72`.
  - Extra pins `22b788424`, `f0ef1fe36` — order `none` (additional coverage, not a Done-when's only evidence).
- **D8 — no stated concern passes the review gates.** Met.
  - `test_runbook_lane_review_gate_stated_concerns.py` — `test-first`; failing run `b158890a8`, log `95815453c4da49659c64931d447d2a1d.log`; fix `d12a8c8b2`; parser fixes `9abe74801` → `05bf0ea24`, `51c4b91c1` → `65746901c`; struck-through rows `mutation-after` (`3133a96ab9244fb0a29375c02b199b09.log`), `5ffcb372b`.
  - `test_github_pr_fetch_findings_resolved_threads.py` — `test-first`; failing run `7eeb922e3`; fix `876832bd4`, `23a94b34e`.
  - Review-wait timeout places — `test-first`; failing run `92b87fdbb`; fix `ccf5be6b3`. Backtick safety — `test-first`; failing run `b9206b92f`; fix `c8381f43e`.

Per-head runs against pushed heads: quality-gate and whole `module-tests` green at `7e2f69fb6`, `0f2e71845`, `193baad34`, `5ffcb372b`, `cf3b57402`; full `verify` green at `6c9cf30bf` and `5bfb13f72`. CI green at `5bfb13f72`; merge-group run 52180765593 green.

## 2. Personas and skills

- All deliverables: `persona-implementer` (the spec's `Persona:` line). Self-review rounds: `persona-code-reviewer`.
- D1–D5: `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`, `pm-plugin-development:plugin-script-architecture`.
- D6: the first three plus `pm-documents:ref-documentation`.
- D7–D8: the first three plus `pm-plugin-development:plugin-architecture`.
- No skill added for surface drift. No global skills declared.

## 3. Hypotheses

- D1: record_result runs before complete, outside any guard — confirmed, `marshalld.py:1432/:1435/:1153` at base.
- D2: no reader needs a job record older than seven days — confirmed; the only readers are `marshalld.py` and `_marshalld_history.samples_from_records`.
- D4: the timeout kill path can end a job on shutdown — confirmed with a qualification, `_marshalld_supervisor.py:377-400`.
- D5: the wait can be told apart from run time where the limits are enforced — confirmed for the build's own limit (`_build_execute._run_bounded`), refuted for the daemon (one timer over the whole child); the daemon gets an allowance of 2405 s.
- D6: the flaky lock test fails because the second thread arrives late — not reproduced in 440 runs; by reading, the test's sleep is a no-op under the autouse `_no_sleep` (`test_build_queue_slot.py:103`), so only the test changed.
- D7: `mark-step-done` accepts `failed` for the merge step without breaking a rerun — confirmed, `_cmd_mark_step.py:8-11, :122-130, :300-304`.
- D8: a fix acknowledgement can be told apart with what the GitHub producer already recognises — refuted; a dedicated recogniser was added in `github_pr.py`.

## 4. Findings

- Self-review, three rounds, `clear`. Round 1: 2 majors and 5 minors, all fixed; F8 nit declined (pre-existing). Round 2: three minors, fixed or documented. Round 3: one vacuous test row, fixed (`5ffcb372b`).
- CI at `cf3b57402`: `verify` failed on four type errors in two new test files; the local quality gate does not type-check the test tree. Fixed in `6c9cf30bf`.
- CI at `6c9cf30bf`: `verify` failed on the two-calls concurrency test; a real gap in the D7 fix. Fixed in `5bfb13f72` (see D7).
- PR comments: a CodeRabbit "review skipped" notice and a Sourcery size-limit notice (7,526 changed lines). Neither is a finding.

## 5. Reviewers

The spec's Standing Constraints order no code review. The PR was created with `--label skip-bot-review`; no reviewer was triggered and none was waited for.

- coderabbit (required by project configuration): not triggered; posted its skip notice; check `SKIPPED`.
- sourcery (optional): not triggered; refused on size; check `SKIPPED`.
- `review-gate` at `5bfb13f72`, called without `--required-reviewer`: `merge_allowed: true`, `all_handled`.

## 6. Operator questions

none asked

## 7. Rule check

- `spec_source: ledger_worktree`, no `spec_differ` marker. `executor-skew: not_applicable` (source checkout).
- **Commit trailer not added** on any commit, including the merge of `main`: the session's system instructions forbid attribution lines and override the lane's trailer rule.
- **Delegation:** D3–D8 and the review fixes were implemented by sub-agents in the same worktree; D1, D2 and the fixes after round 3 are mine.
- **Lane text re-read:** done at session start and after two compactions. After the last compaction only sections 7 (end) and 8 were re-read from the file; the rest came from the retained skill text.
- Mine: one `wc -l`; one undeclared flag on `architecture search` (refused); one Read of a harness output file outside the repository; `uv.lock` committed on the branch (`a3188642c`, byte-identical to `main`'s) so that the merge of `main` could run; one quality-gate run was moved to the background by the harness and its result never read (re-run later, green).
- Sub-agents, as they reported: direct reads of job logs; reads of harness output files outside the repository; `git grep` twice; `git blame -L` and `git log -S` as line locators; undeclared flags (refused); builds moved to the background by the harness; waits attached to another session's job; mutations left in the shared worktree for up to 15 minutes; fix commits mixing items; one fix commit carrying a test change (D4); several commits in one push; two fixes committed before their green run; one read-only Explore sub-agent; one `git ls-files` listing; Bash timeouts below 600000 on two builds.
- Guard log `.plan/temp/guard.log`: not searched for this run. The lines read carry OpenCode session ids; no refusal was shown to this session by a guard. The list above counts the run's own actions.
- Mailbox: read three times; each time `mailbox_state: no_mailbox`, `never_delivered`. That is "could not look", not "no mail".

## 8. Build server

- Setup preflight: `ready`.
- Every build whose routing line was read: `daemon_longpoll`. No `in_process_fallback`, no launch-fault retry, no `killed` job. For some builds a sub-agent's call was moved to the background and the routing line was not read.
- Counts: mine about 30; sub-agents 13 (D3/D4), 22 (D8), 19 (D5/D6), 6 and 16 (round-1 fixes), 8 (round-2 fixes).
- Runtime stamp: `resolve` at landing time reported `model: unknown`, `effort: unknown`, without a `runtime_stamp_reason`.

## 9. Residue

- D1 Done-when 1b and the adjusted D5 expectations have evidence of order `none`.
- A daemon that `upgrade` has to SIGKILL may leave its builds running.
- Builds routed through the wrapper with `--working-dir`/`--env` reach the daemon only on a direct submit.
- The review-gate parser does not recognise the plural form "Addressed in commits A to B" (it reads "remains", the safe direction); a negation hard-wrapped across lines and doubt stated in a later sentence are documented limits.
- `switch-and-pull` still retries when an untracked file would be overwritten (pre-existing).
- Operator-decline sites in `branch-cleanup.md` record Branch C `done`.
- The GitHub read no longer carries three `post_resolution_followups` fields that nothing read.
- The announced Bash timeout is below twice the build limit (forced by the spec).
- The local quality gate does not type-check the test tree, CI's `verify` does; this cost two CI rounds.
- The PR body's loader-bound sentence is stale (see top).
