envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:22:47Z

## Candidate lesson: plan-phase region line ranges flagged as description drift

- Source: Q-Gate finding 5f96dc, phase 4-plan, severity warning, resolution accepted
- Plan: incident-report-content-language (PR #173)

## Observation

The 4-plan Q-Gate reported "description drift" because the region-declaration lines of TASK-2, TASK-3, TASK-7 and TASK-13 carry numeric line ranges (e.g. rest-api.adoc 922-930, 4625-4659, 7707-7710) that the solution outline names only as around-line hints. The large-file split standard requires those ranges to be measured at planning time; the anchor text of each region is the execution anchor.

## Resolution in the run

Accepted as a warn-only note: expected, not drift.

## Possible rule

The 4-plan description-drift check should not flag planning-time line ranges that the large-file split standard requires, when the outline names the same region by an around-line hint. A false positive of the validator, not a planning defect.
