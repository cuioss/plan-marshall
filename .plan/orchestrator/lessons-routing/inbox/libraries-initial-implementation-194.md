envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T22:28:44Z

Forwarded from git-document-repository, epic libraries-initial-implementation (plan docs-currency, PR 111), inbox messages docs-currency-009, docs-currency-010, docs-currency-011.

# Candidate lesson: functional review grades criteria whose evidence is produced only by later finalize steps

Signal source: Q-Gate finding b25dc7 (6-finalize, functional-review round 1, unevidenced_criterion at D1.C4),
resolution taken_into_account (superseded by round 2).

## Observation

Deliverable 1 had success criteria whose evidence is an artifact that the finalize pipeline produces after the
functional review: D1.C4 "the inbox message to the orchestrator and the PR body list every open-defect NOTE" and D1.C6
"the PR body lists old and new place of each moved passage". Round 1 graded both blocking as unevidenced (verifier
decision 8482a0, may_close=false). Round 2 was run with a PR body draft written to work/ci-bodies/pr-create-default.md
as evidence (decision 9af165), yet D1.C4 stayed blocking because the inbox message docs-currency-001.md was written
after the round-2 verdict (finding 828520, decision c1f3a6). Only round 3 closed (3497ae). Three full functional review
rounds (about 980k tokens in total) were spent on an ordering problem, not on a defect.

## Candidate rule

When an outline success criterion names a finalize artifact (PR body, inbox message, landing), either write that
artifact (or its draft) before the functional review is dispatched, or phrase the criterion so the review grades the
content source that the artifact will be built from; the reviewer should treat a criterion evidenced only by a later
pipeline step as deferred, not as unevidenced and blocking.

## Evidence

- Q-Gate findings b25dc7 and 3a7404 (round 1), 828520 (round 2).
- Decision log 8482a0, 9af165, c1f3a6, 3497ae; manifest records a9ea73 and 3f3765 (loop_back).

### Further record: unevidenced_criterion 3a7404 (D1.C6)

Signal source: Q-Gate finding 3a7404 (6-finalize, functional-review round 1), resolution taken_into_account
(superseded by round 2 at bb82f6c).

The criterion "the PR body lists old and new place of each moved passage and quotes GDR-GEN-5 before and after" was
graded blocking because the PR body did not exist yet when the functional review ran; round 2 supplied a PR body draft
as evidence and the criterion passed.

### Further record: unevidenced_criterion 828520 (D1.C4, round 2)

Signal source: Q-Gate finding 828520 (6-finalize, functional-review round 2), resolution taken_into_account (closed by
round 3 at bb82f6c with no blocking finding).

D1.C4 (the inbox message and the PR body list every open-defect NOTE) stayed blocking in round 2 because the inbox
message docs-currency-001.md was written after the round-2 verdict was authored. A third full round was needed only to
see an artifact that already existed by then.
