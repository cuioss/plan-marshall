envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:29Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-035, created 2026-12-11T14:51:21Z.

component=plan-marshall:phase-6-finalize
category=bug
source=plan-retrospective (work.log, resolve-workflow)

# Dispatch plan-retrospective with a notation resolve-workflow accepts

## Context

The finalize dispatcher sent the retrospective with `workflow=plan-marshall:plan-retrospective` (work.log 14:47:36Z).
`extension_api resolve-workflow` rejects that form with `workflow_not_found`: a workflow notation must be
`{bundle}:{skill}/{relative path}.md`. The leaf had to retry with `plan-marshall:plan-retrospective/SKILL.md`.

## Root cause

The dispatch site for the post-run-review retrospective builds the notation from the step name alone, while
lessons-capture is dispatched with a full path.

## Proposed action

Dispatch the retrospective as `plan-marshall:plan-retrospective/SKILL.md`, or let resolve-workflow map a bare
`{bundle}:{skill}` to its SKILL.md.

## Evidence

- work.log line 284: DISPATCH ... workflow=plan-marshall:plan-retrospective
- resolve-workflow: status error, workflow_not_found, "a workflow notation must be {bundle}:{skill}/{relative path}.md"
