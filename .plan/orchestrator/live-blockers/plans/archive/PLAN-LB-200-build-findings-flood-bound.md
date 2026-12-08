# PLAN-LB-200: Bound the build-findings ingest and add a bulk resolve

epic: live-blockers
workstream: WS-02

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-200-build-findings-flood-bound.md` and is queued as one row file, `queue/PLAN-LB-200.json`,
> in the epic ledger. The orchestrator EMITS the command below; it never launches the plan inline.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no
> brief, so every per-plan carry is authored here and nowhere else.

## Objective

A single failing build run stores every parsed issue as its own pending finding, so one run can bury the
actionable set: the source lesson records `pending_findings_blocking_count` going from 0 to 2,435 (2,434 of them
`build-error`), and 508 findings were then resolved by hand over three triage dispatches. This plan bounds the
ingest so a noisy run cannot flood the store, and gives `manage-findings` a bulk resolve by producer and category so
a noisy ingest that still happens is reversible in one call.

## Deliverables

1. Add a bounding stage between parse and store in the build wrapper's auto-store path. Identical issues (same type,
   same normalised message signature, same location) collapse into ONE finding that carries an occurrence count, and
   a per-producer-and-command cap stops the store at a stated limit, writing ONE summary finding that names how many
   issues were suppressed and why. A suppressed issue is never silent: the producer-mismatch check
   (`count_seen` against `count_stored`) must account for grouped and capped issues and must NOT report a mismatch
   for a bound it applied itself. Consumer-visible fields to enumerate with one verification criterion each: the
   stored finding's occurrence count, the summary finding's suppressed count, and the edges empty, single, duplicate,
   exactly-at-cap and over-cap.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: implementer
2. Add a bulk-resolve verb to `manage-findings` that selects pending findings by producer and category (and the
   finding type), takes the resolution and its detail, and reports the resolved count together with the population it
   was drawn from, so a zero states whether nothing matched or nothing was pending. It resolves only findings that
   are still pending, refuses an empty selector, and never resolves a finding of another producer or category.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: implementer
3. Tests for both verbs and the skill documentation: the bounding stage (collapse, cap, summary finding, no false
   producer mismatch) and the bulk resolve (selection, population report, refusals), plus the `manage-findings`
   SKILL.md invocation entry and the build-wrapper documentation of the cap.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: module-tester

## Standing Constraints

- The cap and the collapse rule are stated once, in one constant or one documented setting, and the tests read that
  value rather than repeating it.
- The bulk resolve is a new verb on the existing script; it adds no new script and follows the argument-naming
  standard for typed-ID flags and read verbs.
- A bound the wrapper applies is visible in the returned TOON and in the stored summary finding; it is never a silent
  drop.
- The change keeps every existing `manage-findings` verb and every finding-store field readable as before.

## Claim Labels

- OBSERVED: the build wrapper stores every parsed issue before any warning filtering, with only a producer-mismatch
  check after the store — read at `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_shared.py`
  lines 1081-1102, `_store_build_findings` called with the full `issues` list.
- OBSERVED: no grouping, deduplication or noise-signature stage exists between parse and store at that site.
- HYPOTHESIS: the store function and the bulk-resolve verb belong in `_findings_core.py` and `manage-findings.py` —
  confirm/refute at `marketplace/bundles/plan-marshall/skills/manage-findings/scripts/_findings_core.py` § the
  resolve and store functions (verify-at-outline).
- HYPOTHESIS: the existing tests for the build store sit in `test_build_findings_store.py` and the resolve tests in
  `test_findings_store_resolve_findings_by_type.py` — confirm/refute by opening both (verify-at-outline).
- Verify-first clause: settle at outline whether the findings store already carries an occurrence field or a
  producer-and-category index the bulk resolve can reuse; if it does, extend it rather than adding a second one.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_shared.py`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-findings/scripts/_findings_core.py` (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-findings/scripts/manage-findings.py` (verify-at-outline)
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-findings/SKILL.md`
- HYPOTHESIS: `test/plan-marshall/build-pyproject/test_build_findings_store.py` (verify-at-outline)
- HYPOTHESIS: `test/plan-marshall/manage-findings/test_findings_store_resolve_findings_by_type.py` (verify-at-outline)
- HYPOTHESIS: `test/plan-marshall/script-shared/test_build_shared.py` (verify-at-outline)

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none
- Adjacent to: `marketplace/bundles/plan-marshall/skills/build-pyproject/scripts/pyproject_build.py` and the other
  build wrappers consume the shared store path and stay untouched.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-200-build-findings-flood-bound.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
