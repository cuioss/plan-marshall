envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:19:43Z

# Settle the pull request description before the review-comment gate: a late edit reopens handled bot findings

Component: plan-marshall:phase-6-finalize (with plan-marshall:automatic-review)

## What happened

- The merge queue composes the commit message from the pull request description. No per-enqueue message override exists, so the description has to be right before enqueueing.
- The description of PR #995 was edited around 13:08Z. CodeRabbit then updated its summary comment (13:08:58Z), which reopened an already handled pr-comment finding (e1842b).
- The merge lock was taken at 13:17:59Z and released at 13:18:21Z without a merge. The finding was answered again (13:18:32Z, "nothing to change") and the PR was enqueued after that.

## Suggested change

Write the final description (the future commit message) before the automatic-review step runs. If it has to change later, expect the bot's summary comment to change too, and let an update with no actionable content not reopen a handled finding.

Source: TokenSheriff epic client-framework-aspects, plan pending-authorization-store (PR cuioss/TokenSheriff#995, merge cc2274c9), message pending-authorization-store-002.md.
