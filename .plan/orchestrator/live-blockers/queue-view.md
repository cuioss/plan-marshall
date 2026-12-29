<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: R=0 of N=4. PLAN-LB-235 (WS-05, runbook lane, 5 deliverables) is staged since 2026-12-29 on the operator word and nothing is running. NEXT: the operator starts it with /plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-235-refusal-way-out-and-handover-leftovers.md. OWED by the operator, best before that start: /apply-changes for #2223 and #2224 (executor and four project pins were at 0.1.2360, the plugin at 0.1.2361), then an upgrade of the build server, which ends no build, then a restart of the sessions. After its landing: analyze. Nothing further is staged without the operator word.
**Phase**: orchestrating
**Archived**: 234 rows in queue/archive/, 234 files in plans/archive/ and 5 charters in workstreams/archive/
**Queue** (staged, in order):
1. PLAN-LB-235 (WS-05)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-235 | WS-05 | staged | marketplace/bundles/plan-marshall/skills/manage-build-server/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py; marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md; marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py; marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_handover.py; test/plan-marshall/build-server/_build_daemon_fixtures.py; test/plan-marshall/build-server/test_shutdown_of_the_jobs.py; test/plan-marshall/build-server/test_unstorable_job_records.py; test/plan-marshall/build-server/test_upgrade_always_comes_to_its_handover.py; test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_objections.py; test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_quotes.py; test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_stated_concerns.py | runbook |
