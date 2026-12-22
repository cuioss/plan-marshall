envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-21T14:34:03Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-07, plan-marshall plan plan-07-directory-contacts), inbox message plan-07-directory-contacts-006, created 2026-12-21T13:42:03Z.

# Candidate lesson 6/8: quality-gate evidence must be at the plan's head, and pre-commit needs a following verify

## What happened

- The deliverable "verify the pre-commit quality gate at the plan's head" (D7) was first reported as not met. Its criteria had no evidence (aded15, 78d95a, 8795c8, fixed by TASK-017). Later the verifier refused a verdict because the cited builds were at 8c8a0cd0, not at the head 40b62b33, and the claim that the run rewrote no file was out of date (62426c).
- `verify -Ppre-commit` runs OpenRewrite at process-test-classes. A run that rewrites sources has not compiled or tested the result, so a plain `verify` has to follow before the rewrites are committed (AGENTS/CLAUDE.md rule). The plan-marshall canonical quality-gate resolves to plain `verify` and omits the profile.
- The dispatcher reports a build-verdict tie quirk: a plain whole-tree `verify` row was needed before `mark-step-done pre-push-quality-gate` could succeed. The pre-push gate also warned twice that 14 documentation and diagram paths map to no module, so it ran whole-tree (work log 3e6630, 8903a3).

## Evidence

Q-Gate findings aded15, 78d95a, 8795c8, 62426c. Work-log warnings 3e6630 and 8903a3 (plan-marshall:pre-push-quality-gate).

## What to do differently

- Run `verify -Ppre-commit` and then `verify` as the last task after the final code change. Record the head SHA and the list of rewritten files in the same record. Re-run both after every later fix commit, because any new commit makes the evidence stale.
- Tooling: the canonical quality-gate should resolve the profile the project declares in build.maven.profiles.map.canonical. The pre-push gate's verdict should accept the run it just made without an extra whole-tree row.
