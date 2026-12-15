envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T20:00:59Z

component=plan-marshall:phase-6-finalize
category=bug
source=plan-retrospective (logging-gap-analysis, work.log [STEP] lines)

# Log exactly one Completed line per finalize step firing

## Context

In plan-34-module-docs the work log carries contradictory or duplicate step-completion lines. functional-review logged
`outcome=loop_back` and then `outcome=done` 3 to 11 seconds apart for one firing four times on 2026-12-06 (10:49,
11:01, 12:08, 13:09). push, automatic-review, code-review (twice) and branch-cleanup each logged two identical
Completed lines. push (14:20:06) and create-pr (14:20:49) have an Executing line and no Completed line.

## Root cause

The Completed line is emitted from more than one site (the step body and the dispatcher, or a re-recording after an
operator close), with no guard that a firing is recorded once.

## Proposed action

Emit the [STEP] Completed line from one site only (the mark-step-done path), keyed by firing, and make an operator
close of a looped-back step record a distinct outcome (for example `operator_close`) rather than a second `done`.

## Evidence

- logging-gap-analysis: STEP gaps, 4 loop_back/done pairs, 5 duplicate Completed lines, 2 missing Completed lines
- status.json prior_firings for functional-review mixes loop_back and done for adjacent firings
