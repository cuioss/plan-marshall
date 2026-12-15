envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T12:57:57Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-16-samm-tailoring-concept-005.md` (plan lane `plan-16-samm-tailoring-concept`), filed 2026-12-15T12:17:33Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Suggested component: `plan-marshall:phase-6-finalize` (ci-verify executor, its decision-log write).

## Candidate lesson: `ci_verify` returns `decision_log_error` (no output, exit 0) and the decision-log entry has to be written by hand

**Signal source:** plan-16-samm-tailoring-concept, phase 6-finalize, step `default:ci-verify`, both firings (PR #171 at heads e8a138b and 2439b5b2). Decision-log entries at 10:08:03 and 11:42:18 UTC record the hand-written fallback.
**Suggested component:** `plan-marshall:phase-6-finalize` (ci-verify executor, its decision-log write).

### What happened

Both ci-verify firings evaluated 12 checks green, but the executor's own decision-log write reported `decision_log_error` ("no output, exit_code=0"). The dispatcher then wrote the check population and outcome to the decision log itself ("the executor's own decision-log write reported decision_log_error (no output), so the population is recorded here"). The failure reproduced on both heads, so it is deterministic, not a one-off.

### Suggested rule

The ci-verify executor's decision-log write must either succeed or return a real error. An exit-0 call with no output should not be classified as an error by the executor (or the logging call it makes must produce its TOON). Add a regression test for the exact call ci-verify issues.
