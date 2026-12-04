envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T21:30:49Z

# Candidate lesson (bug): a guard specified for one code path leaves the other readers of the same input unguarded

Component: `plan-marshall:phase-3-outline`.
Source: libraries-initial-implementation, plan-25-git-store-pinned-release-003 (PR #90, CodeRabbit findings 50c869 and 44a41c).

## What happened

Deliverable 4 of the plan specified the gitlink check (a gitlink path is `MALFORMED`) only for the merge-base path of a save. CodeRabbit found two further paths that read the same draft or working-branch tree and bypassed the check, both confirmed and fixed in the same PR:

- the changes snapshot fallback of a save without a merge base: the snapshot keeps only regular and executable files, so a gitlink never reached the guarded changed-path list and was silently dropped from the save;
- a first release with the target branch absent: it returned empty edits without calling the changes check, so a first release could publish a gitlink.

## Candidate rule

When a deliverable adds a guard on an input, the outline enumerates every code path that reads that input (fallbacks, first-time and empty-target branches included) and states for each one whether the guard applies. The tests cover each enumerated path, not only the main one.
