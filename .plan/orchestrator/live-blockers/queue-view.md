<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: PLAN-LB-189 SHIPPED (#2091, merge f3892e1da, landings/PLAN-LB-189.md, row stamped and archived). PLAN-LB-190 (relocation detector quotes and foreign ids, WS-03, runbook lane) is RUNNING, operator-confirmed, no landing yet (its inbox sender rb-lb-190-relocation-detector-quotes-and-foreign-ids is awaited). NEXT: wait for 190's landing, then analyze (inbox drain). Do not launch PLAN-LR-08 or PLAN-LR-09 of lessons-routing while 190 runs. After 190 lands, mark the Sonar entry with a keep marker. REPORTED TO THE OPERATOR, NOT STAGED: the 189 landing's two layer-3 majors (_cmd_mark_step.py:650 a whole-tree non-gate arm clears an unreadable row; :950-951 the whole-tree re-stamp reads only rows after the newest gate row), both following from spec ambiguities; a fix plan only on the operator's word (Open Defects, newest entry). Owed: /apply-changes (189 changed manage-status, manage-tasks, phase-6-finalize source). Open and in no plan: trust-model residual and the concurrent status write, the Sonar docs-only-head defect (Sonar is not enabled), the PLAN-LB-181 wait-call documents, the 184 minors on ci_complete_precondition.py, ci_verify.py, runbook_lane.py and build_server.py, every BACKLOG entry under the focus rule. epic.md is about 86 KB against the 80000 knob (cleanup or condense are the remedies; the operator's call). The detector reads one unclassified entry (the Sonar entry cites a plan id another repository owns), expected until 190 lands. Ledger land: see the land result in the conversation; this anchor was written before it.
**Phase**: orchestrating
**Archived**: 189 rows in queue/archive/, 189 files in plans/archive/ and 5 charters in workstreams/archive/
**Running**:
- PLAN-LB-190 (WS-03)
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-190 | WS-03 | running | marketplace/bundles/plan-marshall/skills/manage-config/standards/data-model.md; marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md; test/plan-marshall/plan-orchestrator/test_cleanup_relocation_report.py; test/plan-marshall/plan-orchestrator/test_orchestrator_archive_plan.py; test/plan-marshall/plan-orchestrator/test_orchestrator_epic_md_size_flag.py; test/plan-marshall/plan-orchestrator/test_orchestrator_mixed_entry_split.py; test/plan-marshall/plan-orchestrator/test_orchestrator_relocation_detector.py | runbook |
