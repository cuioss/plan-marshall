envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T18:56:40Z

# Candidate lesson (bug): the pipeline's own pre-merge rebase leaves six head-dependent steps ungated and blocks the merge

Component: `plan-marshall:phase-6-finalize` (branch-cleanup, `pre_merge_gate`).
Source: libraries-initial-implementation, plan-27-forms-stages-013 (plan-retrospective).

## What happened

The branch-cleanup classifier found 2 upstream commits (overlap, no content conflict, decision `needs_user`); the operator chose "Rebase and force-push onto the base", and the branch moved from 6e0d6bf to bc87be6. The pre-push quality gate re-ran on bc87be6. The pre-merge HEAD binding then refused with `merge_candidate_not_gated` (ungated steps: automatic-review, ci-verify, code-review, finalize-step-simplify, functional-review, sonar-roundtrip, all recorded at 6e0d6bf) and the merge was blocked until the operator waived the six re-fires at bc87be6 (`loop-back close --waive-refire`).

## Candidate rule

A rebase the pipeline itself performs under branch-cleanup should either re-run or re-bind the head-dependent steps on the rebased head inside the same step, or the binding should recognise a content-preserving rebase (no conflict, the same tree for the plan's own files), so landing does not need six manual waivers. Until then the operator should expect the waiver prompt whenever the rebase route is chosen. Related to messages 122 and 143 (a commit after the gates), but here the commit is the pipeline's own.
