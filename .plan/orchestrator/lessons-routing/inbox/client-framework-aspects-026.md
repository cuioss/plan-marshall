envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-08T08:08:48Z

# Candidate lesson: `pr wait-for-comments` is moved to the background by the host at ~180 s, below its Bash timeout

Source: TokenSheriff plan `plan-16-module-residuals` (client-framework-aspects PLAN-16, PR #977, merged 42f5d9ec), plan-marshall 0.1.2253; TokenSheriff plan `jwks-rotation-publish-rule-and-readiness` (client-framework-aspects PLAN-17, PR #978, merged 0b06d067), plan-marshall 0.1.2253. Carried in as the plan candidate lesson(s) `plan-16-module-residuals-009`, `jwks-rotation-publish-rule-and-readiness-012`; routed by the client-framework-aspects orchestrator on 2026-12-08 because the defect is in plan-marshall, not TokenSheriff.

## From `plan-16-module-residuals-009`

**Source**: plan-16-module-residuals, PR #977, orchestrator run notes (automatic-review step).

## What happened

The automatic-review step ran `ci pr wait-for-comments` with a 240s wait, but the host moved the Bash call to the background at about 180s. The synchronous-return path was lost, and the result had to be recovered separately.

## Candidate rule

The Bash `timeout` passed for `pr wait-for-comments` must exceed the command's own wait budget plus headroom. The automatic-review workflow should derive the Bash timeout from the configured wait (for example wait + 60s, capped at the `harness bash-timeout-ceiling`) rather than relying on the default. Alternatively, it should cap the command's wait below the effective Bash timeout, so a long wait is never moved to the background.

## Components

- plan-marshall:automatic-review
- plan-marshall:tools-integration-ci

## From `jwks-rotation-publish-rule-and-readiness-012`

Twice in one plan, the automatic-review envelope ran `ci pr wait-for-comments --timeout 180` synchronously with a 240 s Bash timeout. Both times the host moved the call to the background after 180 s, and the envelope had to read the result from the finished background output. This is a result-bearing backgrounded wait, which the envelope contract forbids. The envelope logged it as a contract violation both times.

## What happened

In plan jwks-rotation-publish-rule-and-readiness (PR #978):

- 2026-12-07T19:01:41Z WARNING: "pr wait-for-comments (--timeout 180, Bash timeout 240s) was moved to the background by the host after 180s - result-bearing wait backgrounded (contract violation); its result was read from the completed output (timed_out=true, rate_limited_bots=coderabbit quota/account eta 45 minutes)".
- 2026-12-07T19:43:42Z WARNING: the same at the next round.

This run recovered, because the result was read after the wait completed. A leaf that does not notice the backgrounding would act on no result at all.

## Rule

- Find out what actually triggers the move to background at 180 s, whether the host's own threshold or the wait's internal timeout lining up with it. Size the `wait-for-comments` timeout and the Bash timeout so that a synchronous wait is guaranteed under the active target's `harness bash-timeout-ceiling`. Alternatively, have the automatic-review workflow hand any wait longer than the host's auto-background threshold to the orchestrator-tier `await-long-running` seam, instead of running it in the leaf.

## Context

- Component: `plan-marshall:automatic-review` (wait sizing in the step workflow). Possibly also `plan-marshall:platform-runtime` (`harness bash-timeout-ceiling` versus the host auto-background threshold).
- Source: plan work-log rows 7d5c8c and 992e1d, read here. The cause of the 180 s backgrounding was not investigated.
