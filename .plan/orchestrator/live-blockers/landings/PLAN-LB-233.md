# Landing Analysis: PLAN-LB-233 — the build server is upgraded without ending a build, one build can be cancelled, and none starts while memory is short

epic: live-blockers
workstream: WS-02
pr: #2221 (https://github.com/cuioss/plan-marshall/pull/2221)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-233.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2221 is merged through the merge queue: merge commit `f0a64b2bc515ae5c854b978f876f54dad783906c`, parent `04bafcd45` (#2220), head `061afbb71`. The merge holds 76 files, +9884/-462, against 52 declared; 30 are in both lists. Of the 46 undeclared files, 28 are tests or test helpers, 5 are production modules (`_marshalld_orphans.py`, `_marshalld_submits.py`, `_build_memory.py`, `_build_server_handover.py`, `_build_shared.py`), one is the plugin's `extension.py`, and 12 are documents; each belongs to a deliverable. PR checks: `verify / conclusion`, `verify / verify`, `verify / gate`, dependency review and generate check SUCCESS.

`inbox landing-check` reports `complete: false` on `total_tokens` and `effort`, both `unknown`: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own.

**Halt-answer provenance:** none to read; a runbook lane has no halt store. Three operator questions, in the inbox message § 6: "Open the PR now" after the third self-review round, free text "analyze and fix first" after the failed queue run, and "Put it in the queue".

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Accept an upgrade while the server builds | shipped as specified | `manage_build_server.py` § `_await_handover`, `_start_after_handover`; `test_upgrade_of_a_busy_server.py` (leaf) |
| 2. Carry the queue over | shipped; an unreadable handover ends its jobs without a reason (L3-2) | `marshalld.py` § `_hand_over`, `_take_handover` (re-read); `test_handover_of_the_queue.py` |
| 3. Sessions wait through the change | shipped, with a submit identity the spec did not name; two reasons do not reach the session (L3-3, L3-4) | `build_server.py` § `run_wait` (re-read); `test_every_session_gets_one_build.py` (leaf) |
| 4. No build left behind by a killed server | shipped as specified | `_marshalld_orphans.py` § `_group_of` (leaf); `test_killed_server_leaves_no_build.py` (leaf) |
| 5. Show and use a pending upgrade | shipped; the digest leaves out the queue code (L3-1) | `marshalld.py:171-203` (re-read) |
| 6. Cancel a single build | shipped as specified | `test_cancel_a_single_build.py` (leaf) |
| 7. Start no build while memory is short | shipped with other figures: a third of the memory and 120 seconds, not a tenth and one minute. The spec called its figures a hypothesis, and the run refuted it by measurement | `_build_memory.py` (leaf); `test_memory_admission.py` (leaf) |

## Three-Layer Analysis

Read on three layers by one read-only leaf (level 5) for this landing alone. No build and no test was run. The orchestrator re-read every point marked so at `f0a64b2bc`; the others are leads.

- **Verdict:** no blocker, no major; layer 3 has four minors and two infos, layer 1 one minor (the test that cannot see L3-2). No path was found on which a build is ended, lost or run twice beyond the limits the pull request names, none on which a session waits without end, and none on which a foreign process is killed.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L3-1 | 3 | minor | The digest that tells changed code covers the server's directory and the shared build modules, but the server also runs `build_queue.py` of the lock skill. After a merge that changes only that file or its helpers, `status` says the server is current and the old queue code runs on. This repository is where it matters, because the path stays the same | `marshalld.py:171-181`, `_build_queue_slot.py:158-192` (re-read) |
| L3-2 | 3 | minor | A handover file that is there and cannot be read counts as none: the queued jobs end as `killed` without a reason and without a log line, and a session that asks later is told not to retry although nobody built its job. It needs a damaged file or a read error | `_build_server_handover.py:133-164`, `marshalld.py:2120-2122` (re-read) |
| L1-1 | 1 | minor | The test for that edge expects the reason `None` and then skips the check | `test_handover_of_the_queue.py:253-281` (re-read) |
| L3-3 | 3 | minor | The cause why a new server refused a job is stored in `refusal`, which the skill promises, and no client reads it; the session sees `externally killed` | `marshalld.py:2151`, `build_server.py:166-195`, `:547-549` (re-read) |
| L3-4 | 3 | minor | When the server does not answer, `unanswered` and its message do not reach the result of the build wrapper, which shows an ordinary queued job. The next direct `wait` names the state | `_build_execute_factory.py:1168-1204`, `_build_server_protocol.py:781` (re-read) |
| L3-5 | 3 | info | A result that is kept in memory after a write fault is lost at the handover, as the documents say for any restart | `marshalld.py` § `_hand_over` (re-read) |
| L3-6 | 3 | info | A process that waits for memory in process and is suspended holds back later builds for up to two hours. Older for slots, new for memory | `build_queue.py` (leaf) |
| L2-1 | 2 | minor, found by the orchestrator | The lane reports a reboot that ended the `verify` of `1855fa36e`. There was none: the machine is up since 2026-12-19, the server since 2026-12-27, and the server's record of job `ee082a027a774582b5e797c38c9a2910` says `success` after 562 seconds. The run wrote its expectation down as a fact. No effect: the same head was verified again, green | `uptime`, `ps`, the server's journal |

**Not shown:** that the new tests failed before the change (one squashed commit; the job logs went with the worktree); whether a third of the memory and 120 seconds are enough on a loaded machine; an upgrade with real sessions on this machine. `test_directory_lock_memory.py` was not read.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| CLAUDE.md Commit trailer | deviates, disclosed | the system rules of the run's session forbid attribution lines from `caac44e1f` on |
| CLAUDE.md Hard Rules | deviates, disclosed | one `git grep`, command shapes of sub-agents |
| Runbook lane, re-read after compaction | deviates, disclosed | late 19 times |
| ADR-019 | deviates in L3-2 | "could not read" is taken for "there is none" |
| Spec constraints | conform | no request over the socket names a path or a command; `cancel` is the only new verb of the client (leaf) |

## Metrics and Anomalies

- Tokens unknown. Three self-review rounds; five CodeRabbit reviews with 27 threads and 16 body findings; 239 builds, all through the server but one whose route was not seen.
- `verify` was red twice after a push: a type error in a test, and a test that depended on 10 ms of real time. The first queue run failed on two tests that asked the real process table about a made-up process id.
- The run found the one real defect after the reviews itself, while it collected evidence for its report: the process of a replaced upgrade could start its older version (`7ea54ea2e`).

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed five heads, the last one `916e0e479`; five commits came after it, and the last two were read by nobody but their author until this analysis. By the ruling of 2026-10-25 that is a note, not a gap. Sourcery refused because of the size.
- Read back from the provider on 2026-12-29 after the merge: 0 unresolved threads and 16 body findings, as the landing says. The 16 dispositions are in the progress file; `review-gate` without that file reads 0 handled, which is no difference. **No thread ended in an objection of CodeRabbit:** each of the four threads with one has a later reply that accepts the fix or closes the thread.
- `review-gate` answered `all_handled` at `af7758994` over two open objections. The run did not use that answer. Carried by PLAN-LB-234 deliverable 1.
- Sonar: `n/a`, not enabled here.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2221; `landing`; `plan_marshall_plan_id`
- [x] epic.md: Decisions entry; the annotation of PLAN-LB-234 rewritten
- [x] L3-1 to L3-4, L1-1 and the three timing-dependent tests of #2208 appended to PLAN-LB-234 as deliverables 5 to 7
- [x] inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- Routing: profile `default`; the findings go into the staged PLAN-LB-234 on the operator's word of 2026-12-29 ("add eventual findings of the current running plans there as well").
- L3-5, L3-6 and L2-1 stay here, and so do the known limits in the body of the pull request.
- Owed by the operator: `/apply-changes` for #2221, and one `upgrade` of the build server while it holds no build. The running server is from 2026-12-27 12:33, before #2215, and does not know the new request; from the next one on an upgrade needs no quiet moment.
