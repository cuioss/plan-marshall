envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:22:49Z

component=plan-marshall:manage-logging
category=improvement
confidence=high
source=plan-retrospective of incident-report-content-language

# Add level and tag filters to manage-logging read

## Context

In plan incident-report-content-language, the lessons-capture leaf had to quote the four `[ERROR] ... script_failure` work-log lines. The work log held about 2050 entries (about 190K tokens), and `manage-logging read` accepts only `--type`, `--limit`, `--phase` and `--store`. The leaf filed three candidate lessons without the failure lines and asked the orchestrator to read them by hand. The retrospective met the same limit: `read --type decision --phase 6-finalize` returned 0 entries although the finalize decisions exist (the decision log does not carry a phase per line).

## Root cause

The sanctioned reader cannot filter by level or tag, and Bash grep on `.plan/` is forbidden, so a leaf has no way to extract a handful of lines from a large log.

## Proposed action

Add `--level {INFO,WARNING,ERROR}` and `--tag TAG` (for example `[ERROR]`, `[OUTCOME]`) filters to `manage-logging read`, applied before `--limit`, and state in the output which filter produced the result.

## Evidence

- aspect: chat_history_analysis - lessons-capture leaf: "no tool I had could filter it, so I could not pull those lines out"
- aspect: llm_to_script_opportunities - log-filter candidate, low complexity
- aspect: log_analysis - errors_work 5, errors_script 4 among 2056 work entries
