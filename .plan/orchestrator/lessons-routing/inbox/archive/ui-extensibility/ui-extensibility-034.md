envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-03-content-structure-concept-003.md` (plan lane `plan-03-content-structure-concept`), filed 2026-12-15T07:55:35Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-6-finalize`, category `bug`.

Duplicate of the routed `client-framework-aspects-029` (`record-merge` refuses a rebase on a queue record, `pre_merge_gate.py:2240-2245`); send it with that message.

# `record-merge` cannot record a rebase on a `merge_queue` record

## Observation

The run rebased the branch and then landed it through the merge queue. `pre_merge_gate record-merge` refuses `action` and `upstream_commit_count` on a `merge_queue` record (`action_on_queue_route`). The rendered detail therefore says "rebase deferred to queue", although a rebase did run before the hand-off.

## Effect

The merge record says something false about the run. The rebase it did, and the upstream commits that rebase took in, are lost from the record.

## Suggested direction

A queue-route record should accept an optional pre-queue rebase (`action`, `upstream_commit_count`), and the rendered detail should say "rebased, then queued" when one ran. Only when no rebase ran should it say "deferred to queue".

## Source

plan-03-content-structure-concept, phase 6-finalize (branch-cleanup, PR #164).
