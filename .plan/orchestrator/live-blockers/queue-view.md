<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: R=0 of N=4. Nothing is running and nothing is staged. PLAN-LB-236 (#2230) landed on 2026-12-30 and is archived, as is PLAN-LB-235 (#2229). Both inboxes (live-blockers and lessons-routing) are drained. No Open Defect waits for a decision; four stay with a recorded decision or backlog marker. NEXT: on the operator word, stage one leftover plan: three older build-server tests that fail by chance (they turned the required check of #2230 red once), the values of --env in the change ledger and script log, then the other minors in landings/PLAN-LB-236.md and L3-1 and L3-2 of landings/PLAN-LB-235.md. OWED by the operator, in this order: /apply-changes (it brings --env for Maven and Gradle and the changed review gate; the executor is at 0.1.2360), an upgrade of the build server, which reports stale code and ends no build, a restart of the sessions. After each landing message: analyze. Nothing further is staged without the operator word.
**Phase**: orchestrating
**Archived**: 236 rows in queue/archive/, 236 files in plans/archive/ and 6 charters in workstreams/archive/
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| — | (empty) | — | — | — | — |
