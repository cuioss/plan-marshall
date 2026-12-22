envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:46Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-23, plan-marshall plan plan-23-signers-scoped-by-path), inbox message plan-23-signers-scoped-by-path-006, created 2026-12-15T12:31:56Z.

# Candidate lesson: quality-gate evidence freshness and long-running call timeouts

**Cluster:** `verify -Ppre-commit` sequencing and evidence, plus Bash timeouts on long waits

**Recurring defect:** The project's quality gate (`verify -Ppre-commit`, which rewrites sources at process-test-classes and is followed by a plain `verify`) has to run on the final tree, and its evidence has to postdate the last rewrite. This plan had to correct that several times:

- `614c20` and `875667` (functional review): the quality gate had not run on the final code, and its outcome was not recorded as the last task. Superseded by a later round.
- `affc0b` (functional-review-state, `verdict_refused`): D5.C2 was graded met, but the plain `verify` it cited predated the last gate rewrite.
- Work log 2026-12-14T16:44: the first TASK-7 `verify -Ppre-commit` run was cut off by the build wrapper's learned 457s timeout and rerun with `--timeout 590` (369s, 3430 tests).
- Work log 2026-12-14T22:25: an earlier pre-commit attempt at 22:06 timed out under load with 0 failures and was rerun.
- `5a2ce9` (automatic-review, 2026-12-15T07:27): `pr wait-for-comments --timeout 180` with a 240000ms Bash timeout was moved to the background by the host after about 180s. The step returned an error, and the retry used `--timeout 100` with a 160000ms Bash timeout.

**Proposed corrective rules:**
1. The quality-gate record of a plan must name the commit it ran on. A verdict that cites a gate or `verify` run must cite one whose commit equals the commit under review, and a mismatch is refused automatically, not found by a reviewer.
2. The build wrapper's learned timeout should not cut off a whole-tree `-Ppre-commit` run below the known duration of this repository's run (about 370s or more under load). Alternatively, the first run should start with the 590s ceiling.
3. Long waits such as `pr wait-for-comments` should take their `--timeout` from the harness's observed backgrounding threshold (about 180s here), not from the nominal Bash ceiling.

**Classification:** left to the orchestrator.
