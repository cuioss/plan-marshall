# PLAN-LB-222: A handed-back build whose only failures are the planned ones closes the owed task

epic: live-blockers
workstream: WS-02

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-222.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

A breaking refactor is planned as an implementation task and a dependent test task, and the implementation task is
expected to leave the enumerated tests red. The leaf knows that exception. The orchestrator does not: when the build of
the implementation task is handed back, only `success` closes the owed task, so the planned red build goes to triage, the
task stays owed, and the test task that would turn it green never starts. Source: `lessons-routing-133`.

## Deliverables

1. Apply the planned-failure exception when the orchestrator evaluates a handed-back build. In the `error` row of the
   handed-back build table, before triage, the orchestrator tests the three boundary conditions of
   `breaking-refactor-task-split.md` section (c) against the owed task. When all three hold, it logs the planned-failure
   decision, closes the owed task through the same `finalize-step … --verification-complete` close (with the reversal
   verdict the close requires) and lets the test task start. When any of them does not hold, the build goes to triage as
   today. The conditions are cited, never restated. Consumer-visible fields with one criterion each: the state of the owed
   task, the decision-log line, and whether triage is dispatched. The edges are a failing set equal to the enumerated
   tests (closes), a strict subset (closes), one failure outside the set (triage), a compile or lint failure with no test
   identity (triage), a test task without a declared dependency (triage), no test task at all (triage) and a `timeout`,
   `killed` or `indeterminate` build (its own row, unchanged).
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
2. State in the exception's own section that it binds both evaluators, the leaf and the orchestrator, and that a build
   closed this way is not a green gate: the test task must still produce a green run, and the end-of-phase gate still
   needs its own successful build.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation
   - Persona: documenter
3. Pin the contract with a test over the two documents: the `error` row names the exception and cites its section, the
   section names both evaluators, and the close it names is the `--verification-complete` close. A behaviour test shows
   that an owed task closed by that call releases the dependent task in `manage-tasks next`.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester

Done when: The handed-back build table tells the orchestrator to test the three cited conditions before it triages a red build, and names the exact close call when they hold; a failure outside the enumerated set, a failure with no test identity, a missing dependency edge and a missing test task each still go to triage; the section that owns the exception names both evaluators and says that the closed build is not a green gate; a test fails when either document loses its half, and a behaviour test shows the dependent task becomes selectable after the owed close; each new test has a matched control that differs in the one variable.

## Standing Constraints

- **No code review on this plan (operator instruction for this batch: "They all are to be run without code-review, so
  each pr needs the skip-bot-review").** The pull request is created with `--label skip-bot-review` in the `ci pr create`
  call itself, after `ci repo label ensure --label skip-bot-review`. The run triggers no reviewer, by comment or
  otherwise, waits for none, and starts no quota or stall recovery. The required-reviewer list is empty for this plan:
  `review-gate` is called WITHOUT `--required-reviewer`, and a missing bot review is not a gap and not a reason to ask.
  Everything else of the merge gate stays: the build gate, green required checks, the lane's own self-review, and
  `review-gate` reporting `merge_allowed: true`. A comment that a bot or a person posts anyway is handled as usual.
- The exception stays narrow: it widens WHO may apply the three conditions, never the conditions.
- The closing `finalize-step` script is not changed. If the outline finds that the close cannot be made without a script
  change, stop and report it; `_tasks_crud.py` belongs to PLAN-LB-221.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: only the `success` row closes an owed task, and the `error` row routes to `verification-feedback` triage with no
  planned-failure test — read at `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md` (the
  handed-back build table, `:443-444`).
- OBSERVED: the exception and its three boundary conditions are written for phase-5-execute's own verification — read at
  `marketplace/bundles/plan-marshall/skills/phase-4-plan/standards/breaking-refactor-task-split.md` § (c) (`:35-47`).
- OBSERVED: an owed task stays `in_progress`, and `--verification-complete` closes it without asking for the build's
  verdict — read at `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_cmd_step.py` (`:506-534`, `:685-694`).
- HYPOTHESIS: `manage-tasks next` does not select the dependent test task while the implementation task is owed —
  confirm/refute at `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_query.py` (verify-at-outline;
  this is the deadlock itself, so reproduce it with a test first).
- HYPOTHESIS: the orchestrator can read the failing test identities from the routed result (`errors[]`) — confirm/refute
  against the structured errors of a routed build (verify-at-outline).
- Verify-first clause: if the dependent task IS selectable while the first is owed, the deadlock does not exist as
  reported; re-scope before editing.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-4-plan/standards/breaking-refactor-task-split.md`
- HYPOTHESIS: `test/plan-marshall/manage-tasks/test_owed_build_planned_failure.py` — new file, absent today; the final name is settled at outline (verify-at-outline)

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none
- Adjacent to: `marketplace/bundles/plan-marshall/skills/phase-5-execute/SKILL.md` § Step 11 carries the leaf's half of the
  exception and is READ, not changed. PLAN-LB-219's L3-1 (the owed-close recipe names no source for the decisions
  document) touches the neighbouring `success` row, is ungraded by the operator and is not part of this plan.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-222-owed-build-with-planned-failures-closes.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
