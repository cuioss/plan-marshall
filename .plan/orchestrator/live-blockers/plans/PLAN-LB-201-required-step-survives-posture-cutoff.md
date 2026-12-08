# PLAN-LB-201: A step the Done-when requires survives the posture cutoff

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-201-required-step-survives-posture-cutoff.md` and is queued as one row file,
> `queue/PLAN-LB-201.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

The execution manifest prunes `phase_6.steps` by posture tier after ceremony selection, without reading the plan's
success criteria or Done-when. A finalize step the plan's Done-when requires can therefore be dropped by
`execution_profile` alone, and the drop is only a warning, so a required gate is absent while the plan proceeds. This
plan makes a step named by a criterion immune to the posture cutoff, or turns its drop into a blocking finding that
names the criterion.

## Deliverables

1. Before the lane resolution result is applied in compose, read the plan's declared criteria and Done-when text and
   identify every `phase_6` step they name. A named step that the lane resolution would drop is KEPT at its class
   default tier, and the compose result records which criterion kept it, in the same decision-line channel the drop
   warnings use. Consumer-visible fields to enumerate with one verification criterion each: the kept step list, the
   `lane_warnings` entry for the neutralised drop, and the edges no criterion names the step, the criterion names a
   step the profile already keeps, the criterion names a step the profile drops, and the criteria are absent or
   unreadable (which must fail closed, not pass as "names nothing").
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: implementer
2. Tests covering each edge above through the compose entry point, and the SKILL.md statement of the rule next to the
   existing immunity rule for the mandatory finalize floor.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: module-tester

## Standing Constraints

- A step is matched to a criterion by its registered step identity, never by a free-text guess; a criterion text the
  matcher cannot read is reported as unreadable and treated as "may name the step", so the step is kept.
- The rule reuses the existing immunity mechanism for the mandatory finalize floor rather than adding a second one.
- A neutralised drop is visible in the compose output; it is never silent.

## Claim Labels

- OBSERVED: the lane resolution runs after ceremony selection and replaces `phase_6.steps` with the kept list — read
  at `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/manage-execution-manifest.py`
  lines 2908-2912.
- OBSERVED: the drop is reported on the `lane_warnings` channel, not as a failure — read at the same file, lines
  2914-2930.
- OBSERVED: no read of the plan's success criteria or Done-when exists on this path.
- HYPOTHESIS: the criteria text is reachable from compose through the solution-outline criteria snapshot —
  confirm/refute at `marketplace/bundles/plan-marshall/skills/manage-solution-outline/scripts/_criteria_snapshot.py`
  (verify-at-outline).
- Verify-first clause: settle at outline which criteria source compose may read at the moment it runs (the snapshot
  is frozen later in some flows); a refutation loops back to re-scope the read.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/manage-execution-manifest.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/SKILL.md`
- HYPOTHESIS: `test/plan-marshall/manage-execution-manifest/test_manage_execution_manifest_compose_lanes.py` (verify-at-outline)

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none
- Adjacent to: `marketplace/bundles/plan-marshall/skills/manage-solution-outline/scripts/_criteria_snapshot.py` is
  read, not changed.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-201-required-step-survives-posture-cutoff.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
