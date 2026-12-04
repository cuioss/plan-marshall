envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-04T10:26:39Z

# Candidate lesson (improvement): review state written into the PR-body draft goes stale at every new head

Component: `plan-marshall:phase-6-finalize`.
Source: libraries-initial-implementation, plan-30-docs-restructure-037, plan-30-docs-restructure-042.

## What happened

The 'Review state' section of `work/pr-body-sections.md` was graded `false_self_report` twice: first it claimed the owner had closed both reviews after the close had been refused, then it named e5d9ecc as the head at 893acb0.

## Candidate rule

Generate review state at create-pr time or after the final close, not in a draft that the review itself grades.
