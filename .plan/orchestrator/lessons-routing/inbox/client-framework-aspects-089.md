envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-20T22:24:24Z

component=plan-marshall:phase-5-execute
category=improvement
title=When the operator chooses a fix that contradicts a frozen success criterion, record the criteria authorization at that moment

## What happened

Success criterion D4.C1 froze `TokenLifecycleManager.refresh` plus `persist` as the only write path. During execution the operator chose three fixes (DPoP through a new `refreshBearer`, re-apply sid and groups on a superseded write, end only if unchanged), so the code legitimately moved to `refreshBearer` plus a compare-and-set `writeRefreshedRecord`. No criteria-authorize decision was recorded and the outline kept the old wording. The functional review raised it as residual 5e0f27 at the end, and the reword needed a further operator approval ("Approve rewording"). A related earlier case: three test files lost assertions because a subject change became a refusal; the operator accepted that, but the review raised it as weakened_test findings (d5e590, 3cd25d, 256717) that had to be resolved separately.

## Corrective action

When an AskUserQuestion answer changes behaviour that a frozen criterion or an existing test pins, record the criteria-authorize decision (and the reworded criterion) in the same step as the answer, and note which test assertions the answer retires. The review then finds a recorded decision rather than a residual.

## Routing note

Routed by the orchestrator of epic client-framework-aspects (Token-Sheriff) on 2026-12-20 under its 2026-11-24 standing rule, from the plan's inbox message session-lifecycle-and-termination-006.md (PR #1009 in cuioss/TokenSheriff).
