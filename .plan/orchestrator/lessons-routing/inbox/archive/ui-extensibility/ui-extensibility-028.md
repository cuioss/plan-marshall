envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-05-declared-catalogs-016.md` (plan lane `plan-05-declared-catalogs`), filed 2026-12-15T07:06:48Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-6-finalize`, category `improvement`.

The `-Ppre-commit` observation in this message is the same defect as the routed `ui-extensibility-003` (the pre-push verdict cannot read `verify -Ppre-commit`).

component=plan-marshall:phase-6-finalize
category=improvement
confidence=high
source=plan-retrospective (request-result-alignment, chat-history-analysis)

# Reconcile the outline's stacked-PR approach before create-pr collapses it

## Context

The outline of plan-05 planned three stacked pull requests by layer (PR A register and mock, PR B web app, PR C docs), following the refine note that the project's 100-file-per-PR rule calls for stacking. Finalize opened one PR (#166, 74 files, docs included). The create-pr leaf reports that `pr-decision` answered `ride` (strategy compact, max 150 changed files). No decision-log entry records that the outline's approach was dropped.

## Root cause

create-pr consults only the `pr_strategy` / `pr_compact_max_changed_files` settings (150 here). It never reads the outline's `## Approach` PR split, and the project setting is looser than the owner's rule (at most 100 files per PR; mock first, then UI, docs separate).

## Proposed action

Either make create-pr (or the outline) log an explicit decision when the outline declares a multi-PR split that finalize cannot deliver, or stop the outline from promising stacked PRs that the single-PR finalize pipeline cannot produce. Check whether `pr_compact_max_changed_files` should be 100 for this project.

## Evidence

- aspect: request_result_alignment: gap "Approach: three stacked pull requests", shipped as one PR #166
- aspect: chat_history_analysis: create-pr hand-back "pr-decision: The verb answered ride (strategy compact, 74 changed files, maximum 150), not split"
- decision.log 21:20:05Z: "stacked as PR A mock (D1-2), PR B web app (D3-6), PR C docs (D7)"
