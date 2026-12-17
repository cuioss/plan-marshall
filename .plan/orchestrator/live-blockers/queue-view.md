<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: 2026-12-17, PLAN-LB-216, 217 and 218 are shipped, analyzed, archived and landed; the ledger is landed (PRs 2161 and 2162). PLAN-LB-219 (runbook lane, WS-01, 8 deliverables) is RUNNING at the operator's confirmation. R=1 of N=3; nothing else is staged. NEXT: wait for the PLAN-LB-219 landing message in the inbox, then run /plan-orchestrator analyze slug=live-blockers; at the landing expect the rollout and fidelity checks on deliverables 1-3 (close gate binding, none authority, owed close), the submodule digest, the rubric restatement and restored verify-first record, the whole-arm supersede and the test_executor_recovery timeout fix. STILL OPEN TO THE OPERATOR, none answered: (1) which PLAN-LB-216/217/218 minors, if any, join a new reusable leftover plan (every other plan is shipped); (2) PLAN-LB-201: does an explicit off outrank a criterion that names the step; (3) PLAN-LB-184: which mechanism can tell a leaf from the main context, or is the gap accepted as unenforceable; (4) whether the D9 consumer rollout (marshall-steward upgrade in the consumer repositories) has run; (5) condense: whether to remove the snapshot marker at epic.md:222 to start a new generation (operator's act). OWED: /apply-changes for 207, 211, 212, 214, 215, 216, 217 and 218. The retired handle-open entries wait for the next cleanup to relocate.
**Phase**: orchestrating
**Archived**: 218 rows in queue/archive/, 218 files in plans/archive/ and 6 charters in workstreams/archive/
**Running**:
- PLAN-LB-219 (WS-01)
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-219 | WS-01 | running | marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py; marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_cmd_step.py; marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py; marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/review-rubric.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/workflow/functional-review.md; marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md; marketplace/bundles/plan-marshall/skills/script-shared/scripts/worktree_digest.py; test/plan-marshall/manage-status/test_mark_step_done_build_verdict_unreadable.py; test/plan-marshall/manage-tasks/test_manage_tasks_finalize_step.py; test/plan-marshall/phase-5-execute/test_reversal_check.py; test/plan-marshall/phase-6-finalize/_review_contract_scanners.py; test/plan-marshall/phase-6-finalize/test_functional_review_contract.py; test/plan-marshall/tools-script-executor/test_executor_recovery.py | runbook |
