envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:28Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-031, created 2026-12-11T14:51:16Z.

component=plan-marshall:phase-6-finalize
category=improvement
source=plan-retrospective (chat-history-analysis, request-result-alignment)

# Record owner decisions taken at finalize where reviewers can read them

## Context

At finalize the operator answered four questions through the question tool, among them a design decision: the
deadline lookup `dueNotifications(since, until)` follows the find rule of ADR-0010. The fix commit and ADR 0014
attributed this to the owner on 2026-12-11. The next functional review could find it neither in `request.md`
Clarifications nor in the decision log, graded the attribution as unverified, and said it would be blocking if the
owner had not decided it.

## Root cause

Operator answers in finalize are kept only in the chat; nothing writes them to the request or the decision log that
review dispatches read.

## Proposed action

When a finalize question settles scope or design, append the question and answer to `request.md` Clarifications
(dated) and log a decision entry before the next review dispatch.

## Evidence

- chat-history-analysis: operator decision at turn 1549 ("Follow the find rule")
- functional review at 0015375, advisory item 2: "Neither the request clarifications nor the decision log records this"
