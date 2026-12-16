<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: 2026-12-16 after the second analyze, land and emit. PLAN-LB-209 (#2142) and PLAN-LB-210 (#2141) analyzed, shipped, archived; landings/PLAN-LB-209.md and 210.md written. Running: PLAN-LB-211 only (R=1 of N=3). EMITTED, NOT LAUNCHED (emit-only; record launched or running only on the operator's confirmation): PLAN-LB-212 and PLAN-LB-214, both runbook lane; 214 shares github_pr.py with running 211 (one file, no prompt); 212 shares two files with the STAGED lessons-routing specs PLAN-LR-08 and 09 (not in flight). emit-state may still flag 211 as an outstanding emit in older logs; the log is append-only. Held: PLAN-LB-207 (dependency declaration unreadable; add a Depends on line to its spec, then land before an emit). Inbox: empty after lessons-routing-126 (post-merge CI wait under the merge mutex) was recorded as an Open Defect, high, not staged. REPORTED TO THE OPERATOR, NOT STAGED (default profile; a fix plan only on the operator's word): PLAN-LB-209 two layer-3 majors (routed e2e command dropped by the footprint pre-filter; Maven -pl module identity lost at the tier resolve); PLAN-LB-210 one layer-3 major (required-queue stop fires on every needs_user, no exit) and its D1 completes a landing only for zero body findings; lessons-routing-126. Standing decisions pending: 208 landing (c) per_task unreachable on Claude, no build-phase handback for compile (209 leaves the carve-out unchanged); handle-open walk stopped at item 2 (PLAN-LB-205, about 82 items left; threshold knob 59 uncommitted in .plan/marshal.json of the main checkout); PLAN-LB-202 L1-1 and L2-1; PLAN-LB-201 L2-1; separator refusal strictness (206 L1-1); condense generation 2 (recommend skip, raise orchestrator.epic_md_warn_bytes, epic.md is 184 KB against 80000); flaky 300 s test_executor_recovery in the merge queue is an unverified watch. Next: land the ledger (this session), then the operator launches 212 and 214 and confirms.
**Phase**: orchestrating
**Archived**: 210 rows in queue/archive/, 210 files in plans/archive/ and 6 charters in workstreams/archive/
**Running**:
- PLAN-LB-211 (WS-05)
**Queue** (staged, in order):
1. PLAN-LB-207 (WS-01)
2. PLAN-LB-212 (WS-02)
3. PLAN-LB-214 (WS-04)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-207 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py; marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md; test/plan-marshall/phase-5-execute/test_reversal_check.py | runbook |
| 2 | PLAN-LB-211 | WS-05 | running | marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md; marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py; marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py; test/plan-marshall/runbook-lane/test_runbook_lane.py; test/plan-marshall/runbook-lane/test_runbook_lane_review_gate.py; test/plan-marshall/workflow-integration-github/test_github_pr_fetch_findings.py | runbook |
| 3 | PLAN-LB-212 | WS-02 | staged | marketplace/bundles/plan-marshall/skills/manage-architecture/scripts/_cmd_client_query.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; test/plan-marshall/manage-architecture/test_cmd_resolve.py; test/plan-marshall/plan-orchestrator/test_orchestrator_append_deliverable.py | runbook |
| 4 | PLAN-LB-214 | WS-04 | staged | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/ci_complete_precondition.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/ci-verify.md; marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py; test/plan-marshall/manage-architecture/test_consumer_ceiling_via_seam.py; test/plan-marshall/phase-6-finalize/test_ci_complete_precondition_checks.py; test/plan-marshall/workflow-integration-github/test_github_pr_bot_completion.py | runbook |
