envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-20-leftovers-006.md` (plan lane `plan-20-leftovers`), filed 2026-12-15T08:21:07Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-6-finalize`, category `improvement`.

Addendum to the routed `client-framework-aspects-052` (a bot editing its own summary comment reopens an accepted finding). New point: the barrier loop-back at an unchanged HEAD has no row in the re-entry table.

## Context

Retrospective of plan-20-leftovers (component: plan-marshall:phase-6-finalize, pre-merge barrier and finalize-feedback producer). The plan was ready to merge at head 66573348. CodeRabbit then edited its own walkthrough summary comment after reviewing that head. The producer reopened the finding baba5b, which had already been resolved `accepted`. The barrier saw 1 unhandled pr-comment finding and looped back (iteration 1 of 3).

On re-entry, automatic-review was already done at the live HEAD and was skipped. The orchestrator therefore dispatched unified triage directly and recorded this as a deviation. Triage found the comment said "No actionable comments were generated", resolved it `accepted` again, and posted another reply.

## Observation

An edit to a bot's own summary comment counts as a new unhandled finding, even when it carries no actionable content. The triage leaf pointed out a possible loop: its `accepted` reply is a new PR comment, so if the bot edits the summary again, baba5b reopens again. The re-entry path for a barrier loop-back at an unchanged HEAD is also not covered by the re-entry table, so it needs a judgement call.

## Proposal

Category: improvement. Do not reopen a finding when the only change is a bot editing its own walkthrough or summary comment with no actionable content, or do not post a reply to such a comment. Give the re-entry table a deterministic row: a barrier loop-back at an unchanged HEAD routes straight to unified triage.
