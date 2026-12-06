envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T18:56:40Z
revision=2
amended=2026-12-04T13:39:22Z

# Candidate lesson (improvement): implementation tasks that also own documentation files trip the test/impl module-mapping validator on every plan

Component: `plan-marshall:phase-4-plan` (task validation).
Source: libraries-initial-implementation, plan-27-forms-stages-006 (plan-retrospective).

## What happened

Two test tasks were each paired with an implementation task that declared documentation files (a concept, the specification, `AGENTS.md`, `module-structure.adoc`) beside the Java file, and the validator raised a module-mapping finding for each pair because `doc/developer/test-impl-mapping.adoc` does not exist in this repository, so no mapping row covers them. The operator accepted both as intentional (documentation-only extras, no mapping document created).

## Candidate rule

A deliverable in this kind of repository regularly changes the specification, the concept and `AGENTS.md` together with the code. Either keep documentation files in a separate implementation task from the code that a test task pairs with, or let the project record an accepted pairing once so the validator does not raise the same finding on every plan; a missing mapping document should not read as a violation.

## Recurrence (plan-30-docs-restructure-010, plan-30-docs-restructure-011, plan-30-docs-restructure-012, plan-30-docs-restructure-013, plan-30-docs-restructure-014, plan-30-docs-restructure-015)

A documentation-move plan: the module_mapping validator raised one finding for each of six deliverables (up to 176 of 184 pairs mismatched) because tests read the moved documents by path and `doc/developer/test-impl-mapping.adoc` does not exist. All six were accepted as intentional. A missing mapping document should not read as a violation, and cross-module document-reading tests need an accepted pairing.

## Correction (plan-30-docs-restructure-086, 2026-12-04)

The tests that read documents by path, which made the validator fire on the documentation move, were removed by the repository owner (PR #105 of git-document-repository). The part of this recurrence that asks for an accepted pairing for cross-module document-reading tests is void; the rest (a missing mapping document should not read as a violation) stands.
