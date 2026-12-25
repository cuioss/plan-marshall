# PLAN-LB-224: The re-fire waiver the merge gate asks for can be recorded

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-224.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

When HEAD moved after the reviews, the merge gate refuses and tells the operator to record a waiver with
`loop-back close --waive-refire` at the candidate head. That call is refused with `close_head_not_validated`, because it
also closes a step and a close must name the head that step was validated at. So the remedy the gate names cannot be
carried out in exactly the case it is named for. The head check is deliberate and stays; the waiver gets a route of its
own. Source: `lessons-routing-130`, the open half of `lessons-routing-060`.

## Deliverables

1. Add a waiver verb beside `loop-back close` that records the operator's re-fire waiver and closes nothing. It takes the
   plan, one or more steps, the full candidate head and a rationale, requires each step to hold a `done` record, stamps
   `refire_waiver = {head, basis}` through the existing writer, and logs the operator's decision. It resolves no finding,
   changes no outcome and moves no `head_at_completion`. Everything is validated before the first write. Consumer-visible
   fields with one criterion each: `waived_steps`, the refusals, the stamped `head` and `basis`, and the unchanged step
   record. The edges are a step validated at an earlier head (waived), a step with no `done` record (refused), a mixed list
   (refused as a whole), a head that is not the full SHA of the current worktree HEAD (refused), a blank rationale
   (refused), a repeated call (idempotent) and a status guard that times out (reported, nothing written).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Make the merge gate name that verb. The refusal message in `pre_merge_gate.py` and the remedy text in
   `branch-cleanup.md` name the new call; a test takes the command the message names, runs it on a plan whose reviews were
   validated at an earlier head, and shows the gate then admits the merge at that head and refuses it at the next one.
   `loop-back close --waive-refire` keeps working as it does today, and its head check keeps its code and its tests.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: implementer
3. Document the verb in `manage-status/SKILL.md` where `loop-back close` and the waiver are documented: its arguments, its
   refusals, and when to use it instead of a close.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter

Done when: An operator can waive the re-fire of a step validated at an earlier head at the current head with one call, that call changes nothing in the step's record but the waiver, and the merge gate then admits the candidate at that head and refuses it once HEAD moves again; the command the gate's message names is the one that works, shown by a test that runs it; a close at a head the step was not validated at is still refused with `close_head_not_validated`; each edge has a test, each test of a changed behaviour fails without the change, and each has a matched control that differs in the one variable (a control and a pin of unchanged behaviour pass before the change too).

## Standing Constraints

- **No code review on this plan (operator instruction for this batch: "They all are to be run without code-review, so
  each pr needs the skip-bot-review").** The pull request is created with `--label skip-bot-review` in the `ci pr create`
  call itself, after `ci repo label ensure --label skip-bot-review`. The run triggers no reviewer, by comment or
  otherwise, waits for none, and starts no quota or stall recovery. The required-reviewer list is empty for this plan:
  `review-gate` is called WITHOUT `--required-reviewer`, and a missing bot review is not a gap and not a reason to ask.
  Everything else of the merge gate stays: the build gate, green required checks, the lane's own self-review, and
  `review-gate` reporting `merge_allowed: true`. A comment that a bot or a person posts anyway is handled as usual.
- The refusal `close_head_not_validated` came deliberately with 3f2d3ab0a (#1925) and is not weakened.
- A waiver is the operator's decision: the verb's documentation says that a run records it only on the operator's answer,
  and it holds for one head alone.
- `_cmd_mark_step.py` is not changed; its waiver writer is used as it is.
- `loop-back close` keeps its exemption from the review-round check. PLAN-LB-223 (#2182, on `main`) refuses a review
  step's `done` without a closing round and recognises the operator's close by its route: the namespace
  `cmd_loop_back_close` builds itself carries no `func` (`_review_round_tie.py` § `is_operator_close`). An edit in
  `_cmd_loop_back.py` that forwards the parser's own namespace would end that exemption. The new verb records no `done`,
  so it needs none.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: `loop-back close` compares `--head` with the head of the step's last record and refuses before it reads the
  waiver list — read at `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py` §
  `cmd_loop_back_close` (`:883-901`).
- OBSERVED: the merge gate's refusal names `loop-back close --waive-refire` at the candidate head as the remedy and
  honours a waiver only at the head it names — read at
  `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/pre_merge_gate.py` (`:625-657`).
- OBSERVED: the waiver stamp is one locked update that needs no step close — read at `_cmd_loop_back.py` §
  `_stamp_refire_waivers` (`:804-850`).
- OBSERVED: the two readers of the waiver are enumerated by
  `test/plan-marshall/manage-status/test_refire_waiver_readers.py`; the new verb writes the key and adds no reader.
- HYPOTHESIS: a new verb name reaches the installed executor only after its regeneration — confirm/refute at the
  executor's embedded argument surface (verify-at-outline), and say so in the landing message.
- Verify-first clause: reproduce the refused remedy with a failing test before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/manage-status.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/pre_merge_gate.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup.md`
- HYPOTHESIS: `test/plan-marshall/manage-status/test_loop_back_waive_refire.py` — new file, absent today; the final name is settled at outline (verify-at-outline)
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_lb55_merge_head_binding.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none in flight. PLAN-LB-223, which shared `manage-status/SKILL.md`, is merged.
- Adjacent to: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md` describes the waiver and is not
  changed; its text stays true, because the record and its readers do not change.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-224-refire-waiver-has-its-own-route.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
