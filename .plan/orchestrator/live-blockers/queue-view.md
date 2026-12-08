<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: In flight, both running (R=2 of N=4, 2 slots free), nothing outstanding to reconcile, inbox drained: PLAN-LB-205 (marshalld start readiness and audit lifecycle) and PLAN-LB-206 (reversal check fails closed). NOTHING STAGED: no plan is emittable until the operator stages one; a landing of 205 or 206 is the next event (run analyze on it). Shipped and archived 2026-12-08: PLAN-LB-200 (#2113, no layer-3 major, 9 minors kept in the landing record), PLAN-LB-201 (#2117), PLAN-LB-203 (#2114), PLAN-LB-204 (#2120). Layer-3 majors REPORTED, NOT staged, fix plan only on the operator's word: 201 (the identity matcher misses underscore and double-hyphen spellings of a step id, _manifest_criteria.py:56 and :77), 203 (recovery.md:63 compose call rejected as written), 204 (acceptance hashes the live tree, not the reviewed commit); older: 198, 199, 195, 196, 189, 190, 184. OPERATOR DECISIONS pending: PLAN-LB-202 L1-1 (record form for approved decisions) and L2-1 (no invocation point); PLAN-LB-201 L2-1 (should an explicit off override outrank a criterion that names the step). Unverified lead (Watch): a flaky 300 s test in the merge queue dequeued the 200 PR twice. Evidence for 205 on the lanes' account: the 200 and 201 lanes both read the build-server preflight down and the daemon recovered mid-run. /apply-changes owed for 197, 198, 199, 200, 201, 202, 203 and 204 bundle changes. epic.md about 148 KB against the 80000 knob, remedy condense (relocation candidates 0). 111 and 113 observed, no plan.
**Phase**: orchestrating
**Archived**: 204 rows in queue/archive/, 204 files in plans/archive/ and 6 charters in workstreams/archive/
**Running**:
- PLAN-LB-205 (WS-02)
- PLAN-LB-206 (WS-01)
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-205 | WS-02 | running | marketplace/bundles/plan-marshall/skills/manage-build-server/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_audit.py; marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/manage_build_server.py; marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py; marketplace/targets/claude/reconcile_daemon.py; test/plan-marshall/build-server/test_manage_build_server.py; test/plan-marshall/build-server/test_marshalld_audit.py; test/plan-marshall/build-server/test_marshalld_daemonize.py | runbook |
| 2 | PLAN-LB-206 | WS-01 | running | marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-5-execute/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py; marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md; test/plan-marshall/phase-5-execute/test_reversal_check.py | runbook |
