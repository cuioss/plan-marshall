envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:23Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-22, plan-marshall plan plan-22-domain-terms), inbox message plan-22-domain-terms-001, created 2026-12-11T08:26:25Z.

## A rename too large for the review bot had no finalize path

PR #143 (the whole PLAN-22 change) was refused by CodeRabbit as structurally too large
(halt reason `refusal_structural`, required bot). The operator chose to split it. The split
landed as #144 (032102b8), #145 (29a59d46) and #146 (f1f090e7), and #143 was closed.

Finalize assumes one plan, one branch, one PR. The three parts were therefore built, reviewed
and merged by hand, and `ci-verify`, `automatic-review`, `sonar-roundtrip` and `branch-cleanup`
were recorded afterwards. Candidates:

- Estimate the diff size at outline time and cut a rename of this breadth into several PRs.
- Give finalize a supported "split the PR" disposition.

The last commit of #146 (c91dee84, documents only) was merged without a CodeRabbit review:
the free review limit was reached. CI and Sonar were green at that head.
