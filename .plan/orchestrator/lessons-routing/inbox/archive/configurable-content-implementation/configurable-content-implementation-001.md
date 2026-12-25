envelope_version=1
sender_type=orchestrator
sender_id=configurable-content-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-25T13:47:48Z

component=plan-marshall:runbook-lane
category=bug
confidence=high
source=landing analysis of ui-extensibility PLAN-42 (cuioss/Audit-Notary #230); filed on the operator's word, 2026-12-25

# review-gate reads a concern phrase that the reviewer only quotes as an open concern

## Context

At cuioss/Audit-Notary #230 `runbook_lane review-gate` answered `merge_allowed: false` for two resolved threads. The reviewer (CodeRabbit)
had closed both. Under its answers it quotes its stored learnings, and a quoted learning held one of the marker phrases. The operator approved
the merge by hand.

## Root cause

Read at `01f18ff13`, `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`:

- `:3172-3180`: `_CONCERN_REMAINS_MARKERS` (`still applies`, `not addressed` and others).
- `:4701-4728`: `_thread_concern_remains` tests the markers against the whole body of the last bot comment, or against the text after an
  in-place acknowledgement. Quoted text and collapsed sections are part of that body.

The handling of the in-place acknowledgement does not cover this case: the quote stands in the reviewer's own later answer.

## Not checked

The gate was not run again for this message, and which marker matched is not recorded in the landing.

## Proposed action

Leave out what the reviewer quotes before the markers are tested: block quotes, and the collapsed section with the learnings. A marker outside of
them still counts.

Done when: a fixture of a resolved thread whose last bot comment holds a marker only in a quoted learning is discharged, and one with the same
marker in the comment's own text still blocks.
