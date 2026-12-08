envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-08T08:08:49Z

# Candidate lesson: Sourcery's monthly reviewed-lines quota notice matches no refusal pattern, so it is filed as a pending finding and counted as a decline

Source: TokenSheriff plan `jwks-rotation-publish-rule-and-readiness` (client-framework-aspects PLAN-17, PR #978, merged 0b06d067), plan-marshall 0.1.2253. Carried in as the plan candidate lesson(s) `jwks-rotation-publish-rule-and-readiness-001`; routed by the client-framework-aspects orchestrator on 2026-12-08 because the defect is in plan-marshall, not TokenSheriff.

Sourcery's monthly quota notice ("you've used your 10,000 reviewed lines for this month") is a fourth refusal phrasing. The `refusal_patterns` list in `automatic-review/standards/sourcery.md` does not match it, so the notice is not handled as a refusal.

## What happened

In plan jwks-rotation-publish-rule-and-readiness (PR #978), after the branch-cleanup rebase to deca28bc, Sourcery answered the re-review trigger with its monthly quota notice instead of a review.

- `github_pr fetch_findings` filed the notice as an ordinary pending pr-comment finding. `count_skipped_refusal` was 0 and `unrecognised_refusal` was empty.
- `github_re_review` classified the reply as a decline, not a refusal. The work log at 2026-12-08T06:20:27Z reads: "returned a comment that does not reference deca28bc (head_sha_verified=false, bot_kind=sourcery; quota notice: monthly 10,000 reviewed lines used) — recorded as declined, NOT a completed review".

The registry block in the installed plan-marshall 0.1.2257 `sourcery.md` lists four refusal phrasings: the size limit, "reached your weekly rate limit of", "used your own review budget of", and "does not allow us to fetch diffs exceeding". None of them matches the monthly reviewed-lines wording. The standard warns about this case: a refusal arrives in the bot's `review_body` participation shape, and when no pattern matches, the bot can be credited with a review it declined.

## Rule

- Add a handle-free and number-free pattern for the monthly reviewed-lines notice (for example "reviewed lines for this month") to `refusal_patterns` and to `refusal_quota_scope_patterns`. The quota belongs to the account, so it should escalate and not re-deliver.
- Decide its `rate_limit_class` and ETA handling. A monthly quota does not reset within a review wait.
- When a known refusal bot posts a comment that matches no pattern and contains no finding marker, report it in `unrecognised_refusal` and do not file it as a pending finding.

## Context

- Component: `plan-marshall:automatic-review` (`standards/sourcery.md` registry block). The consumers are `workflow-integration-github` `fetch_findings` and `github_re_review`.
- Source: the orchestrator's finalize account, and plan work-log line 627c87 (2026-12-08T06:20:27Z). The registry contents were checked against the installed 0.1.2257 copy. The fetch_findings counters (`count_skipped_refusal 0`, empty `unrecognised_refusal`) are from the orchestrator's account only and were not re-read.
