envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:39Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-018, created 2026-12-14T09:19:04Z.

# Candidate lesson: weakened-test detector flags intended test changes (DeadlinesTest)

- Source: Q-Gate finding c21eb8, phase 6-finalize, functional-review weakened_test, severity error, resolution accepted (operator)
- Component: git-forms (DeadlinesTest.ClockSkew::historyWalkCost, ::pagedReads)

4 assertions disappeared from DeadlinesTest. The operator accepted the change as intended (the plan removed measuring
prints and reworked these tests).

Candidate rule (for the orchestrator to judge): when a deliverable deliberately rewrites or removes assertions, record
the intent in the task so the weakened-test check can be answered without an operator prompt.

Resolution in run: operator accepted all four weakened_test findings (c21eb8, 198fa4, 23021b, 5b2bc4).
