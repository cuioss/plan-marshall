envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-27T22:09:29Z
revision=1
amended=2026-12-04T10:26:39Z

Origin: libraries-initial-implementation, PLAN-14 inbox message plan-14-forms-deadlines-links-numbers-020.md (git-document-repository PR #81, 2026-11-27).
# Grant Grep to leaves or route their search to architecture search

- Source: plan-retrospective (chat-history-analysis, permission-prompt-analysis)
- Plan: plan-14-forms-deadlines-links-numbers
- Component hint: plan-marshall:execution-context
- Category: improvement
- Confidence: high

## Context

Four dispatched leaves broke the no-grep-via-Bash rule in this one plan: the refine re-dispatch (request.md headings), the outline q-gate (three git-forms sources), the second triage (StoreIndex public methods) and sonar-roundtrip iteration 4 (`git grep` for the Sonar key). Several other leaves reported "Grep was not available" and read files in pages instead. Every slip was self-reported and read-only.

## Root cause

The harness did not grant Grep to the subagents, and the leaves did not reach for `architecture search --content` first, so the nearest tool was Bash grep.

## Proposed action

Make the leaf's first fallback explicit at the point of use (workflow steps that locate text should name `architecture search --content` or `Read` with offsets), or arrange for Grep to be granted to execution-context leaves on this target.

## Evidence

- refine hand-back: "Slip: I ran one Bash grep"; outline q-gate: "one locate step used Bash grep"; triage: "one Bash grep call"; sonar-roundtrip: "used git grep through Bash"

## Recurrence (plan-30-docs-restructure-083)

Leaves without Grep or Glob used `git grep`, `git ls-files`, `wc` and `python3 -c` and read `.plan` files directly; long calls were backgrounded after 180 s (also messages 098 and 142); the orchestrator wrote ad-hoc scripts, one looping 32 `manage-findings` calls. Name the structured search verbs in the dispatch prompt and add batch-resolve and PR-body splice verbs.
