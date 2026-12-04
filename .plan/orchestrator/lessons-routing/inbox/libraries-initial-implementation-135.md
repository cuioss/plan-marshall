envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T16:54:15Z

# Candidate lesson: a rename sweep that proves a success criterion must match every spelling of the term

Component: `plan-marshall:phase-3-outline` (scope criterion validator, Q-Gate).
Source: libraries-initial-implementation, plan-28-identity-seams-005 (Q-Gate finding 4afac2, `scope_criterion_validator` under_coverage, warning, resolved taken_into_account).

## What happened

The closing sweep of deliverable 5 (the OIDC `step-up` vocabulary replaced by `verify-identity`) matched `step-up` and `StepUp` case-insensitively but not the underscore form `STEP_UP` (`STEP_UP_REQUIRED`, `STEP_UP_DETAIL`). That form occurred in eleven files (code, log messages, specification, tests). A leftover identifier or table row would have passed the sweep that success criterion 4 relied on. The alternation was widened to `step.?up` under `--ignore-case`.

## Candidate rule

When a success criterion is proved by a term sweep, write the pattern to cover every spelling the term takes in code and docs: kebab-case, camelCase, PascalCase and UPPER_SNAKE (for example `step.?up` with ignore-case), and check the pattern against a known occurrence of each form before relying on it. The outline validator could flag a sweep pattern containing a hyphen or a camel-case form and no separator-tolerant alternative.
