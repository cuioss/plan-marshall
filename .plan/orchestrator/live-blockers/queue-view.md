<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: RUNNING (2 of 4 slots), both runbook lane, both on the operator's word: PLAN-LB-197 verify-links-unexamined-inputs (WS-06; landing arrives as inbox rb-lb-197-verify-links-unexamined-inputs) and PLAN-LB-198 next-gates-fail-closed (WS-03; landing arrives as inbox rb-lb-198-next-gates-fail-closed). EMITTED, awaiting the operator's launch confirmation: PLAN-LB-199 consumer-base-evidence-and-order (runbook lane, WS-04), command /plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-199-consumer-base-evidence-and-order.md; its row is still staged (auto_emit=false), record it launched and then running only on the operator's word. PLAN-LB-199 is the consumer-reported runbook-lane finding (test-first order unprovable in consumer repositories), staged on the operator's choice of causes 1, 2 and 3; its design for cause 1 and its reproduction are HYPOTHESIS in the spec. Next action on a fresh session: run resume; wait for a landing, then analyze (drain), land, then next. SEQUENCING: the staged lessons-routing specs PLAN-LR-08 and PLAN-LR-09 share files with PLAN-LB-198 (orchestrator.py, SKILL.md, orchestrate.md and two test files); do not run them until 198 lands. epic.md is about 109 KB above the 80000 knob (condense is the operator's call). REPORTED, NOT STAGED (a fix plan only on the operator's word, one plan per surface): the 195 landing documents and profile-verb minors, the 189 mark-step-done majors, the 190 relocation-detector majors, all in Open Defects.
**Phase**: orchestrating
**Archived**: 196 rows in queue/archive/, 196 files in plans/archive/ and 5 charters in workstreams/archive/
**Running**:
- PLAN-LB-197 (WS-06)
- PLAN-LB-198 (WS-03)
**Queue** (staged, in order):
1. PLAN-LB-199 (WS-04)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-197 | WS-06 | running | marketplace/bundles/pm-documents/skills/ref-asciidoc/SKILL.md; marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_classify_links.py; marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_stats.py; marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_verify_links.py; marketplace/bundles/pm-documents/skills/ref-asciidoc/workflow/link-verification.md; marketplace/bundles/pm-documents/skills/ref-documentation/references/repository-documentation-guidebook.md; test/pm-documents/ref-asciidoc/fixtures/link-verify/; test/pm-documents/ref-asciidoc/test_asciidoc.py | runbook |
| 2 | PLAN-LB-198 | WS-03 | running | marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md; marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py; test/plan-marshall/plan-orchestrator/test_orchestrator_append_deliverable.py; test/plan-marshall/plan-orchestrator/test_orchestrator_queue_view.py; test/plan-marshall/script-shared/test_epic_spec_parser.py | runbook |
| 3 | PLAN-LB-199 | WS-04 | staged | marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md; marketplace/bundles/plan-marshall/skills/workflow-integration-git/SKILL.md; marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/git-workflow.py; marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/prepare_execute.py; test/plan-marshall/runbook-lane/test_runbook_lane.py; test/plan-marshall/workflow-integration-git/test_prepare_execute_worktree_setup.py | runbook |
