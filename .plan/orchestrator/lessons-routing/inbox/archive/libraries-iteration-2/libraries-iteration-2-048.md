envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:30Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-003, created 2026-12-13T12:24:07Z.

# Candidate lesson: consumer-adaptation tests sit in another module than the API change

- Source: Q-Gate finding 68e326 (phase 4-plan, severity warning, resolution accepted)
- File: git-timestamp/src/test/java/de/cuioss/git/document/timestamp/Rfc3161AnchoringTest.java

## Observation

The module_mapping_validator flagged TASK-2 (module_testing) declaring git-timestamp tests while its sibling implementation task TASK-1 touched only git-store, git-forms and git-directory. The tests adapt to the changed git-store API (StoreWriter open and signatures). No doc/developer/test-impl-mapping.adoc exists, so a strict module match applied. The caller accepted the mismatch.

## Possible rule

For a breaking API change in a lower module, either record cross-module test adaptation in a test-impl mapping document or expect and pre-accept this validator warning.
