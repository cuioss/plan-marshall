<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: R=0 of N=4. PLAN-LB-239 (WS-01, runbook lane, 3 deliverables: the main checkout stays at its head when two plans finish together, a build is recorded as it ended when its output cannot be written, true texts and one unused function removed) is STAGED and EMITTED on 2027-01-01; the operator starts it. NEXT: on the operator's word set the row to running, then wait for its landing message and analyze. Nothing else is staged. Five Open Defects, none waits for a decision; one of them closes with PLAN-LB-239. OWED by the operator: /apply-changes, best before the start of PLAN-LB-239, then a restart of the sessions. The ledger commits after #2235 are local and go along with the next land. Nothing further is staged without the operator word.
**Phase**: orchestrating
**Archived**: 238 rows in queue/archive/, 238 files in plans/archive/ and 5 charters in workstreams/archive/
**Queue** (staged, in order):
1. PLAN-LB-239 (WS-01)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-239 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/manage-change-ledger/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-change-ledger/scripts/_ledger_core.py; marketplace/bundles/plan-marshall/skills/manage-logging/standards/log-format.md; marketplace/bundles/plan-marshall/skills/tools-script-executor/templates/execute-script.py.template; marketplace/bundles/plan-marshall/skills/workflow-integration-git/SKILL.md; marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/_cmd_switch_and_pull.py; test/plan-marshall/tools-script-executor/test_execute_script.py; test/plan-marshall/tools-script-executor/test_executor_integration.py; test/plan-marshall/workflow-integration-git/test_cmd_switch_and_pull_concurrent.py; test/plan-marshall/workflow-integration-git/test_cmd_switch_and_pull_switch_core.py | runbook |
