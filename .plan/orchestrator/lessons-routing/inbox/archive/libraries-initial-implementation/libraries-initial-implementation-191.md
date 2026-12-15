envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T20:01:00Z

component=plan-marshall:manage-change-ledger
category=bug
source=plan-retrospective (log-analysis build_time, plan-efficiency)

# Record a kind=build ledger row for in-process maven builds

## Context

plan-34-module-docs logged 40 `plan-marshall:build-maven:maven` calls (all resolved `in_process` because the build
server is disabled, serialization fallback-slot), yet the change-ledger, present and readable with 42 rows scanned,
holds no build row for this plan. Build time is reported `unavailable`, so the maven share (5.0M ms, 50% of script
time) never reaches the build-time total and the build-count reconciliation renders no verdict.

## Root cause

The in-process fallback build path does not write the plan-scoped kind=build ledger entry, or writes it without the
plan id the retrospective keys on.

## Proposed action

Write the kind=build row (command, duration, status, plan id, worktree sha) on the in-process fallback path exactly as
on the build-server path, and add a test that a fallback build is visible to `summarize_build_ledger`.

## Evidence

- log-analysis: build_time ledger_rows_scanned 42, summed_rows 0, build_count 0; log_build_calls 40
- work.log: every build line "resolved=in_process, reason=disabled, mechanism=in_process_fallback"
