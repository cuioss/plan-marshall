<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: PLAN-LB-175, 176, 177, 179 and 182 are landed (182 as #2061; landings/PLAN-LB-182.md). Running: PLAN-LB-178 (phase-4-plan qgate type drift and guard), PLAN-LB-180 (close-and-reopen orphaned findings) and PLAN-LB-183 (orchestrator ledger hygiene, 8 deliverables); a fourth slot is free and PLAN-LB-181 (explicit Bash timeout on the review wait verbs; shares automatic-review/SKILL.md with 180, one-file overlap, no prompt; emit_allowed true, no blocking verdict) is emitted for launch, not started. epic.md is forward-facing, the narrative is history.md (history.md:START-END); rows, specs and charters of terminal plans are in queue/archive, plans/archive and workstreams/archive. On each landing: run analyze, archive its row and spec by hand as a pair (pr and landing stamped first), then compact, until 183 ships; a cleanup run relocates settled narrative to the END of history.md without asking. Never re-stamp an archived plan id or slug by hand. OPERATOR DECISIONS OPEN, none staged: (1) the PLAN-LB-182 landing's three layer-3 majors (the build-verdict re-stamp reads the newest row of the whole shared ledger, rows match on the tree hash whatever the arm, the override provenance is a typed string); (2) the PLAN-LB-179 landing's layer-1 major (D1 does not change the incident: wait ceiling default 3, every automatic-review loop-back is await). OPEN, awaiting the operator: the 177 layer-3 majors and the PLAN-LB-174 landing majors are not staged. OWED: /apply-changes (registry pins 0.1.2189, executor 0.1.2183; --build-verdict-override now needs --operator-answer and --override-label, max_wait_iterations is new, the strict ledger reader changed), executor regeneration, harness sync, removal of the PLAN-LB-179 base-evidence worktree (refuses without force), rotation of the OpenCode credential leaked by the PLAN-LB-62 run. A later close must append to history.md, not overwrite it.
**Phase**: orchestrating
**Running**:
- PLAN-LB-178 (WS-01)
- PLAN-LB-180 (WS-05)
- PLAN-LB-183 (WS-03)
**Queue** (staged, in order):
1. PLAN-LB-181 (WS-05)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-178 | WS-01 | running | marketplace/bundles/plan-marshall/skills/phase-4-plan/SKILL.md; test/plan-marshall/manage-findings/ | runbook |
| 2 | PLAN-LB-180 | WS-05 | running | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md | runbook |
| 3 | PLAN-LB-181 | WS-05 | staged | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup-rereview.md | runbook |
| 4 | PLAN-LB-183 | WS-03 | running | marketplace/bundles/plan-marshall/skills/manage-status/scripts/_orchestrator_ledger.py; marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/_orchestrator_inbox.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/close.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/condense.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/handle-open-leaf.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/handle-open.md; test/plan-marshall/manage-status/; test/plan-marshall/plan-orchestrator/ | runbook |
