# PLAN-LB-176: `pre-push-quality-gate` cannot be marked done over a red build — `mark-step-done` consults the recorded build verdict

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for `/plan-marshall-runbook-lane` hand-off.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.
> Source: inbox message `lessons-routing-098` (operator-graded high), source lesson `2026-11-22-21-004`, plan `libraries-initial-implementation-054`.

## Objective

A truthful-signals defect. On the final round of one plan's PR, `finalize-step-simplify` and `pre-push-quality-gate` were logged `Completed (outcome=done)` one second apart, in the same second a build ended in BUILD FAILURE (1 error in 406 tests). The branch was pushed on that verdict. A re-run on the identical tree was green, so no broken code landed, but the gate passed on a red build. The re-fired steps logged no `Executing step` line.

`mark-step-done` (`cmd_mark_step_done` in `manage-status/scripts/_cmd_mark_step.py`) canonicalises the step key and records the outcome, but at HEAD it does not read the change-ledger's build row, so nothing ties the step's `done` outcome to the recorded build verdict for the current HEAD. The suspected cause is a chained command that never read the build TOON `status` before marking the step.

The outcome: `mark-step-done --step pre-push-quality-gate --outcome done` is refused unless the last build row for the current HEAD is `status: success`, with an explicit operator override, and a re-fired step always logs its `Executing step` line.

## Deliverables

1. The build-verdict tie. `cmd_mark_step_done` reads the change-ledger build row for the plan's current HEAD when the step is in the set of build-gated phase-6 steps (the manifest validation already names it, `_BUILD_EVIDENCE_PHASE_6_STEPS`, so the outline reuses that set and does not restate it) and the outcome is `done`. It refuses unless the row is `status: success`; an absent row, an unreadable row and a row for another HEAD are each refused with their own code, never read as a pass. An explicit operator override exists, is recorded on the step entry, and is never the default. The outline settles where the build row is read from (the change-ledger reader the executor already resolves) and how a refusal reaches the caller.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:manage-status, plan-marshall:manage-change-ledger
   - Persona: implementer
2. The re-fire trail. A re-fired build-gated step always logs its `Executing step` line, so a step closed without executing is distinguishable in the log. The outline names the call site that omits it today and reproduces the omission against the unfixed tree before changing it; if the omission does not reproduce at HEAD, this deliverable records that and is dropped, not invented.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:manage-logging
   - Persona: implementer
3. Tests pin it, written against the unfixed tree first: `done` over a red build row is refused; `done` over a green row for the current HEAD succeeds; a green row for an earlier HEAD, an absent row and an unreadable row are each refused; the operator override passes and is recorded; a step outside the build-gated set is unchanged. They extend the existing `test_mark_step_done*.py` fixtures, whichever file already holds the gated-step cases (the outline names it).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- An unknown verdict is never a pass: absent, unreadable and wrong-HEAD rows refuse exactly as a red row does.
- The override is explicit and recorded; no default path skips the check.
- Steps outside the build-gated set keep their current `mark-step-done` behaviour.
- Order inside the plan: reproduce at HEAD first (the gate code was not traced by the sender), then deliverable 1, 2, 3 written against the unfixed tree.
- No change under `.plan/orchestrator/` other than the plan's own inbox message.
- Scope-bloat note: three deliverables, well under the presumptive-split guard.

## Claim Labels

- OBSERVED (re-read at `origin/main` bb32dd156 on 2026-11-28): `_cmd_mark_step.py` contains no build-row or build-verdict read; its only evidence reads are step-key canonicalisation and the head-at-completion anchor (confidence 80 that no check exists elsewhere on the `mark-step-done` path).
- OBSERVED: `_manifest_validation.py:1008-1012` already names the phase-6 steps that gate on `kind=build` evidence, with `pre-push-quality-gate` its sole member.
- HYPOTHESIS: the push-time gate (`_push_gate.py`) does not catch the same defect, because it consults the recorded head of the step and not the build verdict (verify-at-outline).
- HYPOTHESIS: the missing `Executing step` line on a re-fire is a call-site omission in a finalize dispatcher and not in `mark-step-done` (verify-at-outline).
- Verify-first clause: the outline settles (a) where the change-ledger build row is read from; (b) whether `check` of the ledger's last build already exposes a HEAD-keyed verdict; (c) which dispatcher omits the `Executing step` line.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py`
- OBSERVED: `test/plan-marshall/manage-status/test_mark_step_done.py`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/ci_verify.py`

## Dependencies and Sequencing

- Depends on: none.
- Overlaps with: none staged or running; every earlier queue row is shipped.
- Adjacent to: `_push_gate.py` and `manage-change-ledger`, which the outline reads and edits only if the build-row read belongs there.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-176-mark-step-done-build-verdict.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates and edits NO file under `.plan/orchestrator/` other than its own `inbox/{sender}-{seq}` message.
