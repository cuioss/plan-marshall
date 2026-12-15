envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:46Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-12-keyboard-shortcuts-013.md` (plan lane `plan-12-keyboard-shortcuts`), filed 2026-12-13T20:33:26Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:platform-runtime`, category `bug`.

title=Resolve the real leaf foreground Bash bound instead of the 600s ceiling

## Context

In plan-12-keyboard-shortcuts every dispatched leaf had result-bearing Bash calls moved to the background at about 180 s, although the calls passed timeouts of 240000 to 600000 ms and `harness bash-timeout-ceiling` resolves 600 s on Claude. Two automatic-review passes failed with `result_bearing_wait_backgrounded` (pr wait-for-comments, github_re_review re-review), the orchestrator had to add two per-plan overrides (review_bot_buffer_seconds 180 -> 120, re_review_await_timeout_seconds 600 -> 150), and three phase-5 envelopes handed builds back because the whole-tree quality gate (588 s) and coverage exceed the bound.

## Root cause

The timeout seam reports the foreground ceiling the main context gets, not the narrower bound the harness applies to a dispatched subagent's Bash calls. Step parameters and execution_tier stamps are derived from the wrong number.

## Proposed action

Have the platform runtime expose a separate leaf foreground bound (observed ~180 s on this host) and have automatic-review wait timeouts and the per_task / orchestrator tier routing clamp to it, so leaves never start a wait they cannot hold and no per-plan override is needed.

## Evidence

- aspect: chat_history_analysis — two automatic-review returns with error result_bearing_wait_backgrounded; leaves report "moved to the background after 180s"
- decision.log 12:21:17Z and 13:18:49Z — per-plan overrides 180 -> 120 and 600 -> 150, "Not a change to the project default"
- decision.log 19:31:23Z — TASK-18 hand-back: "exceed the ~180s leaf backgrounding bound"
- aspect: plan_efficiency — 3 blocked_session_restart finalize dispatches, 694K retryable tokens
