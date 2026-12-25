envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:44Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-17 (plan plan-17-administration-views), candidate message 011.

Addendum: Same term in the routed messages `libraries-iteration-2-095` (text search only, not compared).

## Candidate lesson: Forbid a leaf from backgrounding a build-server wait it needs the result of

- component: plan-marshall:execute-task
- category: anti-pattern
- confidence: medium
- source: plan-retrospective of plan-17-administration-views

## Context

The envelope-1 leaf of this plan submitted the per-task quality gate to the build server, then stopped with that wait still running as its own background work. The harness reported "Agent is waiting on its own background work" with an interim result, and the leaf later delivered the same hand-back twice. The hand-back itself said the job had been queued for 881 s and asked the orchestrator to collect it with `build_server wait --job-id ...`.

## Root cause

The leaf treated the build-server wait as fire-and-forget although its outcome decides whether TASK-1 is verified. The execution-context contract allows `run_in_background` in a leaf only for work whose result no later step needs; the queue delay made the backgrounded wait look attractive.

## Proposed action

In `plan-marshall:execute-task` (and the build-server-client usage notes for leaves), state that a leaf either waits synchronously within the resolved Bash ceiling or hands the job back as `pending_verify_steps` with its `job_id` and returns at once — never both, and never with the wait left running in the background. Add the duplicate-hand-back symptom to the orchestrator's return classification so a second identical hand-back is ignored rather than processed twice.

## Evidence

- aspect: chat-history-analysis — task-notification for agent a99aad23af80b354c: "is waiting on its own background work", followed by two identical hand-backs (commit cd2dfc6, job d436ec0e...)
- aspect: log-analysis — 5-execute boundary row at 23:47 recorded for that return
