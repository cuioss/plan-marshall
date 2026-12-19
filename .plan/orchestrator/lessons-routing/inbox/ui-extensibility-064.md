envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:22:48Z

component=plan-marshall:platform-runtime
category=bug
confidence=high
source=plan-retrospective of incident-report-content-language

# Align the bash-timeout ceiling with the harness 180s background move

## Context

In plan incident-report-content-language, several dispatched leaves reported that the Claude harness moved a synchronous Bash call to the background after about 180 seconds, although an explicit Bash `timeout` of 240000 ms (and up to 600000 ms for builds) was passed. Affected: `ci pr wait-for-comments --timeout 180` in automatic-review, and three long builds in 5-execute. The leaves recovered through bounded waits (the build server's `wait`), so nothing was lost, but the synchronous-return path the envelope relies on did not hold.

## Root cause

The `harness bash-timeout-ceiling` seam resolves 600000 ms for the Claude target, while this host backgrounds calls well below that. A `--timeout 180` plus a margin still crosses the real limit.

## Proposed action

Measure the effective background threshold per host and resolve it through the seam; derive `wait-for-comments` buffers and build hand-back tiers from the resolved value instead of the nominal 600000 ms, or route long waits to the orchestrator tier.

## Evidence

- aspect: chat_history_analysis - automatic-review leaf: "moved to the background by the host after 180 s, even though I passed --timeout 180 and a Bash timeout of 240000 ms"; 5-execute leaf: "Three long builds were moved to the background by the harness after 180s"
- aspect: log_analysis - 115 of 2345 script calls at or over the 30s ceiling; build-maven max 1510s
