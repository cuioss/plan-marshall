envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:25Z

component=plan-marshall:workflow-integration-git
category=improvement

# git-workflow commit with nothing staged fails with a bare exit 1

`git-workflow commit` with nothing staged should return a structured `nothing_staged` error that names the unstaged files of the plan task, or stage the task's recorded artifacts; a bare exit 1 sends the caller to guess.

## What happened

In plan plan-10-client-and-cache-residuals the TASK-22 per-deliverable commit, `git-workflow commit --plan-id ... --message-file ...`, failed with exit 1 at 12:15:29Z; the plan's work log records it (`logs/work.log:654`, read by the orchestrator): "commit failed: exit_code=1, args={--plan-id, --message-file} (nothing staged; retrying after git add of the task files)". It worked after a manual `git add`. The leaf had expected the verb to stage the files the task wrote itself.

## Why it matters

- A bare exit 1 reads as a tooling fault; the cause (an empty index) is only visible to a caller that already suspects it.
- The same step is a commit nobody had a chance to review, because the failure is the signal that the index was empty.

## Rule

- With an empty index the verb returns a structured `nothing_staged` error that names the unstaged files the plan's task wrote, or it stages the task's recorded artifacts when the caller asks it to.

## Context

- Component: `plan-marshall:workflow-integration-git` (`git-workflow commit`).
- Source: inbox message plan-10-client-and-cache-residuals-006 of epic api-sheriff-seams, 2026-11-18 (its other half, the version skew, is folded into lesson 2026-11-18-12-002). The orchestrator read the work-log line; the verb's source was not read for its empty-index handling.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-18-13-005` (created 2026-11-18, status active); removed there once this message is on main.
