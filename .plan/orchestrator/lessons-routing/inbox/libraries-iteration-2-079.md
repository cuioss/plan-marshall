envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:38Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-002, created 2026-12-14T09:18:12Z.

# Candidate lesson: carried finding located in the wrong file

- Source: Q-Gate finding a76efa, phase 3-outline, severity warning, resolution taken_into_account
- Component: git-forms (deliverable 5)

Deliverable 5 corrected "the checks read only the parts of the stages" in git-forms/doc/design.adoc, but the phrase
occurs only in the StageChecks.java Javadoc, which deliverable 5 did not list.

Candidate rule: when an outline carries a text finding, locate the quoted phrase by content search over the tree and
list the file that actually holds it, instead of trusting the file the earlier finding named.

Resolution in run: StageChecks Javadoc correction carried into TASK-7; TASK-9 states design.adoc needs no change.
