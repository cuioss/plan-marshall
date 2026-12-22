envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-21T14:34:08Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-07, plan-marshall plan plan-07-directory-contacts), inbox message plan-07-directory-contacts-011, created 2026-12-21T13:48:05Z.

# Candidate lesson (retrospective 3/3): two plan records read as complete although they are not

## What happened

Two records of this plan report a clean or measured state that the data behind them does not support.

1. **The 6-finalize metrics row carries a stale end_time.** In `metrics.md` the 6-finalize row shows Start 2026-12-21T07:13:04Z and End 2026-12-20T16:50:14Z, so its end lies before its start. The end_time is left from the first finalize close, before the seven loop-backs into 5-execute; the row was re-opened later but its old end_time stayed. Because the "missing end_time" check only asks whether the key exists, `generate` reported `any_phase_missing_end_time: false` while finalize was still running, and the only trace is a "boundary monotonicity" note. The retrospective's own reconcile step relies on that check to mark finalize as partial.
2. **The change-ledger holds no build row although the plan ran 260 builds.** The ledger was present and readable (56 rows scanned) but none was a build row for this plan (`summed_rows: 0`), while the script log shows 260 build calls (244 Maven, 15 build-server). Build time for the plan is therefore `unavailable`, and the build-count reconciliation could not run.

## Evidence

Plan plan-07-directory-contacts: `metrics.md` Phase Details for 6-finalize, `manage-metrics generate` output (`any_phase_missing_end_time: false`, `boundary_monotonicity: [6-finalize]`); log-analysis fragment `build_time` (ledger_rows_scanned 56, summed_rows 0, total_build_seconds unavailable) and `build_count_reconciliation.log_build_calls: 260`.

## What to do differently

Tooling (manage-metrics): when a phase is re-entered by `start-phase` after an earlier close, drop or supersede its old end_time, or let the missing-end_time check treat `end_time < start_time` as missing. Tooling (build-maven / build-server-client / manage-change-ledger): append a `kind=build` ledger row for every plan-bound build so build time is measured. Plan side: until then, read a finalize row whose end precedes its start as still open.
