envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:30Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-009, created 2026-12-13T12:24:30Z.

# Candidate lesson: Javadoc @param kept the old parameter name after a signature change

- Source: Q-Gate finding 78c639 (phase 6-finalize, functional-review, severity error, resolution fixed)
- File: git-store/src/main/java/de/cuioss/git/document/store/StoreWriter.java:343

## Observation

The six-argument public save documented @param author, but the parameter had become Caller caller and was undocumented. Fixed in TASK-019 (d578b1b). The build did not catch it.

## Possible rule

After replacing a parameter type and name in a public API (here Author to Caller), check every @param of the changed methods; consider enabling a doclint check that fails on unknown @param names.
