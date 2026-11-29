<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: PLAN-LB-175, 176 and 177 are landed and shipped. Two plans are started: PLAN-LB-179 (review quota wait budget) and PLAN-LB-182 (fix for the 176 re-stamp blocker). epic.md is forward-facing, the full narrative is history.md (cited as history.md:START-END); rows, specs and charters of terminal plans are in queue/archive, plans/archive and workstreams/archive, so queue/ and plans/ list only live work. NEXT: the operator launches the emitted PLAN-LB-178 and PLAN-LB-183 (orchestrator ledger hygiene, 8 deliverables, disjoint from every running plan), then PLAN-LB-181 after 179 lands (181 shares automatic-review/SKILL.md with 179); each is recorded running with a queue transition. PLAN-LB-180 is held behind 179. INTERIM PRACTICE until 183 ships: after each landing, as the last reconciliation step (pr and landing stamped first), git mv the row and its spec as a pair into queue/archive and plans/archive, and the charter once its workstream has no live row, then compact; a cleanup run relocates settled narrative to the END of history.md without asking. Never re-stage an archived plan id or slug by hand. OPEN, awaiting the operator: the 177 layer-3 majors and the PLAN-LB-174 landing majors are not staged. OWED: /apply-changes (registry pins 0.1.2189, executor is 0.1.2183; --build-verdict-override is a new flag), executor regeneration, harness sync. A later close must append to history.md, not overwrite it.
**Phase**: orchestrating
**Running**:
- PLAN-LB-179 (WS-05)
- PLAN-LB-182 (WS-01)
**Queue** (staged, in order):
1. PLAN-LB-178 (WS-01)
2. PLAN-LB-180 (WS-05)
3. PLAN-LB-181 (WS-05)
4. PLAN-LB-183 (WS-03)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-178 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/phase-4-plan/SKILL.md; test/plan-marshall/manage-findings/ | runbook |
| 2 | PLAN-LB-179 | WS-05 | running | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py; marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_re_review.py | runbook |
| 3 | PLAN-LB-180 | WS-05 | staged | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md | runbook |
| 4 | PLAN-LB-181 | WS-05 | staged | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup-rereview.md | runbook |
| 5 | PLAN-LB-182 | WS-01 | running | marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_ledger_core.py; marketplace/bundles/plan-marshall/skills/manage-status/scripts/manage-status.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/pre-push-quality-gate.md; test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py | runbook |
| 6 | PLAN-LB-183 | WS-03 | staged | marketplace/bundles/plan-marshall/skills/manage-status/scripts/_orchestrator_ledger.py; marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/_orchestrator_inbox.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/close.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/condense.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/handle-open-leaf.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/handle-open.md; test/plan-marshall/manage-status/; test/plan-marshall/plan-orchestrator/ | runbook |
