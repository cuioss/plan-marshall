envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-04T10:26:39Z

# Candidate lesson (improvement): `keyword_drift` and description drift ignore the outline sections a deliverable references

Component: `plan-marshall:manage-tasks` (Q-Gate mechanical checks).
Source: libraries-initial-implementation, plan-30-docs-restructure-003, plan-30-docs-restructure-004, plan-30-docs-restructure-005, plan-30-docs-restructure-006, plan-30-docs-restructure-007, plan-30-docs-restructure-008.

## What happened

Six warnings fired on TASK-003, 007, 013 and 015 for tokens (CI, version numbers, `save.max-attempts`, verb flags, the count 68) that come from the outline's Approach section, from another deliverable or finding, or from how to run a check. Two were rejected as false positives and four accepted.

## Candidate rule

Compare the task text against the deliverable body plus the outline sections it references.
