# PLAN-LB-212: A parent-pom quality-gate profile is enriched, and append-deliverable writes a bullet into a template Done-when block

epic: live-blockers
workstream: WS-02

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-212-quality-gate-profile-enrichment-and-done-when-append.md` and is queued as one row file,
> `queue/PLAN-LB-212.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

Two silent-success defects, each reported by consumer repositories and re-read at HEAD. `quality-gate` never receives a
Maven profile that only a parent pom declares: `_needs_profile_enrichment` tests `executable == verify_exec`, but every
executable string ends in its own `--canonical {name}` suffix, so the two are never equal, enrichment is never
requested and the gate silently runs plain `verify` — a false-green quality gate. And `orchestrator corpus
append-deliverable` over a spec written from the template (a `**Done when:**` label, a blank line, a bullet list) glues
the new clause onto the LABEL (`**Done when:**; {clause}`), leaves the bullets below and reports success. This plan
fixes both and pins each with a test over the written bytes or the resolved command.

## Deliverables

1. Compare the quality-gate and verify commands without the canonical suffix. In `_needs_profile_enrichment`, decide
   whether the cheap `quality-gate` value is still the plain `verify` base by comparing the command arguments without the
   `--canonical {name}` suffix (or by the construction `_build_commands` uses, `cmd_map.get('quality-gate') ==
   f'verify{pl_arg}'`), so a profile only a parent pom declares reaches `quality-gate`. Settle at outline which of the two
   comparisons is the one the builder's own construction supports. Consumer-visible fields with one criterion each: the
   resolved `executable` of `quality-gate`, its `resolution_level` and the `mutating` marker; the edges are a gate whose
   value differs from `verify` only by the suffix (enriched), a gate already carrying a profile (not re-enriched), a
   module with no `quality-gate` (unchanged), a `verify` with a different module restriction and the plain build verbs
   (never enriched).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Append a bullet after the last bullet of a bulleted Done-when block. In `append-deliverable`, follow the block's own
   form: over a bulleted block (the template's label, blank line, bullets) append `- {done_when}` after the last bullet;
   join with `; ` only for a single prose sentence; never append to the label line. The Done-when span reader keeps
   stopping at the block it reads today for the other shapes. Consumer-visible fields with one criterion each: the
   written spec bytes of the Done-when block, `deliverable_count`, `entries_added` and the cross-check fields of the
   return; the edges are label plus blank plus bullets (the template shape), label plus bullets with no blank line, a
   single prose sentence, a heading-form block, a block inside a fence (masked, unchanged) and a spec with no Done-when
   (creates one, unchanged).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Cover both with tests that fail when the behaviour is removed, each with a matched control that differs in the one
   variable: the quality-gate resolve over a map whose `quality-gate` and `verify` differ only in the suffix against one
   that differs in the arguments; and the append over the template's `**Done when:**` plus bullet-list shape asserting on
   the written bytes, not only on the returned counts, with the prose-sentence control. A test whose assertion the
   change alters is rewritten with the reason stated, never deleted.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- The plain build verbs (`compile`, `verify`, `test`, `package`, `clean`, `install`) never trigger enrichment.
- A command map entry of an unexpected shape keeps surfacing as a resolve error on the resolve path, as today.
- `append-deliverable` keeps every refusal it makes before writing and keeps writing the spec in one atomic replace; a
  spec it cannot place a bullet in is refused, never half-written.
- Consumers keep working against today's return fields: fields are added, none is renamed or removed.

## Claim Labels

- OBSERVED: `_needs_profile_enrichment` returns `verify_exec is not None and executable == verify_exec` for
  `quality-gate`, and `_command_executable` returns the stored executable unchanged
  (`manage-architecture/scripts/_cmd_client_query.py:877-895`, `:807-825`, re-read at `cba678aa6`).
- OBSERVED: each command string is built as `... --command-args "{args}" --canonical {name}`
  (`script-shared/scripts/build/_build_shared.py:88-89`, re-read by the lessons sweep at `4c796d0b8`, not re-read here), so
  two commands with identical arguments still differ in the suffix.
- OBSERVED: for a Done-when LABEL line the span runs from the label and stops at the first blank line
  (`plan-orchestrator/scripts/orchestrator.py:5868-5877`, re-read at `cba678aa6`), and the anchor is the last non-blank
  unmasked line of that span, with the clause appended to it by `'; '` (`:6127-6139`, re-read at `cba678aa6`); no branch
  writes `- {clause}` after the last bullet.
- OBSERVED: consumer evidence for the first is git-document-repository on plan-marshall 0.1.2254 (`quality-gate`
  resolving to plain `verify -pl git-store -am` after `architecture discover --force`; two plans passed the gate
  without license headers and OpenRewrite) and for the second TokenSheriff PLAN-02 and PLAN-04 (both specs repaired by
  hand); the figures are the consumers' reports and were not reproduced here.
- OBSERVED: no existing test references `_needs_profile_enrichment` (content sweep over the test inventory at `cba678aa6`,
  zero hits); the nearest tests are `test_cmd_resolve.py` and the build-maven enrich tests, which name
  `enrich_maven_module`.
- HYPOTHESIS: a resolve over a map whose `quality-gate` and `verify` differ only in the suffix never requests enrichment
  today — confirm/refute at outline by running `resolve_command` over such a map in a test
  (`_cmd_client_query.py` § `resolve_command`, `test_cmd_resolve.py`); not run by the orchestrator.
- Verify-first clause: reproduce both defects with a failing test before changing code; a defect that does not reproduce
  re-scopes the deliverable rather than proceeding on the report.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-architecture/scripts/_cmd_client_query.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`
- OBSERVED: `test/plan-marshall/manage-architecture/test_cmd_resolve.py`
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_append_deliverable.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none observed; no other live or staged spec declares these files
- Adjacent to: `script-shared/scripts/build/_build_shared.py` (the suffix construction) is read, not changed; the older
  `append-deliverable` minors in the PLAN-LB-196 landing record stay out of scope.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-212-quality-gate-profile-enrichment-and-done-when-append.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
