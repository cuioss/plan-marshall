envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:29Z

component=plan-marshall:tools-integration-ci
category=bug

# A post-merge ci checks wait --adaptive waits on non-gating workflows past the harness ceiling

A post-merge `ci checks wait --adaptive` on the merge commit also waits for non-gating post-merge workflows (here a JMH benchmark run), so the synchronous call can outlast the 600 s Bash ceiling or return only at its deadline with no verdict; restrict the post-merge wait to the required checks, or bound its budget below the harness ceiling.

## What happened

In plan implement-plan-14-closing-sweep (PR #938, merge `57a50058`) the lane's post-merge `ci checks wait --adaptive` on the merge commit ended at its deadline with only the non-gating Performance Benchmark (JMH) workflow still running; every gating check was green (the landing message's residue). The candidate lesson (-006) reads the cause as the adaptive wait including non-gating workflows that take far longer than the gating checks, so the call exceeds the 600 s Bash tool ceiling and does not return a verdict inside one call.

## Why it matters

- A lane that waits for the merge commit's checks gets no verdict from the one call it can make, and has to infer "all gating checks green" from a separate read.
- The same non-gating workflow runs after every merge on this repository, so every plan meets it.

## Rule

- The post-merge wait reads the gating (required) check set only, or accepts an exclude or required-only filter.
- The adaptive budget is bounded by the harness's Bash ceiling, so the call returns a partial verdict instead of being killed.
- Until then a lane waits with an explicit timeout below the ceiling and records the required checks separately.

## Context

- Component: `plan-marshall:tools-integration-ci` (`checks wait`).
- Source: inbox message implement-plan-14-closing-sweep-006 of epic api-sheriff-seams, 2026-11-20, and the landing message's residue (the JMH workflow still running at the deadline, gating checks green). The orchestrator did not re-run the wait; the cause (the adaptive mode waiting on non-gating workflows) is the lane's reading.

## Recurrence 2026-12-07 (client-framework-aspects PLAN-16, PR #977, squash 42f5d9ec)

The post-merge `ci checks wait --adaptive` again waited the full 600 s on the main-branch JMH benchmark run (47921745080), which is not a required check; it was stopped by hand (inbox plan-16-module-residuals-011).

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-20-15-001` (created 2026-11-20, status active); removed there once this message is on main.
