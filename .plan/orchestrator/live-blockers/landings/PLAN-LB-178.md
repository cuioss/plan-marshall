# Landing Analysis: PLAN-LB-178 — The documented `phase-4-plan` Step 8 `qgate add` call is accepted by the script, and a guard test pins every documented `qgate add` call to the script's vocabularies

epic: live-blockers
workstream: WS-01
pr: #2065 (merge `7562120a26f944997685c6e6b3932f6f6b20ab31`, merge queue, 4 files, +669 −7)

> Landing record for one shipped plan. Source: inbox message `rb-lb-178-phase-4-qgate-type-drift-and-guard-001` (landing-check `complete: false`, missing key `total_tokens`; the OpenCode harness measured none, so the lane wrote `unknown`: no defect, ruling 2026-10-23 item 4). The lane's report is a lead; the PR state, the merge commit and the merged code were read independently below.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. The Step 8 call is corrected and the sweep is done | shipped-modified | `phase-4-plan/SKILL.md:919` is now `--type triage --severity warning` (re-read). The sweep found the second family member the spec asked about: the Q-Gate 2.14 severity scale (`q-gate-validation.md:714-715`, `:724`, `:730`, `high`/`low` to `error`/`warning`), the Step 8b `--source` prose (`phase-4-plan/SKILL.md:993`, to `qgate`), and the matching prose at `phase-2-refine/standards/refine-workflow-detail.md:943`. The last file is outside the spec's Expected Surface and is a consistency edit the lane disclosed. |
| 2. The guard test | shipped-modified | New `test/plan-marshall/manage-findings/test_qgate_add_documented_vocabulary.py` (28 test functions in the merged file). It imports `FINDING_TYPES`, `FINDING_SEVERITIES` and `QGATE_SOURCES` (`:47`), fails on an empty population (`:349`) and below a floor of five graded documents (`:353`), and requires `checked > 0` per flag (`:366`). It goes beyond the spec by also grading `--source`. The spec's "written against the unfixed tree first" is met as `mutation-after` only (the fix commit is the parent of the test commit); the lane says so. |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, the `orchestrator.analyze` surface, `[DISPATCH]` recorded at the resolve). The orchestrator re-read the points marked below at their `file:line` at the merge commit; the reading is by reading only, no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: a new extractor with a parsing grammar and its own controls, where only a read of the extractor against the documents shows whether the guard can miss a value; the lane's report cannot vouch for that.
- **Verdict:** layer 1 findings (1 minor, 5 confirming or not shown); layer 3 findings (3 minor, 4 info, no blocker, no major). Layer 2 is clean once one artifact is removed: the leaf's "7 files, 21 tests" narrative finding came from the orchestrator's own brief (which said 7 files and quoted the PR's "+20 more"), not from the lane, and is discarded. The diff has 4 files, all explained.

**Re-read by the orchestrator at file:line (held):** `phase-4-plan/SKILL.md:915-922`; the ALL-CAPS slot rule (`test_qgate_add_documented_vocabulary.py:260-292`, in particular `:290-291`); the tautological scan-root test (`:376-378`); the source-control docstring (`:445`); the stat (4 files, +669 −7) and the file list. **Not re-read, recorded as unverified leads:** the `_INVOCATION` pattern at `:70` and so the claim that the prose sites the sweep corrected are outside the guard's reach; the whole-line flag scan at `:240`; the backslash-only line join at `:131`; the quoted-placeholder case at `:274`; the `Invocation.line` field (`:102`); the `_DOCUMENTED_ROOT` definition at `:53`; that quality-gate passed on the final head; sweep completeness over the other documents.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | OBSERVED: `phase-4-plan/SKILL.md:919` was `--type warning`. | checked | confirms | `phase-4-plan/SKILL.md:919` (re-read after the change; the removed line is in the diff) |
| L1-2 | OBSERVED: `FINDING_TYPES` (`constants.py:96`) has no `warning`; `FINDING_SEVERITIES` (`:126`) is `error`, `warning`, `info`. | checked | confirms | `tools-file-ops/scripts/constants.py:96`, `:126` (leaf) |
| L1-3 | OBSERVED: `manage-findings.py:542` declares `qgate add --type` with `choices=FINDING_TYPES`; `--source` choices are `QGATE_SOURCES` (`:541`), `--severity` choices are the severities alias (`:547`). | checked | confirms | `manage-findings.py:541-547` (leaf) |
| L1-4 | HYPOTHESIS (other calls carry the same drift): partly confirmed, but by a shape the spec's D2 cannot see. The second member was a bare `{severity}` placeholder resolved in prose to `high`/`low`; D2 as specified grades literal values, and the merged extractor skips bare placeholders. The guard would not have caught the drift the sweep found. | checked | confirms | `q-gate-validation.md:724`; `test_qgate_add_documented_vocabulary.py:288-292` |
| L1-5 | The spec says to extend an existing canonical-invocation guard if one covers `manage-findings` calls; the lane says none does. | not_shown_by_reading | none | the leaf had no content search |
| L1-6 | The spec's fail-first order against the unfixed tree. | not_shown_by_reading | none | the failing run logs live under `.plan/local` and were not read; the commit order shows mutation-after |

**Layer 1 verdict:** findings — one minor (L1-4, a design limit of D2 as written, no persisted verdict: PLAN-LB-178 is a landed spec and no longer belongs to the staged corpus), two not shown by reading, three confirming.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `phase-4-plan/SKILL.md:919`, `:993`; `q-gate-validation.md:714-730`; `refine-workflow-detail.md:943` | the guard (the lane ran it against the reverted line: 15 passed, 1 failed on `SKILL.md:919`; log not read) | `refine-workflow-detail.md` is outside the Expected Surface, disclosed and explained | checked |
| 2 | `test_qgate_add_documented_vocabulary.py:47`, `:349-366`, `:422-452` | the matched controls at `:422-452` (an off-vocabulary type, severity and source each reported) | none | checked |

- **L2-1 (minor, not shown).** The PR's test evidence stops at head `6c6b98194`, where the file was about 346 lines; the merged file is 662 lines. A green run on the final head rests on the lane's report (the merge queue's run passed, and the landing names CI green on `00f1b5b0e`, `9ac710c40`, `dc5f1f5e4`).
- **Lane claims the diff bears out:** 4 files, +669 −7, nothing under `.plan/`. The residue the lane names, `phase-3-outline/standards/outline-workflow-detail.md:677` (`severity: blocking` for an `architecture-mismatch` finding, a value `FINDING_SEVERITIES` lacks), is confirmed by the leaf and outside the guard.

**Layer 2 verdict:** clean beyond the not-shown items above.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `test_qgate_add_documented_vocabulary.py:290-291` | A document says `--type WARNING` or `--severity HIGH`. | The ALL-CAPS token is treated as a slot name unless it case-folds into the flag's vocabulary; `warning` is not a type and `high` is not a severity, so the check returns `[]` and the value argparse rejects passes the guard silently, including the upper-cased form of the reported drift. The case-drift control (`:455`) covers only an in-vocabulary fold. (Re-read.) | minor |
| L3-2 | `test_qgate_add_documented_vocabulary.py:445` | Restore `qgate-module-mapping` at `phase-4-plan/SKILL.md:993` or `high` at `q-gate-validation.md:714`. | The docstring says a reintroduction of the corrected source "would pass otherwise", which implies the guard covers it. The prose sites carry no `manage-findings qgate add` on their own logical line, so the extractor would not read them (lead: `_INVOCATION` not re-read). The guard stays green. | minor (lead) |
| L3-3 | `test_qgate_add_documented_vocabulary.py:376-378` | n/a | `test_the_scan_root_is_the_marketplace_corpus` asserts `_DOCUMENTED_ROOT == MARKETPLACE_ROOT.parent`; the leaf reads `:53` as defining it that way, so the test cannot fail and adds no coverage. (The assertion is re-read; the definition at `:53` is not.) | minor |
| L3-4 | `:240`, `:131`, `:274`, `:229-230`, `:102` | A table row holding a `qgate add` mention beside another command's flag; a call wrapped without a trailing backslash; a quoted placeholder; the docstring return shape; an unread field. | A false failure (loud) in two cases, a silent miss in one (the unwrapped call), a stale docstring and an unused field. Whether any live document has the shape is not shown. (Leaf, not re-read.) | info |

**Layer 3 not shown by reading:** that quality-gate and the whole test tree passed on the final head; sweep completeness over documents the leaf could not search.

**Layer 3 verdict:** findings — 3 minor, 1 info (4 rows). No blocker, no major; nothing fails open on an observed input, so under the focus rule these are BACKLOG minors that ride a plan editing this test file.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Documentation Standards | No timestamps | deviates (pre-existing) | `q-gate-validation.md:730`, a line this diff edits, still carries example dates (2026-04-08, 2026-04-15) and a PR number; they predate the change and are illustrative |
| CLAUDE.md § Documentation Standards | No duplication | deviates (pre-existing) | `refine-workflow-detail.md:943` says the verdict rule lives in the central standard only, yet restates the severity mapping; the restatement was updated rather than removed |
| CLAUDE.md § Documentation Standards | Current state only | conforms | the doc edits replace values in place |
| spec Standing Constraint | vocabularies are the authority, constants not widened | conforms | `constants.py` is not in the diff |
| spec Standing Constraint | no change under `.plan/orchestrator/` | conforms | 4 paths, none under `.plan/` |
| pm-dev-python:pytest-testing | every test can fail | deviates | `:376-378` (L3-3) |
| plan-marshall:ref-code-quality | documentation accuracy | deviates | `:229-230` docstring and `:445` docstring (L3-2, L3-4) |

## Metrics and Anomalies

- Tokens: `unknown` (the harness measured none; recorded as unobserved, not zero).
- Duration: not measured by the landing.
- Anomalies: the CodeRabbit first trigger was refused on quota and the 90-minute wait was honoured before the re-trigger was accepted; the lane recorded `self-review: budget-exhausted` after three rounds. The lane reports four rule breaks of its own (a `rm` the guard refused, two sub-agent shell constructs, one shell `grep`), recorded here, none with an effect on the merged tree.

## Routing and Merge Behavior

- Review: `coderabbit` (required) reviewed after the quota wait; five findings, four fixed and one declined with a stated reason (deriving the flag map from the parser is the framework the plan excludes). `sourcery` (optional) refused on its own budget. Re-read at the merge: `review-gate --pr-number 2065` reports 0 unresolved threads and 5 body findings, matching the landing. `merge_allowed: false, reason: body_findings_undisposed` is the gate's own blindness to the run's progress file: `review_body_findings_handled` is **not fully re-verified**, because the progress file carries `finding:` lines for `inline-1` to `inline-3` only (`inline-4` and `inline-5` were fixed on later heads and have no line there); recorded as not re-verified, not as a difference.
- CI/merge: merged through the merge queue (run `46347350592`); `ci pr view` reports `state: merged`, merge commit `7562120a2`, which matches the landing. No rebase conflict.
- Sonar: `n/a` (not enabled for this project; ruling 2026-10-28).

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-178 --status shipped`
- [x] row `pr` stamped — `2065`
- [x] row `landing` stamped — `landings/PLAN-LB-178.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-178-phase-4-qgate-type-drift-and-guard`
- [x] epic.md narrative reconciled against the queue rows
- [x] the layer-3 minors recorded as one BACKLOG Watch entry
- [x] inbox message consumed (`inbox archive`), then the row and spec archived as a pair
- [x] resume anchor updated; `queue-view.md` regenerated

## Follow-Ups

- The three guard minors (L3-1, L3-2, L3-3) and the pre-existing prose drift at `outline-workflow-detail.md:677` ride any plan that edits `test_qgate_add_documented_vocabulary.py` or `phase-3-outline/standards/outline-workflow-detail.md`; nothing is staged (focus rule: none fails open on an observed input).
