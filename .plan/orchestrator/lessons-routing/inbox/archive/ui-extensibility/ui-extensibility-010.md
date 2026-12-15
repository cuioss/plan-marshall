envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:45Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-02-choices-and-tags-concept-011.md` (plan lane `plan-02-choices-and-tags-concept`), filed 2026-12-14T11:19:05Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store.

## Candidate lesson: log the build-server wait loop once per state change, not once per poll

- Plan: plan-02-choices-and-tags-concept (PR #154)
- Signal source: plan-retrospective (aspects logging_gap_analysis, log_analysis); first noticed by the lessons-capture leaf, which did not send it because no lessons signal pointed at it
- Suggested component: plan-marshall:build-server-client (`build_server` wait / long-poll)
- Suggested category: bug

### What happened

Every build wait of the run wrote the line `build-server wait result ... job_status=running` to the plan work log about 200 times per long-poll. These lines make up most of the 947 work-log entries (work.log 158 KB plus work-2026-12-14.log 71 KB). Real STATUS, DECISION and OUTCOME lines are buried between them, which makes the log hard to read for the operator and for the retrospective.

### Rule

A polling client logs a state transition (submitted, running, finished, timed out), not every unchanged poll result.

### Suggested correction

In the build-server client's wait path, log the first `running` result and then only a change of `job_status` (plus a final line with the elapsed time); keep per-poll detail at DEBUG or in the script log only.
