# Landing Analysis: PLAN-LB-239 — the main checkout stays at its head, and a build is recorded as it ended

epic: live-blockers
workstream: WS-01
pr: #2236 (https://github.com/cuioss/plan-marshall/pull/2236)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-239.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2236 is merged: merge commit `53ed9e5d5db3619614fdbbaab0a7266f09d3a160`, parent `70d0e04df` (#2235). The merge holds 8 files, +816/-119, all declared. Two declared test files, both marked HYPOTHESIS, were not touched and did not need to be.

`inbox landing-check` reports `complete: false` on `total_tokens` alone: the run could not measure it, no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own.

**Halt-answer provenance:** none to read; a runbook lane has no halt store. The run reports no operator question.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. No checkout on the base branch, no success on a tree that is not at the head | shipped as specified; one document missed (L2-1) | a forced rollback is `pull_failed` after 5 attempts and 3.9 s, new time stamps and a start from another branch succeed, 374 rounds of two calls at once all clean (run) |
| 2. A build is recorded as it ended, whoever reads the output | shipped as specified | green and red build, output full, closed or both: the row has the exit code of the script, one script log entry, the call ends with an exit code other than 0; the parent recorded `error` or nothing (run) |
| 3. Texts on `outcome`, one helper for the failure detail | shipped; the new text is not exact (L2-2) | no reference to the removed function left (searched) |

**Beyond the spec:** the names of the fields in `outcome` are masked too, from the review. No check of the ledger depends on a name that can be masked (leaf, run).

## Three-Layer Analysis

Read on three layers by one read-only leaf (level 5) for this landing alone. No build and no test suite was run. "Run" means that the merged code ran on probes with the parent as control; the orchestrator re-read or re-ran the points marked "re-read" or "re-run".

- **Verdict:** no blocker and no major. Layer 1 sound with one gap, layer 2 complete but for two texts, layer 3 with minors.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L1-1 | 1 | minor, from the spec, not new | The second call after a reported mismatch says `success`: the tree is dirty at its start, so the check is skipped. The first call does report it; the parent said `success` both times | re-run |
| L3-1 | 3 | minor, new | `pull_failed` although the pull is right: a commit that moves an initialised submodule, a `post-merge` hook that writes a tracked file, a tracked file edited during the pull. Five attempts, then the message blames the pull; for the submodule a second call succeeds. This repository has none of the first two | re-run |
| L3-2 | 3 | minor, new | The kept message on the mismatch replaces the last error: mismatch first, a network error next, the tree right again, and the result still says the files are not at the head | re-run; `_cmd_switch_and_pull.py` § `cmd_switch_and_pull` (re-read) |
| L3-3 | 3 | minor, not new | A call that starts while the other is writing takes its files for the caller's own and ends after one attempt. An error, never a wrong success; not met in 114 and 374 real rounds | re-run, simulated |
| L3-4 | 3 | minor, not new | An `--env` value of digits only stays in `outcome` when a field holds exactly that value, because the field is read as a number | re-run |
| L3-5 | 3 | minor, rare, not new | With a closed error output the notice lands on the standard output, after the result of the script | re-run |
| L2-1 | 2 | minor | `worktree-handling.md:359-361` still describes checkout and pull as a fixed pair, and `:275` tells the agent to run the checkout by hand, the step this plan removes from the script | re-read |
| L2-2 | 2 | minor | `manage-change-ledger/SKILL.md:207` and `_ledger_core.py:338` say only the value of `--env` is masked as `NAME=***`. Any word equal to the value becomes `***`, and a field name can get `#2` | re-run, re-read |
| L2-3 | 2 | minor | The tests for output that cannot be written skip where `/dev/full` is missing; closed output has no test. The behaviour is right | re-read |

**Checked and in order:** the error types and the three callers; attributes for line endings; a detached head; 400 kB of output with the reader gone; ordinary scripts get the same fix. The only other script that moves the main checkout is the ledger landing, by fast-forward: no wrong tree in 295 rounds beside the new verb (leaf, run).

**Not shown:** the leaf did not see the old rollback in 246 rounds of the old code, so its clean races prove little alone. The forced rollback and the removed checkout carry the proof. A build that is ended while its output waits for a reader gets no row, as before (read only).

### The Test That Failed Once in CI

`test_an_exhausted_run_alone_wait_names_the_build_it_waited_for[True-False-no_parallel]` failed in the first attempt of run `53228868228`. The last such label hid a real defect, so it was checked: this one is the test. It gives the whole wait 0.05 s; when the first ask takes longer, the wait ends before the expected note is written. Shown with an ask of 0.06 s: 5 of 5 without the note, against 5 of 5 with it at normal speed (one ask takes about 2 ms here). The real wait is long, so no build is affected. The log of the failed attempt could not be read, only that of the repeat: the cause fits, it is not confirmed from that log.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| Spec: never reset, restore or stash | conforms | re-read |
| Spec: limit, waits and error types unchanged | conforms | re-read |
| Spec: the check of build-gated steps does not change | conforms | no file of `manage-status` in the diff |
| Spec: no value of `--env` in a record | deviates in L3-4, as on the parent | re-run |
| Spec: the caller sees the bytes unchanged | deviates in L3-5, as on the parent | re-run |
| `AGENTS.md`: current state only | deviates in L2-1 | re-read |

## Metrics and Anomalies

- Tokens unknown. Run on OpenCode with `deepseek-v4.1-flash`. 23 builds through the build server, four cancelled by the run.
- Two rounds of self-review.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed three heads, the last `2c8ae19b3`; Sourcery (optional) is green. The merged head `711f5ab87` has no review of its own: a note, not a gap (ruling of 2026-10-25).
- `review-gate` read again after the merge: 0 unresolved, 2 of 2 body findings handled, `all_handled`. All required checks passed.
- Sonar: `n/a`, not enabled here.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2236; `landing`; `plan_marshall_plan_id`
- [x] epic.md: Decisions entry; the `switch-and-pull` defect closed and moved to `history.md`; the entries on the staging of 239 and the landing of 238 moved to `history.md`
- [x] inbox message archived; row, spec and charter archived; view and anchor updated

## Follow-Ups

- Routing: profile `default`. Only minors, so they stay here and no plan is proposed (focus on high and blocking).
- Owed by the operator: `/apply-changes`, then a restart of the sessions. Until then plans that finish run the old `switch-and-pull`.
