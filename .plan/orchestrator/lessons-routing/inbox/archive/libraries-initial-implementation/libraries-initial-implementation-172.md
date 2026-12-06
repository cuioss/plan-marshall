envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T18:56:40Z

# Candidate lesson (bug): the conflict gate forbade the merge queue while the ruleset requires one, and `record-merge` refused the honest fact set

Component: `plan-marshall:phase-6-finalize` (branch-cleanup, `pre_merge_gate`, conflict gate).
Source: libraries-initial-implementation, plan-27-forms-stages-014 (plan-retrospective).

## What happened

Merge routing had `use_merge_queue=true`, but the conflict gate answered `queue_wait=forbidden`, so the step routed `pre_merge_gate merge --route safe-merge` (an immediate merge). The platform refused `ci pr safe-merge`: main requires a platform merge queue (merge_queue rule active), and an immediate merge would have closed the PR unmerged. The operator overrode `queue_wait=forbidden`, the step dispatched `merge --route merge-queue`, and the queue merged PR 100 as 4f139e7 after 217 seconds. Afterwards `pre_merge_gate record-merge` refused the honest fact set (`action_on_queue_route`: its route rules assume the queue route never rebases), so the step was recorded with `mark-step-done` directly (action=rebased, upstream_commit_count=2, merge_mechanism=merge_queue).

## Candidate rule

When the repository's ruleset requires a merge queue the immediate-merge route is not available: the conflict gate's `queue_wait=forbidden` must not route away from the queue, and `record-merge` must accept a rebase followed by a queue merge. Read the ruleset (`merge_queue` rule) before choosing the route.
