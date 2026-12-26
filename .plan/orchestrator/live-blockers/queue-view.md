<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: R=3 of N=4. PLAN-LB-224 (#2189 open), 225 (#2188 open) and 226 are RUNNING (operator-confirmed). PLAN-LB-227 is EMITTED and awaits the operator's confirmed launch; it is the last staged plan. PLAN-LB-220 (#2183), 221 (#2185), 222 (#2181) and 223 (#2182) shipped, analyzed and archived: no blocker. All plans of this batch run without code review (skip-bot-review at PR creation, no reviewer triggered or awaited); a landing analysis must not count the missing bot review as a gap. OWED: /apply-changes for 207, 211, 212, 214, 215, 216, 217, 218, 219, 220, 221, 222 and 223 as last recorded; on 2026-12-25 the registry pinned 0.1.2324 while the executor of the main checkout stated 0.1.2304, so part of it may have run and the executor regeneration is owed. OPEN for the operator, one per turn, most consequential first: (0) stage a fix for the MAJOR found in the 221 landing (first entry of Open Defects: a red owed task that gets a fix task stalls phase-5-execute; way out add-step); the two PLAN-LB-219 majors of item 1 concern the same phase and could join that plan; (1) grade the two PLAN-LB-219 layer-3 majors L3-1 (execution.md:443 owed-close recipe: no decisions source, no --confirmed-reading; the new planned-failure close of 222 meets it on every use) and L3-2 (workflow.md:83/85 baseline-less recovery can hide an earlier reversal), and say which 216 to 223 minors, if any, go into a new reusable leftover plan (themes: the planned-failure group of 222 L1-1, L3-1, L3-2, L3-3; the layout-reader group of 220 L3-1 to L3-4; the close group of 221 L1-1, L3-2, L3-3); (2) PLAN-LB-201: does an explicit off outrank a criterion that names the step; (3) PLAN-LB-184: which mechanism can tell a leaf from the main context, or is the gap accepted; (4) has the D9 consumer rollout (marshall-steward upgrade in consumer repos) run; (5) remove the snapshot marker in epic.md for a new condense generation (operator's act; Decisions, 80 percent of the file, stay verbatim in any case). Nothing further is staged without the operator's word.
**Phase**: orchestrating
**Archived**: 223 rows in queue/archive/, 223 files in plans/archive/ and 6 charters in workstreams/archive/
**Running**:
- PLAN-LB-224 (WS-01)
- PLAN-LB-225 (WS-01)
- PLAN-LB-226 (WS-02)
**Queue** (staged, in order):
1. PLAN-LB-227 (WS-06)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-224 | WS-01 | running | marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py; marketplace/bundles/plan-marshall/skills/manage-status/scripts/manage-status.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/pre_merge_gate.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup.md; test/plan-marshall/manage-status/test_loop_back_waive_refire.py; test/plan-marshall/phase-6-finalize/test_lb55_merge_head_binding.py | runbook |
| 2 | PLAN-LB-225 | WS-01 | running | marketplace/bundles/plan-marshall/skills/extension-api/SKILL.md; marketplace/bundles/plan-marshall/skills/extension-api/scripts/extension_api.py; marketplace/bundles/plan-marshall/skills/extension-api/standards/ext-point-execution-context-workflow.md; test/plan-marshall/extension-api/test_execution_context_workflow_resolution.py; test/plan-marshall/extension-api/test_extension_api_resolve_workflow.py | runbook |
| 3 | PLAN-LB-226 | WS-02 | running | marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py; test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py; test/plan-marshall/manage-status/test_mark_step_done_build_verdict_unreadable.py; test/plan-marshall/manage-tasks/test_freshness_notation_crosscheck.py | runbook |
| 4 | PLAN-LB-227 | WS-06 | staged | marketplace/bundles/pm-documents/skills/ref-asciidoc/SKILL.md; marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_validate.py; marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/asciidoc.py; test/pm-documents/ref-asciidoc/test_asciidoc.py | runbook |
