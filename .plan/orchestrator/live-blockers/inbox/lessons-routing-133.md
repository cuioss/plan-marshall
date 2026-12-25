envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-25T14:36:40Z

# An owed build with planned test failures deadlocks the task chain

Severity: high (operator)
Bundle: plan-marshall (plan-marshall workflow, manage-tasks, phase-4-plan)

A plan split a contract change into implementation tasks and a later task that rewrites the tests they break. The last implementation task closed with `--verification-owed`, and the orchestrator ran the module tests for it. They failed on exactly the planned tests. The owed task therefore stayed open, the test task depends on it, and nothing could run. The plan continued only after a manual `finalize-step --verification-complete` override. One occurrence.

The sender's statement that no planned-failure exception is documented is wrong. The exception exists, but only for the leaf: it lets the implementation task close as `done` when the failing set is a subset of the tests the dependent task enumerates. The orchestrator's handling of a handed-back build does not mention it and sends every `error` to `verification-feedback` triage.

Evidence at 01f18ff13, under `marketplace/bundles/plan-marshall/skills/`:

- `phase-4-plan/standards/breaking-refactor-task-split.md:35-47`: the exception and its three conditions.
- `plan-marshall/workflow/execution.md:395`: the exception is named as the leaf's work.
- `plan-marshall/workflow/execution.md:443-444`: only `success` closes an owed task; `error` goes to triage.
- `manage-tasks/scripts/_cmd_step.py:506-534`: the hold stays until `--verification-complete`.

Read, not run. Whether the plan's test task enumerated the failing tests, as the exception requires, is not reported.

Requested: apply the same three conditions when the orchestrator evaluates a handed-back build, and close the owed task when they hold. A failure outside the enumerated set must still go to triage. As an alternative, plan the implementation task's verification so that the module-wide run belongs to the test task.

Source: `ui-extensibility-112`.
