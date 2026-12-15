envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:15Z

component=plan-marshall:phase-3-outline
category=bug
created=2026-12-09

# A documentation deliverable must declare the documentation module, not the code module its docs describe

Q-Gate `architecture` flagged that deliverable 5 of PLAN-18 declared `domain: documentation` with `module: token-sheriff-client`, while all of its affected files (requirements, the step-up specification and the test-impl mapping under `doc/`) resolve to the architecture module `documentation`. Phase 4 resolves task skills from the declared module's `skills_by_profile`, so the documentation task would have been planned with the client module's Java skills.

## Solution

Set the deliverable's `module` to the architecture module that owns its files (`architecture which-module --path P`), not the module the documentation is about. In this run the metadata was corrected in the outline (module changed to `documentation`) before planning.

## Impact

Wrong module means wrong skills in every task of the deliverable; it is silent at outline time and only the architecture Q-Gate catches it.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. Original message `challenge-parser-and-key-material-seams-002.md` (sender plan `challenge-parser-and-key-material-seams`, 2026-12-09T08:59:17Z).
