<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: 2026-12-17, PLAN-LB-216, 217 and 218 are shipped, analyzed and archived; cleanup, condense and handle-open ran. R=0 of N=3 (nothing running, nothing staged, nothing held). OPEN QUESTIONS TO THE OPERATOR, none answered yet: (1) grade the PLAN-LB-217 majors (landings/PLAN-LB-217.md: the close gate binds a worktree digest and not the check's verdict, the digest is independent of the diff the check read, a none verdict has no authority, the owed close has no verdict flags, an uninitialized submodule makes every close refuse), the two PLAN-LB-218 layer-2 majors (functional-review.md:300-302 still restates rubric section 2 and the detector misses it, :91 claims a verify-first record the rewrite deleted) and the PLAN-LB-215 layer-3 major (D5 same-arm is token-level, _cmd_mark_step.py:742-750): which are high, and which minors go into a new reusable leftover plan (every earlier plan is shipped, so a new plan is needed); (2) PLAN-LB-201: does an explicit off outrank a criterion that names the step; (3) PLAN-LB-184: which mechanism can tell a leaf from the main context, or is the gap accepted as unenforceable; (4) the recurring test_executor_recovery CI timeout (hit 211, 215, 216, 218): high or not; (5) whether the D9 consumer rollout (marshall-steward upgrade in the consumer repositories) has run. ROLLOUT NOTE from 217: a task already in_progress with no task_start_sha now fails closed at close as reversal_verdict_unobserved. OWED: /apply-changes for 207, 211, 212, 214, 215, 216, 217 and 218. Handle-open retired 7 entries, narrowed 2 and re-headed 1 (see the 2026-12-17 Decisions entry); the retired entries wait for the next cleanup to relocate. The ledger work of this round is committed in the ledger worktree; land it next.
**Phase**: orchestrating
**Archived**: 218 rows in queue/archive/, 218 files in plans/archive/ and 6 charters in workstreams/archive/
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| — | (empty) | — | — | — | — |
