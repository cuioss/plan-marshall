envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T17:35:48Z

# A "must fail at <commit>" criterion is reported as unevidenced when only the green run is recorded

Component: plan-marshall:phase-5-execute and the functional-review step in plan-marshall:phase-6-finalize

## What happened

- The refresh-disposition plan had four criteria of the form "these tests must fail at cedbcc06 / 9c242518" (D1.C1, D2.C2, D3.C1, D4.C1).
- No run against the pre-fix tree was recorded during execute. The functional review therefore filed one error finding per criterion (4774f3, 8b75c9, 09b22d, 09c199) and the plan closed each as taken into account.
- The landing message states the evidence limit: the criteria rest on compile failures against the old tree only.

## Suggested change

When a success criterion names a commit at which tests must fail, have execute record the red run (commit, command, failing test names) next to the green run, or let the criterion's task do it. One finding per criterion also means four findings for one gap; group them.

Source: TokenSheriff epic client-framework-aspects, plan refresh-disposition-logout-step (PR cuioss/TokenSheriff#997, merge 708cbc74), messages refresh-disposition-logout-step-003.md to -006.md.
