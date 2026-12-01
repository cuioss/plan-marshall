<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: PLAN-LB-187 (manage-status, WS-05) and PLAN-LB-188 (plan-orchestrator, WS-03) are STAGED, runbook lane, not emitted and not running; they are disjoint and run together. Sequencing: the staged lessons-routing specs PLAN-LR-08 and PLAN-LR-09 share six paths with 188, so do not launch them while it runs. NEXT: on the operator's word, emit both (/plan-orchestrator next), or analyze when a landing is filed. Cleanup is done: the detector reads 0 candidates and 0 unclassified; epic.md is about 100 KB against the 80000 knob because the entries are open, and condensing the long open entries (Sonar defect, 184, 181) is the operator's call. Still open and in no plan: the trust-model residual (a leaf can call halt answer) and the concurrent status write, the Sonar docs-only-head defect (Sonar is not enabled), the PLAN-LB-181 wait-call documents, the 184 minors on ci_complete_precondition.py, ci_verify.py, runbook_lane.py and build_server.py, every BACKLOG entry under the focus rule. Owed to the operator: /apply-changes (185 added orchestrator.epic_md_warn_bytes; 186 changed manage-status and phase-6-finalize); the registry pins 0.1.2217 ahead of the executor 0.1.2216. 185's source report is still incomplete (gap 3 cut off, gap 4 absent): a resend becomes a follow-up.
**Phase**: orchestrating
**Archived**: 186 rows in queue/archive/, 186 files in plans/archive/ and 5 charters in workstreams/archive/
**Queue** (staged, in order):
1. PLAN-LB-187 (WS-05)
2. PLAN-LB-188 (WS-03)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-187 | WS-05 | staged | marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/pre-push-quality-gate.md; test/plan-marshall/manage-status/_mark_step_done_fixtures.py; test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py | runbook |
| 2 | PLAN-LB-188 | WS-03 | staged | doc/user/configuration.adoc; marketplace/bundles/plan-marshall/skills/extension-api/standards/marshal-json-reference.md; marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md; test/plan-marshall/plan-orchestrator/test_cleanup_relocation_report.py; test/plan-marshall/plan-orchestrator/test_orchestrator_epic_md_size_flag.py; test/plan-marshall/plan-orchestrator/test_orchestrator_mixed_entry_split.py; test/plan-marshall/plan-orchestrator/test_orchestrator_relocation_detector.py | runbook |
