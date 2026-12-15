envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T12:58:04Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-16-samm-tailoring-concept-013.md` (plan lane `plan-16-samm-tailoring-concept`), filed 2026-12-15T12:18:39Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Suggested component: `plan-marshall:build-server-client` (wait / long-poll logging).

## Candidate lesson: one build-server long-poll writes the same "wait result" line dozens of times to the work log

**Signal source:** plan-16-samm-tailoring-concept, work log (found while reading the logs for this step, not one of the three gate signals).
**Suggested component:** `plan-marshall:build-server-client` (wait / long-poll logging).

### What happened

Each 300 s long-poll that returned `job_status=running` was logged as about 50 to 70 identical lines, all with the same timestamp, job id, `elapsed=299`/`300` and ETA, for example:

```text
"2026-12-15T09:28:45Z",INFO,e4cef1,"build-server wait result: job_id=1f271b39... job_status=running elapsed=299 eta=207.35 mechanism=daemon_longpoll"
(repeated about 55 times, then about 8 more with elapsed=300)
```

The plan's work log has 660 entries, and most of them are these duplicates. Reading the log (as this step and a retrospective must) costs tens of thousands of tokens and hides the warnings that matter.

### Suggested rule

Log one "wait result" line per long-poll return (or per state change), not one per internal iteration. A test should assert that a single long-poll that times out with `running` writes exactly one work-log line.
