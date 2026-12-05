# PLAN-LB-199: a consumer repository's lane can show a plan's test-first order

epic: live-blockers
workstream: WS-04

> Staged plan spec — one shippable unit of work, ready for hand-off.
> Source: a framework finding reported from the consumer repository `ui-improvements` (landings PLAN-169, 192, 207, 216, 233 and 235), pasted by the operator. The mechanism of cause 1 and the absence in cause 3 were re-read against HEAD `066de9e7b`; the consumer's PR numbers, shas and landing figures were not reachable and are unverified leads. Recorded in `epic.md` § Open Defects.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

A runbook-lane plan in a consumer repository cannot prove it wrote its test before its fix, so every Done-when that says "fails at `{sha}`" is graded `not evidenced` and `deliverables_done` reads low for a plan whose behaviours were all met. Three causes, independent of each other: the detached base-sha tree never gets an executor where the project vendors no `marketplace/bundles` (generation writes nothing and the copy-from-main fallback is off for a detached tree by design), so no red run against the base exists; the per-deliverable order and failing-run identifier never reach `main` after a squash merge; and the lane has no rule that reads a spec's commit-order constraint, so a plan can commit test and fix together and still claim `test-first`. Make the base tree runnable from the installed bundles, carry the order into the PR body, and make the lane read and state the commit-order constraint at its start.

## Deliverables

1. A detached base-sha tree in a project with no vendored `marketplace/bundles` gets its executor: when marketplace-anchored generation leaves the slot empty for a detached tree, the seam generates once more against the installed plugin cache with the working directory pinned to the base tree, never copies main's executor, and reports which source produced it beside `executor_in_worktree`. When both generations leave the slot empty it still reports `absent` with the reason of each attempt.
   - Skills: pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: implementer
2. The lane carries each deliverable's evidence order into the pull request: the PR body gets one line per Done-when with its `order`, the failing run's commit and output identifier, so the order is readable after a squash merge, and the landing report names that PR body section as the place a later reader checks. The base-sha recipe text states the new executor source and that `executor_in_worktree: absent` after both attempts is still a blocker.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
3. The lane reads the spec's Standing Constraints for a commit-order constraint ("commit each red test before its fix" or the same meaning) at the start of the run and writes `commit-order: required` or `commit-order: none` to its progress file. Under `required`, a deliverable whose first commit carries a file outside the test tree is reported `order: none` with the reason, and a deliverable the lane cannot split into a red test commit and a fix commit says "test-first not possible here" in the progress file before its first commit rather than in the landing.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
4. Tests pin the three: a detached tree whose first generation writes nothing reports the plugin-cache source and `executor_in_worktree: present`, one where both generations write nothing reports `absent` with two reasons, and the copy fallback is still never taken for a detached tree; the lane text carries the PR-body order line, the `commit-order` progress line and the `order: none` rule, each pinned by a test that fails when the text is removed.
   - Skills: pm-dev-python:pytest-testing, pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: module-tester

Done when: a detached base tree created in a project with no vendored `marketplace/bundles`, where the marketplace-anchored generation exits 0 having written nothing, reports `executor_in_worktree: present` and names the plugin cache as the source, fails at `066de9e7b`; the same case with the plugin-cache generation also writing nothing reports `absent` with a reason for each attempt, fails at `066de9e7b`; a detached tree never takes the copy-from-main path whichever generation succeeds, holds at `066de9e7b`; the lane text states the PR-body order line and the `commit-order` progress line and the test that pins each fails when its sentence is removed, fails at `066de9e7b`.

## Standing Constraints

- ADR-019: an executor the seam could not produce is reported `absent` with the reason of every attempt and is never read as present; an order the lane could not show is reported `none`, never `test-first`.
- The copy-from-main fallback stays disabled for a detached tree: a copied executor carries main's paths and would make a base run cite main's code (`runbook-lane/SKILL.md` § Base-sha evidence). The new source is generation, not a copy.
- A non-detached worktree keeps today's order exactly: marketplace-anchored generation, then the copy fallback.
- No change to how the lane grades `mutation-after` or `none`, and no change to the `landing-facts` required keys: the order rides the PR body and the landing report, which exist today.
- The lane's existing `order` vocabulary (`test-first`, `mutation-after`, `none`) is unchanged.

## Claim Labels

- OBSERVED: `worktree-create --detach` calls the seam with the copy disabled — read at `marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/git-workflow.py` § `_produce_worktree_executor(target, args.plan_id, allow_copy=not detach)`
- OBSERVED: with the copy disabled and generation not landing, the seam returns `copy-from-main is disabled for this caller` and the slot is absent — read at `marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/prepare_execute.py` § `_generate_worktree_executor` (the `if not allow_copy:` return) and § `produce_worktree_executor`
- OBSERVED: generation is run with `--marketplace-root {worktree}`, and the same function documents that this exits 0 having written nothing where the worktree has no vendored `marketplace/bundles` — read at `marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/prepare_execute.py` § `_generate_worktree_executor` (the docstring and the `subprocess.run` argv)
- OBSERVED: the lane treats `executor_in_worktree: absent` as "not evidence: remove the tree and report the blocker" and grades a "fails at" Done-when with order `none` as not met as written — read at `marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md` § 1 Rules, Evidence and Base-sha evidence
- OBSERVED: the lane carries the failing log identifier in the PR body only for base-sha evidence, and the per-deliverable `order` only in the progress file and the landing report — read at `marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md` § Base-sha evidence (the PR body sentence), § the progress-file line `D{n} test:` and § the landing report section 1
- OBSERVED (an asserted absence, swept): no file of `runbook-lane/`, `plan-orchestrator/templates/` or `plan-orchestrator/standards/` asks for a commit-order constraint, a first-commit check or a "test-first not possible here" statement — swept by `grep` over those three trees for `commit each`, `red test`, `first commit`, `test and fix`
- HYPOTHESIS: generating with the working directory pinned to the base tree and `--marketplace-root` unset resolves the installed plugin cache and writes the executor into the base tree — confirm/refute at `marketplace/bundles/plan-marshall/skills/tools-script-executor/scripts/generate_executor.py` § `get_base_path` and the `generate` verb's output-path resolution (verify-at-outline)
  - verdict: corroborated | checked_at: 9a71a32401b2b7a4eef29d8f75bf56fa1b94fa17 | by: live-blockers/analyze | rescoped: n/a | evidence: marketplace_paths.py:1050-1063 cache-first returns the installed cache when no explicit anchor; the anchored attempt raises FileNotFoundError at 1056-1060 in a consumer project; output path is the cwd walk (prepare_execute.py:548-563). Re-read by the orchestrator at the merge commit.
- HYPOTHESIS: an executor generated from the installed plugin cache is acceptable base-run evidence, because it names the installed bundles every consumer executor names and not main's paths — confirm/refute at `marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md` § Base-sha evidence ("carries main's paths") against what the generated file embeds (verify-at-outline)
  - verdict: corroborated | checked_at: 9a71a32401b2b7a4eef29d8f75bf56fa1b94fa17 | by: live-blockers/analyze | rescoped: n/a | evidence: execute-script.py.template:510-519 rewrites only when a SCRIPTS value carries /marketplace/bundles/, so a cache-generated executor names installed-bundle paths and not main's. Caveat recorded in the landing: it dispatches the INSTALLED version's scripts, not the base sha's (L3-1).
- HYPOTHESIS: the reported failure is this one, a consumer repository with no vendored `marketplace/bundles` — the report says only "the executor could not be copied" and names three PRs and shas that were not reachable; confirm/refute by reproducing `worktree-create --detach --base {sha}` in a project that vendors no bundles (verify-at-outline)
- HYPOTHESIS: the lane's definition of `test-first` ("written and seen failing against the unfixed code") is satisfied by an uncommitted test, so a lane can claim it with test and fix in one commit — confirm/refute at `marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md` § Evidence (verify-at-outline)
  - verdict: corroborated | checked_at: 9a71a32401b2b7a4eef29d8f75bf56fa1b94fa17 | by: live-blockers/analyze | rescoped: n/a | evidence: runbook-lane/SKILL.md:444-445 test-first asks that the test was written, seen failing and the output recorded, with no commit requirement; only the new Commit-order rule (462-472), under commit-order: required, demands a separate red-test commit.
- Verify-first clause: settle at outline whether a plugin-cache generation into the base tree can be told from a main-anchored one in the payload (the new source field) and whether it leaves the tree's `status --porcelain` clean, because the recipe removes the tree only when it is clean. A refutation of the first hypothesis re-scopes deliverable 1 to a reproduction and a different source.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/prepare_execute.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/git-workflow.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-git/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md`
- HYPOTHESIS: `test/plan-marshall/workflow-integration-git/test_prepare_execute_worktree_setup.py` (swept: the file exists; verify-at-outline that it carries the seam's tests)
- HYPOTHESIS: `test/plan-marshall/runbook-lane/test_runbook_lane.py` (swept: the file exists; verify-at-outline that it is where lane text is pinned)

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none declared by a live spec of this epic (PLAN-LB-197 declares `pm-documents` paths, PLAN-LB-198 declares `plan-orchestrator` and `script-shared` paths); the lessons-routing epic's staged specs are checked by `corpus cross-check` at emit
- Adjacent to: the `runbook_lane.py` minors of the PLAN-LB-184 landing and the PLAN-LB-181 wait-call documents stay unstaged under the focus rule; the lane's grading of `mutation-after` and `none` is deliberately unchanged

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-199-consumer-base-evidence-and-order.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. See
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
