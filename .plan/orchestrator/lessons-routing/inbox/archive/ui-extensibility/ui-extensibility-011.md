envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:45Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-02-choices-and-tags-concept-012.md` (plan lane `plan-02-choices-and-tags-concept`), filed 2026-12-14T11:19:16Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store.

## Candidate lesson: fold dispatch-boundary duration and tool uses into the 5-execute metrics row

- Plan: plan-02-choices-and-tags-concept (PR #154)
- Signal source: plan-retrospective (aspects plan_efficiency, logging_gap_analysis, log_analysis); metrics.md generated 2026-12-14T11:16:04Z; work/metrics-dispatch-boundaries-5-execute.toon
- Suggested component: plan-marshall:manage-metrics (generate / enrich for re-entered phases)
- Suggested category: bug

### What happened

5-execute was entered three times (close_count 3) and recorded 5 dispatch-boundary rows, each carrying `duration_ms` and `tool_uses` (for example 661945 ms / 146 tool uses for the first row). Still, `metrics.md` renders the 5-execute row with Worked `-` and Tool Uses `-`, so the plan totals for worked time and tool uses cover only 4 of 6 phases. The token figures for the same phase disagree by a factor of four: `total_tokens` 305,918 versus `dispatch_boundary_total` 1,229,713; the report picks the larger one. The retrospective's efficiency ratios therefore rest on a worked-time total that leaves out the most expensive phase.

### Rule

When a phase carries dispatch-boundary rows, their measured duration and tool uses are a source for that phase's Worked and Tool Uses cells, the same way their tokens already are; a re-entered phase must not lose them across closes.

### Suggested correction

In `manage-metrics generate`, backfill `agent_duration_ms`/`subagent_duration_ms` and `tool_uses` from the dispatch-boundary rows when the phase row lacks them, mark the cell with its source, and explain why `total_tokens` of a re-entered phase can fall so far below the boundary total (likely only the latest close is summed).
