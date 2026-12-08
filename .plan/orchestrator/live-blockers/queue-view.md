<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: PLAN-LB-205 (marshalld) and PLAN-LB-206 (reversal check) EMITTED, launch not yet recorded: when the operator confirms each started, record launched then running via queue --transition (nothing re-emitted). In flight: PLAN-LB-200 (stopped at the merge gate, PR #2113 open, kept running, see the Watch), PLAN-LB-201 running; with 205 and 206 that is 4 of N=4, no slot left. PLAN-LB-203 (#2114) and PLAN-LB-204 (#2120) shipped and archived on 2026-12-08; their layer-3 majors (203: recovery.md:63 compose call rejected as written; 204: acceptance hashes the live tree not the reviewed commit) are reported, NOT staged. PLAN-LB-202 L1-1 and L2-1 stay the operator's decisions. PLAN-LB-201 has no landing yet. /apply-changes owed for 197, 198, 199, 202, 203 and 204 bundle changes. epic.md about 142 KB against the 80000 knob, remedy condense (relocation candidates 0). Reported, not staged: 198 dependency-reader over-match, 199 reuse major, 195, 189, 190 majors. 111 and 113 observed, no plan.
**Phase**: orchestrating
**Archived**: 202 rows in queue/archive/, 202 files in plans/archive/ and 6 charters in workstreams/archive/
**Running**:
- PLAN-LB-200 (WS-02)
- PLAN-LB-201 (WS-01)
**Queue** (staged, in order):
1. PLAN-LB-205 (WS-02)
2. PLAN-LB-206 (WS-01)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-200 | WS-02 | running | marketplace/bundles/plan-marshall/skills/manage-findings/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-findings/scripts/_findings_core.py; marketplace/bundles/plan-marshall/skills/manage-findings/scripts/manage-findings.py; marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_shared.py; test/plan-marshall/build-pyproject/test_build_findings_store.py; test/plan-marshall/manage-findings/test_findings_store_resolve_findings_by_type.py; test/plan-marshall/script-shared/test_build_shared.py | runbook |
| 2 | PLAN-LB-201 | WS-01 | running | marketplace/bundles/plan-marshall/skills/manage-execution-manifest/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/manage-execution-manifest.py; test/plan-marshall/manage-execution-manifest/test_manage_execution_manifest_compose_lanes.py | runbook |
| 3 | PLAN-LB-205 | WS-02 | staged | marketplace/bundles/plan-marshall/skills/manage-build-server/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_audit.py; marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/manage_build_server.py; marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py; marketplace/targets/claude/reconcile_daemon.py; test/plan-marshall/build-server/test_manage_build_server.py; test/plan-marshall/build-server/test_marshalld_audit.py; test/plan-marshall/build-server/test_marshalld_daemonize.py | runbook |
| 4 | PLAN-LB-206 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-5-execute/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py; marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md; test/plan-marshall/phase-5-execute/test_reversal_check.py | runbook |
