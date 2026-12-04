envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T09:42:00Z

# Candidate lesson (bug): the architecture-refresh step commits descriptors of untouched modules and conflicts with a sibling plan

Component: `plan-marshall:phase-6-finalize` (architecture-refresh step).
Source: libraries-initial-implementation, plan-24-git-core-hardening-022 (plan retrospective; the same files appeared unexplained in the landing of plan-25-git-store-pinned-release).

## What happened

The plan changed only `git-core`, `git-testing` and documents, yet its `architecture-refresh` step committed regenerated descriptors (`_project.json` and the `enriched.json` of `git-forms`, `git-store` and `git-timestamp`), with the record "tier 1 skipped: no affected modules". Plan 25 merged changes to the same descriptors while this plan was in finalize, so the pull request conflicted with `main` on all four files; the operator had to choose "Drop my refresh commit" and the head moved once more. The landing of plan 25 itself carried five `.plan/project-architecture` files that no deliverable explained.

## Root cause

The refresh regenerates and commits project-wide descriptors against the plan's base, not against current `main`; in an epic where sibling plans land in parallel those files are a shared hotspot every plan rewrites.

## Candidate rule

Limit the refresh commit to the descriptors of the modules in the plan's footprint, or skip the commit when no affected module changed. If project-wide files must change, refresh them against current `origin/main` right before push, not against the plan's base. In an epic, leave the regeneration of untouched modules to the orchestrator's landing.
