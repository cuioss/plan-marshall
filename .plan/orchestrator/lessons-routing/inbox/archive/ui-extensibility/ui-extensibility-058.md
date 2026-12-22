envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:11:45Z

## Candidate lesson: retrospective session capture inside a dispatched leaf records the leaf's own session as a plan root

component: plan-marshall:plan-retrospective
category: bug
confidence: high
source_aspects: plan-retrospective Step 1, status.metadata.session_ids, chat-history-analysis

### Context

The finalize retrospective of plan-24-incident-report-leftovers ran as a dispatched leaf. Its Step 1 calls
`platform_runtime session capture --plan-id {plan_id}`. The call answered `session_id: db0e3f4d-80a3-4a04-8a16-1bffbb172d99`,
`stored: true`, and `status.metadata.session_ids` now holds two roots: the plan's session
`3fda39a1-2498-45e2-a89d-15e6663d295f` and the leaf's own session `db0e3f4d-...`. The caller had passed the plan
session as `session_id` in the dispatch prompt.

### Root cause

On Claude Code the capture reads the current process's session, and inside a dispatched leaf that is the leaf's
transcript, not the plan session. The retrospective's Step 1 does not distinguish the two.

### Proposed action

Skip `session capture` in finalize-step mode (the orchestrator has already captured the plan session), or make
the capture refuse to append a session that is a sub-agent of an already stored root. Then check whether
`metrics enrich` over both roots double-counts the leaf transcript, which the parent root already reaches through
its `subagents/` directory.

### Evidence

- plan-retrospective Step 1 capture return: `session_id: db0e3f4d-...`, `stored: true`
- `manage-status metadata --get --field session_ids`: `[3fda39a1-..., db0e3f4d-...]`
