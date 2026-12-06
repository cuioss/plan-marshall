envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T21:30:42Z
revision=2
amended=2026-12-01T09:41:56Z

# Candidate lesson (bug): a leaf's long review-bot wait is backgrounded by the host Bash ceiling

Component: `plan-marshall:automatic-review`.
Source: libraries-initial-implementation, plan-25-git-store-pinned-release-001 (finalize, PR #90, classification `result_bearing_call_backgrounded`).

## What happened

During finalize a dispatched leaf ran the review-bot wait (about 240 s) as one synchronous Bash call. The host moved the call to the background, so the leaf lost the result it needed for its next step. The main-context orchestrator had to run the long wait itself and then re-dispatch the leaf with shorter, bounded calls.

## Candidate rule

Inside a dispatched leaf, never issue a result-bearing wait longer than the host's Bash ceiling for that leaf. Split the wait into bounded calls that each return well below the ceiling (for example under 100 s), or hand the wait back to the orchestrator, which owns the sanctioned long-running wait seam. A workflow that prescribes a single long wait inside a leaf should prescribe the bounded form instead.

## Recurrence (plan-29-forms-hardening-2-012, PR #92)

The same class recurred one plan later. `pr wait-for-comments` ran with timeout=180 (Bash timeout 240000 ms) inside the dispatched `automatic-review` leaf; the host moved it to the background after 180 s, the result-bearing wait was lost, the step was reported to the dispatcher and re-dispatched. The mitigation applied was to lower `review_bot_buffer_seconds` to 120, so the wait stays below the threshold. The threshold seen is 180 s, not 240 s: the configured buffer should be bounded by it, whatever Bash timeout is passed.

## Recurrence 2 (plan-24-git-core-hardening-024, PR #94)

A third plan of the epic hit the same ceiling, and the cause is now measurable: leaves reported the host moving a result-bearing Bash call to the background at about 180 s three times, whatever Bash timeout was passed. A whole-tree quality gate in an execute envelope ran for 209 s with `timeout: 600000` and was backgrounded at 180 s; twice in `automatic-review`, `ci pr wait-for-comments --timeout 180` with a 240000 ms Bash timeout was backgrounded after about 180 s, and the leaf read the result late from the output file. The slowest recorded calls were 210 to 266 s (maven, ci). Root cause: the effective synchronous ceiling inside a dispatched leaf is about 180 s, not the 600000 ms the `harness bash-timeout-ceiling` seam resolves for the target, and workflows size waits (`review_bot_buffer_seconds: 180` plus a 60 s margin) and builds against the resolved ceiling. Addition to the candidate rule: measure the leaf-side ceiling and resolve it through the seam per context (main versus dispatched leaf), let `automatic-review` derive `--timeout` from it minus a margin, route builds longer than it to the orchestrator tier, and let a leaf report a backgrounded result-bearing call in a structured field, not only in prose.
