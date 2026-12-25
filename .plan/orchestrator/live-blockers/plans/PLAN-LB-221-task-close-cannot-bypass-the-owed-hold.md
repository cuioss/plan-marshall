# PLAN-LB-221: A task cannot be closed past the owed-verification hold and the reversal gate

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-221.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

`manage-tasks update --status done` writes the status with no further check, so it closes a task whose verification is
still owed to the orchestrator and skips the reversal-verdict gate of the closing `finalize-step`. Two shipped documents
tell the leaf to use exactly that call. The execute document also puts the task-closing step before the verification, so
a leaf learns the execution tier too late to hold the task open. Source: `lessons-routing-128` (rev 1).

## Deliverables

1. Refuse `update --status done`. The verb returns a stated error code, writes nothing and names the closing
   `finalize-step` as the way to close. Settle at outline whether a caller exists that legitimately needs the write (the
   sweep below found none outside the two documents and three tests); if one does, route it through the same close checks
   instead of refusing. Consumer-visible fields with one criterion each: the error code, its message, and the task record
   after the refusal. The edges are a task with `verification_owed: true` (refused, still owed), a task with pending steps
   (refused), a task already `done` (stated answer, record unchanged), `--status done` beside another field such as
   `--title` (refused as a whole, nothing written) and every other status value (unchanged).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Correct the three tests that use the bypass as their setup. They reach "done without the closing call" through
   `cmd_update(... status='done')` to test the late `[OUTCOME]` emission. Build that state by writing the record, keep each
   assertion at full strength, and state the reason in the test.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester
3. Correct the documents. `execute-task/SKILL.md` and `execute-task-skills.md` stop naming `update --status done` and
   name the closing `finalize-step`. In `execute-task/SKILL.md` the execution tier is resolved BEFORE the task-closing
   `finalize-step`, so the leaf knows whether to pass `--verification-owed`; and the text states that a pass at an
   earlier HEAD does not discharge an owed gate. `manage-tasks/SKILL.md` states the refusal on the `update` row. A test
   pins that no shipped document tells a caller to close a task through `update`.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter

Done when: `update --status done` is refused with a stated code and leaves the record byte-identical for an owed task, a task with pending steps and a call that carries other fields, and every other status value behaves as it does today; the closing `finalize-step` is the only documented way to close a task, and a test fails when a shipped document names the bypass again; the execute document resolves the execution tier before the task-closing step and says that a pass at an earlier HEAD does not discharge an owed gate; the three setup tests keep their assertions at full strength; each new test fails without the change and has a matched control that differs in the one variable.

## Standing Constraints

- **No code review on this plan (operator instruction for this batch: "They all are to be run without code-review, so
  each pr needs the skip-bot-review").** The pull request is created with `--label skip-bot-review` in the `ci pr create`
  call itself, after `ci repo label ensure --label skip-bot-review`. The run triggers no reviewer, by comment or
  otherwise, waits for none, and starts no quota or stall recovery. The required-reviewer list is empty for this plan:
  `review-gate` is called WITHOUT `--required-reviewer`, and a missing bot review is not a gap and not a reason to ask.
  Everything else of the merge gate stays: the build gate, green required checks, the lane's own self-review, and
  `review-gate` reporting `merge_allowed: true`. A comment that a bot or a person posts anyway is handled as usual.
- The closing `finalize-step` itself (`_cmd_step.py`) is not changed; PLAN-LB-222 builds on it at the same time.
- A test is never deleted to make the change pass; one whose setup or assertion changes states the reason.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: `cmd_update` accepts `done` and assigns it with no owed or reversal check — read at
  `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_crud.py` § `cmd_update` (`:776-785`).
- OBSERVED: the hold and the reversal gate live in the closing `finalize-step` only — read at
  `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_cmd_step.py` (`:506-672`).
- OBSERVED: `execute-task/SKILL.md:177` tells the leaf to mark the task done via `update --status done`, while `:65-67` of
  the same file says the closing `finalize-step` refuses without a verdict; "Mark Step Complete" (`:111`) stands before
  "Run Verification" (`:128`).
- OBSERVED: `marketplace/bundles/plan-marshall/skills/ref-workflow-architecture/standards/execute-task-skills.md:184-191`
  carries the same call.
- OBSERVED: a search of `marketplace/bundles` and `.claude/skills` for `status done` finds no other `manage-tasks` caller,
  and a search of the manage-tasks tests finds three `cmd_update(... status='done')` calls
  (`test_manage_tasks_finalize_step.py:831`, `:859`, `:916`).
- HYPOTHESIS: `phase-5-execute/SKILL.md:950` and `execution.md:392`, which say to mark a task done or complete without
  naming a call, are followed through `finalize-step` — confirm/refute there (verify-at-outline). `execution.md` belongs
  to PLAN-LB-222; report a needed correction there in the landing message instead of editing it.
- Verify-first clause: reproduce the bypass of an owed task with a failing test before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_crud.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/ref-workflow-architecture/standards/execute-task-skills.md`
- OBSERVED: `test/plan-marshall/manage-tasks/test_manage_tasks_finalize_step.py`
- HYPOTHESIS: `test/plan-marshall/manage-tasks/test_manage_tasks_update_done_refused.py` — new file, absent today; the final name is settled at outline (verify-at-outline)

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none
- Adjacent to: PLAN-LB-222 (the owed close in `execution.md`) and PLAN-LB-226 (`_freshness_crosscheck.py` in the same
  skill); neither shares a file with this plan.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-221-task-close-cannot-bypass-the-owed-hold.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
