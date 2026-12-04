envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T18:56:39Z

# Candidate lesson (improvement): a fix-round commit message must claim no more than the diff changes, and the class Javadoc that summarises a behaviour changes with it

Component: `plan-marshall:phase-5-execute` (fix rounds) and the functional-review verifier of `plan-marshall:phase-6-finalize`.
Source: libraries-initial-implementation, plan-27-forms-stages-003 (plan-retrospective).

## What happened

The functional-review verifier declined a full round at 12f9678 because the grading of finding F1 was not supported: the commit message of e5197db claimed only a Javadoc rewrap, and the over-long line the finding named was untouched. The same advisory recurred in four later rounds: commit 840ab92 said "a failed restore is no longer dropped" while the caller still discarded the returned `Restoration`; commit 8453c74 claimed a rewrap while one Javadoc line stayed at 176 columns. Later rounds also flagged class Javadoc (`TransitionStep`, `StageChecks`) that described a rule more narrowly than the code and the specification.

## Candidate rule

Write a fix-round commit message only after re-reading the diff and claim no more than it changes; when a fix leaves a known gap (a returned result nobody consumes), say so in the message. When a behaviour changes, update the class-level Javadoc that summarises it in the same commit.
