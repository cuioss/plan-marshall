envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:45Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-06, plan-marshall plan directory-leftovers), inbox message directory-leftovers-015, created 2026-12-14T12:13:35Z.

# Operator-accepted findings stay blocking, so no full review round can close and each one costs about 0.5M tokens

Source: plan-retrospective of directory-leftovers (status.json phase_steps, decision log, session transcript). Distinct from message 008, which reports the missing `accept-scope` verb; this one reports what the review loop cost because accepted findings never leave the blocking set.

Facts:

- functional-review fired 11 times, code-review 7, finalize-step-simplify 10, pre-push-quality-gate 8. Loop-back budget: functional-review spent 5 with 2 operator grants, code-review spent 4 with 1 grant.
- 6-finalize used 4.93M of 9.49M tokens (52%). Recorded full review rounds cost 0.47M to 0.68M tokens each (decision log record-step lines 19:42, 03:59, 06:44, 07:24, 07:29).
- From the second functional round on, the verifier accepted the grading but answered may_close=false only because of findings the operator had already accepted: 20:59 "may_close=false because of the three operator-accepted findings", 03:59 "6 blocking findings, all changes the operator accepted earlier", 07:28 "7 blocking, all awaiting recorded acceptance".
- The main session told the operator (transcript): "the removed test will block every further full round, so both need your acceptance to close. Each full round costs roughly half a million tokens."
- Both reviews ended by operator override at 4191bb86 (08:36), and the merge went through on re-fire waivers at 4379c583. CodeRabbit then found eight real defects (messages 001 to 006) that none of the internal rounds had flagged.

Defect pattern: an operator acceptance is recorded in the decision log only, not in the review's own state, so every new full round re-grades the same accepted items as blocking. The rounds then spend tokens re-reading all 9 deliverables to reach a verdict that can only be closed by override.

Candidate rule: an operator acceptance of a review finding is recorded on the finding (bound to the head and the finding id) and removes it from the blocking set of later rounds; a round whose only blockers are accepted findings closes. Until that exists, after the first round whose only blockers are accepted items, ask the operator for a narrow round or a close before dispatching another full round.

Component: plan-marshall:phase-6-finalize (functional-review, code-review, review_support), plan-marshall:manage-status (loop-back budget).
