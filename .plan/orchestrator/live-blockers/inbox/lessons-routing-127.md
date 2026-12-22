envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-22T20:33:59Z

# review-gate reads findings under an unknown, uncounted review-body heading as zero and allows the merge

Severity: high (false green on the merge gate)
Bundle: plan-marshall (runbook-lane)

`review-gate` recognises review-body sections from a closed label table with no "Architecture Findings" entry. An unknown `<summary>` title becomes `unclassified` (which blocks) only when it declares a count; without one it is ignored. An unknown bold heading is ignored even with a count. A consumer's CodeRabbit body held an "Architecture Findings" entry and the gate reported 0 body findings and `merge_allowed: true`. An unknown section should be reported as unclassified or unknown, never as zero.

Evidence at 19597266b, `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`: `_heading_section` :3928-3943, `_bold_heading_section` :3946-3967, documented behaviour :4478-4481, label table :3108-3124, verdict :5071-5171.

Not proven: the report does not show the heading's markup, so which branch was hit is inferred. Start by reproducing against that review body. Read, not run.

Source: `libraries-iteration-2-129` item 1 (consumer PR #171, merge 9b319b08).
