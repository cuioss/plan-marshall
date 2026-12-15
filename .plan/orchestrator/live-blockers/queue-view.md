<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: 2026-12-15: inbox DRAINED (12 messages, lessons-routing-114 to 125: 10 staged into PLAN-LB-208 to 212, 2 low findings discarded; PLAN-LB-213 staged then retired, spec in plans/archive). SIX plans staged, none emitted or launched: PLAN-LB-207 (WS-01), 208 (WS-04), 209 (WS-01), 210 (WS-01), 211 (WS-05), 212 (WS-02), all runbook lane, all surfaces declarative and pairwise disjoint. R=0 of N=4. NEXT: land the ledger worktree (/plan-orchestrator land), then run next and emit up to 4 commands; launched and running are never recorded without the operator (auto_emit false). STILL OPEN from the 2026-12-08 handle-open walk (state in epic.md Open Defects, Watches and Decisions, not repeated here): handle-open stopped at item 2, the PLAN-LB-205 layer-2 major (proposals: 1 test-and-cleanup plan on the build-server files, 2 only the two tests, 3 leave open), about 82 items still to present, threshold knob 59 (uncommitted in .plan/marshal.json of the main checkout); majors reported not staged: 205 layer-2, 201, 203, 204, older 198, 199, 195, 196, 189, 190, 184; operator decisions pending: PLAN-LB-202 L1-1 and L2-1, PLAN-LB-201 L2-1, separator refusal strictness (PLAN-LB-206 L1-1), condense generation 2 (recommendation: skip it, raise orchestrator.epic_md_warn_bytes), whether to commit the knob change. Unverified watch: flaky 300 s test_executor_recovery in the merge queue. epic.md about 170 KB against the 80000 knob.
**Phase**: orchestrating
**Archived**: 207 rows in queue/archive/, 207 files in plans/archive/ and 6 charters in workstreams/archive/
**Queue** (staged, in order):
1. PLAN-LB-207 (WS-01)
2. PLAN-LB-208 (WS-04)
3. PLAN-LB-209 (WS-01)
4. PLAN-LB-210 (WS-01)
5. PLAN-LB-211 (WS-05)
6. PLAN-LB-212 (WS-02)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-207 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py; marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md; test/plan-marshall/phase-5-execute/test_reversal_check.py | runbook |
| 2 | PLAN-LB-208 | WS-04 | staged | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-architecture/scripts/_cmd_client_build.py; marketplace/bundles/plan-marshall/skills/platform-runtime/scripts/_claude_runtime_impl.py; marketplace/bundles/plan-marshall/skills/platform-runtime/scripts/claude_runtime.py; marketplace/bundles/plan-marshall/skills/platform-runtime/scripts/runtime_base.py; test/plan-marshall/platform-runtime/test_harness_bash_timeout_ceiling.py | runbook |
| 3 | PLAN-LB-209 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/manage-execution-manifest/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/_manifest_rules.py; marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/manage-execution-manifest.py; marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_query.py; marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md; test/plan-marshall/manage-execution-manifest/test_parse_verification_command.py; test/plan-marshall/manage-tasks/test_manage_tasks_loop_exit_guard.py | runbook |
| 4 | PLAN-LB-210 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/conflict_gate.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/pre_merge_gate.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/emit-landing.md; test/plan-marshall/phase-6-finalize/test_conflict_gate_d2.py; test/plan-marshall/phase-6-finalize/test_pre_merge_gate.py | runbook |
| 5 | PLAN-LB-211 | WS-05 | staged | marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md; marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py; marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py; test/plan-marshall/runbook-lane/test_runbook_lane.py; test/plan-marshall/runbook-lane/test_runbook_lane_review_gate.py; test/plan-marshall/workflow-integration-github/test_github_pr_fetch_findings.py | runbook |
| 6 | PLAN-LB-212 | WS-02 | staged | marketplace/bundles/plan-marshall/skills/manage-architecture/scripts/_cmd_client_query.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; test/plan-marshall/manage-architecture/test_cmd_resolve.py; test/plan-marshall/plan-orchestrator/test_orchestrator_append_deliverable.py | runbook |
