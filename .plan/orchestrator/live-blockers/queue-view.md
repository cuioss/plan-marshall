<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: R=1 of N=4. PLAN-LB-235 (WS-05, runbook lane, 5 deliverables) is running in the worktree lb-235-refusal-way-out-and-handover-leftovers; its base is c6ae376a9, before #2227 (Python toolchain, mypy 2.5.0). A test merge with 564479ce3 is clean and #2227 touches none of its 12 files; the operator got a paste that tells the run to merge main once its running build has ended. The inbox is empty and nothing else is staged. OWED by the operator, best after this plan has landed: /apply-changes (the run started on executor 0.1.2360), then an upgrade of the build server, which reports stale code and ends no build, then a restart of the sessions. NEXT: after its landing message, analyze. Nothing further is staged without the operator word.
**Phase**: orchestrating
**Archived**: 234 rows in queue/archive/, 234 files in plans/archive/ and 5 charters in workstreams/archive/
**Running**:
- PLAN-LB-235 (WS-05) — plan=lb-235-refusal-way-out-and-handover-leftovers
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-235 | WS-05 | running | marketplace/bundles/plan-marshall/skills/manage-build-server/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py; marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md; marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py; marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_handover.py; test/plan-marshall/build-server/_build_daemon_fixtures.py; test/plan-marshall/build-server/test_shutdown_of_the_jobs.py; test/plan-marshall/build-server/test_unstorable_job_records.py; test/plan-marshall/build-server/test_upgrade_always_comes_to_its_handover.py; test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_objections.py; test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_quotes.py; test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_stated_concerns.py | runbook |
