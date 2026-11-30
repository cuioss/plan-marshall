<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: PLAN-LB-175, 176, 177, 178, 179, 180, 182 and 183 are landed (178 as #2065, 180 as #2067, 183 as #2064; landings/PLAN-LB-178.md, 180, 183; the ledger as #2068). Running: PLAN-LB-181 only (explicit Bash timeout on the review wait verbs; 180 rewrote the Branch 5 region of automatic-review/SKILL.md, so a rebase may conflict near :1074-1109). Nothing is staged and waiting; three of four slots are free. epic.md is forward-facing, the narrative is history.md; terminal rows, specs and charters are in queue/archive, plans/archive and workstreams/archive. Each landing ends with orchestrator archive-plan --plan-id PLAN-NN (dry-run first) after its row is stamped and its inbox message archived, then compact. A later close must append to history.md, not overwrite it. DECIDED 2026-11-30 (operator, handle-open): the six OPEN MAJOR defects (the PLAN-LB-182, 180, 179, 183, 177 and 174 landings) go into ONE correction plan, PLAN-LB-184, NOT yet staged: the operator words the staging, runbook lane, sequenced after PLAN-LB-181 lands because the 180 and 179 minors sit on automatic-review/SKILL.md; the 179 fork (raise the wait default, or take participation waits out of the loop-back budget) is answered at spec time; two delegating-consumer follow-ups ride its runbook_lane.py deliverable (the stale runbook-lane/SKILL.md:776-778 sentence, and the shape with no literal skip-on-docs-only line, to be checked with a test checkout first); see the 2026-11-30 Decisions entries. The handle-open walk is COMPLETE: the other eight walked items were narrowed, retired in part or marked under the focus rule, none staged. APPLIED by the operator's /apply-changes: targets regenerated, all three harnesses synced, executor regenerated (0.1.2209), registry repinned to 0.1.2209 (a session restart is still needed to load it). OWED: removal of the PLAN-LB-179 base-evidence worktree (refuses without force), rotation of the OpenCode credential leaked by the PLAN-LB-62 run. The ledger commits of this run are on chore/orchestrator-ledger and are not yet landed (land verb).
**Phase**: orchestrating
**Archived**: 182 rows in queue/archive/, 182 files in plans/archive/ and 4 charters in workstreams/archive/
**Running**:
- PLAN-LB-181 (WS-05)
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-181 | WS-05 | running | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup-rereview.md | runbook |
