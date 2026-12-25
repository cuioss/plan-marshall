# Landing Analysis: PLAN-LB-220 — review-gate reads CodeRabbit's new review body and ignores quoted concerns

epic: live-blockers
workstream: WS-01
pr: #2183 (https://github.com/cuioss/plan-marshall/pull/2183)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-220.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2183 is merged: merge commit `adb12b149df6c9c12ef03d792f3abd24e35d6926`, parent `47ca0fa64` (#2182). `git show --stat` reads 5 files, +1112/-19: `runbook_lane.py` (declared), `runbook-lane/SKILL.md` (not declared, documents the three deliverables) and three new test files in place of edits to the two declared ones, which the lane explains with the 400-line module budget. PR checks: `verify / conclusion` SUCCESS, CodeRabbit and Sourcery SKIPPED by the `skip-bot-review` label. `review-gate --pr-number 2183` re-read after the merge: 0 threads, 0 body findings, `merge_allowed: true`. The missing bot review is the operator's instruction for this batch and is not a gap.

`inbox landing-check` reports `complete: false` on `total_tokens` and `effort`, both `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own `git show --stat`.

**Halt-answer provenance:** none to read; a runbook lane has no halt store and the message records no operator question.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Read the current layout | shipped | `_read_layout_groups`, `_layout_group_count`, `_BADGE_SECTIONS` (re-read); a one-entry `Minor` group counts 1 and blocks (run by the orchestrator) |
| 2. Unread findings stop the gate | shipped | `_unread_findings_reason` (re-read); covers the two markers the spec names, not the layout's inline-entry marker (L3-1) |
| 3. A concern is read from the reviewer's own words | shipped | `_own_words`, `_without_learnings`, `_without_block_quotes` (re-read) |

Spec hypotheses: all confirmed by the lane. The spec's list of badge names omitted `Trivial`, which the lane added.

## Three-Layer Analysis

Read on three layers by one read-only `execution-context-level-5` leaf for this landing alone, which ran no build and no test. The orchestrator re-read the cited code at `41260903e` and ran the parser functions on constructed bodies (a throwaway script outside the repository) for the points marked "reproduced".

- **Dispatch:** one leaf; reason: this gate decides whether an unhandled review may merge.
- **Verdict:** no blocker, no major. Layer 2: 1 minor. Layer 3: 4 minors. No body in the observed layout was found that holds findings and reads as 0.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L3-1 | 3 | minor | An inline entry (`<!-- actionable-inline: -->`) outside every badge group, whose thread is not in the read, counts 0 and the merge is allowed. The unread check looks for the other two markers only. Observed bodies keep these entries inside badge groups, and the thread is normally in the read | `runbook_lane.py:4716-4735` (reproduced) |
| L2-1 | 2 | minor | The lane's report states the nested-group limit the wrong way round, and its "only one that can under-count" is not right (L3-1). The code treats a nested count that is NOT LARGER than the outer count as covered by it | `runbook_lane.py:4581-4586` (re-read) |
| L3-2 | 3 | minor | An unescaped `<details>` tag in an entry's text makes the group read as never closed; the gate answers `undecidable_read` and no disposition clears it. The escaped form reads correctly | `runbook_lane.py:4642-4645` (reproduced) |
| L3-3 | 3 | minor | `Critical` is not in the badge table, so a `Critical` group whose thread is handled is counted again as `unclassified` and needs a disposition. Safe direction | `runbook_lane.py:3250-3257` (reproduced) |
| L3-4 | 3 | minor | The lazy continuation line of a block quote is read as the reviewer's own words, so a concern phrase there still blocks a resolved thread | `runbook_lane.py:5012-5034` (reproduced) |

**Why L3-2 is not a major.** The leaf asked for that grade if CodeRabbit does not escape HTML in this layout. The saved review text of #2156, #2157, #2160 and #2163 (11 layout markers) writes code as `<code>` elements and an apostrophe as `&apos;`, so the entry text is escaped HTML. No body in the sample mentions a tag, so the escaping of `<` itself is inferred and not observed. The same sample carries no `Critical` badge.

Confirmed by the leaf: the thread de-duplication matches the finding id and never path and line, so a foreign thread cannot drop an entry; no ordinary text was found in which quote stripping swallows the reviewer's own concern; the new ids are stable on a re-read; no other module calls the changed functions; no new quadratic pattern beyond the disclosed one.

**Not shown by reading:** the lane's run results, its hand counts on the four pull requests, and that all 68 new tests fail on the old base.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| ADR-019 | deviates in L3-1 only | every other unread shape traced is `undecidable_read` or `unclassified` |
| CLAUDE.md Documentation Standards | conforms | `runbook-lane/SKILL.md` describes present behaviour |
| CLAUDE.md Commit Trailer | deviates | not added, because the session's system instructions forbid attribution lines; disclosed by the lane |
| spec: Expected Surface | deviates, explained | three new test files and `SKILL.md`, see above |

## Metrics and Anomalies

- Tokens unknown. Three self-review rounds, clear at round 3; full `verify` green at the merged head (lane, 35938 tests).
- Lane process: a few shell file operations, two `git grep` calls and one command substitution, all disclosed.

## Collisions with plans in flight

- None. No plan in flight declares `runbook_lane.py`.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2183; `landing`; `plan_marshall_plan_id`
- [x] epic.md Decisions entry; inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- Nothing staged (default profile). The four layer-3 minors share one file and one theme (the layout reader) and fit one deliverable of a leftover plan.
- OWED: `/apply-changes`; until it runs the installed `review-gate` reads the new layout as 0 body findings.
