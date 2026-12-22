envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:38Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-007, created 2026-12-14T09:18:28Z.

# Candidate lesson: under-coverage, the same stale wording also sits in a test

- Source: Q-Gate finding 575965, phase 3-outline, severity warning, resolution taken_into_account
- Component: git-forms (deliverable 5)

Deliverable 5 reworded "however each spells the remote" in KindConfiguration.java and design.adoc; the same phrase also
occurs in KindConfigurationTest.java, which no deliverable listed.

Candidate rule: a wording fix searches main sources, tests and documents for the phrase, and lists every hit.

Resolution in run: KindConfigurationTest Javadoc carried into TASK-10. See the related 4-plan finding a4f662: the
outline was not re-declared, so the task targeted an undeclared file.
