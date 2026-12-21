envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:22Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-18, plan-marshall plan plan-18-tags-concept), inbox message plan-18-tags-concept-010, created 2026-12-10T12:52:38Z.

component=plan-marshall:phase-6-finalize
category=improvement

# Treat a CI-skipped Sonar analysis on docs-only PRs as not-applicable, not failed

## Context

For PR 140 of plan-18-tags-concept (documentation only), CI skipped the Sonar build, so Sonar reported no analysed
commit for the pull request. sonar-roundtrip recorded `outcome: failed` with "open-finding count at b46441c is unknown"
and raised an operator question; the operator answered "Accept unknown and merge".

## Root cause

sonar-roundtrip cannot tell "Sonar did not analyse because CI deliberately skipped the build for this footprint" from
"Sonar analysis is missing", and treats both as a failure that needs the operator.

## Proposed action

When the CI run shows the Sonar job skipped by the repository's change filter and the plan footprint holds no
analysable source, record sonar-roundtrip as not applicable (with the skip as evidence) instead of failing and asking.

## Evidence

- status.metadata.halts 6-finalize sonar-roundtrip: failed, escalate_ask, answered "Accept unknown and merge"
- aspect: chat_history_analysis - sonar-roundtrip loop-back recorded
