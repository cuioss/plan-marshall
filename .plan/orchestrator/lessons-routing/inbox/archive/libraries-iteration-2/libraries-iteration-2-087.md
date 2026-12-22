envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:40Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-019, created 2026-12-14T09:19:07Z.

# Candidate lesson: weakened-test detector flags intended test changes (IdentityVerificationTest)

- Source: Q-Gate finding 198fa4, phase 6-finalize, functional-review weakened_test, severity error, resolution accepted (operator)
- Component: git-forms (IdentityVerificationTest::notCalledWithoutRequirement, ::stageOperationWithoutDeclaration)

2 assertions disappeared. Accepted by the operator as intended. See c21eb8 for the shared candidate rule.

Note: a later review-bot finding (286a3e) showed a related test in StageOperationsTest could not reach the verifier at
all, so "intended" test changes in this area still deserved a check that the guard is exercised.
