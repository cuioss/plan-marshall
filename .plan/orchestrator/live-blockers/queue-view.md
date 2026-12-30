<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: R=1 of N=4. PLAN-LB-235 (#2229) landed on 2026-12-30 and is archived. PLAN-LB-236 (WS-02, runbook lane, 3 deliverables: Maven and Gradle builds get the variables of their caller) is running; pull request #2230 is open. Nothing else is staged. NEXT: the operator starts nothing; when PLAN-LB-236 has landed, analyze. Both inboxes are drained (live-blockers and lessons-routing); nothing there was high or critical and still open. No Open Defect waits for a decision; four stay with a recorded decision or backlog marker. OWED by the operator, best after PLAN-LB-236 has landed: /apply-changes (it brings the changed gate and the --env option; the registry pins 0.1.2364 and 0.1.2365, the executor is at 0.1.2360), then an upgrade of the build server, which reports stale code and ends no build, then a restart of the sessions. The local ledger commits go along with the next land. After each landing message: analyze. Nothing further is staged without the operator word.
**Phase**: orchestrating
**Archived**: 235 rows in queue/archive/, 235 files in plans/archive/ and 5 charters in workstreams/archive/
**Running**:
- PLAN-LB-236 (WS-02) — plan=lb-236-build-environment-reaches-maven-and-gradle
**Queue** (staged, in order):
- (empty)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-236 | WS-02 | running | marketplace/bundles/plan-marshall/skills/build-gradle/SKILL.md; marketplace/bundles/plan-marshall/skills/build-gradle/scripts/_gradle_execute.py; marketplace/bundles/plan-marshall/skills/build-maven/SKILL.md; marketplace/bundles/plan-marshall/skills/build-maven/scripts/_maven_execute.py; marketplace/bundles/plan-marshall/skills/build-npm/SKILL.md; marketplace/bundles/plan-marshall/skills/build-npm/scripts/_npm_execute.py; marketplace/bundles/plan-marshall/skills/build-npm/scripts/npm.py; marketplace/bundles/plan-marshall/skills/build-pyproject/SKILL.md; marketplace/bundles/plan-marshall/skills/build-pyproject/scripts/_pyproject_execute.py; marketplace/bundles/plan-marshall/skills/build-pyproject/scripts/pyproject_build.py; marketplace/bundles/plan-marshall/skills/extension-api/standards/build-api-reference.md; marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py; marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_cli.py; marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py; marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_format.py; marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_protocol.py; test/plan-marshall/build-gradle/test_gradle_run.py; test/plan-marshall/build-maven/test_maven_run.py; test/plan-marshall/build-npm/test_npm_execute.py; test/plan-marshall/build-server/test_build_estimate_variants.py; test/plan-marshall/build-server/test_build_execute_routing.py; test/plan-marshall/manage-tasks/test_freshness_notation_crosscheck.py; test/plan-marshall/script-shared/test_build_cli.py | runbook |
