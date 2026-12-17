<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: 2026-12-17, ledger land #2159 merged (merge 01ab1ee06). PLAN-LB-217 (now 5 of 8 deliverables: the 207 directory path_preserved major and the SHA-256 digest-verb major were appended before emit) is EMITTED and awaiting the operator's confirmation; record it launched/running only on the operator's word (R=2 running: PLAN-LB-216 and PLAN-LB-218; with 217 confirmed R=3 of N=3, no free slot). Emitted command: /plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-217-reversal-check-verdict-record-and-recorded-decision-checks.md. REPORTED TO THE OPERATOR, NOT STAGED (default profile): the 215 layer-3 major (D5 same-arm is token-level, _cmd_mark_step.py:619-663 and :746-750; the operator's answer on whether it is high is still open), the 215 minors (landings/PLAN-LB-215.md), the 207 minors, the 211, 212 and 214 minors. OPEN QUESTIONS TO THE OPERATOR: (1) is the 215 layer-3 major high, and which minors go into a new reusable leftover plan (215, 217 and 218 are started or full), (2) whether the D9 consumer rollout has run. Owed: /apply-changes for 207, 211, 212, 214 and 215. Next: confirm 217 running, then when 216, 217 or 218 lands drain and analyze it. The emit record and this anchor are committed in the ledger worktree and not yet landed.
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
