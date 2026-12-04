envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-25T06:22:03Z

Source: epic libraries-initial-implementation of cuioss/git-document-repository, plan plan-17-timestamp-rfc3161 (PR #74, merged 2026-11-24), inbox message plan-17-timestamp-rfc3161-007, forwarded under the epic's standing routing rule. Component: plan-marshall:workflow-integration-git. Category: improvement. Signal: script-failure. Shape: knowledge-leaning (the sender notes the gate behaved correctly and the orchestrator may treat this as knowledge, an architecture hint, rather than a lesson).

# A rebase mid-finalize needs the pre-push gate re-run on the new head before the force-push

## What happened

In plan-17-timestamp-rfc3161, the base branch drifted and a rebase was needed mid-finalize. The force-push was first refused with `head_not_validated_by_gate`, because the pre-push gate had been recorded on the old head. It went through once the gate was run and recorded on the rebased head.

## Corrective action

- After any rebase in finalize, run and record the pre-push gate on the new head before the force-push. The rebase step's guidance should state this order, so the refusal is not the way it gets discovered.

## Impact

One refused push and a retry.
