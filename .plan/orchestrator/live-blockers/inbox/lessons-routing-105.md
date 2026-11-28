envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-11-28T14:23:29Z

# finding (high, operator grade; evidence for the leaf-stall filing `lessons-routing-090`): review-bot waits run below the host's auto-background limit

**Severity:** high, graded by the operator from a borderline medium/high. **Bundle:** `plan-marshall` (`automatic-review`, `tools-integration-ci`).

**What happened.** In three automatic-review rounds of one docs-only plan (14 AsciiDoc files) the host moved leaf calls to the background after 180 s: `ci pr wait-for-comments --timeout 180` (twice) and a `github_re_review` call for sourcery whose output was still empty when the leaf finished. One leaf (iteration 5) then stopped "waiting on its own background work" and reported only on a later notification. `tools-integration-ci:ci` (20 calls, 2715180 ms) and `github_re_review` (5 calls, 1634910 ms) are among the plan's five slowest scripts.

**Root cause as reported.** The wait verbs are invoked without an explicit Bash timeout above their own wait, so the host default moves them to the background, which the execution-context leaf contract forbids for result-bearing work.

**Ask of `live-blockers`.** Have the automatic-review workflow pass an explicit Bash timeout (wait seconds plus margin, within the harness ceiling) on every `wait-for-comments` and re-review await call, and state that a backgrounded result-bearing call is a contract violation. Read `lessons-routing-090` and the plan that owns the branch-cleanup leaf stall first: the two may share one fix. Not verified at HEAD by the orchestrator: the report rests on the sender's chat and script-cost evidence.

**Sources.** `pm-mcp-core-m2-m4-v2-074` (candidate-lesson, component `plan-marshall:automatic-review`, category bug, created 2026-11-27).
