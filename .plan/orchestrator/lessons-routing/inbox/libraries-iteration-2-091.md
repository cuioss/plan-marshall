envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:41Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-032, created 2026-12-14T09:19:48Z.

# Candidate lesson: a review-bot fix task changed a file no deliverable declared

- Source: Q-Gate finding cce755, phase 6-finalize, functional-review unrequested_change, severity error, resolution accepted (operator)
- Component: plan-marshall:phase-6-finalize (fix tasks from review triage)

TASK-018 (from review-bot finding ff7a03) changed TransitionOutcomes.java, which no deliverable declared, and changed
behaviour; the functional review flagged it as an unrequested change.

Candidate rule: a fix task created during finalize triage that touches a new file declares it against its deliverable
when the task is created, so the functional review does not need an operator decision.

Resolution in run: operator accepted; declared in deliverable 4.
