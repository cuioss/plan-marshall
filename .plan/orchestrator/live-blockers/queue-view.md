<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: IDLE: no live row, 0 of 4 slots in use, nothing staged in this epic, nothing emittable. /apply-changes ran 2026-12-05 (bundles, executor and registry pin all at 0.1.2247, parity in_parity, daemon already current); only the operator's session restart remains, so the first action of the fresh session is: run resume, then ask the operator which reported majors to turn into one fix plan each. The ledger through PLAN-LB-198 and 199 reached main in the land that follows PR 2107. PLAN-LB-198 is shipped and archived (PR 2105, merge fdf17d43c, landings/PLAN-LB-198.md): ONE LAYER-3 MAJOR reported and NOT staged: the new dependency reader over-matches (epic_spec_parser.py:1017-1030 and :1094-1097), so a spec whose prose or sibling bullet says depends on beside an id reads unreadable and next sequences it (measured: 8 of 64 archived none/parsed specs now unreadable, including PLAN-LB-195 with a valid Depends on bullet; PLAN-LR-08 and 09 read none). The restarted session's next runs this reader. A fix plan only on the operator's word, one surface (epic_spec_parser.py, the plan-spec authoring contract, two or three tests). PLAN-LB-199 (PR 2106, merge 9a71a3240): ONE LAYER-3 MAJOR reported and NOT staged: reusing a detached base tree can replace the base sha's executor with the installed plugin cache's (prepare_execute.py:579-586 and :724). PLAN-LB-197 (PR 2104): minors only; the one that matters is a target with a space still reading broken_links 0. epic.md is about 120 KB against the 80000 knob; compact reports 0 relocation candidates; the lever is moving live BACKLOG entries to backlog.md, the operator's decision. PLAN-LR-08 and PLAN-LR-09 (lessons-routing) no longer wait for 198; they are that epic's to launch. REPORTED, NOT STAGED (a fix plan only on the operator's word, one plan per surface): the 198 over-match, the 199 reuse major, the 195 landing documents and profile-verb minors, the 189 mark-step-done majors, the 190 relocation-detector majors, all in Open Defects.
**Phase**: orchestrating
**Archived**: 199 rows in queue/archive/, 199 files in plans/archive/ and 6 charters in workstreams/archive/
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| — | (empty) | — | — | — | — |
