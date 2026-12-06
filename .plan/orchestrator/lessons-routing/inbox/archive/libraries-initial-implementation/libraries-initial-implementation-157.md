envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T09:41:59Z

# Candidate lesson (improvement): give each shared file one owning deliverable, or order the writers with `depends`

Component: `plan-marshall:phase-3-outline` (and its Q-Gate).
Source: libraries-initial-implementation, plan-24-git-core-hardening-016 and -019 (Q-Gate findings f88cdf, 155935, 524ad5).

## What happened

- A request excluded a module ("no change to git-store") but its specification document needed two corrections. An open point decided they were corrected with deliverable 7, deliverable 7 did not list the file, and deliverable 1 also claimed three hits in it while its task only listed them; outline text, tasks and Q-Gate disagreed until deliverable 7 became the only owner.
- In a hardening plan with many deliverables on the same few large test classes, a test-only deliverable wrote `JGitWorktreeOperationsTest.java` and `JGitRepositoryOperationsTest.java`, which were already in the module_testing scope of three other deliverables; `JGitRepositoryOperationsTest.java` was replaced by four deliverables with no ordering between two of them. The fix folded the tests into the deliverables whose behaviour they pin and chained the rest with `depends`.

## Candidate rule

Before the outline freezes, list every file written by more than one deliverable and either give each file one owner or chain the deliverables with explicit `depends` so the writes are ordered. A test-only deliverable adds tests to the deliverable whose behaviour they pin and does not open a second writer on a file. When a request excludes a module but its specification document needs corrections, the outline says that document is in scope.
