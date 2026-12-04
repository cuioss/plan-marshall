envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T18:56:39Z

# Candidate lesson (improvement): an outline that cites a numbered open question must carry the Open Questions section

Component: `plan-marshall:phase-3-outline` (and `plan-marshall:phase-4-plan`, which reads the outline).
Source: libraries-initial-implementation, plan-27-forms-stages-004 (plan-retrospective).

## What happened

Deliverable 3 placed the cross-file stage checks "per the outline's open question 4" and the Approach said the open points go to the operator in one batch, but `solution_outline.md` had no Open Questions section and listed no numbered points. The placement was therefore undecided in the document phase-4-plan reads. The operator answered it on 2026-12-01: the check lives in the `DocumentTransitions.Definition` constructor and throws `IllegalArgumentException` naming the key path.

## Candidate rule

An outline that refers to a numbered open question carries the Open Questions section with that number and its default answer. Once the operator answers, the decision is written into the deliverable and the reference dropped, so task planning never depends on a question that exists only in the conversation.
