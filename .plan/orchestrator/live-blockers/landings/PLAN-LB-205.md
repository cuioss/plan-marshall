# Landing Analysis: PLAN-LB-205 — marshalld start reports ready only when the socket answers; the audit and death records are bounded and complete

epic: live-blockers
workstream: WS-02
pr: #2124 (merge commit ee1ba961376b17fd499df07b9bd989b44d2b2407, merge queue, base main)

> Landing record for one shipped plan. Runbook lane, sender `rb-lb-205-marshalld-start-readiness-and-audit-lifecycle`, inbox
> message `-001`. The landing narrative was treated as a lead and corroborated against git, the CI abstraction, the lane's
> progress file and the merged code.

## Deliverable Fidelity vs Spec

PR state read through the CI abstraction: `pr_state: merged`, merge commit `ee1ba9613`, no queue entry, newest merge-group run
`48064538869` completed with `success`. `git merge-base --is-ancestor` confirms the merge commit is on `origin/main`; its parent
is `5537cbb32`, the ledger land (#2125) merged earlier in the same session, so the plan merged on top of it. `git show --stat`
reads 10 files, +1456/-106, which matches the landing's description. Review numbers re-read from the provider with
`runbook_lane review-gate --pr-number 2124 --required-reviewer coderabbit`: 0 unresolved threads, 0 review-body findings,
`merge_allowed: true`, `all_handled` — equal to the landing's claims, so there is no difference to classify. The handled count
is 0 of 0, so there is nothing to re-verify. The lane's progress file (`.plan/temp/rb-lb-205-.../progress.md`, read directly)
records the same four deliverable commits, two self-review rounds, two CodeRabbit rounds and the merge commit.

One small mismatch is recorded as a lead, not a contradiction: the progress file names `8f4b62f77` as the merge head, the
landing names `544ef28ef`. Both exist; `544ef28ef` ("reject a stale or reused-pid readiness marker") is not an ancestor of
`8f4b62f77`, which is a branch-only `merge: origin/main into fix/lb-205-...` commit that the squash replaced. Which head the
queue merged cannot be read after the squash, and CodeRabbit's last check state on the head was `NEUTRAL` (rate-limited), so the
head after the last reviewed commit `3cf66821a` carries a qualifying review only through the standing authorization.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 readiness from the socket for `start`, `install` and the start half of `upgrade`, no second spawn during the starting window | shipped-as-specified | `_READINESS_WAIT_SECONDS` `manage_build_server.py:148`, `_wait_for_ready` `:702`, the start path `:925-1014` (live pidfile, live marker, kernel `flock`, re-read under the lock), `readiness` payload fields; the daemon's `daemon.starting` marker `marshalld.py:226-243`, `:1045-1052` (re-read) |
| D2 bound the audit log at append time, retention off the bind path, no lost records | shipped-as-specified, one property untested (L2-1) | append-time rotation `_marshalld_audit.py:250-286` (re-read), streaming `gc` under a shared lock with the locked tail copy `:455-523` (re-read), retention scheduled after the bind `marshalld.py:1108-1118` (re-read) |
| D3 death records, a `daemon.log` author, control-verb `stale_state_cleaned` | shipped-as-specified, two edges untested and one record can be false (L2-3, L3-3) | writer `marshalld.py:251-287`, handlers `:1068-1079`, `stale_state_cleaned` `manage_build_server.py:531-557`, `_down_reason` `:511-528` (re-read) |
| D4 SKILL.md corrections and the named tests | shipped-as-specified in letter | the "config — not exposed" section is gone and the config verbs stay documented, no `restart` verb (leaf); the named large-log test exists but cannot reach the property it motivates (L2-1) |
| Adjacent (HYPOTHESIS in the spec) | confirmed | `reconcile_daemon.py:388-392` now needs a positive `running` verdict; `readiness: starting` maps to `daemon_not_ready`, which keeps the owed marker (leaf; fails closed, correct) |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, resolved on the
`orchestrator.analyze` surface), and the orchestrator re-read the `checked` points listed below at their `file:line`
before writing them here. The reading is **by reading, no build, no test run, no write**.

- **Dispatch:** one read-only leaf per landing — reason: the change adds a readiness protocol (a `flock`, a start marker, a
  bounded wait), a worker-thread retention pass beside a locked appender, and signal handlers to a long-lived daemon, across ten
  files; whether any state can still lose a record, spawn a second daemon or report ready on a socket that does not answer is
  the depth the dispatch rule exists for, and one landing's read must not share context with another's.
- **Re-read by the orchestrator:** `manage_build_server.py:148-161`, `:505-560`, `:925-1014`, `:1036-1092`;
  `marshalld.py:225-304`, `:355-370`, `:1040-1160`; `_marshalld_audit.py:250-290`, `:455-524`;
  `test_manage_build_server.py:240-281`; `test_marshalld_audit.py:288-325`; `SKILL.md:150-159`; a content search of the whole
  build-server test directory for the retention scheduler (no match); the five callers of `_cleanup_stale_state`. The working
  tree is at the merge commit (`rev-parse HEAD`). Points not re-read are marked below.
- **Verdict:** layer 1 findings (1 minor, 2 info); layer 2 findings (1 major, 3 minor, 1 info); layer 3 findings (8 minor) — no
  layer-3 major.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 (minor) | Two deliverables conflict and the spec has no edge for it. D1 says a `start` during the starting window must not spawn; D4 makes `upgrade` the restart path. An `upgrade` that lands while a daemon, possibly pinned to the old version, is still starting finds no pidfile in its drain and its start half adopts the starting daemon, so the upgrade reports success on a daemon it did not replace | checked | refutes | `manage_build_server.py:943-953` (adoption) and `:1076-1079` (drain keyed on the pidfile alone), re-read; the upgrade's call into the start path not re-read |
| L1-2 (info) | The spec's OBSERVED citations match the pre-change code at `5537cbb32` (`_start_daemon` returning `running: True` after the spawn, `serve` running rotate, takeover, replay and `gc` before the bind, `gc` reading the whole file, `run_drain` of a down daemon an unaudited no-op) | checked | confirms | leaf; the parent blobs not re-read |
| L1-3 (info) | The verify-first clause asked for the delay to be settled "by timing"; the lane settled it by reading (progress file lines 19-21: "confirmed by code reading not by a timed run", disclosed). The other pre-bind steps (rotate, takeover, journal replay, the replayed-job fate audit) still run before the bind, so which one produced the observed minute is not established; D1's bounded wait covers the whole of it either way | checked | confirms | `marshalld.py:1080-1108` re-read; progress file read |

The spec leaves the live corpus with this reconciliation (it archives in the same drain), so no `corpus set-verdict` call was
made; the claims the leaf settled have no consumer once the spec is archived.

**Layer 1 verdict:** findings — 1 minor (L1-1), 2 info

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `manage_build_server.py:148`, `:702`, `:925-1014`; `marshalld.py:226-243`, `:1045-1052` | readiness verdict, second-start and marker tests in `test_manage_build_server.py` and `test_marshalld_lifecycle.py` (leaf; the large-log test re-read) | the third sub-branch (live marshalld pid, silent socket, not foreign) has no test of its own (L2-4) | checked |
| D2 | `_marshalld_audit.py:250-286`, `:455-523`; `marshalld.py:1108-1118`, `:1125-1146` | rotation, tail-copy and `logs` tests in `test_marshalld_audit.py`; none for bind-before-retention (L2-1) | none | checked |
| D3 | `marshalld.py:251-287`, `:1068-1079`; `manage_build_server.py:511-557` | `test_marshalld_lifecycle.py` (151 lines, new): SIGTERM through a real foreground daemon, uncaught exception, start refusal, line shape; two control-side edges untested (L2-3) | `test_marshalld_daemonize.py` was declared and is untouched; the death-record tests went into the new file | checked |
| D4 | `SKILL.md` hunks | the named large-log test (L2-1), the rotation test, the death-record tests | `test_reconcile_daemon.py`, `reconcile_daemon.py` and `timestamp_render_classification.json` are explained (the HYPOTHESIS consumer, the new `now_utc_iso` call at `marshalld.py:262`) | checked |

- **L2-1 (major, the plan's central property has no test that can fail):** deliverable 2 and hypothesis 1 are about the bind no
  longer waiting on the retention pass. The only test the plan names for it,
  `test_start_with_a_large_audit_log_reports_starting_until_the_socket_answers`
  (`test_manage_build_server.py:244-277`, re-read), seeds a 1 MB log but stubs `_spawn_detached` to a no-op (`:257`) and
  `_ping` (`:261`, `:268`), so no daemon ever reads the log; it proves D1's readiness rule and nothing about D2. A content
  search of the whole `test/plan-marshall/build-server` directory finds no reference to `_schedule_retention`,
  `_run_retention`, `_retention_task` or `to_thread`. Moving `self._interaction_audit.gc()` back before
  `asyncio.start_unix_server` (`marshalld.py:1108`) would leave every test green, which is exactly the regression the
  incident was. The spec's literal wording for the test ("start returns `running: true` only once the socket answers a ping")
  is met; the property behind it is not covered.
- **L2-2 (minor):** `test_gc_copies_records_appended_while_it_streams` (`test_marshalld_audit.py:293-322`, re-read) is
  documented as the "append crosses the bound while retention is running" edge, but it constructs `InteractionAudit` with the
  default 8 MiB bound (`:302`), so no append crosses a bound. The guard that suppresses rotation while the pass runs
  (`if not self._gc_active`, `_marshalld_audit.py:281`, re-read) is therefore reached by no test that fails when it is removed.
- **L2-3 (minor):** two D3 control-side edges have no test: `drain` of an already-down daemon with stale state writing
  `stale_state_cleaned` (`manage_build_server.py:1076-1079`), and `start` over a pidfile whose pid is alive but foreign, which
  cleans, records and spawns (`:994-1008`). The drain tests in the file are `test_drain_sigterm_only_and_audits` and
  `test_drain_reports_non_exit_without_sigkill` (names read), both with a live pid; the stale-pid test covers `status` only.
- **L2-4 (minor):** the lane's own residue, confirmed: the branch for a live `marshalld` pidfile pid whose socket is silent
  (wait, then `already_running: true`, `manage_build_server.py:929-940`, re-read) is covered by the wait path but not by its own
  test.
- **L2-5 (info):** every Standing Constraint is met by the diff as read by the leaf: the `ping` payload keys and the protocol,
  registry and journal formats are untouched, `0600` holds on every generation written, no record is dropped except through
  rotation or retention, the wait is bounded and reported, and existing tests are not deleted (the test diffs only add stubs;
  the one removed line is a comment). Not re-read except the `0600` sites at `_marshalld_audit.py:261`, `:475`, `:496`.
- Not shown by reading: the lane's test counts (35325 passed), that `quality-gate` and CI `verify` pass, and the timed
  behaviour of a 347 MB log.

**Layer 2 verdict:** findings — 1 major (L2-1), 3 minor (L2-2..4), 1 info; not shown by reading — 2

### Layer 3 — Correct

No blocker and no major. Every defect below is a minor; the first six are narrow windows or doc and bookkeeping drift, and
none fails open on an input the daemon sees in ordinary use.

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `marshalld.py:1045-1048`, `:226-238`, `:363-368`, `:1108-1110` | the first child needs longer than the 30 s readiness bound to reach `write_starting_marker` (`:1048`), so the lock is released and a second `start` spawns a second child that finds no marker | the marker check (`:1045`) and the write (`:1048`, temporary file plus `os.replace`, no exclusive create) are not atomic, and `stale_socket_takeover` reads the pidfile only when the socket exists (`:363-364`), so between the first child's bind (`:1108`) and its pidfile (`:1110`) a second child can unlink the live socket; the lane's tradeoff claim "a second child always refuses at `serve()`" holds only once the first child has written its marker. Narrow: the work before `:1048` is an import and a directory check. Re-read; not run | minor |
| L3-2 | `manage_build_server.py:1045-1048`, `:1076-1079`, `:943-953`, `:511-528` | `stop` or `drain` while a daemon is in its pre-bind work, or in the instant between bind (`marshalld.py:1108`) and pidfile (`:1110`) | both verbs read the pidfile alone (`_running_pid`), so they report `was_running: false` and the daemon comes up afterwards; in the bind-to-pidfile instant `_cleanup_stale_state` unlinks the live socket and writes a false `stale_state_cleaned`; `status` reports `no_pidfile` for a starting daemon. Re-read the verbs and the daemon order | minor |
| L3-3 | `manage_build_server.py:531-557`, `:1050-1057` | `stop` whose SIGTERM did not end the daemon within the grace window and which then sends SIGKILL | the daemon's handler already wrote a `signal` line, so the newest `daemon.log` event is `signal`, not `exit` (`_has_daemon_exit_record`, `:505-508`); `_cleanup_stale_state()` then appends `stale_state_cleaned` with `death_recorded: false` and "the daemon was down with no exit record", although the daemon was up and `stop` killed it. `record_death=False` is documented for a cleanup that is not a death, but all five callers use the default (`:1008`, `:1047`, `:1056`, `:1078`, `:1084`), so the parameter is unused. Re-read | minor |
| L3-4 | `marshalld.py:1061-1063`, `:1080-1118` | a SIGTERM arrives during the pre-bind work | the handler is only queued: the replay is synchronous and the first `await` is `asyncio.start_unix_server` (`:1108`), so the daemon binds, writes its pidfile, clears the marker, starts the retention worker (`:1118`) and only then exits. Start-up is not aborted, and a retention thread starts during shutdown. Re-read | minor |
| L3-5 | `_marshalld_audit.py:461-505`, `:256-261`; `SKILL.md:154-155` | a low-traffic host, or the first append after the first `gc` over a legacy 347 MB current file | retention prunes only the current generation, so `interaction-audit.log.1` keeps records past the seven days the document states until the next size rotation (the document says rotation can retire records "sooner", never later), and the rename at `:260` moves an arbitrarily large legacy file into `.1`, so `.1` has no size bound on that path. The second half rests on the leaf's reading of the first-append path, not re-read | minor |
| L3-6 | `_marshalld_audit.py:475-476` | the log removed between the existence check (`:461`) and the open, or an unreadable log | `os.open` of the `.gc` temporary runs before `open(self._path)`; if the source open raises, `os.fdopen(descriptor)` is never reached and the descriptor leaks in a long-lived daemon; the `finally` unlinks the path but never closes the descriptor. The lane's own residue, re-read | minor |
| L3-7 | `marshalld.py:1134-1153`, `:1141-1146` | any programming error inside the retention pass | `except Exception: pass` swallows it without a trace although `daemon.log` now exists to record it; `_run_retention_blocking` and its `RuntimeError` branch are unreachable (the only caller runs inside the loop, `:1136-1137` carries `pragma: no cover`); the `_retention_task` comment promises no duplicate on a second `serve()` call but nothing checks it. Re-read | minor |
| L3-8 | `manage_build_server.py:154-157` | a reader of the `_READINESS_WAIT_SECONDS` docstring | it says the daemon "binds its socket before its start-up work" and that the retention pass can still delay the bind; both are false after this change (the bind follows the replay at `:1083-1108` and the retention runs after the bind at `:1118`). Re-read | minor |

Info, leaf-checked unless stated: the lock scope in the audit is sound — the flag flip and the tail merge both run under the
lock, rotation is suppressed while `gc` streams, a partial last line is kept raw and completed by the tail copy, the temporary
is created `0600` and chmodded before the replace, and at exactly the bound no rotation happens (`<=` at `:256`, re-read), so
the current generation stays at or below the bound plus one record, which matches the document's "past 8 MiB"; the
`reconcile_daemon.py` running gate does not fail a legitimate reconcile; the write of `daemon.log` and the lifecycle audit
swallow `OSError` by design (`marshalld.py:267-268`, re-read), while the control script's own writer raises, a split the leaf
named as two writers with different failure semantics.

**Layer 3 not shown by reading:** the daemon's shutdown path. `SIGTERM` now sets `stop_event` instead of killing the process,
so shutdown runs `Server.__aexit__` (which can wait on open client connections), cancels the job tasks, and joins the
`to_thread` retention worker, which has no cancellation hook; if a `drain` or `stop` arrives during a long retention pass or a
long-poll wait, exit may exceed the 30 s drain or 10 s stop grace, so `upgrade` would report `drain_did_not_exit` and `stop`
would escalate to `SIGKILL`. The fate of an in-flight job under cancellation, against the earlier replay-as-`killed`, was not
read (the supervisor's `run_job` cancellation handling is outside the diff and the leaf's search tool was denied). Also not
shown: whether the tests and quality-gate pass.

**Layer 3 verdict:** findings — 8 (0 major, 8 minor); not shown by reading — 2

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| spec Standing Constraints | `ping` keys, socket protocol, registry and journal formats unchanged | conforms | `marshalld.py:529-542` is not in the diff; no protocol, registry or journal module is in the 10-file stat |
| spec Standing Constraints | audit secrets discipline; `0600` on every generation | conforms | `_marshalld_audit.py:261`, `:475`, `:496` re-read; `marshalld.py:237`, `:265-266` re-read |
| spec Standing Constraints | no record dropped except through rotation or retention | conforms | locked tail copy `_marshalld_audit.py:493-497`, `:508-523` re-read |
| spec Standing Constraints | readiness wait bounded and its bound reported | conforms | `manage_build_server.py:148`, `:702-725`; worst-case `upgrade` is about 30 s drain, 10 s reap and 30 s wait (leaf) |
| spec Standing Constraints | existing tests keep their meaning, none deleted | conforms | the test diffs add stubs only (leaf; not re-read) |
| plugin-script-architecture | stdlib only; output contract stable | conforms | new imports are `fcntl`, `signal`, `shutil`, `threading`; the old payload keys stay and readiness fields are added (leaf) |
| python-core | no broad `except Exception` that swallows | deviates | `marshalld.py:1145`, `:1152` (L3-7, re-read) |
| ref-code-quality | no dead code | deviates | `_run_retention_blocking` (`marshalld.py:1148-1153`); `record_death` never passed `False` (`manage_build_server.py:531`, L3-3) |
| ref-code-quality | resource released on every error path | deviates | `_marshalld_audit.py:475-476` (L3-6, re-read) |
| ref-code-quality | one rule in one place | deviates | two lifecycle-audit writers with different failure semantics: `manage_build_server.py:232-256` raises, `marshalld.py:251-273` swallows (leaf; the second re-read) |
| ref-code-quality | no drift between code and the governing doc | deviates | `manage_build_server.py:154-157` (L3-8), `SKILL.md:154-155` (L3-5) |
| ref-code-quality | a test can fail for the property it names | deviates | `test_manage_build_server.py:244-277` (L2-1), `test_marshalld_audit.py:293-322` (L2-2) |
| CLAUDE.md | tests, quality-gate and verify pass | not_shown_by_reading | no run |
| CLAUDE.md | no `git grep` via Bash (the leaf's own conduct) | deviates | the leaf reported one read-only `git grep` against the merge commit; nothing was written |

## Minors kept here (no deliverable)

Under the default plan profile no minor or info finding becomes a deliverable on its own; they stay in this record.

| Finding | Severity | File:line |
|---------|----------|-----------|
| L1-1 | minor | `manage_build_server.py:943-953`, `:1076` |
| L2-2, L2-3, L2-4 | minor | `test_marshalld_audit.py:293-322`; `manage_build_server.py:1076-1079`, `:994-1008`, `:929-940` |
| L3-1 to L3-8 | minor | `marshalld.py:1045`, `:1061`, `:1134`; `manage_build_server.py:531`, `:1045`, `:154`; `_marshalld_audit.py:256`, `:475` |

## Metrics and Anomalies

- Tokens: `unknown` — the harness measured none (a plan-less run records no metrics); recorded as an unobserved fact. The
  drain-completeness check reads `unknown` as a missing key, so the landing is `complete: false` on `total_tokens` alone,
  which is no defect (ruling 2026-10-23 item 4); no Open Defect is recorded for it.
- Duration: not supplied.
- Model: `deepseek-v4.1-flash/high` on harness `opencode`, effort `high`, executor `0.1.2247`, plugin `0.1`.
- Anomalies: the setup preflight read the build server `ready` and every build was routed (`daemon_longpoll`, no `degraded`
  result, no `in_process` fallback), unlike the two preceding landings (PLAN-LB-200 and PLAN-LB-201), whose preflight read the
  daemon `down`; one routed `verify` hit the daemon's 1477 s supervisory bound (`timeout_source: explicit`) and the split form
  (`quality-gate` plus `module-tests`) was the green run, so the lane's standing local gate is the split form. This change is
  not yet running in any daemon: the daemon that served this lane is the pre-merge one. Self-review: two rounds, round 1 three
  should-fix and one false doc, all fixed in `a7de54d5d`, round 2 clear. CodeRabbit: round 1 on `a7de54d5d` (3 major, 1 minor,
  1 nitpick, fixed in `3cf66821a`), round 2 on `3cf66821a` (1 major fixed in `544ef28ef`, 1 minor dispositioned as a bounded
  tradeoff, 1 nitpick fixed); the tradeoff reasoning is narrower than stated (L3-1). The lane reports one `wc -l` shell file
  operation, a CodeRabbit re-trigger it should have skipped, and a direct `doctor-marketplace quality-gate` diagnostic run that
  it says did not replace the build gate; these are self-reported and the harness transcript was not read, so they are not
  re-verified.

## Routing and Merge Behavior

- Review: coderabbit (required) reviewed `a7de54d5d` and `3cf66821a`, every thread replied to and resolved; its final check
  state on the head was `NEUTRAL` (rate-limited), and the gate used the qualifying review plus the resolved threads under the
  standing review authorization. sourcery (optional) refused on its monthly quota. Review numbers re-read from the provider:
  0 / 0 / `merge_allowed: true`.
- CI/merge: merged through the merge queue as `ee1ba9613` (merge-group run `48064538869`, read as `success`).
- Cleanup: worktree removed, local and remote branch pruned, main switched and pulled to `ee1ba96`; `cleanup_owed=false`, so no
  Watch is owed for cleanup.
- Sonar: `n/a` — Sonar is not enabled for this project.
- Collisions: none observed. The files outside the declared surface (`test_marshalld_lifecycle.py`, `test_reconcile_daemon.py`,
  `timestamp_render_classification.json`, and `reconcile_daemon.py`, which the spec declared only as a HYPOTHESIS) are in no
  other live or staged spec's declared surface (PLAN-LB-206 declares `phase-5-execute`, `execute-task` and
  `test_reversal_check.py`). The declared `test_marshalld_daemonize.py` was not touched. Authoring lessons: a consumer of a
  changed output (`reconcile_daemon.py` reading the `start` and `upgrade` payload) is part of the surface and should be
  declared OBSERVED, not left as a hypothesis; and a Done-when that names a test should name what the test must fail on, because
  the named large-log test met its wording while the property it exists for (the bind not waiting on retention) went untested.
- Evidence for the running plans: the readiness fix is in `main`, and the daemon that served this lane was started before it
  merged (an inference from the order of events, not a read of the running process). `/apply-changes` is owed for the bundle
  change; whether it also replaces the running daemon was not read here, so the restart of the daemon is named as owed
  without a stated mechanism.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-205 --status shipped`
- [x] row `pr` stamped — `#2124`
- [x] row `landing` stamped — `landings/PLAN-LB-205.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-205-marshalld-start-readiness-and-audit-lifecycle`
- [x] epic.md narrative reconciled (landing decision entry; one Open Defect for the layer-2 major with the layer-3 minors in the landing record)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated

## Follow-Ups

Routing applied: the epic's plan profile is `default` (`standards/plan-profiles/default.md`). A layer-3 defect is reported to
the operator at once and is never staged without the operator's word; this landing carries no layer-3 major.

- **L2-1 (major, the central D2 property has no test that can fail) — reported, not staged.** The fix is small: a test that
  starts a real or stubbed `Daemon.serve` over a seeded large audit log and asserts the socket answers a ping before the
  retention pass finishes (or that `_schedule_retention` runs after the bind), and one for the `_gc_active` rotation
  suppression; it could carry L2-3 and L2-4 (the three missing control-side and branch tests), L3-3 (pass `record_death=False`
  from `stop` after a forced kill, or treat a trailing `signal` as a recorded exit), L3-6 (open the source before the
  temporary), L3-7 (log the swallowed retention error to `daemon.log`, drop the unreachable blocking path), L3-8 and L3-5 (the
  document and docstring corrections, prune or bound `.1`) if the operator wants it.
- L3-1, L3-2 and L3-4 are narrow start-up and shutdown windows; they ride a plan that touches the start path (L1-1, an
  `upgrade` during the starting window, belongs with them).
- The shutdown path (`SIGTERM` now joins the retention worker and cancels job tasks) is not shown by reading; it is the one
  point worth a run. If an `upgrade` reports `drain_did_not_exit` on a daemon busy with retention, that is the evidence.
