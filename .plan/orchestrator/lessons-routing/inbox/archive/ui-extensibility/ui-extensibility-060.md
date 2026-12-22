envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:11:46Z

## Candidate lesson: plan a task that needs browser screenshots for the main context, not for a dispatched envelope

component: plan-marshall:phase-4-plan
category: improvement
confidence: high
source_aspects: chat-history-analysis, decision.log (TASK-7 hand-back), log-analysis (5-execute voluntary_checkpoint row)

### Context

TASK-7 of plan-24-incident-report-leftovers had to capture the incident report preview in 12 combinations plus
6 note captures and critique them with the project design skill. Envelope 2 handed it back unstarted with
`handback: missing_capability`, `missing_capability: browser_screenshot_capture`: Claude in Chrome tools are not
available to a dispatched leaf, and the skill's Playwright fallback needs the scenario mock and the dev server
running in the background, which a leaf may not do (and `web-mock/start.sh` builds with `./mvnw` outside the
build server). The main context then took the captures. The dispatch spent a round trip for nothing.

### Root cause

The plan phase sized and placed TASK-7 by step count and cost; it did not check whether the task's required
tools exist inside a dispatched envelope.

### Proposed action

When a task's skills or description require a capability that only the main context has (browser control,
screenshots, long-running background servers), phase-4-plan marks the task for main-context execution, or the
execute phase routes it there before dispatching its envelope.

### Evidence

- decision.log 09:45:06 `TASK-7 handed back unstarted: the screenshot critique needs browser capture`
- chat transcript: envelope-2 hand-back with `missing_capability: browser_screenshot_capture`, then the main context's captures
