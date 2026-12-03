<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: NO LIVE ROW. PLAN-LB-189 (#2091) and PLAN-LB-190 (#2092) are SHIPPED, reconciled and archived (landings/PLAN-LB-189.md, landings/PLAN-LB-190.md); the Sonar entry carries its keep marker and the detector reads 0 candidates and 0 unclassified. Nothing is staged, launched or running. REPORTED TO THE OPERATOR, NOT STAGED (a fix plan only on the operator's word, one plan per surface): (1) the 189 landing's two layer-3 majors in manage-status mark-step-done (_cmd_mark_step.py:650 a whole-tree non-gate arm clears an unreadable row; :950-951 the whole-tree re-stamp reads only rows after the newest gate row); (2) the 190 landing's four layer-3 majors in the relocation detector (orchestrator.py:8863-8884 disposition-first clears every unplaceable reason; :8715-8722 carried_only bypass with an unreadable or second carrying spec; :8529-8536 a blank-separated quote joins a pointer), all in Open Defects newest first. Both fix plans would settle a spec question first. Owed: /apply-changes (189 and 190 changed manage-status, manage-tasks, phase-6-finalize, plan-orchestrator, persona-plan-orchestrator and manage-config source; the registry is behind the executor). The staged lessons-routing specs PLAN-LR-08 and PLAN-LR-09 are that epic's to launch. Open and in no plan: trust-model residual and the concurrent status write, the Sonar docs-only-head defect (Sonar is not enabled), the PLAN-LB-181 wait-call documents, the 184 minors on ci_complete_precondition.py, ci_verify.py, runbook_lane.py and build_server.py, every BACKLOG entry under the focus rule. epic.md is about 89 KB against the 80000 knob (cleanup or condense are the remedies; the operator's call). The ledger through the 190 reconciliation lands in the same PR as this anchor.
**Phase**: orchestrating
**Archived**: 190 rows in queue/archive/, 190 files in plans/archive/ and 5 charters in workstreams/archive/
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| — | (empty) | — | — | — | — |
