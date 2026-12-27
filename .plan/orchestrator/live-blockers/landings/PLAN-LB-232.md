# Landing Analysis: PLAN-LB-232 — the build server lets no build hang and none run on unseen, and a plan merges only what was checked

epic: live-blockers
workstream: WS-02
pr: #2218 (https://github.com/cuioss/plan-marshall/pull/2218)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-232.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2218 is merged through the merge queue: merge commit `b3d4516783ebbef2e71d4b492f66bc42df97675c`, parent `5f8493a59` (#2217). The merge holds 83 files, +7024/-545, against 56 declared. 42 files were not declared: 8 source and document files (`_marshalld_scheduler.py`, `gitlab_ops.py`, `build-server-client/SKILL.md`, `build-systems-common.md`, `runbook-lane/SKILL.md`, `worktree-handling.md`, `build-server.adoc`, `doc/user/parallelism-and-locking.adoc`), one test helper and 33 test files; each belongs to a deliverable. 15 declared test files were not touched, because the new tests went into files of their own. PR checks: `verify / conclusion`, `verify / verify`, `verify / gate`, dependency review and generate check SUCCESS; CodeRabbit and Sourcery SKIPPED. `review-gate` reads 0 threads and 0 findings. The missing bot review is the operator's instruction for this plan and is not a gap.

`inbox landing-check` reports `complete: false` on `total_tokens`, `model` and `effort`, all `unknown`: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own.

**Halt-answer provenance:** none to read; a runbook lane has no halt store. No operator question was asked.

## Deliverable Fidelity vs Spec

The lane reports 8 of 8 implemented and counts 6 as done; D1 and D5 each have one Done-when whose test was never seen failing.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. An unrecordable build holds up no other | shipped | `marshalld.py` § `_execute` frees the job in a `finally` block (re-read); `test_unstorable_job_records.py` (leaf) |
| 2. Old job records are removed | shipped, one edge open (L3-3) | `_marshalld_journal.py` § `gc` (re-read); `test_job_record_retention.py` (leaf) |
| 3. One estimate per build | shipped | `test_build_estimate_variants.py`, `test_queue_view_promises.py` (leaf) |
| 4. Clean stop and upgrade of a busy server | shipped | `marshalld.py` § `end_jobs`, `manage_build_server.py` § `run_upgrade` (re-read); tests with a real server (leaf) |
| 5. No build killed because the machine is busy | shipped; a hanging build through the server is not shown | `test_build_limit_twice_learned.py`, `test_server_limit_above_the_build.py` (leaf) |
| 6. A dead build with a reused process id | shipped | `build_queue.py` § `run_directory_acquire` (re-read); `test_reused_pid_records.py` (leaf) |
| 7. Merge exactly the checked commit | shipped; the failed-step record is a document rule | `pre_merge_gate.py` (leaf), `test_pre_merge_gate_pr_head.py` (leaf) |
| 8. No stated concern passes the review gates | shipped, with the major L3-1 | `github_pr.py:1662-1700`, `runbook_lane.py` § `_acknowledgement_end` (re-read and run) |

Spec hypotheses: D2, D4 and D7 hold. D5 holds for the build's own limit and fails for the server, which got the allowance the spec foresaw. D8 is refuted (the existing recogniser was not enough). The cause of the flaky lock test in D6 stays unproven; only the test changed.

## Three-Layer Analysis

Read on three layers by one read-only leaf (level 5) for this landing alone. No build and no test was run. The orchestrator re-read the points marked so at `b3d451678`; the others are leads. For L3-1 and L3-2 the orchestrator also ran the two reader functions on sample texts, without any write.

- **Verdict:** no blocker, one major (layer 3), nine minors. No path was found on which a stated concern newly passes or a job stays in the running set.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L3-1 | 3 | major | The new reader of fix acknowledgements knows one commit only. "Addressed in commits A to B", which CodeRabbit writes when several commits lie between two of its looks, is not read as one. In the full plan lifecycle a finding that was already handled goes back to pending, and the merge gate refuses with `blocking_findings_present`; it clears after one more triage per edit. New with this merge. The form is real: `inbox/archive/oc-lb-63-lb-60-completion/oc-lb-63-lb-60-completion-001.md:56` quotes one. The runbook lane does not know it either (older, `landings/PLAN-LB-211.md`) and refuses only when the defect text holds a concern phrase. No test holds the form | `github_pr.py:1662-1666`, `:1770-1782`, `:2816-2827` (re-read, run) |
| L3-2 | 3 | minor | In the runbook lane the `!` of an HTML comment after an acknowledgement without a full stop counts as the end of its sentence, so the acknowledgement is unread. It refuses only when the defect text holds a concern phrase | `runbook_lane.py` § `_acknowledgement_end` (re-read, run) |
| L3-3 | 3 | minor | The history counts as filled before it is saved, so with a full disk at the start the removal of old records goes on and a later restart loses those durations. Only estimates suffer | `_marshalld_history.py` § `merge_records`, `_save` (re-read) |
| L3-4 | 3 | minor | An `upgrade` without `--force` takes a server that does not answer within its time, or reports no counts, for one without builds and ends it with its builds. Documented and pinned by a test, but it reads "could not look" as "idle" | `manage_build_server.py:1163-1169` (re-read) |
| L3-5 | 3 | minor, older | A submit is queued before its record is written. When that write fails, the session builds in process and the server builds the same job later, unseen | `marshalld.py:786-789` (re-read) |
| L3-6 | 3 | minor | Three rare record states: a corrupt record is named as a write fault and stops the later retries; a record with invalid text can leave jobs of one pass without a task; a job whose record cannot be read after a restart is answered `running` without end (older) | `marshalld.py:1588`, `:1231`, `:822-875` (the second and third re-read) |
| L3-7 | 3 | minor | A result kept in memory after a write fault is not written once more at a normal stop, so a successful build reads as `killed` afterwards. Documented for a restart | `marshalld.py` § `end_jobs` (re-read) |
| L3-8 | 3 | minor | The first upgrade away from a server of before this merge, with `--force`, can leave its builds running | `manage_build_server.py` § `run_upgrade` (re-read) |
| L3-9 | 3 | minor, found by the orchestrator | In this repository the server runs from the source tree, so after a merge `status` says `binary_diverges: false` and the reconcile says `already_current` while the old code still runs. Seen live: server started on 2026-12-27 at 12:33, merge pulled at 23:44 | `manage_build_server.py:1424`, `reconcile_daemon.py` § `decide` (re-read), `status`, `ps` |
| L2-1 | 2 | minor | The lane report names the plural form only for the runbook lane and as the safe direction; it does not say that its own new reader has the gap | lane report, residue |

**Closed by this landing:** three majors of low likelihood in the Open Defects (229 L3-1; stop and upgrade of a busy server; the unchecked pull request head), and the minors of PLAN-LB-229 that the spec had taken over.

**Not shown:** a really hanging build through the server; that two `switch-and-pull` calls succeed in repeated runs; whether a stop shortly after a start over many records keeps its window; the failing runs and logs the lane names, because the merge is one squashed commit.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| ADR-019 | deviates in L3-4 and L3-9 | see above |
| CLAUDE.md Commit trailer | not added, disclosed | the session's system rules forbid attribution lines |
| CLAUDE.md No duplication | small deviation | "one cap, two counts" is told in full in two documents (leaf) |
| CLAUDE.md Hard Rules | deviates, disclosed by the lane | `git grep`, `git blame -L`, short Bash timeouts on two builds, mostly by sub-agents |

## Metrics and Anomalies

- Tokens unknown. Three self-review rounds, the last with nothing open. About 115 builds by the lane's counts.
- CI failed twice after the pull request was opened: four type errors in new tests, which the local quality gate does not check, and a real gap in deliverable 7. Both were fixed. PLAN-LB-233 therefore runs the whole `verify` before it opens its pull request.

## Collisions with plans in flight

- The predicted conflict with PLAN-LB-231 in `test_conftest_loader_contract.py` was resolved with main's bounds, 0.08 and 0.13. Neither spec had declared the file; PLAN-LB-233 now does.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2218; `landing`; `plan_marshall_plan_id`
- [x] epic.md: Decisions entry; three Open Defects relocated to `history.md`; one new Open Defect (L3-1)
- [x] PLAN-LB-233 grounded again on the merge; L3-4, L3-5 and L3-9 folded into its deliverables 1, 2 and 5; L3-8 is what its deliverable 4 is about
- [x] inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- L3-1 with L3-2: a small plan on the two review readers, on the operator's word.
- L3-3, L3-6 and L3-7 stay here.
- Owed by the operator: `/apply-changes` for #2214, #2215 and #2218; `upgrade` of the build server at a moment when it holds no build, because the running one is from before the merge; then a restart of the sessions.
