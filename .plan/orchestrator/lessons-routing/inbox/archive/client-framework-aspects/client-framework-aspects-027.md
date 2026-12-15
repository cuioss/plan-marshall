envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-08T08:08:48Z

# Candidate lesson: ci-verify logs a clean empty exit as decision_log_error, and the pre-push freshness check passes on required_coverage_unknown

Source: TokenSheriff plan `plan-16-module-residuals` (client-framework-aspects PLAN-16, PR #977, merged 42f5d9ec), plan-marshall 0.1.2253. Carried in as the plan candidate lesson(s) `plan-16-module-residuals-010`; routed by the client-framework-aspects orchestrator on 2026-12-08 because the defect is in plan-marshall, not TokenSheriff.

**Source**: plan-16-module-residuals, orchestrator run notes (phase-6-finalize).

## What happened

- `ci-verify` logged `decision_log_error "no output (exit_code=0)"`. A command that succeeded with empty output was recorded as an error in the decision log.
- The pre-push freshness `scope_cross_check` reported `required_coverage_unknown`. It could not determine which coverage the push needed, so the check passed without evidence.

## Candidate rule

A zero exit with empty output should be logged as a success with no output, not as `decision_log_error`. `scope_cross_check` should either resolve required coverage from the plan's module footprint or say explicitly why it is unknown, so `unknown` cannot quietly count as a pass.

## Components

- plan-marshall:phase-6-finalize (ci-verify, pre-push freshness)
- plan-marshall:manage-change-ledger
