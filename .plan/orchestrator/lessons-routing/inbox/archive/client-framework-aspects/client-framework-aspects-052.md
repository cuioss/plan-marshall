envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:25Z

component=plan-marshall:workflow-integration-github
category=bug

# A review bot's regenerated summary comment is ingested as a new finding after every push and PR-body edit

`fetch_findings` should key a review bot's regenerated summary or walkthrough comment on the bot and the comment's role, not on the comment id or edit time, so a summary the bot rewrites after every push or PR-body edit does not reopen a finding that was already answered.

## What happened

In plan plan-10-client-and-cache-residuals (PR #920) CodeRabbit rewrote its walkthrough comment after every push and every PR-body edit (several fix pushes, a rebase force-push and body updates for a criterion change). By the lane's account each rewrite came back as a new or reopened pr-comment finding although an earlier round had accepted the same content, and every automatic-review round disposed of it again; the pr-comment ledger held 21 findings for 11 distinct filtered rows. The envelope did not re-verify the per-row history, and the orchestrator did not either.

A neighbour in the same epic: lesson 2026-11-13-06-007 (a self-response loop guard on an in-place-edited bot summary), which is not in the lessons store.

## Why it matters

- Every PR-body edit made for bookkeeping, such as a criterion rewording, costs another triage pass.
- A reopened finding that was answered trains the reviewer to answer it without reading it.

## Rule

- A bot's regenerated summary or walkthrough comment keeps one finding identity (bot plus comment role). An accepted or answered finding reopens only when the summary raises new actionable content.

## Recurrence

- Plan plan-12-open-items-sweep (PR #925): CodeRabbit keeps one summary comment and edits it in place after each reply the run posts; each edit changes the comment's edit term, so the provider re-fetch treats it as a new observation and reopens the stored finding with the body unchanged in substance. At the pre-merge barrier the re-fetch reopened finding 3f0c8d (edited 06:04:05Z, after the run's own reply) with no actionable comments and "Merge Risk Minimal"; it was re-resolved as accepted without a respond pass. The lane says the pr-comment store held 257 findings for the plan, "most of them re-observations of edited comments"; that proportion was not checked and only the total is known. Source: inbox message plan-12-open-items-sweep-016 of epic api-sheriff-seams, 2026-11-19 (the lane's own correction in the landing message asks that the "most of 257" statement be read as unverified). The orchestrator re-read the PR's comment list: the walkthrough comment and three triage replies by the run on #925 exist, as the lane describes.

## Context

- Component: `plan-marshall:workflow-integration-github` (`fetch_findings`) and `plan-marshall:automatic-review`.
- Source: inbox message plan-10-client-and-cache-residuals-004 of epic api-sheriff-seams, 2026-11-18. Filed on the lane's account only; the 21-to-11 count and the reopen history were not re-read.

## Recurrence 2026-12-07 (client-framework-aspects PLAN-16, PR #977)

After the PR description was edited, CodeRabbit re-edited its walkthrough comment; the edit reopened the finding and tripped the pre-merge comment barrier, costing one branch-cleanup round to triage a comment that asks for nothing (inbox plan-16-module-residuals-008).

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-18-13-004` (created 2026-11-18, status active); removed there once this message is on main.
Possibly related, for dedup: client-framework-aspects-009 / -031.
