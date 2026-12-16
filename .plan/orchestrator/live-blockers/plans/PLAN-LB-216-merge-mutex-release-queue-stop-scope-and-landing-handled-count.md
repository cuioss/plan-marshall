# PLAN-LB-216: The post-merge wait releases the merge mutex, the required-queue stop fires only on a content conflict, and a landing with body findings completes

epic: live-blockers
workstream: WS-04

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-216-merge-mutex-release-queue-stop-scope-and-landing-handled-count.md` and is queued as one
> row file, `queue/PLAN-LB-216.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

Three defects on the phase-6-finalize merge path are confirmed and have no owner. The post-merge CI wait is spent while
the merge mutex is still held, so one plan's wait blocks every other plan's merge for the length of that wait (lessons
finding 126, `branch-cleanup.md`). PLAN-LB-210 added a stop route that fires on every `needs_user` verdict beside a
required merge queue, not only on a content conflict, and leaves a queue-enabled repository with no in-workflow exit
(`conflict_gate.py`). And the PLAN-LB-210 landing counts keep `review_body_findings_handled` at `unknown` whenever the PR
has body findings, because the verb measures it only against caller-passed row-keyed dispositions, so a landing for such a
PR can never complete (`emit-landing.md`). This plan closes all three on the one surface, phase-6-finalize. It is the
phase-6-finalize companion of PLAN-LB-214 (the wait sizing): it shares none of 214's files.

## Deliverables

1. Release the merge mutex before the post-merge CI wait. The wait runs at `branch-cleanup.md:1961-1968` and the mutex
   release is at `:2118-2125`, with the hold bound defaulting at `:44`, so the plan holds the mutex for the whole wait.
   Release the mutex as soon as the merge has landed and run the post-merge wait outside it; the wait keeps its bound, and
   a failure of the wait never re-acquires the mutex silently (it follows the existing loop-back path). Settle at outline
   whether the mutex hold and release are documentation of a script that implements them (change the script) or the
   workflow text alone. Consumer-visible fields with one criterion each: the order of release and wait in the documented
   sequence, the hold bound's meaning (a hold now ends at the merge), and the mutex state a waiting second plan observes;
   the edges are a wait that passes, a wait that fails, a wait that times out, a release that fails (the wait still runs,
   the failure is reported) and a second plan queued behind the mutex.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
2. Narrow the required-queue stop to a content conflict. `conflict_gate.py:380` and `:404-415` route EVERY `needs_user`
   verdict beside a required merge queue to the stop (`queue_wait: forbidden` is never routed to a direct merge), so a
   `needs_user` that is not a content conflict has no exit left in the workflow. Fire the stop only for a content
   conflict, and give every other `needs_user` verdict its own in-workflow exit (the operator question the gate already
   asks elsewhere, or the existing loop-back), never a direct merge. Consumer-visible fields with one criterion each: the
   gate's `route` and `reason` for each verdict; the edges are a content conflict beside a required queue (stop,
   unchanged), a non-content `needs_user` beside a required queue (its own exit, never a direct merge), a `needs_user`
   with no required queue (unchanged), a queue whose requirement could not be read (fails closed to the stop) and a
   verdict that is not `needs_user` (unchanged).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Let a landing for a PR with body findings complete. `review_body_findings_handled` is `unknown` whenever the total is
   above zero and the run holds no row-keyed disposition (`emit-landing.md:263-265`), because `review-gate` measures it
   only against caller-passed `--disposition` rows (`runbook_lane.py:4902-4911`); a lifecycle landing has none, so it
   drains `complete: false` at `handled` for every PR with a body finding. Give the lifecycle producer the row-keyed
   dispositions its review-bot handling already records, so the measured value is available, and keep `unknown` for a run
   that truly holds none. Settle at outline where the lifecycle holds the dispositions (the review-bot handling record)
   and whether the fix is in the document, in `review-gate`, or both. Consumer-visible fields with one criterion each: the
   three review counts of the landing message, `complete` of the drained landing and the `handled` value; the edges are a
   PR with zero body findings (unchanged), a PR with body findings all handled, a PR with one body finding undisposed (still
   `unknown`/incomplete, never reported handled), a run with no PR (`n/a`) and a failed `review-gate` read (`unknown`).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
4. Cover deliverables 1 to 3 with tests that fail when the behaviour is removed, each with a matched control that differs
   in the one variable (a queue-enabled against a queue-less repository, a content conflict against another `needs_user`,
   a PR with body findings against one with none). A test whose assertion the change alters (the stop on every
   `needs_user` at `test_conflict_gate_merge_route.py`) is rewritten with the reason stated, never deleted; a refusal branch
   the change adds has a test that reaches it.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- The merge gate itself, the merge mutex's meaning and the queue-wait prohibition (`queue_wait: forbidden` never routes to
  a direct merge) keep their names and meaning; this plan narrows when the stop fires and when the mutex is released, it
  does not remove either.
- A value the code did not observe is reported unknown and fails closed (ADR-019): an unreadable queue requirement is the
  stop, an unreadable disposition record is `unknown`.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

- OBSERVED: the post-merge CI wait holds the merge mutex: the wait at `branch-cleanup.md:1961-1968`, the release at
  `:2118-2125`, the hold default at `:44` (re-read at `cfbffc478`).
- OBSERVED: the stop fires on every `needs_user` beside a required queue (`conflict_gate.py:380`, `:404-415`, re-read at
  `cfbffc478`; PLAN-LB-210 landing L3-1).
- OBSERVED: `review_body_findings_handled` is `unknown` with a total above zero and no row-keyed disposition
  (`emit-landing.md:263-265`) because the verb measures it only against `--disposition` rows
  (`runbook_lane.py:4902-4911`), read in the PLAN-LB-210 landing at `cfbffc478`.
- HYPOTHESIS: the mutex hold and release have a script that implements them, so deliverable 1 also changes a script —
  confirm/refute at `branch-cleanup.md` § the release step and `manage-locks` (verify-at-outline).
- HYPOTHESIS: the lifecycle's review-bot handling already records per-row dispositions that `review-gate` can read —
  confirm/refute at `emit-landing.md` § the review counts and `runbook_lane.py` § `review-gate` (verify-at-outline).
- Verify-first clause: reproduce the stop on a non-content `needs_user` beside a required queue, and the `complete: false`
  landing of a PR with body findings, with failing tests before changing code; a defect that does not reproduce re-scopes
  its deliverable.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/conflict_gate.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/emit-landing.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_conflict_gate_merge_route.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_conflict_gate_d2.py`
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_landing_completeness.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: PLAN-LB-211 shares `runbook_lane.py` (one file; it adds the loaded-skills record, this plan touches
  `review-gate`'s disposition read — different regions, the lane rebases over whichever lands first). PLAN-LB-214 declares
  `ci-verify.md` and `ci_complete_precondition.py`, the same phase-6-finalize surface; this plan shares none of its files.
- Adjacent to: `ci-verify.md` and the wait sizing (PLAN-LB-214, left untouched), and `manage-locks` (read for the mutex
  contract, changed only if the hold lives there).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-216-merge-mutex-release-queue-stop-scope-and-landing-handled-count.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
