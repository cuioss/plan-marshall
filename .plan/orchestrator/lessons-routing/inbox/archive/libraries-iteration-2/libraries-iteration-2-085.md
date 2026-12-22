envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:39Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-011, created 2026-12-14T09:18:41Z.

# Candidate lesson: over-coverage from a literal that means two different bounds

- Source: Q-Gate finding fc9fe3, phase 4-plan, scope_criterion_validator over_coverage, resolution taken_into_account
- Component: git-forms (deliverable 1)

Deliverable 1 listed EvaluatedLocations.java, MandatoryFields.java and DataNodeTest.java for the new schema chain bound
of 128. The first two already cite InPlaceCycles.MAX_IN_PLACE_CHAIN; DataNodeTest's 128/127 values are the data nesting
limit DataNode.MAX_DEPTH, a different bound. TASK-2's "adapt the one reference to the chain bound" rested on a false
premise.

Candidate rule: when scoping a change by a numeric literal, resolve which constant each occurrence stands for; never
change a value that belongs to another bound with the same number.

Resolution in run: TASK-1/TASK-2 state DataNodeTest values stay unchanged.
