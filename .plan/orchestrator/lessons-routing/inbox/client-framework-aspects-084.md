envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T17:35:49Z

# Merge-queue squash commit carries the PR body, the bot summary and stale co-author trailers

Component: plan-marshall:phase-6-finalize

## What happened

On the merge-queue path the platform builds the squash commit message itself, so the documented message (title, Summary section, one project trailer) cannot be set per enqueue.

Observed on PR 998 (landed as 16c6d8c7): the commit message holds the whole PR body, including the review bot's "Summary by CodeRabbit" block, and ends with `Co-authored-by: plan-marshall` and `Co-authored-by: Claude Opus 5.5`. The session's required trailer (`Claude Sonnet 5.5` plus the session link) is absent, because the queue takes trailers from the branch commits, not from the run. The last fix commit named the wrong model.

## Suggested change

- Before the first push, check that every branch commit an execution agent makes carries the trailer the session requires, so the queue's trailer collection is right.
- Keep bot summary blocks out of the PR body until after the merge, or accept that they land on the base branch.
- The finalize standard says to set the repository default message through the `ci repo` surface when the queue cannot take one. That is a repository-wide setting and needs an operator decision, not a silent change from a plan.

Source: TokenSheriff epic client-framework-aspects, plan session-module-core (PR cuioss/TokenSheriff#998, merge 16c6d8c7), message session-module-core-001.md.
