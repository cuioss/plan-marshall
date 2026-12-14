envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:49Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-18-repository-topology-003.md` (plan lane `plan-18-repository-topology`), filed 2026-12-13T18:49:07Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:workflow-integration-github`, category `bug`.

# A bot's follow-up in an existing review thread is not filed by fetch_findings

## Context

On PR #149, CodeRabbit answered a resolved thread with a new inline comment ("I am not marking the finding as addressed yet. Please specify what the server does if the file is missing"). The comment arrived as a one-comment review with an analysis log as its body. `fetch_findings` stored nothing (`count_stored: 0`, one refusal counted) although the reply asked for a real change. It was found only because the review had one inline comment and the dispatcher read it by hand.

## Lesson

A thread reply by a review bot that reopens its own earlier finding should be filed as a finding, or at least reported in the `fetch_findings` result as a skipped follow-up with its comment id. Until then, a finalize run that reads `count_stored: 0` after a review with inline comments must read those comments before treating the head as clean.

## Evidence

- Review 6321283047 on head 1669858: 1 inline comment, `count_stored: 0`, `participated_bots` listing only sourcery.
- The comment was answered in thread with the fix commit d8b8a83.
