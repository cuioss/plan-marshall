# PLAN-LB-210: The lifecycle landing carries its review counts, and a required merge queue is never routed to a direct merge

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-210-landing-review-counts-and-required-queue-merge-route.md` and is queued as one row file,
> `queue/PLAN-LB-210.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

Two finalize defects each make a correct run improvise by hand. The `emit-landing` step writes the three review counts
of the `landing-facts` block as placeholders with no stated source, so every lifecycle landing carries them as
`unknown` and `orchestrator inbox landing-check` answers `complete: false` at every such landing, three consumer
repositories deep, while `runbook_lane review-gate` already computes all three. And a `queue_wait: forbidden` verdict
from the pre-rebase conflict gate routes the merge to `pre_merge_gate merge --route safe-merge` even when
`use_merge_queue == true`, so on a base branch whose rules require a merge queue the platform refuses the direct merge
and the run has to enqueue by hand. This plan makes `emit-landing` read the review gate at emit time and gives the
conflicting signals a stated, safe outcome.

## Deliverables

1. Write the three review counts from the review gate. In `emit-landing.md`, state the source of
   `unresolved_review_threads`, `review_body_findings_total` and `review_body_findings_handled`: the step reads the
   PR's `review-gate` verdict (or an equivalent recorded step fact) at emit time and writes the three counts from it,
   writing `unknown` only when that read fails, and no longer says the lifecycle producer records none of them. Settle
   at outline whether the read is a documented call in the step or a recorded fact of an earlier step. The Sonar figure
   stays as it is (Sonar is not enabled in this repository). Consumer-visible fields with one criterion each: the three
   keys of the written block and the `complete` verdict of `landing-check` over it; the edges are a landing with a
   readable gate (complete), a gate read that fails (`unknown`, incomplete, honestly), a PR with no review threads
   (a measured `0`, never `n/a`) and a run with no PR (`n/a`).
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
2. Give `queue_wait: forbidden` beside a required merge queue a stated outcome. In the finalize merge routing, when the
   conflict gate's `queue_wait` is `forbidden` and the base branch requires a merge queue (the declared signal
   `use_merge_queue == true`, or a provider read settled at outline), the run does not choose `safe-merge`: it takes the
   queue route, or stops with a reason that names the conflict between `queue_wait=forbidden` and the required queue.
   Settle at outline which of the two is correct, since the forbidden verdict exists because the operator was asked
   about a conflict the queue cannot resolve. State the outcome once in `branch-cleanup.md` § merge routing and § the
   pre-rebase routing, and in the gate script. Consumer-visible fields with one criterion each: the selected `--route`,
   the logged routing line and the stop reason; the edges are `forbidden` with `use_merge_queue == true`, `forbidden`
   with `use_merge_queue == false` (unchanged, `safe-merge`), `allowed` with the queue (unchanged) and an unreadable
   queue setting (fails closed, never a direct merge).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Cover deliverable 2 with tests that fail when the behaviour is removed, each with a matched control that differs in
   the one variable: `forbidden` plus the queue, `forbidden` without it, and `allowed` with it. A test whose assertion
   the change alters is rewritten with the reason stated, never deleted.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- The conflict gate's question to the operator, and the operator's answer, are never answered by the routing: the
  outcome is a route or a stop, never a silent default.
- `landing-check` keeps its required-key set and its `unknown`-is-missing rule; this plan supplies the facts, it never
  relaxes the check. A value the run did not observe stays `unknown`.
- `use_merge_queue == false` keeps its present routing exactly.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: `emit-landing.md:276` says the lifecycle producer records none of the review counts yet and `:299-303` carry
  the three counts as placeholders in the block; `runbook-lane/SKILL.md:1243-1249` and `runbook_lane.py:4909-4911` name
  the three counts as `review-gate` facts (re-read by the lessons sweep at `443800fc1`; `emit-landing.md:276` and `:299-303`
  re-read at `cba678aa6`).
- OBSERVED: `branch-cleanup.md:405` and `:1741` state that a `queue_wait: forbidden` verdict overrides the queue skip and
  that the merge goes through `pre_merge_gate merge --route safe-merge` even when `use_merge_queue == true`; no branch
  handles a base that requires the queue (re-read at `cba678aa6`).
  - verdict: corroborated | checked_at: cfbffc478ea35c2ebe1b2d0f38fbcce13fcacbd3 | by: live-blockers/analyze | rescoped: n/a | evidence: emit-landing.md pre-change text said the lifecycle producer records none of the review counts; the merge diff removes that sentence (diff of cfbffc478)
- OBSERVED: `use_merge_queue` is read by `conflict_gate.py`, `_cmd_quality_phases.py`, `ci_base.py` and the two provider
  scripts, and `queue_wait` is carried by `conflict_gate.py`, `pre_merge_gate.py`, `merge_lock.py` and
  `_config_defaults.py` (content sweep over the script inventory at `cba678aa6`).
- OBSERVED: consumer evidence is three consecutive `ui-extensibility` landings (PLAN-10, -04, -13) and four TokenSheriff
  lane landings with the counts `unknown`, and Audit-Notary PR #164 merged through the queue after a refused direct
  merge; the figures are the consumers' reports and were not re-measured.
- HYPOTHESIS: the routing decision is made in `pre_merge_gate.py` from the carried `queue_wait` verdict — confirm/refute
  at outline by reading `pre_merge_gate.py` § the `merge` route selection and `conflict_gate.py` § the `queue_wait`
  return (verify-at-outline).
- HYPOTHESIS: one TokenSheriff landing (PLAN-11, #987) arrived complete because a different producer filled the counts —
  confirm/refute at outline by reading which producer wrote that landing's `landing-facts`; it is a working
  counter-example worth reusing if it exists.
  - verdict: contradicted | checked_at: cfbffc478ea35c2ebe1b2d0f38fbcce13fcacbd3 | by: live-blockers/analyze | rescoped: n/a | evidence: pre_merge_gate.py takes --route from the caller (ROUTES at :133, refusal at :2317) and never reads queue_wait; the routing lived in branch-cleanup.md prose
- Verify-first clause: settle at outline whether a required queue plus `forbidden` takes the queue route or stops; the
  choice must be stated in the decision log line the routing already writes.
  - verdict: unverifiable | checked_at: cfbffc478ea35c2ebe1b2d0f38fbcce13fcacbd3 | by: live-blockers/analyze | rescoped: n/a | evidence: the TokenSheriff landing is a consumer artefact outside this repository; no file here bears on which producer filled its counts

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/emit-landing.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/conflict_gate.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/pre_merge_gate.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_pre_merge_gate.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_conflict_gate_d2.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none observed; no other live or staged spec declares these files
- Adjacent to: the review gate itself (`runbook_lane.py`, `review-gate`) is read here and changed by PLAN-LB-211; this
  plan reads its verdict and changes no gate logic.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-210-landing-review-counts-and-required-queue-merge-route.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
