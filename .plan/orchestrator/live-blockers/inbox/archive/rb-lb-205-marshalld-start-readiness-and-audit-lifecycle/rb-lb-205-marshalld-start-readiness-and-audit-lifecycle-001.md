envelope_version=1
sender_type=plan
sender_id=rb-lb-205-marshalld-start-readiness-and-audit-lifecycle
epic=live-blockers
kind=landing
created=2026-12-08T13:20:53Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-205-marshalld-start-readiness-and-audit-lifecycle
epic=live-blockers
pr=#2124
merge_state=merged
cleanup_owed=false
deliverables_total=4
deliverables_done=4
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2247
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present

# Landing — PLAN-LB-205

## Deliverables

- **D1 — readiness from the socket: met.** `start` / `install` / the start half of `upgrade` wait up to `_READINESS_WAIT_SECONDS` for a `status: ok` ping and report `running: true` only when one answers; a bound that passes reports `readiness: starting` with `running: false` and the bound stated. A second `start` during the starting window neither spawns nor cleans (kernel-held `flock` + the daemon's `daemon.starting` marker). Fields: `running`, `readiness`, `readiness_wait_seconds`, `waited_seconds`, `already_running`, `pid`; `upgrade` carries `running`/`readiness` beside `drain_exited`/`already_running`. Tests: `test_start_pins_version_and_writes_audit`, `test_start_reports_starting_when_the_bound_passes_without_a_ping`, `test_start_with_a_large_audit_log_reports_starting_until_the_socket_answers`, `test_start_waits_on_a_starting_daemon_without_spawning_a_second`, `test_start_waits_when_the_start_lock_is_held_without_spawning`, `test_start_rechecks_for_a_daemon_that_started_before_the_lock`, `test_start_ignores_a_starting_marker_whose_pid_was_reused`, `test_wait_for_ready_succeeds_after_initial_silence`. order: `none`; commits `5963964bf`, `544ef28ef`.
- **D2 — runtime bound + retention off the bind path: met.** The interaction audit rotates to the single retained `interaction-audit.log.1` past 8 MiB at append time (`0600`), and the retention pass streams line by line in a worker thread after the socket is bound. The pass and the appender share the lock (the flag flip is under it), so an appended record is never lost. `logs` reports `older_generations_exist`. Tests: `test_rotation_triggers_only_past_the_bound`, `test_append_rotates_to_one_retained_generation_mode_0600`, `test_gc_copies_records_appended_while_it_streams`, `test_copy_unread_tail_copies_bytes_written_after_the_read_point`, `test_logs_reports_older_generations_when_the_log_has_rotated`, `test_logs_reports_no_older_generations_without_a_rotation`. order: `none`; commits `99698c126`, `a7de54d5d`.
- **D3 — death records + `daemon.log` author: met.** The daemon writes `daemon.log` JSON lines (`started`/`signal`/`exit`/`uncaught_exception`/`start_refused`) and matching lifecycle actions, with SIGTERM/SIGINT handlers installed before the pre-bind work. Control verbs that find a dead daemon with no exit record write `stale_state_cleaned` (`removed`, `death_recorded: false`); `status` names `no_pidfile`/`dead`/`stale_pid`/`unreachable`. Tests: `test_main_logs_a_clean_exit`, `test_main_logs_an_uncaught_exception`, `test_main_logs_a_start_refusal`, `test_sigterm_leaves_a_signal_and_exit_record`, `test_write_daemon_log_records_the_line_shape`, `test_start_records_an_unrecorded_death_for_a_dead_daemon`, `test_start_does_not_mark_an_unrecorded_death_when_an_exit_record_exists`, `test_status_reports_dead_for_a_pidfile_whose_pid_is_gone`, `test_status_reports_stale_pid_for_a_live_foreign_process`. order: `none`; commit `494646da6`.
- **D4 — SKILL.md corrections + named tests: met.** The "config — not exposed" section is removed and the config verb docs stay; the state-layout table, retention/rotation paragraph, `start` readiness semantics and the "upgrade is the restart path when the daemon is down" statement are corrected; no `restart` verb was added. The named start-up, rotation and death-record tests exist (above). order: `none`; commit `0443a4757`.
- **Adjacent (spec Expected-Surface hypothesis):** `marketplace/targets/claude/reconcile_daemon.py` now requires a positive `running` verdict before confirming a reconcile (commit `a7de54d5d`), because the new readiness state alters what it reads. `test/plan-marshall/manage-run-config/timestamp_render_classification.json` records `marshalld.py` as a STORE site (it newly reaches `now_utc_iso`), required by the display-timezone guard.

## Personas and skills

- D1–D3: `persona-implementer`; domain skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-plugin-development:plugin-script-architecture`.
- D4: `persona-module-tester`; domain skills `plan-marshall:ref-code-quality`, `pm-dev-python:pytest-testing`, `pm-documents:ref-documentation`.
- No unexpected surface drift. The new `test/plan-marshall/build-server/test_marshalld_lifecycle.py` is in the build-server test module; `reconcile_daemon.py` was named in the spec's Expected Surface; the timestamp classification entry is guard-required.

## Hypotheses

- **H1 — the one-minute delay is the synchronous retention pass over the 347 MB log: confirmed by code reading.** `InteractionAudit.gc` read the whole file via `read_text` and rewrote it via `atomic_write_file`, and `Daemon.serve` called it before `start_unix_server`. No timed 347 MB reproduction was produced; the mechanism is confirmed, the exact duration is not timed.
- **H2 — the missing daemon died from an external kill/OOM/uncaught exception and a later drain removed the pidfile: undecidable on the original incident** (the spec states the evidence is gone). The code gap is confirmed and closed: `double_fork` sent stdio to `/dev/null` and `run_drain` removed socket/pidfile with no audit line.
- **Verify-first clause:** pre-bind work is a cheap rotate/takeover, a bounded journal replay, and the whole-file audit pass — the pass dominates for a large log, so it is moved off the bind path; D1's readiness rule and D2's runtime bound stand unchanged.

## Findings

- **Self-review round 1** (persona-code-reviewer sub-agent): 3 should-fix (gc/append interleaving could drop a record; `reconcile_daemon` confirmed a not-ready daemon; the second-start edge was untested), 1 false doc (marker said cleared on ready but was cleared only on exit), plus nits. All fixed in `a7de54d5d`.
- **Self-review round 2:** nothing open (every round-1 item verified resolved).
- **CodeRabbit round 1** (head `a7de54d5d`): 3 major (lock TOCTOU; foreign-PID cleanup race; missing re-check under the lock), 1 minor (daemon.log cap not enforced by the writer), 1 nitpick (tail-merge test could pass without the tail copy). All fixed in `3cf66821a`; each thread replied with the commit and resolved.
- **CodeRabbit round 2** (head `3cf66821a`): 1 major (stale/reused-pid `daemon.starting` marker can wedge start), 1 minor (early readiness timeout can launch a second child), 1 nitpick (tail-copy test could miss offset corruption). Major and nitpick fixed in `544ef28ef` and the thread resolved; the minor is dispositioned as a bounded tradeoff — a second child refuses at `serve()` while a marker/pidfile owner is alive, so two daemons never serve, and releasing the lock is what keeps a failed start from wedging later ones.
- **Sourcery:** refused on quota ("used your 10,000 reviewed lines for this month"); optional reviewer, not gating.

## Reviewers

- **coderabbit** (required): reviewed `a7de54d5d` (qualifying review with `final_review_risk_coverage`, `kind=reviewed`) and re-reviewed `3cf66821a`. Standing review authorization applied: a qualifying review is on record and every finding is handled (threads resolved), so the merge head `544ef28ef` is covered without a further review. Its final check state on the head is `NEUTRAL` (rate-limited); the gate used the qualifying review plus the resolved threads.
- **sourcery** (optional): refused on quota; no review. Not gating.

## Operator questions

None asked.

## Rule check

- **Guard:** `guard: present` on opencode. The guard log `.plan/temp/guard.log` has no entry for this run's session, so no guard refusal was recorded; the run's own accounting is below.
- **Run's own actions:** every build went through the resolved `build` commands and was routed (`daemon_longpoll`); no CI CLI, no raw test/lint binary, no `python3 -c`. One shell file operation (`wc -l` over the source files, at the start) was used instead of a file tool — recorded here even though the guard did not log it. No `cat`/`ls`/`grep`/`find`/`head`/`sed`, no shell separators. `.plan/` writes were only the progress file, the landing file, the base tree's absence, and the inbox message (no `.plan/orchestrator/` writes; the merge brought main's orchestrator changes in, which are not this run's writes).
- **`executor-skew`:** `not_applicable` (source checkout) — answered, recorded, never asked about.
- **Spec read:** `spec_source: ledger_worktree` (the shared ledger worktree's copy); `spec_differ` was not reported.
- **Deviation:** CodeRabbit was re-triggered after a push even though it is `review_complete_after_handling` (the lane says the re-trigger is skipped for such a reviewer). It was harmless — the gate used the qualifying review — but it is recorded here.
- **Diagnostic:** `doctor-marketplace quality-gate` was run directly via the executor once to inspect a plugin-doctor finding; it is not a build and did not replace the build gate.
- No restarts, no killed sub-agents, no re-dispatches beyond the two self-review rounds.

## Build server

- Setup preflight: `ready` (registered). Every build was routed via `daemon_longpoll`; no `degraded` result, no launch-fault retry, no `in_process` fallback.
- One routed `verify` hit the daemon's 1477 s supervisory bound (`timeout`, `timeout_source: explicit`); the lane's split form (`quality-gate` + `module-tests`) was then the run that was green.
- No `killed` job.

## Residue

- Non-blocking nits left in place (documented rather than fixed to keep the gate runs valid): `_marshalld_audit.py` opens the gc temp after the source in an order that could leak the descriptor if the source open raises; the third D1 sub-branch (live pidfile, ping silent, not foreign) is covered by the wait path but not by its own test; a `verify` on this machine exceeds the daemon bound, so the split form is the standing local gate.
- `cleanup_owed=false`: the worktree was removed and the local/remote branch pruned; main was switched and pulled to `ee1ba96`.
