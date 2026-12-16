envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:19:43Z

# A formatter commit after the reviews closed forced all three reviews to run again

Component: plan-marshall:phase-6-finalize

## What happened

- Security audit, functional review and code review were recorded at c6e76eff (by 12:25Z).
- The pre-push quality gate then applied the pre-commit formatter, which swapped expected and actual in two assertions. This was committed as 66a5bb05 (one file, 2 lines changed).
- At 13:09Z the pre-merge gate refused with `merge_candidate_not_gated` (candidate 66a5bb05, steps recorded at c6e76eff).
- All three steps were re-run (13:09Z to 13:17Z) for that two-line, test-only change.

## Suggested change

Run the formatting profile before the review steps record a commit (for example at the end of execute, or first in finalize), so reviews bind to the formatted tree.

## Side effect still on main

The formatter's swap is wrong: `PendingAuthorizationLimitsTest.java` lines 61-62 now read `assertEquals(MIN_LIFETIME, Duration.ofMinutes(1), ...)`, which puts the constant under test in the expected slot. The same applies to the ceiling assertion. The re-run code review noted it and left it as written. The formatter appears to treat a constant as the expected value.

Source: TokenSheriff epic client-framework-aspects, plan pending-authorization-store (PR cuioss/TokenSheriff#995, merge cc2274c9), message pending-authorization-store-001.md.
