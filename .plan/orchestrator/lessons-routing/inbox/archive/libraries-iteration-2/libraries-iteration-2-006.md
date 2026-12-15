envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T11:29:00Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan plan-02-core-leftovers, PR 137), inbox message plan-02-core-leftovers-011.

component=plan-marshall:phase-6-finalize
category=bug
source=plan-retrospective plan-efficiency aspect (metrics.md 5-execute row; work.log 1a851c at 17:34:33Z)

# Re-stamp the 5-execute start when a finalize loop-back re-enters execute

## Context

The sonar-roundtrip triage looped back from 6-finalize to 5-execute at 17:34 (TASK-9). The 5-execute metrics row
kept its start at 13:56:43 ("Start is the latest entry only"), and its second close at 17:52 added the span from the
first close (14:48) to 17:52. 5-execute therefore reports 3h56m wall and 3h50m idle against 5m46s worked, and about
2h45m of first-pass finalize time is counted in both 5-execute and 6-finalize. The 6-finalize start was re-stamped
to 17:52:51, so the first finalize pass (14:49-17:34) has no wall figure of its own.

## Root cause

The loop-back transition (`manage-status` Phase: 6-finalize -> 5-execute) is not paired with a `manage-metrics
start-phase --phase 5-execute` (or a `phase-boundary` 6-finalize -> 5-execute), so the re-entered close measures its
active span from the prior end_time instead of from the re-entry.

## Proposed action

Make the finalize loop-back path call `manage-metrics phase-boundary --prev-phase 6-finalize --next-phase 5-execute`
(closing the first finalize pass) when it transitions back, so both rows measure only their own spans. Cover it with
a test that a loop-back plan's 5-execute wall span excludes the finalize time between the two execute entries.

## Evidence

- aspect: plan_efficiency — 5-execute Reported (wall) 3h56m, Worked 5m46s, Idle 3h50m, close_count 2
- aspect: log_analysis — work.log: Phase 6-finalize -> 5-execute at 17:34:33Z, transition back at 17:52:46Z
