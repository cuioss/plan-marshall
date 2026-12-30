<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: R=0 of N=4. PLAN-LB-237 (WS-02, runbook lane, 4 deliverables: three tests that fail by chance, no --env value in the records, three edges of --env, two gaps of the review reader) is staged since 2026-12-30; nothing is running. NEXT: the operator starts it with /plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-237-chance-failures-and-env-values.md. Both inboxes (live-blockers and lessons-routing) are drained. No Open Defect waits for a decision; four stay with a recorded decision or backlog marker. OWED by the operator, in this order and before the plan starts: /apply-changes (it brings --env for Maven and Gradle and the changed review gate; the executor is at 0.1.2360), an upgrade of the build server, which reports stale code and ends no build, a restart of the sessions. The staging is committed in the ledger worktree and goes along with the next land. After each landing message: analyze. Nothing further is staged without the operator word.
**Phase**: orchestrating
**Archived**: 236 rows in queue/archive/, 236 files in plans/archive/ and 5 charters in workstreams/archive/
**Queue** (staged, in order):
1. PLAN-LB-237 (WS-02)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-237 | WS-02 | staged | marketplace/bundles/plan-marshall/skills/extension-api/standards/build-api-reference.md; marketplace/bundles/plan-marshall/skills/manage-change-ledger/scripts/_ledger_core.py; marketplace/bundles/plan-marshall/skills/manage-logging/scripts/plan_logging.py; marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py; marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py; marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_protocol.py; marketplace/bundles/plan-marshall/skills/tools-script-executor/templates/execute-script.py.template; test/plan-marshall/build-server/_real_server.py; test/plan-marshall/build-server/test_build_env_option.py; test/plan-marshall/build-server/test_build_env_tools.py; test/plan-marshall/build-server/test_cancel_a_single_build.py; test/plan-marshall/build-server/test_run_alone_processes.py; test/plan-marshall/manage-tasks/test_freshness_notation_crosscheck.py; test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_stated_concerns.py; test/plan-marshall/tools-script-executor/test_execute_script.py | runbook |
