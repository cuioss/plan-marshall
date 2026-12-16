<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: 2026-12-16, ledger land in progress on the operator's order 'land all changes'. Running: PLAN-LB-211, PLAN-LB-212 and PLAN-LB-214 (R=3 of N=3, no free slot); 212 and 214 confirmed running by the operator, both runbook lane, queue rows transitioned. Held: PLAN-LB-207 (dependency declaration unreadable; add a Depends on line to its spec, then land before an emit). Inbox empty. handle-open COMPLETE at threshold 68 (knob orchestrator.decision_confidence_threshold 68 carried in the ledger worktree .plan/marshal.json and riding this land; the main checkout copy was set back to 69 and is clean). Decided by the orchestrator: headlines closed for items 40, 41, 31 (blocking half), 52; item 5 retired; items 1, 2, 3, 7, 8, 12 confirmed real with follow-ups named. Decided by the operator: item 16 (fail closed), 24 (refresh-verb test), 60 (retire), 208 landing (c) (compile via the orchestrator handback), PLAN-LB-202 invocation point and decision form, PLAN-LB-184 halt answer (answered_by). NOTHING STAGED. STANDING LEFTOVER RULE (operator): a leftover joins an existing plan on a similar location (up to 8 deliverables), else ONE reusable leftover plan; CodeRabbit limits plans per hour. PLAN-LB-214 is now running, so it can no longer host follow-ups: the lessons-routing-126 post-merge wait and the 210 required-queue stop (with the 210 D1 residue) go to the leftover plan or a new plan on the phase-6-finalize surface. Named follow-ups for the leftover plan: the 209 majors and 208 (c) on manage-execution-manifest, the 201 identity token, the 204 accepted-scope hash and the 189 supersede on manage-status, the 199 executor read, the item 24 refresh-verb test, the 202 finalize-step verdict record; their own plans: the 202 recorded decision check and the 184 answered_by. Standing questions still open: PLAN-LB-202 L2-1 and PLAN-LB-201 L2-1; separator refusal strictness (206 L1-1, in history.md). epic.md about 142 KB against the 80000 warn knob. Next: when 211, 212 or 214 lands, drain and analyze it; the operator words staging of the follow-up plans.
**Phase**: orchestrating
**Archived**: 210 rows in queue/archive/, 210 files in plans/archive/ and 6 charters in workstreams/archive/
**Running**:
- PLAN-LB-211 (WS-05)
- PLAN-LB-212 (WS-02)
- PLAN-LB-214 (WS-04)
**Queue** (staged, in order):
1. PLAN-LB-207 (WS-01)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-207 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py; marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md; test/plan-marshall/phase-5-execute/test_reversal_check.py | runbook |
| 2 | PLAN-LB-211 | WS-05 | running | marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md; marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py; marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py; test/plan-marshall/runbook-lane/test_runbook_lane.py; test/plan-marshall/runbook-lane/test_runbook_lane_review_gate.py; test/plan-marshall/workflow-integration-github/test_github_pr_fetch_findings.py | runbook |
| 3 | PLAN-LB-212 | WS-02 | running | marketplace/bundles/plan-marshall/skills/manage-architecture/scripts/_cmd_client_query.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; test/plan-marshall/manage-architecture/test_cmd_resolve.py; test/plan-marshall/plan-orchestrator/test_orchestrator_append_deliverable.py | runbook |
| 4 | PLAN-LB-214 | WS-04 | running | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/ci_complete_precondition.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/ci-verify.md; marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py; test/plan-marshall/manage-architecture/test_consumer_ceiling_via_seam.py; test/plan-marshall/phase-6-finalize/test_ci_complete_precondition_checks.py; test/plan-marshall/workflow-integration-github/test_github_pr_bot_completion.py | runbook |
