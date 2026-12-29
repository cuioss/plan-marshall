# Landing Analysis: PLAN-LB-234 — the review readers understand what the reviewer says, and an `off` that leaves a criterion unmet is named

epic: live-blockers
workstream: WS-05
pr: #2223 (https://github.com/cuioss/plan-marshall/pull/2223)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-234.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2223 is merged through the merge queue: merge commit `feab8fbd35cbab1a3b46f6bdfda9dd9f66eb0b5e`, parent `1f8f1a1a0` (#2222), merged head `d7ff575e0`. The merge holds 35 files, +2240/-198, against 31 declared. Undeclared files are two new or touched modules of the build server (`_marshalld_code.py`, `_marshalld_journal.py`), two shared build modules (`_build_queue_slot.py`, `_build_server_protocol.py`), three documents and six test modules; each belongs to deliverable 1 or 4 to 6. Nine declared files were not touched, eight of them tests.

`inbox landing-check` reports `complete: false` on `total_tokens` and `effort` alone: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own.

**Halt-answer provenance:** none to read; a runbook lane has no halt store. The run asked the operator nothing.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. No objection of the reviewer passes the gate of the lane | shipped; one listed edge is not met when the opening comment is edited once more (L3-1), and an objection that wraps inside an alert is missed (L3-3) | `runbook_lane.py` § `_states_an_objection`, `_opening_answers_an_objection` (re-read and run); `test_runbook_lane_review_gate_objections.py` (leaf) |
| 2. An acknowledgement that names several commits, in both readers | shipped as specified | `runbook_lane.py:3220-3224` (re-read); `github_pr.py` § `_states_only_a_fix` (leaf) |
| 3. An acknowledgement beside an HTML comment | shipped, with one new false refusal (L3-2) | `runbook_lane.py` § `_without_html_comments`, `_acknowledgement_end` (re-read and run) |
| 4. The criterion that an `off` leaves unmet is named | shipped as specified | `manage-execution-manifest.py` § `_unmet_criterion_warnings` (leaf); `test_manage_execution_manifest_unmet_criterion.py` (leaf) |
| 5. A server that runs old queue code is called stale | shipped as specified, seen live: the running server of 2026-12-29 now reports `stale: true` | `_marshalld_code.py` (re-read) |
| 6. A session is told why its build was not made | shipped, with one more file than the spec names: `handover-waiting.json` lists the waiting jobs, because a job recorded as queued may have run | `marshalld.py` § `_take_handover`, `_end_unbuilt_jobs` (re-read) |
| 7. Three tests no longer depend on the machine | shipped as specified | `test_queue_view_replies.py` (leaf) |

## Three-Layer Analysis

Read on three layers by one read-only leaf (level 5) for this landing alone. No build and no test was run. The orchestrator re-read every point marked so at `feab8fbd3` and ran the three gate cases, each with a control, against the merged reader.

- **Verdict:** no blocker; layer 3 has one major and four minors, layer 1 one minor.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L3-1 | 3 | major, low likelihood | A stated objection still passes the gate when three things come together: the opening comment was acknowledged before the objection, the bot then refuses, and the opening comment is edited once more for any reason. The provider states only the time of the last edit. The spec names the older acknowledgement as an edge that must remain. Not a regression: before the merge every such objection passed. The lane text states the limit and tells the run to read the last reply of the bot | `runbook_lane.py` § `_opening_answers_an_objection`; `runbook-lane/SKILL.md:319-325` (run: passes; both controls refuse) |
| L1-1 | 1 | minor | The cause of L3-1: the spec assumes that the time of the last edit tells an older acknowledgement from a newer one | spec, deliverable 1 and its Verify-first clause (leaf) |
| L3-2 | 3 | minor, regression | A handled thread is refused when the last visible sentence before the acknowledgement holds a negation and has no end mark, for example a code line `if not ready:` above a marker comment, and the defect text holds a concern phrase. It fails closed; one more reply of the bot clears it | § `_acknowledgement_end` (run: refused; the control with a full stop passes) |
| L3-3 | 3 | minor | An objection that wraps over two lines inside an alert box is missed, because the `>` of the second line stays in the text. On one line it is read | § `_own_lines`, `_OBJECTION_RE` (run: passes; the control refuses) |
| L3-4 | 3 | minor | Three faults together can build one job twice: the handover can be neither noted nor removed, the record of the started job is not written, and the server is then killed. `clear_handover` asks its caller to check `handover_remains`; `_end_handover` only logs | `marshalld.py` § `_end_handover`, `_build_server_handover.py` § `clear_handover` (re-read, not run) |
| L3-5 | 3 | minor | `status` of an installation older than this merge calls a new server stale, because the old digest reads `*.py` directly in the third directory. It ends when the installations agree | `marshalld.py:183-197` at `1f8f1a1a0` (re-read) |
| L2-1 | 2 | info | `test_shutdown_of_the_jobs.py:87` waits a fixed 0.1 seconds and then expects two jobs to have ended; it failed once on a loaded machine during the run. Older than this plan and named by the run | re-read |

**Measured afterwards for L3-1:** six threads of #2221 and #2223 hold a refusal; each was lifted by a later reply, and in five the opening comment was edited after the refusal. **Not shown:** whether blanking many HTML comments is slow on a body of the largest size; that the new tests failed before the change (one squashed commit). An ignored `off` of a floor step under the `full` posture has no test. `doc/concepts/build-server.adoc` and `doc/developer/build-architecture.adoc` do not name `not_taken_over` and `refusal`: incomplete, not wrong.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| CLAUDE.md Commit trailer | deviates, disclosed | the system rules of the run's session forbid attribution lines |
| CLAUDE.md Hard Rules | deviates, disclosed | one `ls`, seven `grep`, one `rm` of an own misplaced file |
| Runbook lane, re-read after compaction | deviates, disclosed | late after compactions 7 to 10 |
| Runbook lane, self-review budget | deviates, disclosed | the limit of three rounds was reached and not put to the operator; no open blocking point |
| Spec: in doubt the merge is refused | deviates in L3-1 | stated as a limit |
| Spec: other constraints | conform | two readers stay two, `off` is never overturned, no path ends a build (leaf) |

## Metrics and Anomalies

- Tokens unknown. Three self-review rounds. 73 builds carry the lane's name in the server's journal, the report counts 76; the difference of three is not explained. 41 succeeded, 31 failed, one was cancelled.
- The full `verify` was red three times before the pull request was final, and green at every pushed head from 14:36 on, the merged one included. Every failing run that the pull request names is recorded as a failure in the journal.
- One existing assertion was changed on purpose: `test_explicit_off_opt_out_is_not_overturned_by_a_criterion` now also expects the warning.

## Routing and Merge Behavior

- Review: CodeRabbit (required) left two formal reviews, `6c5d262a0` and `4958c6637`, with 11 threads, one Major. All are resolved. The Major was refused three times and accepted before the merge. The last two heads have no formal review: a note, not a gap (ruling of 2026-10-25). Sourcery refused because of its monthly limit.
- `review-gate` read again after the merge with the merged version: 0 unresolved, 0 body findings, `all_handled`.
- **Deliverable 1 shown live:** during the run the installed gate already said `merge_allowed: true`, while the gate of the branch said `thread_concern_remains`. The run followed the stricter one and waited for the reviewer.
- Sonar: `n/a`, not enabled here.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2223; `landing`; `plan_marshall_plan_id`
- [x] epic.md: Decisions entry; three Open Defects closed and moved to `history.md`; L3-1 recorded as an Open Defect
- [x] inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- Routing: profile `default`. L3-1 fails open on a merge gate, so it qualifies for a fix plan (ruling of 2026-11-07); L3-2 to L3-4 and L2-1 would ride along. Staging is the operator's word.
- L3-5, L1-1 and the points under "Not shown" stay here.
- Owed by the operator: `/apply-changes` for #2223. The plugin 0.1.2361 holds the merged skills already; the executor and four project pins are at 0.1.2360. Then `upgrade` of the build server, which needs no quiet moment any more, and a restart of the sessions.
