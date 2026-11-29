# PLAN-LB-182: A `done` re-stamp of `pre-push-quality-gate` never passes over a red build, and the build-verdict override carries operator provenance

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for `/plan-marshall-runbook-lane` hand-off.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.
> Source: the layer-3 analysis of PLAN-LB-176 (`landings/PLAN-LB-176.md`, PR #2054, merge `631fe238d`), findings L1-3, L3-1 to L3-4 and L3-6, staged on the operator's word.

## Objective

PLAN-LB-176 tied `mark-step-done --outcome done` on a build-gated step to the recorded build verdict, and its own incident (a `pre-push-quality-gate` marked `done` in the second a build failed) is not closed. The tie carries an exemption for a re-stamp that fails open.

In `cmd_mark_step_done` (`manage-status/scripts/_cmd_mark_step.py`), `is_restamp` is set from a prior `done` record alone (around `:1033`), and any `build_verdict_other_head` refusal is admitted on a re-stamp (around `:1079-1080`) without reading the newest build row's status. That status is carried by the row reader (around `:553`) and never consulted. The trigger is a step already recorded `done`, a red build at one tree, any later change to the tree (a commit of the same content, an edit, a new untracked file), then `mark-step-done --outcome done` with no override. `done` is recorded, `head_at_completion` moves, and the push gate passes it, because `_push_gate.py` passes on an absent or matching head and never reads the verdict. The code comment above the exemption states the opposite. No test covers it.

Four companion defects sit on the same tie: the override flag takes any non-blank text with no operator provenance; a `skipped` outcome bypasses the tie and the push gate passes it; a build row whose tree-hash capture failed never matches, so an earlier green row decides; and three statements (`manage-status/SKILL.md:452`, the `_cmd_mark_step.py:145` docstring, the `other_head` diagnostic's `log_file`) say more than the code does.

The outcome: a re-stamp is admitted only when the newest build row is not red, an unreadable or hashless row refuses, the override cannot be supplied by a leaf alone, and the docs state what the code does.

## Deliverables

1. The re-stamp exemption fails closed. A `build_verdict_other_head` refusal is admitted on a re-stamp only when the newest build row for the step's scope carries `status: success`; a red, unreadable or status-less newest row refuses with its own code. The outline settles why the exemption exists (item 5f of the finalize dispatcher re-stamps `head_at_completion` at a commit no build observed) and keeps that legitimate flow working with a green newest row. It reproduces the trigger above against the unfixed tree first, and rewrites the comment so it states the rule the code enforces.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:manage-status, plan-marshall:manage-change-ledger
   - Persona: implementer
2. The override carries operator provenance. `--build-verdict-override` is accepted only with the same operator-answer provenance that the merge-authorization override requires, and the provenance is recorded on the step entry beside the reason. The outline reads the merge-authorization override (`manage-status.py`, the flag's neighbours) and reuses its mechanism; it invents no second one. A leaf that retries with free text after a refusal gets a refusal naming the missing provenance.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:manage-status
   - Persona: implementer
3. The remaining tie gaps close. A `skipped` outcome on a build-gated step is held to the same tie as `done` (the outline settles whether `skipped` over a red build refuses or is recorded with a distinct code, and reads `_push_gate.py:109-121` to confirm what the gate then does); a build row without a tree hash is read as unknown and refuses rather than yielding to an earlier green row; the `other_head` diagnostic carries the `log_file` its narrative promises, or the narrative stops promising it.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:manage-status
   - Persona: implementer
4. The documentation states what the code does. `manage-status/SKILL.md` (the tie paragraph near `:452`) and the `_cmd_mark_step.py` docstring near `:145` name the strict reader the code uses (`read_entries_strict`), the scope the newest row is taken from, and the exact refusal codes, including those of deliverables 1 to 3. The outline checks the freshness-gate predicate claim against `_push_gate.py` and states only what holds.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, plan-marshall:manage-status
   - Persona: documenter
5. Tests pin all of it, written against the unfixed tree first so each fails there: a re-stamp over a red newest row at another tree refuses; a re-stamp over a green newest row at another tree is admitted; a re-stamp over an unreadable newest row refuses; the override without provenance refuses and with it is recorded; `skipped` over a red build follows the settled rule; a hashless red row refuses. They extend `test_mark_step_done_build_verdict.py` and its shared fixtures, and add a positive-control case for each refusal.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- An unknown verdict is never a pass: red, unreadable, hashless and status-less newest rows refuse exactly as a red row at the current tree does.
- The legitimate item-5f re-stamp (a green newest row, head moved) keeps working; the outline proves it with a test and does not remove the exemption wholesale.
- The override stays explicit, recorded and never the default; its provenance is the existing mechanism's, not a new one.
- Steps outside the build-gated set keep their current `mark-step-done` behaviour.
- Order inside the plan: reproduce the trigger at HEAD first (the real arm order of the finalize dispatcher was not run-verified by the analysis), then deliverables 1 to 4 with deliverable 5 written against the unfixed tree.
- `mark-step-done --build-verdict-override` is an existing flag whose accepted inputs narrow; the outline records every in-repo caller of the flag (the dispatcher prose, `pre-push-quality-gate.md`) and corrects each in the same change.
- No change under `.plan/orchestrator/` other than the plan's own inbox message.
- Scope-bloat note: five deliverables, under the presumptive-split guard of about six; one tie, one file family.

## Claim Labels

- OBSERVED (re-read by the orchestrator at `main` `75f935258` on 2026-11-29): `_cmd_mark_step.py:1017-1033` sets the exemption from a prior `done` record and `:1079-1080` admits any `build_verdict_other_head` refusal on a re-stamp; the newest row's status is carried at `:553` and not consulted.
- OBSERVED: `_push_gate.py:109-121` passes on an absent or matching head and never reads a build verdict.
- OBSERVED: `manage-status.py:534-552` accepts any non-blank `--build-verdict-override` text with no provenance.
- OBSERVED: `_cmd_mark_step.py:1028` ties only `--outcome done`; `:542` skips a row with no worktree hash.
- LEAD (reported by the analysis leaf, not re-read): `_ledger_core.py:166-180` — a torn final line or a non-UTF-8 byte; the strict reader still skips malformed lines and a non-UTF-8 byte raises instead of returning a coded refusal. The outline reads it and includes the fix if it holds, or records that it does not.
- HYPOTHESIS: the finalize dispatcher's real arm order produces the blocker's input at runtime (verify-at-outline by reproduction; only a run can show it).
- Verify-first clause: the outline settles (a) the trigger reproduces at HEAD; (b) the provenance mechanism of the merge-authorization override; (c) `skipped` semantics at the push gate; (d) the callers of `--build-verdict-override`.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/manage-status.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md`
- OBSERVED: `test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/pre-push-quality-gate.md` and `marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md` (override callers, named at outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_ledger_core.py` (the strict reader's non-UTF-8 behaviour)

## Dependencies and Sequencing

- Depends on: PLAN-LB-176 (shipped, #2054).
- Overlaps with: none staged or running. PLAN-LB-179 (running) edits the review-wait surface (`automatic-review`), which this plan does not touch; PLAN-LB-178 and PLAN-LB-181 are disjoint.
- Ordering: to be launched ahead of PLAN-LB-178 and PLAN-LB-181 on the operator's word.
- Adjacent to: `_push_gate.py` (read, edited only if the outline finds the gate must read the verdict), `worktree_sha.py`, `manage-change-ledger` (read).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-182-mark-step-done-restamp-fails-closed.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates and edits NO file under `.plan/orchestrator/` other than its own `inbox/{sender}-{seq}` message.
