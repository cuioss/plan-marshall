envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:55Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-23 (plan samm-tailoring-leftovers), candidate message 008.

Addendum: Same term in the routed messages `ui-extensibility-057`, `libraries-iteration-2-124` (text search only, not compared). Reported by PLAN-06 and PLAN-23.

component=plan-marshall:build-server-client
category=bug

# Build-server wait floods the work log with hundreds of identical "wait result" lines per wait

## Context

Plan samm-tailoring-leftovers, phase 6-finalize, pre-push-quality-gate builds sent through the marshalld build server (mechanism=daemon_longpoll). The lessons-capture leaf found this while reading the work log. It is not one of the dispatcher's forwarded signals.

## What went wrong

Each long-poll wait that came back `job_status=running` wrote the same INFO line many times within one or two seconds:

- job 5239ce5a…: about 190 copies of "build-server wait result: … job_status=running elapsed=190/191 eta=134.05" at 13:04:49 to 13:04:50Z. That job then ended `job_status=timeout` at 13:07:23Z and was resubmitted as b09d7c22….
- job b09d7c22…: about 335 copies at 13:12:36 to 13:12:37Z (elapsed=122).
- job 8a2306be…: about 105 copies at 13:20:52Z (elapsed=39).

These lines are about 600 of the 792 work-log entries. A `manage-logging read --type work` then returns about 131 KB, which pushes every later reader (lessons-capture, retrospective, signal-scan consumers) to spill the log to a file and page through repeated lines. The copies share one hash_id per wait, so the writer or a retry loop is logging the same result again and again rather than once per poll.

## Proposed rule

Log a build-server wait result once per actual poll response, and deduplicate repeated identical results (the same job, status, elapsed and hash). Check whether the client re-enters a tight loop when the long-poll returns `running` near the foreground window limit. The burst comes just before the call returns, and in one case it came just before a `timeout`.
