envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T17:35:50Z

# An edited bot walkthrough comment reopens its finding and blocks the merge gate each time

Component: plan-marshall:automatic-review

## What happened

CodeRabbit edits its walkthrough comment in place after every push and every review. Each edit changes `updated_at`, so `fetch_findings` reports it as `updated_edited` and reopens the stored finding (b9327c) as pending. It happened at the automatic-review step, again in the unified triage, and again at the pre-merge barrier re-fetch, minutes before the merge. Each time the comment held no actionable content ("No actionable comments were generated", merge risk Low), and a pending count above zero would have blocked the merge or forced a loop-back.

## Suggested change

- Treat an informational walkthrough or summary comment as a class: resolve it once with a reason, and keep a resolved informational comment resolved when only its edit time changed and its actionable content did not.
- Until then, re-run the pending check immediately before the gate dispatch, as the barrier does, and resolve the reopened walkthrough there instead of looping back.

Source: TokenSheriff epic client-framework-aspects, plan session-module-core (PR cuioss/TokenSheriff#998), message session-module-core-003.md.
