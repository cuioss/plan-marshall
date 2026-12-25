# PLAN-LB-223: A review step is recorded done only for a head a closing review round examined

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-223.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

After a commit moves HEAD, `functional-review` or `code-review` can be stamped `done` at the new head without having run:
`mark-step-done` checks that the head exists and is supplied, never that the review examined it. The merge gate then reads
the stamp as a validated head. This plan ties the `done` of the two review steps to the review's own recorded round.
Source: `lessons-routing-129`.

## Deliverables

1. Record the round. `review_support validate` is the call that computes `may_close` for both review kinds. When it
   answers for a round, it records in the plan status the review kind, the head the round graded, `may_close` and the
   digest of the file it graded. A later round of the same kind replaces the record. Consumer-visible fields with one
   criterion each: the recorded kind, head, `may_close` and digest, and the payload field that says whether the record
   landed. The edges are a round that may close, a round that may not, a call without a verifier answer (never recorded as
   closing), an unresolvable head (recorded as unknown, never as the current one) and a status record that cannot be
   written (reported, never silent).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Require the round. `mark-step-done --outcome done` for the two review steps is refused with a stated code, and writes
   nothing, unless the recorded round of that kind has `may_close: true` and the same head as `--head-at-completion`. Put
   the check in its own new module and call it from one place, because PLAN-LB-226 reads the same script's build-verdict
   part. The edges are a round at this head (accepted), a round at an earlier head (refused, naming both heads), a
   non-closing round at this head (refused), no round (refused), an unreadable round record (refused as unobserved), a
   re-stamp of an existing `done` at a new head (refused), `--force` (does not waive it), the outcomes `loop_back` and
   `failed` (unchanged) and every other step (unchanged).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: implementer
3. Keep the operator's close working. `loop-back close` records a review step `done` as an operator override and rests on
   no closing round, so it is exempt by its own route and not by a flag a caller of `mark-step-done` can pass. Document the
   refusal codes and the exemption in the `mark-step-done` section of `manage-status/SKILL.md`.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-dev-python:pytest-testing
   - Persona: implementer

Done when: A review step cannot be recorded done at a head for which no closing round of that kind is recorded, whether the call is a first completion, a re-stamp or a forced write, and the refusal names the claimed head and the recorded one and leaves the status byte-identical; a closing round at the claimed head is accepted for both review kinds; a call without a verifier answer never leaves a closing record; an unreadable or absent record is refused, never read as a round; `loop-back close` still closes a review step, and no `mark-step-done` flag reaches that exemption; every other step and outcome behaves as it does today; each edge has a test, each new test fails without the change and has a matched control that differs in the one variable.

## Standing Constraints

- **No code review on this plan (operator instruction for this batch: "They all are to be run without code-review, so
  each pr needs the skip-bot-review").** The pull request is created with `--label skip-bot-review` in the `ci pr create`
  call itself, after `ci repo label ensure --label skip-bot-review`. The run triggers no reviewer, by comment or
  otherwise, waits for none, and starts no quota or stall recovery. The required-reviewer list is empty for this plan:
  `review-gate` is called WITHOUT `--required-reviewer`, and a missing bot review is not a gap and not a reason to ask.
  Everything else of the merge gate stays: the build gate, green required checks, the lane's own self-review, and
  `review-gate` reporting `merge_allowed: true`. A comment that a bot or a person posts anyway is handled as usual.
- A plan already in finalize when this change is installed has no recorded round: its next review round writes one, and the
  refusal message says so. No fallback reads the absence as a pass.
- The build-verdict tie in the same script is not changed.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: for a head-dependent step `mark-step-done` requires a head and resolves it to a commit, and compares it with
  nothing the step produced — read at
  `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py` (`:2015-2058`); a changed head on an
  existing `done` record is written as a re-fire (`:2345-2380` region, `existing_outcome == outcome and not entry_matches`).
- OBSERVED: `run_validate` computes `may_close` for both kinds from the findings and the verifier answer and returns it in
  the payload, with no write in its body — read at
  `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/review_support.py` § `run_validate` (`:416-552`).
- OBSERVED: only the functional review seals its verdict; the code review validates an unsealed findings file — read at the
  same docstring (`:425-431`) and at
  `marketplace/bundles/plan-marshall/skills/phase-6-finalize/workflow/code-review.md` § Step 5.
- HYPOTHESIS: `loop-back close` reaches the shared completion writer of `_cmd_mark_step.py`, so the new check can see its
  call — confirm/refute at `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py` §
  `cmd_loop_back_close` (verify-at-outline). That file belongs to PLAN-LB-224; make the exemption without editing it, or
  report that this is not possible.
- HYPOTHESIS: existing tests that record a review step `done` directly need a recorded round in their setup — confirm/refute
  by running the manage-status and phase-6-finalize tests with the check in place (verify-at-outline). The surface widens
  by the test files that fail, and by no production file.
- Verify-first clause: reproduce the unearned stamp with a failing test before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_review_round_tie.py` — new file, absent today; the final name is settled at outline (verify-at-outline)
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/review_support.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md` [append]
- HYPOTHESIS: `test/plan-marshall/manage-status/test_mark_step_done_review_round.py` — new file, absent today; the final name is settled at outline (verify-at-outline)
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_review_support.py` [append]

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: PLAN-LB-224 in `manage-status/SKILL.md` alone, in different sections; one shared file does not block.
- Adjacent to: `finalize-step-simplify` and `finalize-step-security-audit` were stamped the same way in the reported case.
  They leave no verdict file, so nothing exists to tie them to; they are out of scope and stay recorded in the epic.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-223-review-step-done-needs-a-round-at-that-head.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
