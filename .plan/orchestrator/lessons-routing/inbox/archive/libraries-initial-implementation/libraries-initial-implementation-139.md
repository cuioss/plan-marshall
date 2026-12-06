envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T16:54:16Z

# Candidate lesson: a staged spec that lists a module read-only and also requires a repository-wide sweep contradicts itself

Component: `plan-marshall:plan-orchestrator` (decompose and spec review) and `plan-marshall:phase-2-refine`.
Source: libraries-initial-implementation, plan-28-identity-seams-015 (TASK-7, 10:06:37Z).

## What happened

The PLAN-28 spec declared `git-core` read-only and also required an identity-term sweep over every `src/main` tree. The sweep found a Javadoc occurrence in `git-core/.../GitResult.java`, so satisfying one constraint broke the other; TASK-7 made the doc-only edit in `git-core` and the PR body listed it as a deviation. Refine had met a similar conflict (git-timestamp read-only against a test, REFINE:8 at 07:41:59Z) and resolved it with the operator, but the git-core case was not caught at refine or outline.

## Candidate rule

When a spec lists modules as read-only and also requires a sweep, refine (or the epic spec review, `cleanup` step A3) should run the sweep pattern against the read-only modules and either exempt them from the sweep or lift the read-only constraint for doc-only edits, stating which. Reconcile the two constraints before execute, not by the executing task. The check can be mechanical: sweep pattern x read-only module list.
