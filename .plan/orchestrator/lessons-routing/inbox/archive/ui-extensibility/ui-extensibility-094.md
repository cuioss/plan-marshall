envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:49Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-21 (plan plan-21-proposals), candidate message 006.

Addendum: Same term in the routed messages `ui-extensibility-003`, `ui-extensibility-043` (text search only, not compared). Reported by three plans of this epic: PLAN-06, PLAN-21, PLAN-23.

component=plan-marshall:pre-push-quality-gate
category=bug
source_signal=automated_review (loop-back of the review fixes) and dispatcher observation
source_record=work log d0dce6 (WARNING, 6-finalize 07:24:16)

# Build-verdict tie does not read the `verify -Ppre-commit` quality-gate rows

## Context

In the pre-push quality gate of PLAN-21 the build-verdict tie read the `-Ppre-commit` quality-gate rows as `arm=None` (unreadable), so `mark-step-done` refused with `build_verdict_no_gate_arm`. A plain `verify` canonical run (green, 1491 tests) supplied a readable gate row and the completion then recorded. The run's own warning names the suspect: `_build_row_arm` does not parse a `verify -Ppre-commit` row.

## Observation

In this project the quality-gate canonical is `verify -Ppre-commit` (from CLAUDE.md). The tie parser therefore never accepts the project's own quality-gate run, and every pre-push gate costs one extra full `verify` (minutes) to satisfy the verdict.

## Proposed rule

`_build_row_arm` maps a row whose command args are `verify -P<profile>` to its canonical (here `quality-gate`) through the resolved canonical command, not through the bare goal; add a test with a profile-carrying quality-gate row.
