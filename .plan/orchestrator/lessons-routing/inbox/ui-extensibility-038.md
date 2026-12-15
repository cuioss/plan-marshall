envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-20-leftovers-005.md` (plan lane `plan-20-leftovers`), filed 2026-12-15T08:20:57Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:script-shared (build wrapper), logged by plan-marshall:build-server-client`, category `bug`.

Addendum to the routed `ui-extensibility-010` (work-log flood) with the cause located: the wait loop at `_build_execute_factory.py:1494-1509` computes `bound = int(remaining)`, which is 0 near the end, and loops without a delay; `build_server.py:693-700` logs one line per call (1,054 of 1,414 work-log lines).

## Context

Retrospective of plan-20-leftovers (component: plan-marshall:build-server-client). The plan work log has 1414 entries. A large share are one line repeated: `build-server wait result ... job_status=running`, about 130 times per long-poll with one timestamp and one hash. Examples: job 5d19e833 at 22:31:05 (elapsed=33 printed on every repeat), job 6ab89d18 at 22:47:45, job 61ca8b14 at 23:08:57, job d9a86f76 at 06:49:48.

## Observation

The wait loop appears to re-poll the daemon with no delay once a long-poll returns `running`, and it logs every spin. Each spin carries the same elapsed value, so the log hides the real wait time. The daemon may also be hot-spun. A lessons-capture leaf reported it could not find one log line because the work log was "mostly repeated build-server wait lines".

## Proposal

Category: bug. Look at the build-server-client wait path for a loop with no sleep or backoff after a `running` return. Log one line per real long-poll, or one line at the start and one at the end, with a true elapsed value.
