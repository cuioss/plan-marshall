<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: PLAN-LB-175, 176, 177, 178, 179, 180, 182 and 183 are landed (178 as #2065, 180 as #2067, 183 as #2064; landings/PLAN-LB-178.md, 180, 183). Running: PLAN-LB-181 only (explicit Bash timeout on the review wait verbs; 180 rewrote the Branch 5 region of automatic-review/SKILL.md, so a rebase may conflict near :1074-1109). Nothing is staged and waiting; three of four slots are free. epic.md is forward-facing, the narrative is history.md; terminal rows, specs and charters are in queue/archive, plans/archive and workstreams/archive. Each landing ends with orchestrator archive-plan --plan-id PLAN-NN (dry-run first) after its row is stamped and its inbox message archived, then compact; archive-plan shipped with PLAN-LB-183 and ran live for 178, 180 and 183. A later close must append to history.md, not overwrite it. OPERATOR DECISIONS OPEN, none staged: (1) the PLAN-LB-182 landing's three layer-3 majors (re-stamp reads the newest row of the whole shared ledger, rows match on tree hash whatever the arm, override provenance is a typed string); (2) the PLAN-LB-180 landing's layer-3 major (a review-barrier-gap authorization is not bound to the foreign finding ids, pre_merge_gate.py:1658-1674; same record in manage-status as (1), one correction plan could take both); (3) the PLAN-LB-183 landing's layer-3 major (condense dispatches the verb doc as its leaf document, condense.md:42) with six minors; (4) the PLAN-LB-179 landing's layer-1 major (D1 does not change the incident: wait ceiling default 3, every automatic-review loop-back is await). OPEN, awaiting the operator: the 177 layer-3 majors and the 174 landing majors are not staged. OWED: /apply-changes (registry pins 0.1.2189, executor 0.1.2183; new archive-plan and condense verbs, --build-verdict-override needs --operator-answer and --override-label, max_wait_iterations, changed strict ledger reader), executor regeneration, harness sync, removal of the PLAN-LB-179 base-evidence worktree (refuses without force), rotation of the OpenCode credential leaked by the PLAN-LB-62 run.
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
