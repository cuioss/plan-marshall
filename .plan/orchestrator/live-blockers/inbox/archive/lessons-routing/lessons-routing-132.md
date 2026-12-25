envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-25T14:36:37Z

# review-gate reads a concern phrase that the reviewer only quotes as an open concern

Severity: high (operator; the merge gate blocks wrongly)
Bundle: plan-marshall (runbook-lane)

On a consumer pull request `review-gate` answered `merge_allowed: false` for two threads that CodeRabbit had resolved. Below its answers the bot quotes its stored learnings, and a quoted learning held one of the marker phrases. The operator merged by hand.

`_thread_concern_remains` tests the markers against the whole body of the last bot comment, or against the text after an in-place acknowledgement. Block quotes and collapsed sections are part of that text. The acknowledgement handling added for `lessons-routing-123` does not help here: the quote stands in the bot's own later answer.

Evidence at 01f18ff13, `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`: `_CONCERN_REMAINS_MARKERS` :3172-3180, `_thread_concern_remains` :4701-4728, `_acknowledgement_end` :4665-4698.

Not proven: which marker matched is not recorded, and the gate was not re-run. Read, not run.

Requested: leave out block quotes and the collapsed learnings section before the markers are tested. A marker in the comment's own text must still block. `_acknowledgement_end` also scans the text after the acknowledgement for a negation, so a quoted "not" there withdraws a genuine acknowledgement; check that path with the same fixture.

Done when: a resolved thread whose last bot comment holds a marker only in a quoted learning is discharged, and one with the marker in its own text still blocks.

Source: `configurable-content-implementation-001` (consumer PR #230).
