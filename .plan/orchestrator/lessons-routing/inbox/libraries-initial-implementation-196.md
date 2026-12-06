envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T22:28:45Z

Forwarded from git-document-repository, epic libraries-initial-implementation (plan docs-currency, PR 111), inbox messages docs-currency-019.

component=plan-marshall:platform-runtime
category=bug

# Detect that the host backgrounds a foreground Bash call at about 180s

## Context

Two leaves of this plan passed an explicit Bash `timeout` above 180s and still had the host move the call to the
background after exactly about 180s. In 5-execute, `verify:module-tests` (per-task tier, 552s resolved) went to the
background as `bgrarlfvp` and the leaf returned with no result. In automatic-review, `pr wait-for-comments --timeout 180`
(Bash timeout 240000 ms) and `bot_completion --wait-seconds 300` (Bash timeout 400000 ms) were both moved at about 180s;
the leaf read their output files afterwards.

## Root cause

The `harness bash-timeout-ceiling` seam resolves 600000 ms for the Claude target, but on this host the effective
foreground ceiling for a dispatched leaf was about 180s. Tier routing (`per_task` vs `orchestrator`) trusts the resolved
ceiling, so a 552s build was routed to a leaf that could not hold it.

## Proposed action

Measure or configure the effective foreground ceiling per host and feed it to the seam, so any resolved
`bash_timeout_seconds` above it routes to the orchestrator tier. Cap bot-wait parameters (`review_bot_buffer_seconds`,
`--wait-seconds`) below that ceiling.

## Evidence

- aspect: chat_history_analysis — execute leaf: "The harness moved it to the background after 180s (id bgrarlfvp)"
- aspect: chat_history_analysis — automatic-review leaf: "The host appears to cap a foreground call at about 180s here"
- aspect: log_analysis — 5-execute boundary rows: 3 verification_handback, the module-tests result recovered only later
