# PLAN-LB-218: Both review steps' tests read the shared rubric, and a retired self-review step id migrates onto both review steps again

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-218-review-rubric-test-reads-and-retired-self-review-migration.md` and is queued as one row
> file, `queue/PLAN-LB-218.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.
> It is the reusable leftover plan for review-step residue: a later finding on the same two surfaces joins it while it is
> staged (`corpus append-deliverable`, up to eight deliverables) instead of becoming a plan of its own.

## Objective

PLAN-LB-37 split the self-review into a functional review and a code review that grade against one shared rubric. Two of
its deliverables are not met on `main`. First, the rubric claims to be the only place the blocking line is stated
(`review-rubric.md:10`; the line itself at `:35` for the functional review and `:56` for the code review), but neither
step's contract test reads the rubric, so a step body that restates the blocking line passes every test: the
`test_charter_invariants.py` the PLAN-LB-37 landing credited with this read no longer exists, and
`test_functional_review_contract.py` and `test_code_review_contract.py` mention the rubric zero times. Second, the config
migration that carried a retired `pre-submission-self-review` step onto both new steps (`migrate_review_steps` in
`marshall-steward/scripts/upgrade.py`, added at `47d21e1bf`) was deleted with its test file `test_review_step_migration.py`
when `upgrade.py` was rewritten at `f5d661d87` (#1774), and the surviving retired-id table
(`RETIRED_STEP_KEY_RENAMES`, `_cmd_sync_defaults.py:60-63`) maps only the two `automated-review` ids, one id to one id. A
consumer `marshal.json` that still names the retired step is therefore no longer carried onto `default:functional-review`
and `default:code-review`. The consumer rollout that was the migration's retire trigger is an operator action and is not
part of this plan.

## Deliverables

1. Make each review step's contract test read the shared rubric. Add to `test_functional_review_contract.py` a test that
   reads `review-rubric.md` § 2 and fails when `workflow/functional-review.md` restates the blocking line, and to
   `test_code_review_contract.py` the same for § 3 and `workflow/code-review.md`; each step body states only a citation of
   the rubric section. Pin the rubric's own statement that it is the only place the blocking line is stated, so removing
   that sentence is a red test. Settle at outline how a "restated blocking line" is detected without matching prose by
   wording alone (the line's distinguishing clause, read from the rubric section rather than copied into the test).
   Consumer-visible fields with one criterion each: the rubric section each test reads, the assertion that the step body
   carries no copy of that section's blocking line, and the assertion that the rubric states the only-place sentence; the
   edges are a step body that cites the section (passes), a step body that restates the line (fails, matched control that
   differs in that one variable), a rubric section that is absent or renamed (fails loudly, never skipped, because an
   extraction that yields nothing is a failure) and the two steps reading different sections (each reads its own).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: module-tester
2. Migrate a retired `pre-submission-self-review` step id onto both review steps. `sync-defaults` (`manage-config`, the
   pass the steward upgrade runs) carries a keyed-map step named `default:pre-submission-self-review`, or its bare form,
   onto BOTH `default:functional-review` and `default:code-review`: each canonical takes the retired step's position and
   its knob block (the `lane`) verbatim, the retired key is dropped, a canonical already present is kept and the retired
   duplicate dropped, and a re-run reports nothing further. The existing table is one id to one id, so settle at outline
   whether a second table (one id to several) or an extension of the first expresses it. The historical behaviour to
   reproduce is in `git show 47d21e1bf` (`upgrade.py`, `migrate_review_steps`) and the deleted
   `test_review_step_migration.py` (`git show f5d661d87^`); read both before outlining, and state in the PR which of that
   behaviour is kept and which is dropped, with the reason. The change carries the SHIM(A) marker lines the existing table
   carries (owner, floor, remove-when). Consumer-visible fields with one criterion each: the keys of
   `plan.phase-6-finalize.steps` after the pass, each canonical's knob block, and the pass's `renamed`/`retired` report;
   the edges are a config naming only the retired id (both canonicals appear, lane carried to each), a config naming the
   retired id and one canonical (the other is added, the first is not duplicated), a config naming both canonicals and the
   retired id (the retired key is dropped, nothing duplicated), a config naming none (untouched, report empty), a
   re-run over a migrated config (idempotent, report empty) and a retired id carrying no knob block (both canonicals are
   added bare). Add tests that fail when the behaviour is removed, each with a matched control that differs in the one
   variable.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer

## Standing Constraints

- A rewrite of a test whose assertion the change alters states the reason; a test is never deleted to make the change
  pass.
- A step body cites the rubric; it never restates a rule the rubric owns (the rubric's own only-place statement).
- A value the code did not observe is reported unknown and fails closed (ADR-019): a config the pass cannot read is
  refused with nothing written.
- The migration is a shim with a stated retire trigger; it is not permanent surface. Whether the consumer rollout has run
  is an operator fact this spec does not establish, which is why the shim is restored rather than assumed unneeded.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: `test_functional_review_contract.py` and `test_code_review_contract.py` carry zero mentions of the rubric,
  and the rubric states at `:10` that it is the only place the blocking line is stated (re-read at `27c6106c4`).
- OBSERVED: `RETIRED_STEP_KEY_RENAMES` holds the two `automated-review` ids and no `pre-submission-self-review` entry
  (`_cmd_sync_defaults.py:60-63`), and a search of `marketplace/` and `test/` finds no `migrate_review_steps` and no
  `test_review_step_migration.py` (re-read at `27c6106c4`).
- OBSERVED: the migration and its test file were removed by the `upgrade.py` rewrite `f5d661d87` (#1774) with no ledger
  record of the removal or of the rollout it waited on.
- HYPOTHESIS: the existing keyed-map rename pass (`_migrate_retired_step_keys`) can express one-id-to-two without
  disturbing the one-id-to-one entries — confirm/refute at `_cmd_sync_defaults.py:96-160` (verify-at-outline).
- HYPOTHESIS: the blocking line of each rubric section can be read as a distinguishing clause rather than a verbatim
  copy — confirm/refute at `review-rubric.md:35` and `:56` (verify-at-outline).
- Verify-first clause: reproduce both gaps with failing tests before changing code: a step body that restates the
  blocking line passing the contract test, and a `marshal.json` naming `default:pre-submission-self-review` coming out of
  `sync-defaults` naming neither new step.

## Expected Surface

- OBSERVED: `test/plan-marshall/phase-6-finalize/test_functional_review_contract.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_code_review_contract.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-config/scripts/_cmd_sync_defaults.py`
- OBSERVED: `test/plan-marshall/manage-config/test_sync_defaults.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none declared. The rubric and both step bodies are read, not changed, unless a step body still restates
  the blocking line, in which case the lane edits that one body and records the file as drift.
- Adjacent to: `marshall-steward/scripts/upgrade.py` and `references/upgrade-flow.md` (the pass that calls
  `sync-defaults`; changed only if the stage list must name the restored migration — settle at outline).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-218-review-rubric-test-reads-and-retired-self-review-migration.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
