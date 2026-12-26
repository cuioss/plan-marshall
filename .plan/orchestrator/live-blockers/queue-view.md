<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: R=0 of N=4. Nothing is staged and nothing runs. PLAN-LB-228 (#2202, merge 5e227e105) was analyzed on 2026-12-26 and closes the four open majors (221 L3-1, 224 L1-1, 219 L3-1 and L3-2). NEXT: wait for the operator. OPEN MAJOR, reported and staged by no plan: 228 L3-1, an owed fix task whose build is red again stalls the execute phase (first Open Defect; the fix is one call in the All owned branch of execution.md, the way out today is manage-tasks update --status pending on the fix task). OWED: /apply-changes for 228 alone. Checked on 2026-12-26: the installed bundles 0.1.2338 to 0.1.2340 carry PLAN-LB-227, the last of the batch, and none carries 228; the executor of the main checkout dates from 2026-12-18 and states 0.1.2304, so its regeneration is owed too. OPEN for the operator, one per turn, most consequential first: (1) stage a plan for 228 L3-1; (2) say which 216 to 228 minors, if any, go with it into a new reusable leftover plan (themes: the planned-failure group of 222 L1-1, L3-1, L3-2, L3-3; the layout-reader group of 220 L3-1 to L3-4; the close group of 221 L1-1, L3-3; the baseline and reset group of 228 L3-2 to L3-5; the text group of 226 L3-1, L3-2 and 227 L3-3; the git-lfs false clean of 227 L3-1; the tool-environment race of test_target_tree_foundational_skill_freshness seen by 221, 225, 226 and 227, with the same ensurepip error in 228; the stale uv.lock on main); (3) PLAN-LB-201: does an explicit off outrank a criterion that names the step; (4) PLAN-LB-184: which mechanism can tell a leaf from the main context, or is the gap accepted; (5) has the D9 consumer rollout (marshall-steward upgrade in consumer repos) run; (6) remove the snapshot marker in epic.md for a new condense generation (operator's act; Decisions, 80 percent of the file, stay verbatim in any case). Spec-authoring note: the Done-when clause that a control passes before the change fits only a change to existing behaviour, not a new option. Nothing further is staged without the operator's word.
**Phase**: orchestrating
**Archived**: 228 rows in queue/archive/, 228 files in plans/archive/ and 6 charters in workstreams/archive/
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| — | (empty) | — | — | — | — |
