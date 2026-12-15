envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T11:29:01Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan plan-05-timestamp-leftovers, PR 136), inbox message plan-05-timestamp-leftovers-004.

component=plan-marshall:phase-3-outline
category=improvement
confidence=high
source=plan-retrospective

# Put the log catalogue in the mutation set when a fix reuses an existing log record

## Context

PLAN-05 (plan-05-timestamp-leftovers) added a new failure path in git-timestamp (`CLIENT_UNAVAILABLE`, returned without contacting the authority) that logs the existing record `GIT_TIMESTAMP-100`. The outline declared `GitTimestampLogMessages.java` and `doc/LogMessages.adoc` as read-only survey files with the note "unchanged; the catalogue is not touched". The first code-review round found that both still described `GIT_TIMESTAMP-100` as "authority could not be reached" and fixed them, so two realized paths fell outside the declared mutation set.

## Root cause

The outline traced the new result outcome into `usage.adoc` and `design.adoc`, but not into the log catalogue that documents every place a reused log record fires.

## Proposed action

In the outline's change-per-file pass, when a deliverable adds a code path that emits an existing `LogRecord`, list the log holder and its catalogue (`LogMessages.adoc`) as files to change, or state why the record text stays correct. Related, not a duplicate: candidate-lesson plan-05-timestamp-leftovers-001 covers listing every cause of an outcome in the usage guide.

## Evidence

- request-result-alignment: 2 realized-but-undeclared paths, both declared "unchanged" in D2
- manifest-decisions: declared_vs_realized_set fail, references_only = GitTimestampLogMessages.java, LogMessages.adoc
- logging-gap-analysis: neither path carries an [ARTIFACT] line; changed by the code-review fix round
- chat transcript: code-review author finding 1, "Contract and doc drift" on LogMessages.adoc:36-37 and GitTimestampLogMessages.java:70
