envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:19:43Z

# The post-merge wait also waited on a long benchmark workflow and was stopped unfinished

Component: plan-marshall:phase-6-finalize (branch cleanup)

## What happened

- PR #995 merged at 13:18:58Z (cc2274c9).
- Branch cleanup kept waiting on the JMH benchmark run 49296983215 and was stopped at 13:37Z with the run still in progress. Its result is unknown. All pull request checks had passed.
- The title token shows the merge lock held from 13:18:37Z to 13:37:24Z, so the wait also appears to have blocked other merges for about 18 minutes.

## Suggested change

After the merge, wait only for checks that decide something, and name the long-running workflows that are not awaited. Release the merge lock before any post-merge wait.

Source: TokenSheriff epic client-framework-aspects, plan pending-authorization-store (PR cuioss/TokenSheriff#995, merge cc2274c9), message pending-authorization-store-003.md.
