<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: PLAN-LB-175 to 183 are landed (178 as #2065, 180 as #2067, 181 as #2069, 183 as #2064; landings/PLAN-LB-178.md, 180, 181, 183). NOTHING is running or staged; four of four slots are free; the inbox is drained and cleanup is done (restart-check: ready). The ledger is landed on main: #2071 carried the PLAN-LB-181 drain (66500f78e), and a second land PR carried this anchor and the cleanup log. epic.md is forward-facing, the narrative is history.md; terminal rows, specs and charters are in queue/archive, plans/archive and workstreams/archive (WS-05 was archived with PLAN-LB-181, its last live row; orchestrator archive-plan --restore puts it back if the staging of PLAN-LB-184 wants it). Each landing ends with orchestrator archive-plan --plan-id PLAN-NN (dry-run first) after its row is stamped and its inbox message archived, then compact. A later close must append to history.md, not overwrite it. The settled-narrative relocation of cleanup Phase B was deferred (first run needs the operator's confirmation; epic.md is already forward-facing). NEXT: the operator words the staging of PLAN-LB-184 (runbook lane, NOT yet staged): the six OPEN MAJOR defects (the PLAN-LB-182, 180, 179, 183, 177 and 174 landings) in ONE correction plan; its sequencing condition, PLAN-LB-181 landed, is MET; the 179 fork (raise the wait default, or take participation waits out of the loop-back budget) is answered at spec time; two delegating-consumer follow-ups ride its runbook_lane.py deliverable (the stale runbook-lane/SKILL.md:776-778 sentence, and the shape with no literal skip-on-docs-only line, to be checked with a test checkout first); the spec is written against the post-181 automatic-review/SKILL.md (:198-202 and the Bash-timeout statements). OPEN DEFECT for the operator's word (PLAN-LB-181 landing, minor, reported, not staged): three more documents issue the review wait calls with no Bash-timeout statement and sit outside the guard (branch-cleanup.md:1297-1301, workflow-pr-doctor automated-review-lifecycle.md:25-28, tools-integration-ci pr-review-operations.md:203-206), plus five minors on the landed text; candidate carrier PLAN-LB-184. The agent-file hygiene finding is a Watch under the focus rule. The handle-open walk is COMPLETE. APPLIED by the operator's /apply-changes: targets regenerated, all three harnesses synced, executor regenerated (0.1.2209), registry repinned to 0.1.2209 (a session restart is still needed to load it). OWED: removal of the PLAN-LB-179 base-evidence worktree (refuses without force), rotation of the OpenCode credential leaked by the PLAN-LB-62 run.
**Phase**: orchestrating
**Archived**: 183 rows in queue/archive/, 183 files in plans/archive/ and 5 charters in workstreams/archive/
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| — | (empty) | — | — | — | — |
