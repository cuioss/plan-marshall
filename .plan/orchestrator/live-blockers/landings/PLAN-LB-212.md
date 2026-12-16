# Landing Analysis: PLAN-LB-212 — A parent-pom quality-gate profile is enriched, and append-deliverable writes a bullet into a template Done-when block

epic: live-blockers
workstream: WS-02
pr: #2148 (https://github.com/cuioss/plan-marshall/pull/2148)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-212.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2148 is `merged` through the CI abstraction: merge commit `b5c37e76b50ee028f3b1a6e1f640be49ca9b0667`, parent `59c981ebf` (the #2149 ledger land), head branch `fix/lb-212-quality-gate-profile-enrichment-and-done-when-append`. `git show --stat` reads 4 files, +518/-13, exactly the four files the spec declares. The lane's progress file (`.plan/temp/rb-lb-212-…/progress.md`) matches the message line for line: commits `9e8112f49` (tests), `b5ee2ed2f` (D1), `89ef0d31e` (D2), self-review fixes `4d5e2d13f`, CodeRabbit fixes `251a6ab4b` and `301fb8fe4`, merge head `301fb8fe4`. The landing is a runbook-lane message from harness `opencode`, model `deepseek-v4.1-flash/high,muse-ember-1.1-free/max`.

`inbox landing-check` reports `complete: false` on `total_tokens` and `effort`, both `unknown` because the harness measured neither. The first is no defect (ruling 2026-10-23 item 4); the second is the same class (a measurement the harness did not supply) and is recorded here as a lead, not as an Open Defect, because it is neither high nor critical.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Compare quality-gate and verify without the canonical suffix | shipped-as-specified | `_cmd_client_query.py:877-891` (`_without_canonical_suffix`) and `:917-919` (the stripped comparison), re-read at `b5c37e76b`; the spec's alternative (the builder's construction) was not chosen, the suffix strip is the resolve-side equivalent of `_maven_cmd_discover.py:1321` |
| 2. Append a bullet after the last bullet of a bulleted Done-when block | shipped-modified | `orchestrator.py:5885-5994` helpers, `:6243-6283` branch, re-read. Modified against the spec: the bare label with no bullets is handled by a prose-join or first-bullet branch (`:6262-6273`) the spec does not describe, and a numbered list under a bare label is joined onto its last item |
| 3. Matched-control tests | shipped-modified | `test_cmd_resolve.py` (suffix-only, already-profiled, differently-restricted verify, plain verbs), `test_orchestrator_append_deliverable.py` (template, no-blank, continuation, prose control, heading forms, indented heading, nested, lazy, indented fence, thematic break, empty heading). Modified: the branch added for a bare label with no bullets has no test (see layer 2) |

## Three-Layer Analysis

The landing was read on three layers by one read-only `execution-context-level-5` leaf (resolved through `orchestrator.analyze`, `three-layer-analysis.md`), dispatched for this landing alone as the dispatch rule requires for every full ship. The orchestrator re-read the points recorded below as re-read at `b5c37e76b`; every other point is an unverified lead. The reading is by reading: no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: reading merged code across two large scripts is the depth the dispatch rule exists for.
- **Verdict:** layer 1 findings (1 minor); layer 2 findings (1 major, 4 minors); layer 3 findings (3 minors). No layer-3 major.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-0 | Every OBSERVED premise holds: `_needs_profile_enrichment` compared full executables; the builder appends `--canonical {name}` to every string; the label span stops at a blank line. The HYPOTHESIS (a suffix-only difference never requests enrichment) is settled by reading | checked (leaf) | confirms | `_cmd_client_query.py:877-891`, `:917-919` re-read; `_build_shared.py:88-89`, `_maven_cmd_discover.py:1285-1321` leaf only |
| L1-1 | The standing constraint "a spec it cannot place a bullet in is refused, never half-written" names a refusal no deliverable or edge defines, and the implementation adds none: every Done-when shape is written | checked (leaf) | refutes | `orchestrator.py:6243-6283` re-read: no refusal branch exists in the span |

**Layer 1 verdict:** findings — 1 (minor). Persisting the layer-1 verdicts onto the spec is not done: the spec moves to `plans/archive/` in this same reconciliation and no live reader (the prep-ready admission test) reads an archived spec.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `_cmd_client_query.py:877-891`, `:917-919` (re-read) | `test_cmd_resolve.py` suffix-only test and matched control (leaf) | none; the edge "module with no quality-gate" is pinned at unit level only (`_needs_profile_enrichment`), not through `resolve_command` (leaf, minor) | checked |
| 2 | `orchestrator.py:5885-5994`, `:6243-6283` (re-read) | the template-shape test and the edge tests (leaf; names re-read in the test file's `def` list) | the bare-label branch `:6262-6273` and `_prose_paragraph_after` `:5968-5985` have NO test: the test file's function list (`grep` of names at `b5c37e76b`) holds no bare-label, no wrapped-label and no `_prose_paragraph_after` test, so deleting the branch falls through to the `:6274-6281` join and recreates `**Done when:**; clause` with no test failing | checked |
| 3 | the two test files | see above | no existing assertion altered or deleted (leaf; both diffs add lines only); the template test asserts the order of the new bullet but not that it sits directly after the last Done-when bullet, and the cross-check fields of the return are not asserted on the bulleted shape (leaf, minors, not re-read) | checked |

**Layer 2 verdict:** findings — 5 (1 major, 4 minors). The major is a deliverable-3 gap: D3 asks for tests that fail when the behaviour is removed, and the branch that alone enforces "never append to the label line" when no bullets follow has none. Not shown by reading: test-first order with the recorded failing runs, 35458 passing tests, and the two declined review-body architecture rows.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `orchestrator.py:6257`, `:6274-6281` (re-read) | a wrapped label paragraph: `**Done when:** every clause below` / `holds:` / blank / `- a` / `- b` | the bullet search starts at the first non-blank line after the label, which is the prose `holds:`, so it returns no insertion point; the label is not bare, so the clause is joined onto the span's last line (`holds:; clause`), the bullets stay unchanged and the verb returns success: the plan's own silent-success defect through a wrapped label | minor |
| L3-2 | `orchestrator.py:6257` (re-read) | a label-form one-sentence Done-when followed by a blank line and an unrelated bullet list with no heading between | the bullet search runs to `len(lines)` for a label form, so the clause is added as `- clause` to the unrelated list instead of being joined to the sentence; the comment at `:6251` makes this deliberate but it conflicts with the spec's "join with `; ` for a single prose sentence" | minor |
| L3-3 | `orchestrator.py:5946`, `:5960` (re-read) | Done-when bullets followed directly by `1. other`, or a blank line and a `*` list | every non-blank line after a bullet is read as a lazy continuation, and a blank line followed by any bullet continues the walk, so the new bullet lands after an unrelated block | minor |

**Layer 3 not shown by reading:** the enrichment path that was unreachable for `quality-gate` is now live, so each CLI process that resolves `quality-gate` for a Maven module whose cheap gate equals `verify` runs `mvn -N help:all-profiles dependency:tree` (default 120 s timeout, `_maven_cmd_discover.py:1030-1033`, memoized per process) — its latency and frequency in real callers need a run. A non-str `executable` now raises at `_cmd_client_query.py:887` instead of comparing unequal; this matches the standing constraint and is not a defect.

**Layer 3 verdict:** findings — 3 (minors); D1 correct, D2 correct for the specified edges.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| plan-marshall:ref-code-quality | Method length < 50 preferred, 100 hard | deviates | `_append_deliverable_locked` spans `orchestrator.py:6117-6334` (218 lines, already over the limit before the change, about 26 net lines added at `:6243-6283`); the span is the leaf's count, not re-counted here |
| plan-marshall:ref-code-quality | Nesting depth max 3, complexity < 15 preferred, 20 max | deviates | `_bulleted_done_when_insert` (`orchestrator.py:5908-5964`, re-read) nests five deep (`while`, `else`, `if`, `if`, `if` at `:5950-5963`) |
| plan-marshall:ref-code-quality | A new guard or branch has a test that reaches it | deviates | `orchestrator.py:6262-6273` and `:5968-5985` (see layer 2) |
| plan-marshall:ref-code-quality | Fail closed: no success after skipped work | deviates | the wrapped-label shape (L3-1) |
| pm-dev-python:python-core | Naming | deviates | `nxt` at `orchestrator.py:5951` (re-read), `insert_at` rebound at `:6260` (leaf) |
| pm-dev-python:python-core | Type annotations, resource management, atomic write | conforms | `_cmd_client_query.py:877`, `orchestrator.py:5908`, `:5968`; one `atomic_write_file` at `:6287` under the guard (leaf) |
| plan-marshall spec standing constraints | Plain verbs never enrich; an unexpected map shape still errors; return fields added, none removed | conforms | `_cmd_client_query.py:902-920` (re-read), `:824-825`, `:887` (leaf) |
| spec standing constraint | A spec it cannot place a bullet in is refused | deviates | no placement refusal exists (L1-1) |

## Minors kept here (no deliverable)

| Finding | Severity | File:line |
|---------|----------|-----------|
| L1-1 un-definable refusal constraint | minor | `orchestrator.py:6243-6283` |
| L2 the template test pins the order, not the position directly after the last Done-when bullet | minor | `test_orchestrator_append_deliverable.py:656-672` (leaf, not re-read) |
| L2 the cross-check return fields are not asserted on the bulleted shape | minor | `test_orchestrator_append_deliverable.py:656` (leaf, not re-read) |
| L2 a numbered Done-when list under a bare label is joined onto its last item by this change; the lane's "pre-existing" label holds only for the variant with no blank line (the `_ANY_BULLET_RE` at `:5772`, which the leaf reads as not matching `1.`, was not re-read) | minor | `orchestrator.py:6267-6269` (re-read) |
| L2 the "module with no quality-gate" edge is pinned at unit level only | info | `test_cmd_resolve.py:1104` (leaf, not re-read) |
| L3-1, L3-2, L3-3 (above) | minor | `orchestrator.py:6257`, `:5946` |

## Metrics and Anomalies

- Tokens: `unknown` (the harness measured none; no defect).
- Effort: `unknown` (unmeasured at landing resolve; same class).
- Duration: not supplied.
- Anomalies: the build server preflight read `down` (`unreachable`) for the whole run, so every build ran `in_process_fallback` with no daemon use; the local full `verify` on `9e7907ecb` hit the learned timeout bound of 1765 s and the split gate was used on the head instead; CI `verify` on `301fb8fe4` first failed on an untouched `tools-script-executor` test (`test_executor_recovery.py::test_the_printed_command_recovers_the_executor`, a 300 s pytest-timeout) and passed on rerun, a lead for a flaky-test watch; one guard refusal (R7, a mistaken write path, corrected at once). These are the lane's own statements; none was re-read here.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed `4d5e2d13f` and `9e7907ecb`; its five inline findings were fixed and the threads replied and resolved; two review-body architecture rows (the enrichment execution authority and the linter/writer boundary) were declined with a reason and reported to the operator; Sourcery (optional) was refused on its monthly quota. `review-gate --pr-number 2148` re-read for this analysis: 0 unresolved threads, 0 body findings, `merge_allowed: true`, `all_handled` — equal to the landing's three numbers; `review_body_findings_handled` 0 of 0 is trivially equal (no finding to count). A lead, not a contradiction: the two declined architecture rows are body content the parser counts as 0 body findings, so `review_body_findings_total: 0` says nothing about them.
- CI/merge: merged through the merge queue; no rebase conflict. A base move (`59c981ebf`, the ledger land #2149) was merged into the branch at `9e7907ecb` before the second review.
- Sonar: `n/a` (the project does not use Sonar here); the lane's `sonar-facts` read `not_configured`.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-212 --status shipped`
- [x] row `pr` stamped — `#2148`
- [x] row `landing` stamped — `landings/PLAN-LB-212.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-212-quality-gate-profile-enrichment-and-done-when-append`
- [x] epic.md narrative reconciled (a Decisions entry; no Open Defect opened — see Follow-Ups)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated and committed with the row change

## Follow-Ups

Routed per the `default` plan profile (`standards/plan-profiles/default.md`, Handling leftovers), with the operator's focus rule for this epic (only high and critical items are tracked in `epic.md`):

- **Layer-2 major (no test reaches the bare-label branch `orchestrator.py:6262-6273`, `_prose_paragraph_after` `:5968-5985`) and the three layer-3 minors, reported to the operator, NOT staged.** None is high or critical, so no Open Defect is opened. If the operator wants them fixed, the standing leftover rule applies: they would join an open staged plan on a similar location (`orchestrator.py` is in no staged plan's surface), else the reusable leftover plan.
- The numbered-Done-when behaviour, the unrefusable-spec constraint and the complexity and naming deviations stay in the Minors table above.
- A flaky `tools-script-executor` test timeout is recorded here as a lead only.
- Collisions: none observed. Realized 4 files against 4 declared; the spec's surface was exact.
- Bundle source changed (`manage-architecture`, `plan-orchestrator`), so `/apply-changes` is owed for 212, like the landings before it.
