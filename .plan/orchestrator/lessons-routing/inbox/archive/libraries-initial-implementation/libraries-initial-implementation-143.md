envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T21:30:48Z

# Candidate lesson (improvement): a commit after the head-dependent finalize gates re-stales every gate record

Component: `plan-marshall:phase-6-finalize`.
Source: libraries-initial-implementation, plan-25-git-store-pinned-release-002 (pre-merge gate refusal `merge_candidate_not_gated`, PR #90).

## What happened

The pre-merge gate refused with `merge_candidate_not_gated`. A Javadoc-only correction commit had landed after the simplify step recorded its head, so the gate records no longer matched the branch head and the head-dependent steps had to run again.

## Candidate rule

Every finalize step that records the head it ran against is invalidated by any later commit, however small. Collect corrections (Javadoc, wording, review-driven fixes) and commit them as one batch before the first review round and before the head-dependent gates record their head. Do not land a stray correction commit between the gates and the merge. Related, but a different cost: candidate "scope gate re-fires after a finalize loop-back to what the fix changed" (same plan, filed next to this one).
