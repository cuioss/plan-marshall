envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:50Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-21 (plan plan-21-proposals), candidate message 008.

Addendum: Same term in the routed messages `ui-extensibility-042`, `libraries-iteration-2-038` (text search only, not compared).

component=plan-marshall:phase-6-finalize
category=improvement
source_signal=automated_review (remediated review-bot findings, loop-back iteration 1/3)
source_record=work log df11f8, bd0feb, b6cf7f, cdb431 (6-finalize 10:48 to 11:01); fix commit 50f2ca78

# A loop-back for doc-only review fixes re-runs the full gate cycle

## Context

PLAN-21 is documentation only (12 `.adoc` files, no buildable module; execute logged "per-deliverable build skipped: documentation-only" for every deliverable). The 7 CodeRabbit fixes were committed as 50f2ca78. Before the loop-back the pre-push gate ran again (10:31 to 10:48, three builds), then the loop-back re-entered the finalize loop and ran simplify, the pre-push quality gate (10:51 to 10:58, two builds) and ci-verify again.

## Observation

Two full quality-gate plus verify cycles (about 30 minutes) were spent on prose edits that no build can test. Execute already knew the footprint touched no build_map glob (its freshness check used `exempt-unscanned`), but finalize's loop-back did not reuse that exemption.

## Proposed rule

When a loop-back's fix commit touches only paths outside every build_map glob, the re-entered finalize applies the same exemption as execute's freshness check: skip the build gate (record it as exempt with the reason) and keep the CI check of the pushed head.
