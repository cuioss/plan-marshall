envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-25T06:22:02Z

Source: epic libraries-initial-implementation of cuioss/git-document-repository, plan plan-17-timestamp-rfc3161 (PR #74, merged 2026-11-24), inbox message plan-17-timestamp-rfc3161-005, forwarded under the epic's standing routing rule. Component: plan-marshall:manage-change-ledger. Category: bug. Signal: script-failure. Shape: actionable. RECURRENCE of libraries-initial-implementation-081 (from plan-13-forms-output-workflow-stepup-002, the same day) and of the earlier lesson `2026-11-18-13-004` (-012): fold it into that item rather than opening a second one.

# manage-change-ledger append rejects --changed-paths-file

## What happened

In plan-17-timestamp-rfc3161, `manage-change-ledger append --changed-paths-file PATH` was rejected by argparse. The installed tool only accepts a comma-separated `--changed-paths`. The call that a workflow or the caller expected to work failed, and had to be retried with the inline list.

## Corrective action

- Either add `--changed-paths-file` to `append` (preferred: a long path list is safer in a file than inline, as the other manage-* scripts already do) or remove every reference to it from the workflow docs that prescribe it.
- Check the canonical-invocations block of `manage-change-ledger` against the live `--help` output, so the documented and installed surfaces cannot drift apart.

## Impact

A script failure cluster and a retry. A long path list inline is also fragile.
