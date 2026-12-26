# Landing Analysis: PLAN-LB-225 — resolve-workflow reads a bare skill notation

epic: live-blockers
workstream: WS-01
pr: #2188 (https://github.com/cuioss/plan-marshall/pull/2188)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-225.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2188 is merged: merge commit `1b896acc90acf0dbd9b20848e81ea40d9d35a141`, parent `4032b27ee` (#2192). `git show --stat` reads 7 files, +194/-32, against 5 declared: all five were touched, plus `agents/execution-context.md` and `ref-workflow-architecture/standards/agents.md`, which listed the accepted forms and would have become incomplete (disclosed). PR checks: `verify / conclusion` SUCCESS, CodeRabbit and Sourcery SKIPPED by the `skip-bot-review` label. `review-gate --pr-number 2188` re-read after the merge: 0 threads, 0 body findings, `merge_allowed: true`. The missing bot review is the operator's instruction for this batch and is not a gap.

`inbox landing-check` reports `complete: false` on `total_tokens` and `effort`, both `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own `git show --stat`.

**Halt-answer provenance:** none to read; a runbook lane has no halt store and the message records no operator question.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Read `{bundle}:{skill}` as its SKILL.md | shipped | `extension_api.py` § `parse_workflow_notation` (re-read) |
| 2. The roster's skill steps resolve | shipped | roster-derived test; the orchestrator ran the verb on main for `plan-marshall:plan-retrospective` and got its `SKILL.md` |
| 3. State the accepted forms | shipped | both named documents and two more |

Spec hypothesis: confirmed for the verb. Whether real finalize runs forwarded the bare notation was not observed.

## Three-Layer Analysis

Read on three layers by one read-only `execution-context-level-5` leaf for this landing alone. By reading: no build, no test run, no write. The orchestrator re-read the parser and the dispatch audit at `16affe78c` and ran the shipped verb twice.

- **Verdict:** no blocker, no major. Layer 3: 2 minors, 2 infos.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L3-1 | 3 | minor | A notation whose path was forgotten now resolves to the skill's router document where it was refused before. `plan-marshall:phase-6-finalize` answers `success`, although that document declares no workflow. The missing check is older (the explicit `/SKILL.md` form has it too); a plain omission reaches it now. The spec asked for this form | `extension_api.py:240-241` (re-read, reproduced) |
| L3-2 | 3 | minor | One document now has two working spellings, and the retrospective's dispatch audit counts by raw spelling, so a step dispatched once each way can hide one missing `[DISPATCH]` line of another step. Measurement only | `check-dispatch-audit.py` § `_distinct_finalize_dispatches` (re-read) |
| L3-3 | 3 | info | A script notation, a segment with whitespace and a `project:` step id end as a probed miss without the format hint. Still `workflow_not_found` | `extension_api.py` (re-read) |
| L3-4 | 3 | info | The roster test would stay green when only one of its two rows is lost; the roster closure test covers that | leaf |

Confirmed by the leaf: the two reported steps reach their own workflow document, the same file the dispatch table names for `automatic-review`; the location restriction holds; the parser has one caller and nothing relies on the old refusal; a leaf loads the document once when it also stands in `skills[]`; no coverage was lost.

**Not shown by reading:** the lane's run results.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| ADR-019 | conforms | a missing skill stays an error naming every probed path |
| CLAUDE.md No duplication | conforms | two documents now point at the addressing table |
| CLAUDE.md Commit Trailer | deviates | not added, because the session's system instructions forbid attribution lines; disclosed by the lane |

## Metrics and Anomalies

- Tokens unknown. Two self-review rounds, clear at round 2. One local test run ended on a tool-environment setup error and passed on repeat (see PLAN-LB-227 Follow-Ups).

## Collisions with plans in flight

- None.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2188; `landing`; `plan_marshall_plan_id`
- [x] epic.md Decisions entry; inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- Nothing staged (default profile). A `project:` step still does not resolve; out of scope, recorded in the epic.
- OWED: `/apply-changes`.
