envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:29Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-036, created 2026-12-11T14:51:22Z.

component=plan-marshall:phase-6-finalize
category=improvement
source=plan-retrospective (status halts, work.log, chat-history-analysis)

# Decide sonar-roundtrip for a change CI does not scan

## Context

sonar-roundtrip failed twice with "sonar new-code count undecidable: marker undecidable" and was finally skipped on
the operator's selection. The change held only documents, and CI skipped `build / sonar-build` for it, so no analysis
for the head existed to read.

## Root cause

sonar-roundtrip waits for a new-code analysis of the head without checking whether CI ran the Sonar job for this
change type; the absent analysis surfaces as undecidable and forces an operator question.

## Proposed action

When the CI run for the head skipped the Sonar job (or the footprint holds no file Sonar analyses), record the step as
not applicable with that reason instead of failing on an undecidable marker.

## Evidence

- status.metadata.halts.6-finalize.sonar-roundtrip: outcome failed, reason marker undecidable (two failed firings)
- operator decision turn 1315: "Sonar returned no result ... CI skipped the Java 21, 25 and 27 build because only documents changed"
