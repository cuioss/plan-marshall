envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:55Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-07 (plan tags-on-persons), candidate message 001.

Addendum: Reported by PLAN-06 too.

## Candidate lesson: build-npm has no `resolve-test-scope` verb, so the breakable-test gate always fails for npm modules

Source signal: script failure cluster `plan-marshall:build-npm:npm` (plan tags-on-persons).

Records:
- 6 x `[ERROR] script_failure notation=plan-marshall:build-npm:npm exit_code=2 failure_kind=argparse_rejection`: `resolve-test-scope` is not a registered verb for `plan-marshall:build-npm:npm` (registered: check-warnings, coverage-report, discover, parse, run, run-config-key). Timestamps 14:38, 15:27, 15:38, 16:02, 16:09, 19:38 (2026-12-21).
- Two phase-level follow-ups: "breakable-test gate falls back to the orchestrator-tier module-tests hand-back" (15:27:54) and "npm build skill has no resolve-test-scope verb; breakable-test slice handed back as module-tests" (16:09:13).

What happened: the phase-5-execute breakable-test step calls `resolve-test-scope` on the module's build skill. build-maven (or another skill) implements it; build-npm does not. Every web-app task paid one rejected call and then fell back to a whole-module hand-back.

Possible corrective directions (for the orchestrator to judge): implement `resolve-test-scope` in build-npm, or have the caller probe the verb set or the build system before calling, so the fallback is a decision and not a failure.
