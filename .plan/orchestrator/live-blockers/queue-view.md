<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: PLAN-LB-175, 176, 177 and 179 are landed (179 as #2055, 7c5cb1bd0; its landing report is landings/PLAN-LB-179.md). Running: PLAN-LB-182 (fix for the 176 re-stamp blocker) and PLAN-LB-183 (orchestrator ledger hygiene, 8 deliverables). epic.md is forward-facing, the narrative is history.md (history.md:START-END); rows, specs and charters of terminal plans are in queue/archive, plans/archive and workstreams/archive. NEXT: the operator launches the emitted PLAN-LB-178 and PLAN-LB-180 (two free slots of 4), each recorded running with a queue transition; PLAN-LB-181 follows when a slot frees (it shares automatic-review/SKILL.md with 180; its claims are re-grounded at 7c5cb1bd0). OPERATOR DECISION OPEN: the PLAN-LB-179 landing's layer-1 major, D1 does not change the incident it was written for (wait ceiling default 3, every automatic-review loop-back is await, so a fourth wait round still needs a grant); a correction is staged only on the operator's word, and its layer-3 minors on automatic-review/SKILL.md and github_re_review.py ride 180 and 181 once those are staged. INTERIM PRACTICE until 183 ships: after each landing, as the last reconciliation step (pr and landing stamped first), git mv the row and its spec as a pair into queue/archive and plans/archive, and the charter once its workstream has no live row, then compact; a cleanup run relocates settled narrative to the END of history.md without asking. Never re-stage an archived plan id or slug by hand. OPEN, awaiting the operator: the 177 layer-3 majors and the PLAN-LB-174 landing majors are not staged. OWED: /apply-changes (registry pins 0.1.2189, executor 0.1.2183; --build-verdict-override is a new flag; max_wait_iterations is a new config knob), executor regeneration, harness sync, removal of the PLAN-LB-179 base-evidence worktree (git worktree remove refuses without force). A later close must append to history.md, not overwrite it.
**Phase**: orchestrating
**Running**:
- PLAN-LB-182 (WS-01)
- PLAN-LB-183 (WS-03)
**Queue** (staged, in order):
1. PLAN-LB-178 (WS-01)
2. PLAN-LB-180 (WS-05)
3. PLAN-LB-181 (WS-05)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-178 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/phase-4-plan/SKILL.md; test/plan-marshall/manage-findings/ | runbook |
| 2 | PLAN-LB-180 | WS-05 | staged | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md | runbook |
| 3 | PLAN-LB-181 | WS-05 | staged | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup-rereview.md | runbook |
| 4 | PLAN-LB-182 | WS-01 | running | marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_ledger_core.py; marketplace/bundles/plan-marshall/skills/manage-status/scripts/manage-status.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/pre-push-quality-gate.md; test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py | runbook |
| 5 | PLAN-LB-183 | WS-03 | running | marketplace/bundles/plan-marshall/skills/manage-status/scripts/_orchestrator_ledger.py; marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/_orchestrator_inbox.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/close.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/condense.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/handle-open-leaf.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/handle-open.md; test/plan-marshall/manage-status/; test/plan-marshall/plan-orchestrator/ | runbook |
