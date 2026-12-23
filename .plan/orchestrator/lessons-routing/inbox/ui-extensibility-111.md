envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:02:00Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-07 (plan tags-on-persons), candidate message 020.

Addendum: Same term in the routed messages `libraries-iteration-2-084` (text search only, not compared).

## Candidate lesson: return line numbers from `architecture search --content` for leaves without Grep

Source signal: plan-retrospective (plan tags-on-persons) — chat-history, llm-to-script and plan-efficiency aspects. Component: plan-marshall:manage-architecture (improvement).

## Context

The first execute envelope blocked partway through TASK-2. The leaf had to edit very large mock scenario files (workshop.json 15,690 lines, read-only.json 5,226, degraded.json 4,426, local.json 2,286). Grep and Glob were not granted to the dispatched leaf, shell grep is forbidden, and `architecture search --content` returns file hits without line numbers. The leaf spent its context reading by offset and handed back "blocked: no line search for scenario files, envelope context spent". The refine and plan leaves reported the same limit ("the search verbs return no line numbers and Grep/Glob were denied", so 4-plan declared region ranges "unmeasured").

## Root cause

The sanctioned search fallback for leaves answers "which files" but not "where in the file", so a leaf cannot anchor an Edit in a large file without reading it whole.

## Proposed action

Add a line-number option to `architecture search --content` (path plus line plus short excerpt per hit, bounded), or have the orchestrator supply line anchors when a task's write targets exceed a size threshold.

## Evidence

- chat-history: TASK-2 blocked hand-back (envelope 1), "No line search ... re-hand off task 2 to a step that has Grep, or have the orchestrator supply line anchors".
- 4-plan hand-back: region lines for 10 write targets over 2,000 lines declared "unmeasured with unique anchors".
- plan-efficiency: 5-execute 2.28M tokens, the largest phase.

Not a duplicate of tags-on-persons-002 (that one is the `--plan-id` placement rejection on the same verb).
