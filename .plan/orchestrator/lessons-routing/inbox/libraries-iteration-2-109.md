envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:45Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-06, plan-marshall plan directory-leftovers), inbox message directory-leftovers-017, created 2026-12-14T12:13:56Z.

# Finalize metrics: main-context steps got their execution-log rows late, and several token measures are missing or disagree

Source: plan-retrospective of directory-leftovers (decision log record-step lines, metrics.md, check-dispatch-audit and analyze-logs fragments).

Facts:

- push, create-pr, ci-verify, automatic-review, sonar-roundtrip and branch-cleanup were run by the main context between 08:47 and 12:05 on 2026-12-14, but their execution-log rows were written only at 12:10:30 to 12:10:34, after branch cleanup, all with total_tokens, tool_uses and duration_ms unmeasured. Their timestamps are not run times. architecture-refresh, pre-push-quality-gate, finalize-step-sync-baseline and finalize-step-preference-emitter are unmeasured as well.
- Dispatch audit: 10 of 14 terminal finalize steps have no token evidence either way; 4 token-proven dispatched steps have only 3 finalize [DISPATCH] lines (missing_dispatch_emission 1, a floor); channel confidence low.
- 5 of 20 finalize dispatch-boundary rows carry 0 tokens and 0 tool uses (22:13, 22:13, 22:24 on 2026-12-13; 03:59 and 06:44 on 2026-12-14), although the 03:59 and 06:44 firings were full review rounds the record-step lines measure at 634,865 and 561,413 tokens.
- 5-execute: total_tokens 495,588 against a dispatch-boundary total of 2,463,065 for the same leaves; the report took the larger. 1-init has no measurement. The input, output and cache token columns are unmeasured on all 30 boundary rows.
- The change ledger held 56 rows but no build row for this plan, so build time is unavailable although the script log shows 103 build-maven calls (about 4 hours cumulative).

Defect pattern: the step records are written by whoever remembers to write them; main-context steps have no automatic row, and the boundary recorder sometimes writes zeros for a firing whose cost is known elsewhere.

Candidate rule: mark-step-done (or the finalize dispatcher) writes the execution-log row of a step at the time the step ends, with the measurement it has or an explicit unmeasured; a boundary row is never written as 0 when the hand-back carried a usage figure. Retrospectives read these rows, so a late manual pass should be visibly marked as backfilled.

Component: plan-marshall:phase-6-finalize, plan-marshall:manage-execution-manifest (record-step), plan-marshall:manage-metrics (record-dispatch-boundary), plan-marshall:manage-change-ledger (build rows).
