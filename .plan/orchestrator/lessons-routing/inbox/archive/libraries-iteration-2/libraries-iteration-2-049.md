envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:30Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-004, created 2026-12-13T12:24:11Z.

# Candidate lesson: a git-forms test asserts trailers that git-store writes

- Source: Q-Gate finding 9450a2 (phase 4-plan, severity warning, resolution accepted)
- File: git-forms/src/test/java/de/cuioss/git/document/forms/IdentityVerificationTest.java

## Observation

The module_mapping_validator flagged TASK-8 (module_testing, git-forms) against sibling TASK-7 (git-store only, e.g. DocumentFinalization.java). IdentityVerificationTest asserts the full version-commit trailer block that git-store writes, so the cross-module routing was intended. Accepted by the caller. Same pattern as finding 68e326 in this plan.

## Possible rule

A repeating module_mapping warning for cross-module consumer tests suggests adding doc/developer/test-impl-mapping.adoc for this repository.
