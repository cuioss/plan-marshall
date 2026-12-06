<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug lessons-routing`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug lessons-routing`, and `git add` the result. -->

# Queue view: Lessons Routing

## START HERE

**Resume anchor**: R54 (2026-12-06) GATHER COMPLETE (macOS /Users/oliver/git). 153 active lessons in 8 stores; 79 in-scope, 74 project-only left in source. Filed to live-blockers: lessons-routing-107 (build-error ingest noise, high), -108 (execution-profile lane cutoff drops a Done-when-required step, high), -109 (phase-5 leaf reverts an operator-approved decision, high), -110 (>10k-line task exhausts envelopes, high), -111 (pm-dev-frontend jest toHaveLength/S5906, domain medium). Archived: 5 filed copies + 74 moved (37 medium + 32 low Audit-Notary, 4 medium + 1 low pm-mcp-clients), verified on disk; the five filed sources removed with tombstones. Queue unchanged: LR-01..05 parked, LR-06 retired, LR-07 shipped, LR-08/09 staged. Next: land this ledger, then confirm live-blockers drains -107..-111. epic.md is above the compaction knob; cleanup recommended.
**Phase**: orchestrating
**Archived**: 0 rows in queue/archive/, 0 files in plans/archive/ and 0 charters in workstreams/archive/
**Parked**:
- PLAN-LR-01 (WS-01)
- PLAN-LR-02 (WS-01)
- PLAN-LR-03 (WS-02)
- PLAN-LR-04 (WS-04)
- PLAN-LR-05 (WS-01)
**Queue** (staged, in order):
1. PLAN-LR-08 (WS-01)
2. PLAN-LR-09 (WS-01)
- PLAN-LR-06 (WS-05) — status: retired
- PLAN-LR-07 (WS-01) — plan=plan-lr-07-lessons-verb-routing — PR 1584 — landing=landings/PLAN-LR-07.md — status: shipped

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LR-01 | WS-01 | parked | marketplace/bundles/plan-marshall/skills/manage-lessons/** | plan-marshall |
| 2 | PLAN-LR-02 | WS-01 | parked | marketplace/bundles/plan-marshall/skills/manage-lessons/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-lessons/scripts/**; test/plan-marshall/manage-lessons/** | plan-marshall |
| 3 | PLAN-LR-03 | WS-02 | parked | marketplace/bundles/plan-marshall/skills/manage-lessons/scripts/**; marketplace/bundles/plan-marshall/skills/tools-integration-ci/**; test/plan-marshall/manage-lessons/** | plan-marshall |
| 4 | PLAN-LR-04 | WS-04 | parked | (prose) | plan-marshall |
| 5 | PLAN-LR-05 | WS-01 | parked | marketplace/bundles/plan-marshall/skills/manage-lessons/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-lessons/scripts/**; test/plan-marshall/manage-lessons/** | plan-marshall |
| 6 | PLAN-LR-08 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/manage-lessons/**; marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/_orchestrator_inbox.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/standards/inbox-envelope.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/lessons-handling.md; test/plan-marshall/manage-lessons/**; test/plan-marshall/plan-orchestrator/** | plan-marshall |
| 7 | PLAN-LR-09 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/manage-status/scripts/_orchestrator_ledger.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/templates/plan-spec.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/handle-open.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md; test/plan-marshall/plan-orchestrator/** | plan-marshall |
