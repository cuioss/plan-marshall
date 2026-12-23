envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:45Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-17 (plan plan-17-administration-views), candidate message 012.

## Candidate lesson: Add a baseline mode to asciidoc validate so "no new finding" is measured

- component: pm-documents:ref-asciidoc
- category: improvement
- confidence: high
- source: plan-retrospective of plan-17-administration-views

## Context

Every documentation deliverable of this plan set the criterion "no new finding" for `asciidoc validate`. In four tasks (TASK-1, TASK-2/3, TASK-5, TASK-8) the executor saw tens to hundreds of findings across the folder (208 warnings on doc/concepts; 40 errors and 294 warnings on doc/use-cases) and declared those on the changed pages "already there" because the same kinds occur on untouched files. None compared against the base; one hand-back says so plainly ("The earlier and current findings were not compared one by one").

## Root cause

`asciidoc validate` reports the absolute set of findings for a path and has no way to diff against a base commit, so the criterion cannot be checked mechanically and executors substitute a by-kind judgement.

## Proposed action

Add `--baseline-ref REF` (or `--changed-only` with a base) to `pm-documents:ref-asciidoc:asciidoc validate`: run the checks on the base version of each changed file and report only findings that are new at HEAD, with the base and HEAD counts. Then let outlines phrase the criterion against that output.

## Evidence

- aspect: llm-to-script-opportunities — candidate 1, repetition 4
- aspect: chat-history-analysis — hand-backs of envelope 1 (TASK-1, TASK-2/3), envelope 2 (TASK-5) and TASK-8
