# PLAN-LB-204: An accepted unrequested change is carried forward while its content is unchanged

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-204-accepted-unrequested-change-carries-forward.md` and is queued as one row file,
> `queue/PLAN-LB-204.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

An operator-accepted or operator-requested `unrequested_change` finding is not carried forward: on a later head the
same file, unchanged in content, is graded blocking again, so a plan can need a fresh override every round. The
bundle already has the mechanism for `weakened_test` (an accepted-removal set keyed by identity and count, where an
unchanged set is not asked about at another head); nothing equivalent exists for `unrequested_change`. This plan
records an acceptance as a declared scope amendment keyed by path plus content hash and carries it forward while the
content is unchanged, reusing the accepted-removal model.

## Deliverables

1. Add an accepted-scope set for unrequested changes, keyed by path plus a content hash of the file at acceptance.
   An operator acceptance of an `unrequested_change` finding, and an operator-requested change recorded as a
   declared scope amendment, write their entry to the set. On a later round, a candidate whose path and content hash
   match an entry is listed with the accepted entries and raises no blocking finding; a candidate whose content hash
   changed is raised again. Consumer-visible fields with one criterion each: the accepted entry's path and hash, the
   validate payload's accepted list, and the edges an unchanged accepted file, a changed accepted file, a renamed
   file, a deleted file, and an acceptance recorded at one head read at a later head.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: implementer
2. Make the delta-round narrowing in the functional review consult the set, so a candidate narrowed out by the delta
   rule is carried forward together with its acceptance and a previous blocking entry for an accepted, unchanged
   path is not copied forward as blocking.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: implementer
3. Update the rubric and the functional-review workflow to state the rule beside the `weakened_test` rule, and add
   the tests for deliverables 1 and 2.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: module-tester

## Standing Constraints

- The new set reuses the existing accepted-removal storage and key discipline instead of adding a second store; the
  two sets stay distinct entries and one never accepts the other.
- An acceptance applies only to the content hash it was recorded at; no acceptance is path-only.
- A file whose hash cannot be computed is raised, not accepted.

## Claim Labels

- OBSERVED: an unrequested change is graded by consequence and is `blocking` when it alters behaviour or a contract —
  read at `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/review-rubric.md` line 40.
- OBSERVED: on a delta round the candidates are narrowed to changed paths and every previous entry for a path outside
  them is copied — read at `marketplace/bundles/plan-marshall/skills/phase-6-finalize/workflow/functional-review.md`
  line 287; there is no accepted set keyed by path and content.
- OBSERVED: the accepted-removal set for `weakened_test` ("a row whose removed set grows or changes is raised again;
  an unchanged set is not asked about at another head") is stated at the same file, line 304.
- OBSERVED: the observed instances are plan-24 (finding 8f205c, passed only by an operator override at the final
  head) and plan-30, where the same unchanged `SignatureVerification.java` was raised five times.
- HYPOTHESIS: the accepted-removal storage and validation live in
  `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/_review_support_validate.py` and
  `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py` — confirm/refute by reading
  both (verify-at-outline).
- Verify-first clause: settle at outline where the accepted set is frozen and re-read, because the weakened-test
  acceptance is frozen with the criteria snapshot and an unrequested-change acceptance happens later, at review time.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/review-rubric.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/workflow/functional-review.md`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/_review_support_validate.py` (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/review_support.py` (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py` (verify-at-outline)
- HYPOTHESIS: `test/plan-marshall/phase-6-finalize/test_review_support.py` (verify-at-outline)

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none
- Adjacent to: `marketplace/bundles/plan-marshall/skills/manage-solution-outline/scripts/_criteria_snapshot.py` holds
  the frozen accepted-removal set and is read, not changed, unless the outline settles that the new set must be frozen
  there.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-204-accepted-unrequested-change-carries-forward.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
