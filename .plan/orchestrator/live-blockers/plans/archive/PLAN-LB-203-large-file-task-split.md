# PLAN-LB-203: Split a task that edits a very large file by method or region batch

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-203-large-file-task-split.md` and is queued as one row file, `queue/PLAN-LB-203.json`, in
> the epic ledger. The orchestrator EMITS the command below; it never launches the plan inline.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

Phase-4 task planning has no rule to split a task that edits a very large file by method or region batch. One task
over a file of about 10,000 lines exhausted its envelope twice, and the planner's only sizing signals are the token
based 10K dispatch rule and the cost-sizing consultation. This plan adds a file-size split rule at task-planning time
and makes the partial-envelope failure a recognised, named cause rather than an opaque error.

## Deliverables

1. Add a task-split standard to `phase-4-plan`: when a task's target file exceeds a stated line count, the planner
   splits the task into batches by method or region, each batch a task of its own with a declared, disjoint region and
   a `depends_on` link where order matters. The standard states the threshold once, how the planner measures the
   file, and what a batch's region declaration looks like. The planning workflow links the standard at the step that
   creates tasks.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
2. Extend the cost-sizing consultation in `cost-sizing.md` so a task over a large file is treated by the split rule
   first, and the mechanical size score is no longer the only signal for it.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
3. Name the failure: record in the execute-phase recovery standard that an envelope exhaustion on a task over a large
   file is classified as `partial_envelope` with the batch remedy, instead of an opaque error.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter

## Standing Constraints

- The threshold is stated in one place and cross-referenced from the other two, never repeated.
- The split rule applies at planning time; it adds no runtime check to the task runner.
- The documentation keeps the existing section anchors the other skills link to.

## Claim Labels

- OBSERVED: the only "10K" reference in `marketplace/bundles/plan-marshall/skills/phase-4-plan/SKILL.md` (line 176)
  is the Dispatch Granularity token rule; it does not size a task by edited-file lines or methods.
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-4-plan/standards/cost-sizing.md` line 104 names
  "unusually large files" only as a case for the consultation contract; no method-batch split exists for an edit task.
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/recovery.md` is where envelope
  failure causes are classified — confirm/refute by reading it (verify-at-outline).
- Verify-first clause: settle at outline the threshold value against the observed instance (a file of about 10,000
  lines exhausted two envelopes) and against the repository's own largest files; a refutation re-scopes the number.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-4-plan/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-4-plan/standards/cost-sizing.md`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/recovery.md` (verify-at-outline)

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: PLAN-LB-202 reads the phase-5-execute standards directory but edits `standards/workflow.md`, a
  different file from this plan's `standards/recovery.md`.
- Adjacent to: `marketplace/bundles/plan-marshall/skills/phase-4-plan/standards/breaking-refactor-task-split.md` is the
  sibling split standard; it is cross-referenced and left unchanged.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-203-large-file-task-split.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
