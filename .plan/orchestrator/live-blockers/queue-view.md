<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: 2026-12-17, ledger land #2158 merged (merge 3c99be89c) carrying the 215 analysis, the 216 start, the 218 staging/emit/start and the companion removal. PLAN-LB-215 shipped (#2154). Running (operator-confirmed): PLAN-LB-216 and PLAN-LB-218 (R=2 of N=3, one slot free, capacity determinate, no outstanding emit). HELD ON PURPOSE, staged, admitted, not emitted: PLAN-LB-217 (dependency on 207 met; a staged plan takes appended deliverables, a started one does not). REPORTED TO THE OPERATOR, NOT STAGED (default profile): the 215 layer-3 major (D5 same-arm is token-level: an unreadable red verify -Ppre-commit build row is cleared by a plain whole-tree verify success, _cmd_mark_step.py:619-663 and :746-750; design-bound, reach not shown), the 215 minors (landings/PLAN-LB-215.md), the 207 layer-3 majors (reversal_check.py:796 directory decision; execute-task SKILL.md:62 SHA-256 no verb computes), the 207, 211, 212 and 214 minors. OPEN QUESTIONS TO THE OPERATOR: (1) append the 207 majors to PLAN-LB-217 before emitting it, or emit it as is into the free slot, (2) whether the 215 layer-3 major is high, and which minors go into a new reusable leftover plan (215 and 218 are started and full), (3) whether the D9 consumer rollout has run. Owed: /apply-changes for 207, 211, 212, 214 and 215. Next: when 216 or 218 lands, drain and analyze it; emit 217 or a leftover plan as the operator decides. This anchor update is committed in the ledger worktree and rides the next land.
**Phase**: orchestrating
**Archived**: 215 rows in queue/archive/, 215 files in plans/archive/ and 6 charters in workstreams/archive/
**Running**:
- PLAN-LB-216 (WS-04)
- PLAN-LB-218 (WS-01)
**Queue** (staged, in order):
1. PLAN-LB-217 (WS-01)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-216 | WS-04 | running | marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/conflict_gate.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/emit-landing.md; marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py; test/plan-marshall/phase-6-finalize/test_conflict_gate_d2.py; test/plan-marshall/phase-6-finalize/test_conflict_gate_merge_route.py; test/plan-marshall/plan-orchestrator/test_landing_completeness.py | runbook |
| 2 | PLAN-LB-217 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-solution-outline/scripts/_criteria_snapshot.py; marketplace/bundles/plan-marshall/skills/manage-solution-outline/scripts/manage-solution-outline.py; marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_cmd_step.py; marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py; marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md; test/plan-marshall/manage-solution-outline/test_manage_solution_outline_cli.py; test/plan-marshall/manage-tasks/test_manage_tasks_finalize_step.py; test/plan-marshall/phase-5-execute/test_reversal_check.py | runbook |
| 3 | PLAN-LB-218 | WS-01 | running | marketplace/bundles/plan-marshall/skills/manage-config/scripts/_cmd_sync_defaults.py; test/plan-marshall/manage-config/test_sync_defaults.py; test/plan-marshall/phase-6-finalize/test_code_review_contract.py; test/plan-marshall/phase-6-finalize/test_functional_review_contract.py | runbook |
