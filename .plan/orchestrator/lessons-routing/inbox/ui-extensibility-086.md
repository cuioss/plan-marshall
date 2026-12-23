envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:44Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-17 (plan plan-17-administration-views), candidate message 010.

Addendum: Same term in the routed messages `libraries-iteration-2-098` (text search only, not compared).

## Candidate lesson: Resolve the gate tier before closing a task so --verification-owed is never lost

- component: plan-marshall:execute-task
- category: bug
- confidence: high
- source: plan-retrospective of plan-17-administration-views

## Context

Two leaves of this plan closed a task whose per-task Maven quality gate had not run, without marking it owed. The envelope-1 leaf reported "TASK-2's last step was marked done before its checks ran, so the task closed without the flag that marks a build as still owed". The envelope-2 leaf reported "TASK-8 was marked done without the --verification-owed flag, because I closed it before resolving the gate's tier" and then chose not to hand the gate back, reasoning that the gate had passed at an earlier HEAD. In both cases the build-necessity decision and the orchestrator-tier resolution came after `mark-step-done`.

## Root cause

The execute-task step order lets the leaf close the last step before it resolves `execution_tier` for the per-task gate. Once the task is done, the owed hold cannot be attached, and the leaf improvises whether to hand back.

## Proposed action

In `plan-marshall:execute-task`, resolve the per-task gate's tier (and the build decision) before the final `mark-step-done`; when the tier is `orchestrator`, close the task only with `--verification-owed` and list the step in `pending_verify_steps`. Add a guard in `manage-tasks` that refuses to close a task whose verification list holds an orchestrator-tier step with neither a recorded result nor the owed flag. A leaf must not waive an owed gate on the strength of an earlier HEAD's pass.

## Evidence

- aspect: chat-history-analysis — envelope-1 hand-back ("Two things not done as specified", point 2) and envelope-2 hand-back ("Decisions for you", first bullet)
- aspect: execution-context-dispatch-audit — 5-execute execution log shows the verification triple run 5 times each, the end-of-phase sweep carrying what the per-task gates skipped
