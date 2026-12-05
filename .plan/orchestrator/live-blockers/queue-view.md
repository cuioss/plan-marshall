<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: RUNNING (2 of 4 slots), both runbook lane, on the operator's word: PLAN-LB-198 next-gates-fail-closed (WS-03; inbox rb-lb-198-next-gates-fail-closed) and PLAN-LB-199 consumer-base-evidence-and-order (WS-04; inbox rb-lb-199-consumer-base-evidence-and-order; the design for cause 1 and the no-vendored-bundles reproduction are HYPOTHESIS in its spec). PLAN-LB-197 landed this turn (PR 2104, merge 993c33569, landings/PLAN-LB-197.md, row shipped and archived, message consumed); no blocker or major, its nine minors stay in the landing record and are NOT staged (a fix plan on the surface _image_macros.py, _cmd_verify_links.py and two documents only on the operator's word; the one that matters is L3-1, a target with a space still reads broken_links 0). Next action on a fresh session: run resume; wait for the 198 or 199 landing, then analyze (drain), land, then next. No staged spec of this epic remains; two free slots. Owed: /apply-changes before the installed skill carries 197 (pm-documents ref-asciidoc and ref-documentation). The ledger is landed through PR 2103 (merge d1b8c306f); the 199 launch transitions, the 197 reconciliation and this anchor are unlanded and ride the next land. SEQUENCING: the staged lessons-routing specs PLAN-LR-08 and PLAN-LR-09 share files with PLAN-LB-198 (orchestrator.py, SKILL.md, orchestrate.md and two test files); do not run them until 198 lands. epic.md is about 109 KB above the 80000 knob (condense is the operator's call). REPORTED, NOT STAGED (a fix plan only on the operator's word, one plan per surface): the 195 landing documents and profile-verb minors, the 189 mark-step-done majors, the 190 relocation-detector majors, all in Open Defects.
**Phase**: orchestrating
**Archived**: 197 rows in queue/archive/, 197 files in plans/archive/ and 6 charters in workstreams/archive/
**Running**:
- PLAN-LB-198 (WS-03)
- PLAN-LB-199 (WS-04)
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-198 | WS-03 | running | marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md; marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py; test/plan-marshall/plan-orchestrator/test_orchestrator_append_deliverable.py; test/plan-marshall/plan-orchestrator/test_orchestrator_queue_view.py; test/plan-marshall/script-shared/test_epic_spec_parser.py | runbook |
| 2 | PLAN-LB-199 | WS-04 | running | marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md; marketplace/bundles/plan-marshall/skills/workflow-integration-git/SKILL.md; marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/git-workflow.py; marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/prepare_execute.py; test/plan-marshall/runbook-lane/test_runbook_lane.py; test/plan-marshall/workflow-integration-git/test_prepare_execute_worktree_setup.py | runbook |
