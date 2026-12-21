envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:42Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-041, created 2026-12-14T09:24:37Z.

# Resolve whole-tree verify to orchestrator tier when it exceeds the harness backgrounding window

- Source: plan-retrospective (finalize-step), plan forms-leftovers
- Component: plan-marshall:phase-5-execute
- Category: bug
- Confidence: high

## Context

In forms-leftovers the whole-tree `verify` took 360 to 645 s. The manifest stamped `verify:quality-gate` as `per_task` (Bash timeout 501 s), but the Claude harness moved every Bash build longer than about 180 s into the background inside the leaf. Five 5-execute dispatches ended as `verification_handback`, and one leaf ("Run three review fix tasks") stopped while waiting on its own background build, which the leaf contract forbids for result-bearing work.

## Root cause

The tier decision compares the expected build time with the Bash timeout ceiling only. It does not account for the shorter window after which the harness backgrounds a foreground call, so a `per_task` stamp can name a build the leaf cannot await.

## Proposed action

Include the harness backgrounding window (180 s on Claude) in the per_task vs orchestrator tier resolution, or resolve any whole-tree gate whose learned duration exceeds that window to the orchestrator tier up front, so the leaf hands it back once instead of trying, timing out or backgrounding, and handing back.

## Evidence

- aspect: logging_gap_analysis - 5-execute boundary rows: 5 verification_handback of 8 dispatches
- aspect: chat_history_analysis - leaf reports "the harness moved the 249s git-forms build into the background after 180s, so a whole-tree run here could not be awaited"; three task notifications "waiting on its own background work"
- aspect: manifest_decisions - step_execution_tier verify:quality-gate=per_task
