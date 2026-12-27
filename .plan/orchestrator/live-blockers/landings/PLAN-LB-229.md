# Landing Analysis: PLAN-LB-229 — any session sees the build queue with expected ends, and a build can run alone

epic: live-blockers
workstream: WS-02
pr: #2208 (https://github.com/cuioss/plan-marshall/pull/2208)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-229.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2208 is merged: merge commit `4675fd4f38c53da9207f973f2bc3d31a36afe184`, parent `57df6b52d` (#2207). `git show --stat` reads 64 files, +5642/-553, against 27 declared paths. PR checks: `verify / conclusion`, `verify / verify` and `generate-check` SUCCESS, CodeRabbit and Sourcery SKIPPED. The PR holds 0 threads, 0 reviews and two bot notices without findings. The missing bot review is the operator's instruction for this plan and is not a gap.

`inbox landing-check` reports `complete: false` on `total_tokens`, `model` and `effort`, all `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own `git show --stat`.

**Halt-answer provenance:** none to read; a runbook lane has no halt store. The message records one operator question: after the third self-review round the operator chose one more round.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Estimate from a build's own history | shipped | `_marshalld_history.py:91-159`, `describe_command` in `_build_server_protocol.py:844` (re-read) |
| 2. `--no-parallel` runs alone on the machine | shipped; one clause in part: a wait after the admission counts against the supervisor's bound, which is documented | `lone_block` in `_build_directory_state.py:343` (re-read) |
| 3. Read-only operation `queue` | shipped | `_marshalld_queue_view.py`, `Scheduler.copy` in `_marshalld_scheduler.py:314` (the latter re-read) |
| 4. Reachable from `submit`, `wait`, hand-back and `status` | shipped | `_job_view` in `marshalld.py:818` (re-read) |
| 5. Documentation | shipped | `build-server-client/SKILL.md`, `build-api-reference.md` |

**The message counts 2 of 5 deliverables as done** although all five are implemented and merged. The one clause not met is "a control passes before the change too", for controls that call the new operation or read the new field. That cannot hold for a new option and is the known gap of the clause (see PLAN-LB-227), not of the code.

Spec hypotheses: all eight confirmed by the lane, not checked again here.

## Three-Layer Analysis

Read and run on three layers by two read-only general-purpose agents for this landing alone, in scratch clones and with their own home directory: one for deliverable 2, one for the others. The orchestrator re-read the points marked so at `4675fd4f3`.

- **Deliverable 2, run:** 573 tests of 13 files pass. 14 real processes on mixed routes, four times: no build ran beside a flagged one, none was overtaken, unflagged builds did overlap. A real daemon of the new version with real `pyproject_build run` calls behaved as documented, which the lane had not tried. 20 of 25 hand-made mutations are caught.
- **The others, run:** 668 tests pass; four of the new test files against the parent's code give 88 failures. 768,000 stated starts from random queues, none wrong. In a run of five real builds every stated end matched to about a second. The first fill from 25,000 records takes 1.5 seconds and holds a request up by at most 15 ms. 29 of 33 mutations are caught.
- **Verdict:** no blocker. One MAJOR of low likelihood. Unflagged builds are admitted as before.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L3-1 | 3 | major, low likelihood | One failed write of a job record can stop every build on the machine until the daemon is restarted. The daemon stores a job's result before it frees the job, and nothing catches a failed store (full disk, I/O error): the job stays `running` for ever and is published as such. When it ran alone, every later build waits, on the server and in process. When it did not, builds go on until the next flagged one, which never starts and holds back all others. A failed status write at the admission does the same to a job that never started, and strands the others admitted in the same pass. Before this change the same fault cost one slot and one directory | `marshalld.py:1432`, `:1435`, `:1153` (re-read); effect run by the agent with a simulated full disk |
| L2-1 | 2 | minor | Without a test: the child of a server job passes over builds that only wait (a regression would be a stall of up to 30 minutes), and a daemon start drops the job records of the previous daemon | run by the agent |
| L2-2 | 2 | minor | Without a test: the list after the first project had its turn (all tests start with the first), the local clock time, `status` saying that the in-process part is unknown, and the guard that keeps a fault of the view from failing `submit` or `wait`. The code is right in all four | `_marshalld_scheduler.py:322`, `marshalld.py:825` (re-read); mutations run by the agent |
| L3-2 | 3 | minor, as the spec ordered | The history key leaves out `--working-dir` and `--env`. Two npm packages of one repository with the same script share one history, so the estimate mixes two builds | `_build_server_protocol.py:824`, `:873` (re-read) |
| L3-3 | 3 | minor, very low likelihood | A leftover record of a killed flagged build whose process id now belongs to another process blocks the machine; before, it blocked one directory. Way out: `directory clear --force`, or a daemon start for a server job | run by the agent |
| L1-1 | 1 | minor, as the spec ordered | An in-process build that waits for a flagged one gives up after 30 minutes and starts at the back on the next call. It names the build it waited for | read by the agent |
| L3-4 | 3 | info | A build that always runs in process adds nothing to the history, so it never has an estimate; the first samples from old records contain waiting time; a child that outlived its daemon is listed as in process with a job id; the docstring of `_marshalld_audit.py:300` does not name `queue` | read by the agent |
| L3-5 | 3 | info, older | `test_two_plan_less_builds_of_one_directory_do_not_overlap` fails in about 3 percent of runs, before and after this change | run by the agent: 9 of 300 and 8 of 300 |

**Older gap confirmed while reading:** nothing removes finished job records. `Journal.gc` has no caller, the documents promise one hour, and the machine holds 22,765 records (91 MB).

**Residues the lane reports:** the guard of the queue file that a killed writer leaves behind is taken over after 60 seconds, as before; the stale `uv.lock` (PLAN-LB-231 deliverable 5).

**Not shown:** Maven, npm and Gradle as real builds, macOS, a real full disk.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| ADR-019 | conforms | an older daemon reads `unknown`, an unreadable lock file is said to be unknown, an estimate without history is `n/a` |
| CLAUDE.md No duplication | conforms | the view and the flag are described once each, other pages link |
| CLAUDE.md Workflow Discipline | deviates | the lane lists its own rule breaks (section 7 of the message): late re-reads after compactions, shell file reads, inline scripts, a commit before its gate |
| CLAUDE.md Commit Trailer | deviates | not added, because the session's system instructions forbid attribution lines; disclosed by the lane |

## Metrics and Anomalies

- Tokens unknown. Four self-review rounds (the fourth at the operator's word) with 27 findings, 26 of them fixed or documented and one rejected with a reason; the sentences corrected after round 4 were not reviewed again. 64 builds through the daemon by the lane's count, no fallback.

## Collisions with plans in flight

- None. PLAN-LB-230 landed during the run and shares no file.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2208; `landing`; `plan_marshall_plan_id`
- [x] epic.md: Decisions entry, L3-1 recorded as a new Open Defect
- [x] findings appended to PLAN-LB-231
- [x] inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- L3-1, L2-1, L2-2, L3-2 and L3-5, the docstring of L3-4 and the removal of old job records are carried by PLAN-LB-231. L3-3, L1-1 and the rest of L3-4 stay here.
- Owed on this machine: `/apply-changes`, then `manage_build_server upgrade`. The running daemon is of bundle 0.1.2311 and answers `queue_view: unsupported`; the registered bundle is 0.1.2345. Until then a session does not know `--no-parallel`.
