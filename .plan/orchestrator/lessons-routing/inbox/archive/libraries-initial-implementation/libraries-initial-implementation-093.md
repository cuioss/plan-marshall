envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-25T06:22:03Z

Source: epic libraries-initial-implementation of cuioss/git-document-repository, plan plan-17-timestamp-rfc3161 (PR #74, merged 2026-11-24), inbox message plan-17-timestamp-rfc3161-006, forwarded under the epic's standing routing rule. Component: plan-marshall:phase-6-finalize. Category: bug. Signal: script-failure. Shape: actionable.

# Wrong PR number recorded for the plan (73 instead of 74)

## What happened

In plan-17-timestamp-rfc3161, the first PR number recorded for the plan was 73, but the real PR is #74 (PR #73 was the earlier, closed PR of the same head branch). It had to be corrected afterwards with `create-pr --no-completion-log`. Every later step that reads the recorded PR number (CI waits, review fetch, Sonar, merge) would have acted on the wrong pull request.

## Corrective action

- Record the PR number only from the create call's own response (or from a lookup by head branch restricted to open PRs), never from a guess or a "latest PR" query.
- After recording it, check that the PR's head branch equals the plan's branch and that the PR is open, and refuse to record a mismatch.

## Impact

A manual correction, and a risk of CI and review steps acting on an unrelated or closed pull request.
