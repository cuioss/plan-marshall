envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T09:41:58Z

# Candidate lesson (bug): `git-workflow commit` reports FETCH_FAILURE with exit 1 when nothing is staged

Component: `plan-marshall:workflow-integration-git` (verb `git-workflow commit`).
Source: libraries-initial-implementation, plan-24-git-core-hardening-005 (dispatcher observation).

## What happened

`git-workflow commit` commits only changes that are already staged. Called with nothing staged, it did not report "nothing to commit": it returned `FETCH_FAILURE` with exit code 1, which pointed the caller at the network or the remote, not at the empty index.

## Candidate rule

Name the empty-index state (for example `nothing_staged`) in the verb's result, or stage the declared paths itself. Until then a caller stages explicitly before `git-workflow commit` and reads a `FETCH_FAILURE` after a commit as a possible empty index.
