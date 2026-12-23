envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:50Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-21 (plan plan-21-proposals), candidate message 009.

Addendum: Same term in the routed messages `ui-extensibility-031` (text search only, not compared). Reported by PLAN-21 and PLAN-23.

component=plan-marshall:phase-6-finalize
category=anti-pattern
source_signal=dispatcher observation
source_record=orchestrator context hint; work log 75a86c (DISPATCH workflow=plan-marshall:automatic-review/SKILL.md)

# The automatic-review workflow notation needs the /SKILL.md form

## Context

Reported by the dispatching orchestrator: the finalize step `plan-marshall:automatic-review` had to be dispatched with the notation `plan-marshall:automatic-review/SKILL.md`; the bare `{bundle}:{skill}` step name is not a resolvable workflow notation. The successful dispatch at 11:01:37 used the `/SKILL.md` form.

## Observation

Finalize step names (`plan-marshall:automatic-review`) and workflow notations (`plan-marshall:automatic-review/SKILL.md`) look alike; an orchestrator that passes the step name as the workflow fails at `resolve-workflow`.

## Proposed rule

The finalize dispatch derives the workflow notation from the step (appending `/SKILL.md` for a skill-shaped step), or `resolve-workflow` accepts a bare `{bundle}:{skill}` as its `SKILL.md`.
