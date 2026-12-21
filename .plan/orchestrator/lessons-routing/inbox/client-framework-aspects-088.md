envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-20T22:24:24Z

component=plan-marshall:phase-5-execute
category=anti-pattern
title=Documents and JavaDoc keep describing the pre-fix behaviour after a fix task changes the code

## What happened

Plan session-lifecycle-and-termination (PR 1009) drew 12 functional-review findings of type `false_self_report` across six review rounds. Each one was a sentence in a document, a JavaDoc comment, or the PR description that stated the behaviour from BEFORE a fix task had changed it. Examples:

- `doc/session/architecture.adoc` and `doc/session/threat-model.adoc` said the refresh goes through `TokenLifecycleManager.refresh`; after the DPoP fix the module calls `refreshBearer`.
- The PR description said "token-sheriff-client is unchanged" after commit 0c12479d added `refreshBearer` to it.
- `doc/LogMessages.adoc` and the class JavaDoc omitted an end cause and an exception that a later fix added.
- `doc/developer/test-impl-mapping.adoc` listed five coverage-gated session classes while the pom gated eight.
- SESSION-7 and the event JavaDoc stated reference uniqueness without the per-binding limit.

## Why it recurs

Fix tasks are scoped to the finding that triggered them. Nothing in the fix task asks "which sentences elsewhere state the behaviour I just changed". The functional review then finds them one round at a time, and each round costs a review cycle (the plan used five of five functional rounds).

## Corrective action

When a fix task changes behaviour, its task body should include a sweep: search the plan's documents, JavaDoc and the PR description for the old behaviour's key terms (method names, cause names, counts) and update them in the same commit. Treat a behaviour change as incomplete until the stated claims agree with it.

## Routing note

Routed by the orchestrator of epic client-framework-aspects (Token-Sheriff) on 2026-12-20 under its 2026-11-24 standing rule, from the plan's inbox message session-lifecycle-and-termination-001.md (PR #1009 in cuioss/TokenSheriff).
