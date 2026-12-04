envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T09:09:16Z

# Candidate lesson (improvement): an execute envelope ends on a baseline drift that is classified no_overlap

Component: `plan-marshall:phase-5-execute`.
Source: libraries-initial-implementation, plan-29-forms-hardening-2-013 (work log [ERROR] lines at 2026-11-30T20:54:39Z and 21:58:13Z).

## What happened

Two sibling landings of the same epic moved `origin/main` while the plan was executing, and each cost one extra execute dispatch.

1. Loop-back 1 (envelope 4): `origin/main` had moved by 2f6c4c6 (`fix(git-store): pin the release recovery and back off lost leases (#90)`). The merge-tree probe found 4 conflicting files, all derived `.plan/project-architecture/*.json`. Execute returned a drift TOON; the orchestrator re-dispatched and the next entry hit the fast path.
2. Loop-back 2 (envelope 5): `origin/main` had moved by 1aab93e (`chore(orchestrator-ledger): land ... ledger (23 paths) (#93)`), classified `no_overlap` (conflict_count=0, only `.plan/orchestrator` ledger paths). Execute still stopped before the task loop, as the dispatcher instructed for any drift; no task ran.

## Root cause

The drift stop is keyed on "the base moved", not on whether the move can affect the plan. A drift that the probe already classified `no_overlap`, or that is confined to derived or ledger paths, ends the envelope the same way as a conflicting one.

## Candidate rule

Absorb a drift classified `no_overlap`, or one confined to derived (`.plan/project-architecture`) and ledger (`.plan/orchestrator`) paths, in place: record it as a fact on the step and continue with the task loop. Stop the envelope only for a drift with a real overlap. Record which of the two happened so a retrospective can count the avoided dispatches.
