envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-08T08:08:49Z

# Candidate lesson: loop-back close refuses a re-fire waiver at a patch-identical rebase, and the waiver rested on an overlap claim that was not computed

Source: TokenSheriff plan `jwks-rotation-publish-rule-and-readiness` (client-framework-aspects PLAN-17, PR #978, merged 0b06d067), plan-marshall 0.1.2253. Carried in as the plan candidate lesson(s) `jwks-rotation-publish-rule-and-readiness-003`, `jwks-rotation-publish-rule-and-readiness-005`; routed by the client-framework-aspects orchestrator on 2026-12-08 because the defect is in plan-marshall, not TokenSheriff.

## From `jwks-rotation-publish-rule-and-readiness-003`

`manage-status` loop-back `close` refuses an operator's waiver of the review re-fire at a new head with `close_head_not_validated`, even when the head moved only by a patch-identical rebase (`git range-diff` shows every commit as `=`). `verdict_currency` cannot preserve the earlier verdicts either, because the review steps declare no `verdict_inputs`. An operator who chose to waive the re-fire still had to pay for two full review rounds.

## What happened

In plan jwks-rotation-publish-rule-and-readiness (PR #978), branch cleanup rebased 48c3e4fe -> deca28bc onto a main that had advanced (#977). The rebase was patch-identical for the PR's own commits. The operator chose to waive re-firing functional-review and code-review at the new head. The loop-back close refused the waiver (`close_head_not_validated`), so both reviews were re-run in full at deca28bc (work log 2026-12-08T06:02-06:07Z).

The re-run was not wasted in this case. The functional review caught F7: #977 had touched `doc/validation/architecture.adoc`, which the PR also edits. So the refusal protected something real here. The open question is the shape of the waiver, not whether reviews should re-fire.

## Rule

- Either offer a narrower waiver: when `git range-diff` is all `=` and the upstream commits touch none of the footprint paths (computed by script, never asserted in prose), carry the earlier verdict forward with the evidence recorded. Or declare `verdict_inputs` on the review steps so `verdict_currency` can decide this mechanically.
- If upstream commits touch footprint paths, as #977 did here, the re-fire stays mandatory.

## Context

- Component: `plan-marshall:manage-status` (loop-back close) and `plan-marshall:phase-6-finalize` (`verdict_currency`, review-step `verdict_inputs`).
- Source: the orchestrator's finalize account. The rebase and the re-run review rounds at the new head are confirmed in the plan work log. The refusal code and the range-diff result are from the orchestrator's account only.
- Neighbour: lesson 2026-11-19-07-008 (when a closing full code-review round may reuse byte-identical readings). That lesson is about reuse inside a round, and this one is about carrying a verdict across a head move. They are related but have different root causes.

## From `jwks-rotation-publish-rule-and-readiness-005`

An orchestrator rebase note claimed that the upstream commits picked up by the rebase touched none of the PR's files. That was false: #977 had touched `doc/validation/architecture.adoc`, which PR #978 also edits. The functional review caught it as F7.

## What happened

In plan jwks-rotation-publish-rule-and-readiness (PR #978), branch cleanup rebased 48c3e4fe -> deca28bc onto a main carrying #977 ("close PLAN-16 module residuals in validation, client, benchmarking"). The orchestrator's rebase note stated there was no overlap with the PR's footprint, and the claim was written from memory or inference. The functional review at the rebased head found the overlap (F7). The same claim is the premise an operator relies on when waiving review re-fires (see the sibling candidate about the patch-identical-rebase waiver).

## Rule

- An overlap claim between upstream commits and the PR footprint must be computed: the file list of the upstream range (`git diff --name-only old_base..new_base`) intersected with the plan's footprint. It must never be stated from inference. Prefer a script output that the note quotes.

## Context

- Component: `plan-marshall:plan-marshall` (orchestrator-side finalize narration; `phase-6-finalize` branch-cleanup rebase reporting).
- Source: the orchestrator's own account of its slip, item 5 of its candidate list. The rebase is confirmed by work-log line f6bee5, and #977 exists on main as 42f5d9ec. The claim that #977 touched `doc/validation/architecture.adoc` comes from the orchestrator and the F7 finding and was not re-read here.
