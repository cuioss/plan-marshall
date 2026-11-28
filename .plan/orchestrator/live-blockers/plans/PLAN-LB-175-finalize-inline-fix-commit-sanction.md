# PLAN-LB-175: A finalize inline-fix source commit obtains its sanction — the commit gate names the ids it accepts and the triage dispatches carry the owning step id

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for `/plan-marshall-runbook-lane` hand-off.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.
> Source: inbox message `lessons-routing-096` (operator-graded high), six recurrence sources across three repositories.

## Objective

The 6-finalize source-commit gate in `git-workflow.py` refuses a source-tree commit with `no_sanction` unless the commit is sanctioned by one of three routes: a loop-back fix task, `--step` naming a composed manifest step id, or a section-6 record. The `--step` route is an exact membership test (`step in manifest_steps`, line 533) with no normalisation, so `plan-marshall:automatic-review` never matches the bare manifest id `automatic-review`. The refusal at lines 564-581 names the three routes but not the ids it would accept. The triage and functional-review-correction inline-fix dispatches are given no owning step id at all, so the commit is refused and the caller improvises one of the routes.

The outcome: a triage or review-correction inline fix commits under the step that owns it without improvisation, a bundle-prefixed step id resolves to the same sanction as the bare one, and a refusal that remains necessary names the ids it would have accepted.

## Deliverables

1. The gate normalises and names. `evaluate_source_commit_gate` in `git-workflow.py` compares the canonical form of `step` against the canonical form of every manifest step (the marketplace already owns `canonicalize_step_key`; the outline reuses it rather than adding a second normaliser), so `bundle:step` and the bare id sanction identically. The `no_sanction` refusal carries the accepted ids as structured data (the canonical manifest steps) beside the three routes, never only in prose.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:workflow-integration-git
   - Persona: implementer
2. The dispatches forward the owning step id. The unified-triage, functional-review-correction and verification-feedback inline-fix dispatches pass the owning manifest step id into the commit call as `--step`, and `triage.md` and `verification-feedback.md` document the sanction before the commit call. The outline reads each dispatch site in `phase-6-finalize` and the two workflow docs, and records which dispatch owns which step id so no dispatch is left unforwarded and none forwards a step that is not in the plan's manifest.
   - Skills: plan-marshall:ref-code-quality, plan-marshall:phase-6-finalize, pm-documents:ref-documentation
   - Persona: implementer
3. Tests pin both halves, written against the unfixed tree first: a prefixed step id and the bare id sanction the same commit; a step not in the manifest is still refused with `no_sanction`, now carrying the accepted ids; the existing three-route behaviour is unchanged; and the forwarding is asserted at each dispatch site that the outline names. They extend `test_source_commit_gate_commit_path.py` in the existing fixture style.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- The guard stays deliberate: a commit with no sanction by any route is still refused. This plan widens what resolves to a sanction and improves what the refusal says; it never turns the refusal into a pass.
- No second normaliser: the existing step-key canonicalisation is reused.
- Order inside the plan: deliverable 1, then 2, then 3 written against the unfixed tree.
- No change under `.plan/orchestrator/` other than the plan's own inbox message.
- Scope-bloat note: three deliverables, well under the presumptive-split guard.

## Claim Labels

- OBSERVED (re-read at `origin/main` bb32dd156 on 2026-11-28): `git-workflow.py:533` is `if step and manifest_steps and step in manifest_steps:` with no canonicalisation of either side, and `:571` returns `reason: no_sanction` (confidence 90).
- OBSERVED: `_cmd_mark_step.py` already canonicalises with `canonicalize_step_key`, so the helper exists and is importable from the marketplace's shared scripts (confidence 85 that it is reachable from `git-workflow.py` without a new cross-skill import).
- HYPOTHESIS: no dispatch in `triage.md`, `verification-feedback.md` or the functional-review-correction path forwards the owning step id (drafting-leaf reading from the message, not re-read; verify-at-outline).
- HYPOTHESIS: each of the three dispatches has exactly one owning manifest step (verify-at-outline).
- Verify-first clause: the outline settles (a) whether `canonicalize_step_key` is importable from `git-workflow.py` without widening a dependency; (b) which step id each dispatch owns; (c) whether `evaluate_source_commit_gate` has other callers that read the refusal shape.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/git-workflow.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/triage.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/verification-feedback.md`
- OBSERVED: `test/plan-marshall/workflow-integration-git/test_source_commit_gate_commit_path.py`

## Dependencies and Sequencing

- Depends on: none.
- Overlaps with: none staged or running; every earlier queue row is shipped.
- Adjacent to: `_step_key_canonical.py` (read, not edited) and the functional-review-correction path in `phase-6-finalize`, which the outline reads to place the forwarding.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-175-finalize-inline-fix-commit-sanction.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates and edits NO file under `.plan/orchestrator/` other than its own `inbox/{sender}-{seq}` message.
