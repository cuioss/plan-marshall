envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:51Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-23 (plan samm-tailoring-leftovers), candidate message 001.

Addendum: Reported by PLAN-17 too.

component=plan-marshall:phase-3-outline
category=improvement

# Outline keeps citing an open question after the operator has answered it

## Context

Plan samm-tailoring-leftovers (epic ui-extensibility), Q-Gate finding b11c86 at 3-outline (severity info, resolution taken_into_account). The outline returned an outline_prompt (single-scope-trend-second-point). The operator answered Include, which matched the outline default, so the orchestrator recorded "no re-dispatch needed" and did not touch solution_outline.md.

## What went wrong

Deliverable 5, Change per file, second bullet still ended with "(See the open question returned with this outline.)". The bullet was settled scope, but the text read as pending a decision. The deliverable's Success Criteria also covered only the samm-trend example and had no criterion for the single-scope trend example (GET /api/v1/samm/payments/trend) that the answer brought into scope. The Q-Gate caught it; phase-4-plan folded the answer and the missing criterion into TASK-005.

## Proposed rule

When an outline_prompt answer is applied without re-dispatching the outline (answer equals the default), the outline text that references the open question must still be reconciled: drop the pending-decision marker and add the success criterion the answer implies. Either the orchestrator patches the outline, or phase-4-plan is told explicitly to carry the answer into the task text.
