<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug lessons-routing`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug lessons-routing`, and `git add` the result. -->

# Queue view: Lessons Routing

## START HERE

**Resume anchor**: R53 (2026-11-28) DRAINED THE INBOX, 50 messages pm-mcp-core-m2-m4-v2-057..106 (Linux, ledger worktree level with main first; -081..-106 arrived mid-drain and were graded in the same run). Filed to live-blockers: lessons-routing-101 (ci-verify false green on a DIRTY PR, high), -102 (phase-4-plan qgate --type warning, reproduced, high), -103 (quota waits charged to loop-back budget, high operator; amended once with the plan-v2-199 recurrence, close-and-reopen 639->648), -104 (close-and-reopen orphans findings, high operator), -105 (180 s waits auto-backgrounded, high operator), -106 (pm-documents asciidoc validate stray tool-call markup, domain medium). Archived 43: medium 18, low 14, covered 11. Inbox now 0 live. OPEN: (1) the six filings, the amend, R52's -096..-100 effects (PLAN-LB-175/176 staged in live-blockers) and the ledger are NOT landed, land before any other machine drains (Multi-Machine rules 3, 4); (2) PLAN-LR-08/09 declare Skills none, run corpus spec-skills before either is emitted; PLAN-LR-09 owes an Inbound Routing check at outline; both overlap analyze.md and orchestrator.py and the parked LR-02/03, so serialise; (3) -103/-104 may fall in PLAN-LB-18 / PLAN-LB-132 territory, live-blockers reads those first; (4) manage-logging decision prints no TOON on either call this session, but manage-logging read confirms both entries wrote (extends the R52 lead from libraries-initial-implementation-075 item 5, not yet filed); (5) lesson-lead not filed: a mid-drain arrival means the shared worktree can gain inbox messages between inbox list and archive, so re-run inbox list before closing a drain. Queue: PLAN-LR-01..05 parked, LR-06 retired, LR-07 shipped, LR-08 and LR-09 staged. Next: land, then confirm live-blockers drains -101..-106.
**Phase**: orchestrating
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
