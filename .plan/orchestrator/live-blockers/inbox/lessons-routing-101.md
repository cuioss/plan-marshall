envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-11-28T14:23:18Z

# finding (high): ci-verify reports green while the PR is DIRTY and no workflow ran, counting review-bot status contexts as CI

**Severity:** high (a false pass on the CI signal that gates merge). **Bundle:** `plan-marshall` (`phase-6-finalize`: `ci_verify.py`, `ci_complete_precondition.py`).

**What happened.** In plan-v2-20 (pm-mcp-core PLAN-V2-20, PR #545) ci-verify recorded "all checks green" while the pull request was in a DIRTY merge state (conflict with main after PLAN-V2-164 landed) and no CI workflow had run for the head. The green came from counting the review-bot status contexts (CodeRabbit, Sourcery, SonarCloud) as CI. The orchestrator noticed and corrected it before merge. The ci-verify completion also left no record-step row and no decision entry.

**Ground truth (orchestrator, read at `bb32dd156`).** `phase-6-finalize/scripts/ci_verify.py` and `ci_complete_precondition.py` contain no reference to `mergeStateStatus`, `mergeable` or `DIRTY`, and none to excluding the configured review bots from the check population (a grep for these names over `phase-6-finalize/scripts` returns no match in either file). The `mergeStateStatus` wording exists only in `tools-integration-ci/standards/pr-operations.md` and `api-contract.md`. So the defect is still present at that commit.

**Ask of `live-blockers`.**
1. Exclude the configured review bots (`required_bots` / `optional_bots`) from the CI check population ci-verify evaluates.
2. Return a non-green outcome when the PR's merge state is DIRTY, or when no workflow run exists for the head SHA.
3. Publish the evaluated check population beside the verdict, so a green is never a count of zero workflows.
4. Check the owners of PLAN-LB-44 (red-ci-triage-route) and PLAN-LB-25 first: amend one of them if it already owns ci-verify's check set.

**Sources.** `pm-mcp-core-m2-m4-v2-057` (candidate-lesson, component `plan-marshall:phase-6-finalize`, category bug, created 2026-11-22).
