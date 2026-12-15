envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T11:29:02Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan plan-05-timestamp-leftovers, PR 136), inbox message plan-05-timestamp-leftovers-006.

component=plan-marshall:workflow-integration-git
category=bug
confidence=high
source=plan-retrospective

# Derive commit attribution from the runtime stamp, not from session context

## Context

In PLAN-05 (plan-05-timestamp-leftovers) the execute leaf wrote two commits carrying both the project trailer `Co-Authored-By: plan-marshall` and the session's Claude attribution lines, with the wrong model name (Opus 5.5 instead of the Sonnet 5.5 the plan ran on). Finalize rewrote both unpushed commits during functional-review and remapped the change-ledger. That moved HEAD, which invalidated every head-bound step record before it and forced re-fires (simplify fired 5 times and functional-review 4 times on this plan).

## Root cause

The commit trailers are composed by the model from whatever attribution text is in its context, not from a single resolved source. A leaf can see an attribution block written for a different model, and the git workflow's own trailer rule then conflicts with it.

## Proposed action

Have the commit helper build the trailer set deterministically: the project trailer from run_config, plus a model line read from `status.metadata.model` when the session asks for one. The model should not write trailers by hand. Optionally, check trailers before the first push so a wrong trailer is fixed before any head-bound step records.

## Evidence

- chat-history-analysis: execute hand-back notes the duplicated trailer sets; work.log 14:49:31Z "Rewrote the two unpushed execute commits to correct the Co-Authored-By model name"
- llm-to-script-opportunities: commit-trailer rewrite listed as a scripting candidate
- logging-gap-analysis: the rewrite has no DECISION entry naming the trailer source
- status.json: finalize-step-simplify firing_count 5, functional-review firing_count 4
