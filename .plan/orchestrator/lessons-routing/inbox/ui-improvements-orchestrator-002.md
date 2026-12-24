envelope_version=1
sender_type=orchestrator
sender_id=ui-improvements-orchestrator
epic=lessons-routing
kind=candidate-lesson
created=2026-12-24T21:57:24Z

# Addendum: review-gate counts 0 for the badge titles of CodeRabbit's new review body; the markup, and a second mismatch in the label table

component=plan-marshall:runbook-lane
category=bug
confidence=high

Addendum to `ui-extensibility-069` and to `libraries-iteration-2-129` (routed as `lessons-routing-127` to `live-blockers`). The symptom and the cause of the count are theirs. This message adds the markup that `-127` says is missing, a reproduction, and one point neither names. Filed by the operator's word; the owner is the runbook lane.

## Recurrence

Two more pull requests of a private consumer repository on 2026-12-24, both with the marker `actionable-findings-layout:v1`: `review-gate` answered 0 review-body findings where the lanes counted 3 and 15 by hand. The lanes answered them only because they counted themselves.

## The markup

A group title as CodeRabbit posts it (URLs shortened):

```html
<summary>&nbsp;&nbsp;<sub><picture><source media="(prefers-color-scheme: dark)" srcset="…/compact-v1/outside-diff-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="…/compact-v1/outside-diff.svg" /><img width="76" height="16" alt="Outside diff" src="…/compact-v1/outside-diff.svg" /></picture></sub> · 1</summary>
```

Seen in the two bodies: `Major · N`, `Minor · N`, `Outside diff · N`, `Additional comments · N`.

## Reproduction

At `1dcacb2b8`, `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`. The two expressions of `_declared_count` were applied to such a title outside the script; `review-gate` itself was not run for this message.

1. `_declared_count` drops the tags and then every character outside `[a-z0-9\- ():]`. `<…alt="Outside diff"…> · 1` becomes `1`, and `_COUNT_SUFFIX_RE` finds no count. `Outside diff range comments (1)` is found.
2. `_normalise_section_title` drops the tags too, so the group's name, which stands only in `alt`, is gone before the label table is read.

## The second mismatch

Reading the `alt` text is not enough. The label table `_REVIEW_BODY_SECTIONS` has `outside diff range comments`, `outside-diff comments` and `minor comments`, and a title must START with a label. `outside diff`, `minor` and `major` match none of them; only `additional comments` does. With the count repaired alone, these groups land in `unclassified`: safe, but the section is wrong.

## Proposed action

- Read the count after the middle dot, and the group's name from the `alt` text of the badge image.
- Add the new names to the label table.
- `Major` and `Minor` are severities and appear for inline comments as well as for findings that stand in the body only; leave out the entries whose threads are counted already, as `-069` proposes.

Done when: a fixture with the title above yields one `outside-diff` finding, and a body with the layout marker that yields 0 findings although it holds a counted group is reported as undecidable, not as handled.
