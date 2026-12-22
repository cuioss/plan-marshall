envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:24Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-22, plan-marshall plan plan-22-domain-terms), inbox message plan-22-domain-terms-007, created 2026-12-11T08:29:50Z.

## A hand-split landing leaves the plan footprint unresolvable for the retrospective

Adds to -001 (split PR with no finalize path): the evidence side.

After #143 was closed and the change landed as #144, #145 and #146, no tier of the shared
footprint resolver found the plan's changed files. The `pr_landing` tier resolved against #143,
which was closed unmerged, and returned 0 files; the worktree was already removed, there was no
realized-footprint capture and no merge commit of the plan branch.

Every footprint-fed retrospective check came back `inconclusive`: artifact-consistency recall and
exact match, manifest rule M4, outline-vs-shipped, routing mis-prune footprint and the
per-plan ARTIFACT coverage floor. 189 declared files went unmeasured.

Candidates:

- Capture the realized footprint (`work/footprint.txt`) before the worktree is removed, whatever
  the landing path.
- When a PR is split, record the landing PR numbers in status metadata so `pr_landing` can union them.
