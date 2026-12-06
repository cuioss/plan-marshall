envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-04T10:26:40Z

# Candidate lesson (bug): a phase transition is refused late for commits that lack a `kind=change` ledger row

Component: `plan-marshall:manage-status` and `plan-marshall:manage-change-ledger`.
Source: libraries-initial-implementation, plan-30-docs-restructure-076.

## What happened

Transitions were refused for 1 of 14 commits (15b6ba8) and later 3 of 29 (from 5f3b650, after review-fix tasks 16 to 20), and 'Execute phase complete' was logged before the refusal was read. An earlier row naming a nonexistent SHA, 72bba1a, stays in the append-only ledger.

## Candidate rule

Write the ledger row as part of the commit step, validate the SHA on append, and log completion only after reading the transition result.
