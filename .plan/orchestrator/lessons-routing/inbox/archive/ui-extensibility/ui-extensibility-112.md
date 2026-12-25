envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:02:00Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-07 (plan tags-on-persons), candidate message 021.

## Candidate lesson: add a planned-failure path so an owed build does not deadlock a task chain

Source signal: plan-retrospective (plan tags-on-persons) — chat-history, logging-gap and plan-efficiency aspects. Component: plan-marshall:phase-5-execute (improvement).

## Context

Deliverable 1 was split into implementation tasks (2, 3) and a test-contract task (4) that rewrites tests the implementation tasks knowingly break (the plan stated "tasks 2 and 3 are expected to leave the twelve-declared-catalogs assertions failing until task 4 rewrites them"). TASK-3 closed with `--verification-owed`; the orchestrator ran the whole-tree web-app module-tests for it, which failed on exactly those planned failures. TASK-4 depends on TASK-3 and `next` only releases tasks whose dependencies are done, so the chain deadlocked. The verification-feedback leaf found "no documented planned-failure exception" and recommended a manual `finalize-step --verification-complete` override.

## Root cause

The owed-verification hold judges an intermediate task by a module-wide build whose expected red state is owned by a later task, and phase-5-execute has no documented way to declare and honour planned failures.

## Proposed action

Let a task declare its planned failures (test ids or files owned by a named later task), and have the owed-build evaluation subtract them; or verify an intermediate task with its own declared narrow command and move the module-wide gate to the chain tail task.

## Evidence

- chat-history: verification-feedback hand-back "TASK-3's owed close (the deadlock)", recommended override.
- logging-gap / log-analysis: 17 of 20 execute dispatch boundaries ended in verification_handback; 16 execute dispatch clusters.
- plan-efficiency: 5-execute 2.28M tokens; whole plan 5.83M against a 2.5M multi_module feature error anchor.
