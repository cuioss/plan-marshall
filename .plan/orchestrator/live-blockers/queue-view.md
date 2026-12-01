<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: PLAN-LB-185 RUNNING (runbook lane, WS-03; epic.md compaction detector, 4 deliverables). PLAN-LB-186 STAGED and EMITTED (runbook lane, WS-05; the two layer-3 majors of the 184 landing in _cmd_mark_step.py: module scope in the gate row, override answer bound to its refusal; 3 deliverables); disjoint from 185, so both may run together: /plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-186-build-verdict-tie-residue.md ; record launched only on the operator's confirmation (auto_emit is false), running is the operator's. NEXT: when 185 or 186 files its landing message, run analyze (full-depth audit, row stamp, archive-plan dry-run first, then compact). PLAN-LB-184 is shipped and archived (#2077). The report behind 185 is incomplete (gap 3 cut off, gap 4 absent); a resend becomes a follow-up. Out of 186 on purpose: the trust-model residual (a leaf can call halt answer; needs a way to tell an operator from an agent, operator decides), the other PLAN-LB-184 minors (orchestrator.py:3082, ci_verify.py, ci_complete_precondition.py, runbook_lane.py, build_server.py), the orchestration-model.md:565 contradiction. Not staged on purpose: the Sonar docs-only-head defect (Sonar is not enabled) and the three wait-call documents without a Bash-timeout statement. /apply-changes is owed. epic.md is forward-facing, the narrative is history.md (append, never insert). The settled-narrative relocation of cleanup Phase B stays deferred.
**Phase**: orchestrating
**Archived**: 184 rows in queue/archive/, 184 files in plans/archive/ and 5 charters in workstreams/archive/
**Running**:
- PLAN-LB-185 (WS-03)
**Queue** (staged, in order):
1. PLAN-LB-186 (WS-05)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-185 | WS-03 | running | marketplace/bundles/plan-marshall/skills/manage-config/scripts/_config_defaults.py; marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md; test/plan-marshall/plan-orchestrator/ | runbook |
| 2 | PLAN-LB-186 | WS-05 | staged | marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_halt.py; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md; test/plan-marshall/manage-status/_mark_step_done_fixtures.py; test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py | runbook |
