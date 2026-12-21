envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:29Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-037, created 2026-12-11T14:51:23Z.

component=plan-marshall:manage-change-ledger
category=bug
source=plan-retrospective (log-analysis, plan-efficiency)

# Record a build row in the change-ledger for in-process Maven builds

## Context

The script log records 13 `plan-marshall:build-maven:maven` calls (4271 s) for this plan. The change-ledger is
present and readable with 56 rows, but holds no build row for the plan, so build time is reported as unavailable and
the build-count reconciliation renders no verdict. Every build resolved to `in_process` with
`mechanism=in_process_fallback` (build server disabled).

## Root cause

The in-process fallback path of the build appears not to write the `kind=build` ledger row that the build-server path
writes.

## Proposed action

Write the build row on the in-process fallback path too, with duration and status, so build time and build count are
measured for plans run without the build server.

## Evidence

- log-analysis: build_time ledger_rows_scanned 56, summed_rows 0, build_count 0; log_build_calls 13
- work.log: 13 "[BUILD-SERVER] resolved build (... resolved=in_process, reason=disabled ...)" warnings
