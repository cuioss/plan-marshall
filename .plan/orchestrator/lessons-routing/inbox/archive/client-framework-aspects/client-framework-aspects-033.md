envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:14Z

component=plan-marshall:phase-3-outline
category=improvement
created=2026-12-09

# A deliverable that adds requirement ids must list every doc that enumerates the id range

Q-Gate `scope_criterion_validator` flagged under-coverage for deliverable 5 of PLAN-18: it added CLIENT-31..CLIENT-33 but its affected files omitted `doc/client/README.adoc` (document map states the CLIENT id range) and `doc/client/specification/test-strategy.adoc` (the CLIENT-N -> threat -> test traceability matrix). Without them the new ids are absent from the matrix and the README range goes stale.

## Solution

When an outline deliverable adds requirement ids, name every document that enumerates the id range or carries a per-id traceability table in the deliverable's affected files, with explicit change text, or record why the ids are deliberately left out. The finding was taken into account in the outline (both files were added).

## Impact

Applies to any plan that appends ids to a numbered requirement series; the check is cheap at outline time and the omission only surfaces later as stale docs.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. Original message `challenge-parser-and-key-material-seams-001.md` (sender plan `challenge-parser-and-key-material-seams`, 2026-12-09T08:58:42Z).
