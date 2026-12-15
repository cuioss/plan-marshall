envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:25Z

component=plan-marshall:phase-6-finalize
category=improvement

# A review-bot fix that contradicts a frozen deliverable criterion is only caught at the next functional-review round

When review triage accepts a bot finding whose fix changes behaviour that a frozen deliverable criterion describes, check the criterion at triage time and ask in the same operator question whether to authorize the criterion change, instead of meeting the conflict at the next functional-review round.

## What happened

This happened twice in plan plan-10-client-and-cache-residuals (PR #920), by the lane's account (its decision log `2026-11-18T06:25:58Z` and `12:24:40Z`, not re-read):

- D7: a CodeRabbit finding that `getDeclaredFields()` guarantees no order led to sorting `DPOP_SUB_PROPERTIES`, which contradicted the frozen wording "same four keys in the same order"; the change needed explicit operator authorization at functional review.
- D6: a CodeRabbit finding led to an operator-decided fix (commit 303ed9ae) that makes the initial-load retry check its eligibility and claim `fetchInFlight` in one `lifecycleLock` critical section, which contradicts the frozen criterion "claims fetchInFlight before it re-checks eligibility". The delta functional-review round flagged it, a second operator question ("Authorize the criterion change") was needed, and the deliverable title and the PR body were rewritten.

## Why it matters

- The operator has already decided the fix; the conflict with the frozen wording costs an extra loop-back and a second question for the same decision.
- A deliverable's frozen criteria are what the functional review grades against, so a fix that contradicts them is graded as a defect until someone authorizes the wording.

## Rule

- At triage, each accepted fix is checked against the frozen criteria of the deliverable it touches; when it contradicts one, the operator question that decides the fix also asks whether to authorize the criterion change, and the approved wording travels with the fix task.

## Recurrence

- Plan plan-15-final-fix-sweep (PR #940): the criterion change came from the operator's answer at a merge-queue ejection ("Fix the probe first", decision-log `e0a7fb`, 2026-11-21T10:07:01Z, read), not from a review bot. The decision knowingly changed the spec's constraint that the probe is left as it is, and it took a separate criteria-integrity authorization of the frozen D2 criterion ("... `BackChannelHttpBodyPhaseTest` and `BackChannelClientExchangeFailureTest` pass unchanged", decision-log `10d919`, 2026-11-21T10:19:39Z, read, twelve minutes later) before the functional review stopped grading "passes unchanged" literally. The authorization names the one edit; the later fixture-hold edit (`be9a2550`, from a CodeRabbit comment on the same probe) is still flagged by the review as "not literally named" (residual D2.R3, the lane's account, not re-read). The refinement: record `criteria-authorize` in the same step as the operator's answer, and word it for the whole change the decision licenses ("the probe may be edited to accept ..., and its server changed so that ..."), because every follow-up edit the decision leads to reopens a narrowly worded one. Source: inbox message plan-15-final-fix-sweep-018 of epic api-sheriff-seams, 2026-11-21.

## Context

- Component: `plan-marshall:phase-6-finalize` (automatic-review triage, functional-review criteria integrity).
- Source: inbox message plan-10-client-and-cache-residuals-003 of epic api-sheriff-seams, 2026-11-18. The two decisions are the lane's account and were not re-read.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-18-13-003` (created 2026-11-18, status active); removed there once this message is on main.
