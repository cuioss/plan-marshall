envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:37Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-001, created 2026-12-14T09:18:08Z.

# Candidate lesson: outline premise already fixed at base (stale version comment)

- Source: Q-Gate finding a260e6, phase 3-outline, severity warning, resolution taken_into_account
- Component: git-forms (deliverable 5)

Deliverable 5 asked to replace "JGit 7.8.0" comments in KindConfiguration, CloneReader and OutputCheck. At base all four
already read 7.8.1, and the one 7.8.0 mention left in git-forms/doc/design.adoc is a correct provenance note. Two files
were false-positive affected files.

Candidate rule: verify every carried finding's premise against the base commit before it becomes a deliverable change;
report a premise already fixed as "already fixed", and do not delete a true provenance statement.

Resolution in run: CloneReader/OutputCheck read-only in TASK-9, L3-8 reported as already fixed.
