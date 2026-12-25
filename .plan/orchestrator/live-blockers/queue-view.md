<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: R=3 of N=4. PLAN-LB-220, 221 and 222 are RUNNING (operator-confirmed); PLAN-LB-223 is EMITTED and awaits the operator's confirmed launch; PLAN-LB-224 to 227 are staged and wait for a free slot, next in queue order is PLAN-LB-224 (shares only manage-status/SKILL.md with 223; re-run the gates before emitting). All eight run without code review (skip-bot-review at PR creation, no reviewer triggered or awaited); a landing analysis must not count the missing bot review as a gap. The inbox is drained; the ledger is committed and not landed. OWED: /apply-changes for 207, 211, 212, 214, 215, 216, 217, 218 and 219 as last recorded; the installed skill now reads 0.1.2317, so check whether it was run before repeating it. OPEN for the operator, one per turn, most consequential first: (1) grade the two PLAN-LB-219 layer-3 majors L3-1 (execution.md:443 owed-close recipe: no decisions source, no --confirmed-reading) and L3-2 (workflow.md:83/85 baseline-less recovery can hide an earlier reversal), and say which 216/217/218/219 minors, if any, go into a new reusable leftover plan; (2) PLAN-LB-201: does an explicit off outrank a criterion that names the step; (3) PLAN-LB-184: which mechanism can tell a leaf from the main context, or is the gap accepted; (4) has the D9 consumer rollout (marshall-steward upgrade in consumer repos) run; (5) remove the snapshot marker in epic.md for a new condense generation (operator's act). Nothing further is staged without the operator's word.
**Phase**: orchestrating
**Archived**: 219 rows in queue/archive/, 219 files in plans/archive/ and 6 charters in workstreams/archive/
**Running**:
- PLAN-LB-220 (WS-05)
- PLAN-LB-221 (WS-01)
- PLAN-LB-222 (WS-02)
**Queue** (staged, in order):
1. PLAN-LB-223 (WS-01)
2. PLAN-LB-224 (WS-01)
3. PLAN-LB-225 (WS-01)
4. PLAN-LB-226 (WS-02)
5. PLAN-LB-227 (WS-06)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-220 | WS-05 | running | marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py; test/plan-marshall/runbook-lane/test_runbook_lane_review_gate.py; test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_lifecycle.py | runbook |
| 2 | PLAN-LB-221 | WS-01 | running | marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-tasks/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_crud.py; marketplace/bundles/plan-marshall/skills/ref-workflow-architecture/standards/execute-task-skills.md; test/plan-marshall/manage-tasks/test_manage_tasks_finalize_step.py; test/plan-marshall/manage-tasks/test_manage_tasks_update_done_refused.py | runbook |
| 3 | PLAN-LB-222 | WS-02 | running | marketplace/bundles/plan-marshall/skills/phase-4-plan/standards/breaking-refactor-task-split.md; marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md; test/plan-marshall/manage-tasks/test_owed_build_planned_failure.py | runbook |
| 4 | PLAN-LB-223 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_review_round_tie.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/review_support.py; test/plan-marshall/manage-status/test_mark_step_done_review_round.py; test/plan-marshall/phase-6-finalize/test_review_support.py | runbook |
| 5 | PLAN-LB-224 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py; marketplace/bundles/plan-marshall/skills/manage-status/scripts/manage-status.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/pre_merge_gate.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup.md; test/plan-marshall/manage-status/test_loop_back_waive_refire.py; test/plan-marshall/phase-6-finalize/test_lb55_merge_head_binding.py | runbook |
| 6 | PLAN-LB-225 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/extension-api/SKILL.md; marketplace/bundles/plan-marshall/skills/extension-api/scripts/extension_api.py; marketplace/bundles/plan-marshall/skills/extension-api/standards/ext-point-execution-context-workflow.md; test/plan-marshall/extension-api/test_execution_context_workflow_resolution.py; test/plan-marshall/extension-api/test_extension_api_resolve_workflow.py | runbook |
| 7 | PLAN-LB-226 | WS-02 | staged | marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py; test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py; test/plan-marshall/manage-status/test_mark_step_done_build_verdict_unreadable.py; test/plan-marshall/manage-tasks/test_freshness_notation_crosscheck.py | runbook |
| 8 | PLAN-LB-227 | WS-06 | staged | marketplace/bundles/pm-documents/skills/ref-asciidoc/SKILL.md; marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_validate.py; marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/asciidoc.py; test/pm-documents/ref-asciidoc/test_asciidoc.py | runbook |
