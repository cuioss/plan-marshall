envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:53Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-23 (plan samm-tailoring-leftovers), candidate message 004.

Addendum: Same term in the routed messages `ui-extensibility-003`, `ui-extensibility-043` (text search only, not compared). Reported by three plans of this epic: PLAN-06, PLAN-21, PLAN-23.

component=plan-marshall:manage-tasks
category=bug

# Build-verdict tie cannot parse the -Ppre-commit profile flag, so pre-push-quality-gate is refused

## Context

Plan samm-tailoring-leftovers, phase 6-finalize, step pre-push-quality-gate. The project's canonical quality-gate command is `maven run --command-args "verify -Ppre-commit" --canonical quality-gate`. The gate ran green on the current head through the build server (whole-tree verify: compile, lint, 1423 tests).

## What went wrong

status.json halts.6-finalize.pre-push-quality-gate (recorded 2026-12-20T15:04:02Z): "Build-verdict tie refused completion (build_verdict_no_gate_arm): it cannot read the -Ppre-commit profile flag of the quality-gate rows. The gate itself ran green on the current head." The operator had to choose "Override the build verdict (record reason)" before mark-step-done would accept the step. The dispatcher traced the cause to `parse_row_scope` in manage-tasks/scripts/_freshness_crosscheck.py: it does not accept a `-P<profile>` token in the command args, so the quality-gate ledger rows read as unreadable and no gate arm matches. About 1h40m passed between the last green build (13:25) and the override (15:04).

## Proposed rule

`parse_row_scope` must accept Maven profile flags (`-P...`, and likely other plain flags such as `-D...`) in a quality-gate row's command args, and treat them as part of the command rather than as an unparseable scope. Add a regression test with `verify -Ppre-commit`. Until then, every Maven project whose quality gate uses a profile needs an operator override at each finalize.
