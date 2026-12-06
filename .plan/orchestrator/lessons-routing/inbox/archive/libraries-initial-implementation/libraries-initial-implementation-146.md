envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T21:30:49Z

# Candidate lesson (improvement): a behaviour decision frozen at refine was reversed at outline by the retry path

Component: `plan-marshall:phase-2-refine`.
Source: libraries-initial-implementation, plan-25-git-store-pinned-release-005 (refine answers q1 to q4, outline deliverable on the pinned release; PR #90).

## What happened

At refine the plan recorded the owner decision that a pinned release whose earlier release is incomplete is refused with `CONFLICT`. At outline, reading the release code showed that a pinned retry could then never complete the earlier tag: every retry hits the same refusal and the release stays incomplete. The decision was reversed to complete the missing tag on the pinned recovery path.

## Candidate rule

Before a decision about the behaviour of an operation is frozen (refine answers, owner decisions), trace what a retry of that same operation does under the decided behaviour. A refusal that the retry hits again with no way out is a dead end, not a safe default. Check the retry and recovery path against the code before the decision is recorded as settled.
