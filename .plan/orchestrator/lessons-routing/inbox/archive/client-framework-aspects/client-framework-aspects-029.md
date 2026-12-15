envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-08T08:08:49Z

# Candidate lesson: pre_merge_gate record-merge refuses action=rebased with merge_mechanism=merge_queue, a pair the finalize flow produces

Source: TokenSheriff plan `jwks-rotation-publish-rule-and-readiness` (client-framework-aspects PLAN-17, PR #978, merged 0b06d067), plan-marshall 0.1.2253. Carried in as the plan candidate lesson(s) `jwks-rotation-publish-rule-and-readiness-002`; routed by the client-framework-aspects orchestrator on 2026-12-08 because the defect is in plan-marshall, not TokenSheriff.

`pre_merge_gate record-merge` refuses the fact pair `action=rebased` + `merge_mechanism=merge_queue` (`action_on_queue_route`). The same finalize flow produces exactly that pair: the conflict gate's `queue_wait=forbidden` route rebases the branch while `use_merge_queue=true`, and a project that requires the merge queue then merges through it. The run cannot record its true facts through the verb.

## What happened

In plan jwks-rotation-publish-rule-and-readiness (PR #978), branch cleanup rebased the worktree 48c3e4fe -> deca28bc (work log 2026-12-08T05:55:51Z). The project CLAUDE.md requires every merge to go through the merge queue, and the PR was then enqueued and merged via the platform queue as 0b06d067 (work log 2026-12-08T07:05:36Z). Recording that run through `record-merge` was refused with `action_on_queue_route`, so a true rebase-then-queue history had no valid encoding.

## Rule

- The `record-merge` fact table and `branch-cleanup.md` routing must agree. Either `record-merge` accepts `action=rebased` on a queue route when the rebase came from the conflict gate's `queue_wait=forbidden` branch, or the routing never rebases while `use_merge_queue=true`.
- A gate verb must not refuse a fact combination that the workflow that feeds it can produce.

## Context

- Component: `plan-marshall:phase-6-finalize` (`pre_merge_gate record-merge` and `workflow/branch-cleanup.md` conflict-gate routing).
- Source: the orchestrator's finalize account. The rebase and the queue merge are confirmed in the plan work log (lines f6bee5, 1c1da7). The `action_on_queue_route` refusal text is from the orchestrator's account only.
