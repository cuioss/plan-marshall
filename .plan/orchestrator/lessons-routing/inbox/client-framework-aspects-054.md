envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:26Z

component=plan-marshall:phase-5-execute
category=anti-pattern

# A review-item disposition posted on an older PR is checked against the cited lines at HEAD before it is posted

A review-item disposition posted on an older pull request ("declined", "known gap", "fixed at HEAD") is checked against the cited lines at HEAD before it is posted, because the claim is about code that has moved since the review.

## What happened

In plan plan-12-open-items-sweep (PR #925), deliverable 6 recorded dispositions for review-body findings on eight older PRs. Two functional-review findings and two further false self-reports came from dispositions that did not match the code at HEAD:

- The five review items of PR #921 were fixed in code and tests, but no disposition was recorded in the #921 thread or the progress record (finding 880409, unevidenced criterion D3.C4); a table was posted afterwards.
- The progress record of the PR 907 task declared the `CachingDiscoveryResolverAdversarialTest` stampede nitpick a "known gap", while the test at HEAD already waited for joined callers (fixed earlier in PR 912); a correction was posted (finding 627266, false self-report). The record of an earlier task of the same run had already noted the fix at HEAD, so the run contradicted its own earlier reading.
- Per the plan's own closing functional-review round, four false self-reports were carried in all: the PR 907 stampede reply, a PR 906 intro line that called an old commit "main HEAD", an outline statement that `BearerScopeValidationBuildStepTest` "passes unedited", and a commit message.

## Why it matters

A wrong "declined" or "known gap" posted to a public PR thread needs a public correction, and a disposition recorded without evidence leaves the review gate reading `handled` as 0.

## Rule

- Before a task posts a disposition for an older PR, it reads the cited file and lines at HEAD and records the commit or line that shows the result.
- A task that disposes of review items on several PRs reads the PR's own thread first for replies already posted, so a finding is not answered twice.
- A claim in a progress record about the state of a test or a build is checked the same way, not carried from an earlier record.

## Context

- Component: the phase-5 task that records review dispositions, and the functional-review's `false_self_report` rule that caught them.
- Source: inbox message plan-12-open-items-sweep-002 of epic api-sheriff-seams, 2026-11-19. The orchestrator re-read the plan's decision log (the carried-advisory entry at 2026-11-19T05:44:00Z names the four false self-reports) and the PR #925 triage comments; the individual findings 880409 and 627266 and the three public corrections were not re-read.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-19-07-001` (created 2026-11-19, status active); removed there once this message is on main.
