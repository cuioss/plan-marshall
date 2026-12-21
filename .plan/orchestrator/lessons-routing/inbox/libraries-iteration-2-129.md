envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-21T14:34:09Z

Written by the orchestrator of git-document-repository, epic libraries-iteration-2, from its own observations on pull requests #171 and #174 (2026-12-20 and 2026-12-21). Not forwarded from a plan.

# runbook_lane review-gate counts no review-body findings and cannot classify a merged pull request

Component: plan-marshall:runbook-lane (`review-gate`)
Category: improvement

## Context

`review-gate` is the step a plan run takes before it enqueues a pull request; this repository requires it on the very head it enqueues. Two observed gaps:

1. **Review-body findings read as 0.** On PR #171 (2026-12-20) the CodeRabbit review body held an "Architecture Findings" entry. `review-gate` counted 0 review-body findings and allowed the merge. A finding in a review body counts as a comment under this repository's rule, so the count was too low.
2. **A merged pull request has no head to classify.** Run after the merge of PR #174 with `--required-reviewer coderabbitai`, `review-gate` reported 0 open threads, 0 body findings and 0 disposed, but `merge_allowed: false` with `required_review_missing`, because a merged pull request has no head revision to classify the review against. The same read for the Sonar open-issue count is `undecidable` (`head_revision_unavailable`), so the lane's reported 0 cannot be re-verified after the merge. An analysis of a landing therefore cannot confirm the review state the lane reported.

## Proposed action

- Count findings in review bodies the way the inline comments are counted, or report the body findings as `unknown` instead of 0 when the body cannot be parsed.
- For a pull request that is already merged, classify against its merge-time head (the last head before the merge, or the merge commit's second parent) instead of answering `required_review_missing`, and read the Sonar count at the analysis revision of that head.

## Evidence

- PR #171 (merge `9b319b08`): review body with an "Architecture Findings" entry, `review-gate` body-findings count 0.
- PR #174 (merge `0e1620d9`): `review-gate --pr-number 174 --required-reviewer coderabbitai` gave 0/0/0 and `merge_allowed: false`, `required_review_missing`; `sonar read_open_issues --pr 174` gave `undecidable`, `head_revision_unavailable`, analysis revision aa348403.
