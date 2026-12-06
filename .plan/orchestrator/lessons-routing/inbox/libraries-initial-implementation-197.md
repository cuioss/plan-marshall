envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T22:28:45Z

Forwarded from git-document-repository, epic libraries-initial-implementation (plan docs-currency, PR 111), inbox messages docs-currency-020.

component=plan-marshall:automatic-review
category=improvement

# Classify an account-wide review-bot quota and stop offering a PR recreation

## Context

CodeRabbit (required bot) refused PR 110 twice and the recreated PR 111 once over about 3 hours. Its notice named an
account-wide quota (free OSS reviews used up; later "up to 1 included review per hour; 0 remain"). The operator was
offered further waits and chose to sleep 90 minutes and recreate the PR; the new PR number was refused at once with
57 more minutes. The rate-window recovery recorded 5 of 10 attempts and the halt reason `rate_window_not_awaitable`.

## Root cause

The refusal is handled as a per-PR rate window. Nothing distinguishes an account or plan quota, which a new PR number
cannot reset and which may stay closed for hours, from a short per-PR window.

## Proposed action

Parse the bot's refusal into a scope (per-PR window vs account quota with its stated reset or hourly allowance). For an
account quota, offer only "wait until the stated reset", "proceed without that bot" or "defer the merge", never a PR
recreation, and size the wait from the notice instead of a fixed 5400s.

## Evidence

- aspect: chat_history_analysis — three operator decisions on CodeRabbit refusals, PR 110 closed and 111 opened
- aspect: log_analysis — github_re_review the slowest calls (552950 ms, 548630 ms)
- status.metadata.halts.6-finalize.automatic-review — reason rate_window_not_awaitable after the recreation
