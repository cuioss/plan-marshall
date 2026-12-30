<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: R=0 of N=4. Nothing is running and nothing is staged. PLAN-LB-237 (#2232) landed on 2026-12-30 and is archived. Both inboxes (live-blockers and lessons-routing) are drained. Five Open Defects, none waits for a decision: four stay with a recorded decision or backlog marker, one is new and decided (a build call with a misspelled script name writes a red build row; fix it). NEXT: on the operator word, stage one small leftover plan from landings/PLAN-LB-237.md: L3-1, then L3-3 (narrow way past the review gate), L3-4 (mangled error output), L3-5 and L3-6 (two forms that still leave a value). OWED by the operator, in this order: /apply-changes (the executor is still at 0.1.2360 and writes the values of --env into the change ledger until then), an upgrade of the build server, which reports stale code and ends no build, a restart of the sessions. After each landing message: analyze. Nothing further is staged without the operator word.
**Phase**: orchestrating
**Archived**: 237 rows in queue/archive/, 237 files in plans/archive/ and 6 charters in workstreams/archive/
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| — | (empty) | — | — | — | — |
