envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-22T20:33:59Z
revision=1
amended=2026-12-25T14:36:28Z

# review-gate reads findings under an unknown, uncounted review-body heading as zero and allows the merge

Severity: high (false green on the merge gate)
Bundle: plan-marshall (runbook-lane)

`review-gate` recognises review-body sections from a closed label table with no "Architecture Findings" entry. An unknown `<summary>` title becomes `unclassified` (which blocks) only when it declares a count; without one it is ignored. An unknown bold heading is ignored even with a count. A consumer's CodeRabbit body held an "Architecture Findings" entry and the gate reported 0 body findings and `merge_allowed: true`. An unknown section should be reported as unclassified or unknown, never as zero.

Evidence at 19597266b, `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`: `_heading_section` :3928-3943, `_bold_heading_section` :3946-3967, documented behaviour :4478-4481, label table :3108-3124, verdict :5071-5171.

Not proven: the report does not show the heading's markup, so which branch was hit is inferred. Start by reproducing against that review body. Read, not run.

Source: `libraries-iteration-2-129` item 1 (consumer PR #171, merge 9b319b08).

## Addition, 2026-12-25: the markup, the cause and five more pull requests

The missing markup is now known. CodeRabbit posts a new layout marked `actionable-findings-layout:v1`, and no file in the inventory names that marker.

Occurrences: consumer PRs #202, #207 and #210 were merged with `review_body_findings_total: 0` while their bodies held 12, 7 and 6 body-only findings. On two more pull requests of another consumer the gate answered 0 where the lane counted 3 and 15 by hand.

A group title in that layout (URLs shortened):

```html
<summary>&nbsp;&nbsp;<sub><picture>...<img width="76" height="16" alt="Outside diff" src=".../outside-diff.svg" /></picture></sub> · 1</summary>
```

Three gaps, read at 01f18ff13 in the same file:

1. **Count.** `_declared_count` (:3890-3904) accepts only `(N)` and `: N`. The count after a middle dot is not read, so the title declares none and the `unclassified` fail-safe in `_heading_section` (:3937-3943) does not fire.
2. **Name.** `_normalise_section_title` (:3870) drops the tags, and the group name stands only in the `alt` of the badge image.
3. **Labels.** The table (:3108-3124) has `outside diff range comments`, `outside-diff comments` and `minor comments`. The new names are `Outside diff`, `Minor`, `Major`, `Nitpick` and `Additional comments`; a title must start with a label, so only the last one matches. With the count repaired alone, the others land in `unclassified`: safe, but in the wrong section.

An entry under "Architecture Findings" is a `<summary>` of its own with a severity badge and the claim, and declares no count. This is the case of the original report.

Requested: read the count after the middle dot and the name from `alt`; add the new names; count one finding per "Architecture Findings" entry; leave out entries whose inline threads are counted already. Fail closed: a body that carries `cr-comment:v1:` markers or this layout marker and yields 0 findings although it holds a counted group is undecidable, not `all_handled`.

Read, not run here. One sender applied the two expressions of `_declared_count` to the title above at 1dcacb2b8 and got no count.

Sources of the addition: `ui-extensibility-069`, `ui-improvements-orchestrator-002`.
