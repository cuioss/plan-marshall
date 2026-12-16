envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T17:35:49Z

# The post-merge wait timed out on the JMH benchmark run again (recurrence of client-framework-aspects-075)

Component: plan-marshall:phase-6-finalize (branch cleanup)

## What happened

- PR #997 merged through the merge queue as 708cbc74. The post-merge CI wait timed out with the JMH benchmark run 49441484000 still running. It finished successfully before the landing message was written.
- This is the second landing in this epic with the same shape: PR #995 waited on JMH run 49296983215 and was stopped with the result unknown (reported as `client-framework-aspects-075`).

## Suggested change

Same as `-075`: after the merge, wait only for checks that decide something, name the long-running workflows that are not awaited, and release the merge lock before any post-merge wait.

Source: TokenSheriff epic client-framework-aspects, plan refresh-disposition-logout-step (PR cuioss/TokenSheriff#997), landing message refresh-disposition-logout-step-020.md (After the merge).
