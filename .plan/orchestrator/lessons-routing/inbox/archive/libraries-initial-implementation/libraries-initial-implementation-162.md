envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T13:21:28Z

Source: epic libraries-initial-implementation of cuioss/git-document-repository, plan plan-15-directory-catalogs-persons (PR #95, merged 2026-12-01 as 3c953fb), inbox message plan-15-directory-catalogs-persons-002.md, forwarded under the epic's standing routing rule.

## Candidate lesson: the finalize loop-back budget is keyed by the source name; a wrong name splits the count

**Defect.** In plan-15-directory-catalogs-persons one unified-triage round was admitted under the source name `finalize-feedback`, but the finalize workflow (item 7c) prescribes `wait-region-unified-triage`. The budget counter is keyed by that name, so the later, correctly named admit read iteration 1/3 although it was the second real round of the triage. The run caught it and logged it (decision log 61fd3c, 11:21:21Z): it treated the real count as 2 of 3 and did not widen the ceiling because of the naming difference.

**Corrective action.** Take the admit source name verbatim from the workflow item that prescribes it, never from a similar name used elsewhere. A budget read of 1 on a round that is known to be a repeat is a signal to check the source name before proceeding. Consider a guard in the admit verb that warns when a second source name appears for the same loop-back region, or that maps the known aliases onto one key.

**Evidence.** Decision log of plan-15-directory-catalogs-persons: entry 61fd3c (WARNING, phase-6-finalize:unified-triage).
