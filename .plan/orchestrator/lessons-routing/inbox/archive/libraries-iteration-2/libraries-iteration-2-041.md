envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:28Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-033, created 2026-12-11T14:51:18Z.

component=plan-marshall:workflow-integration-git
category=bug
source=plan-retrospective (permission-prompt-analysis, chat-history-analysis, work.log)

# Stop the commit when its message-file write fails

## Context

Commit c23afd3 carries the subject of the previous commit f3d5be6. The work log (11:46:29Z) says the message file
write was refused and the commit ran anyway. Three reviewers graded the commit message as a false self-report in later
rounds, and the stale log warning needed a correction entry.

## Root cause

The commit flow reads a fixed message file; when the new message cannot be written, the old file is still there and
the commit uses it.

## Proposed action

Write the message to a unique file per commit (or delete it after each commit) and refuse to commit when the write
did not succeed.

## Evidence

- permission-prompt-analysis: 1 refused Write for the commit message file
- functional review A5 and code review notes: c23afd3 message describes the previous commit
