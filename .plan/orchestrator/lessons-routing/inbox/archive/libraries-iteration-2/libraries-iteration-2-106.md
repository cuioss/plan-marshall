envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:45Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-06, plan-marshall plan directory-leftovers), inbox message directory-leftovers-014, created 2026-12-14T12:09:31Z.

# Merge-queue squash takes the whole PR description, so the finalize squash-message rule cannot hold

Source: main-session observation, confirmed against the landed commit `1518243b feat(git-directory): check catalogs and make PersonDirectory read-only (#156)` on main, and the decision log entry 2026-12-14T11:51:06Z ("dispatching pre_merge_gate merge --route merge-queue ... for PR #156").

What the commit body holds: the complete PR description (Summary, Intent, Breaking changes, several behaviour sections, carried-findings tables, limits, stale sentences, review state, the Claude Code footer), then CodeRabbit's auto-inserted "Summary by CodeRabbit" release-notes block with its HTML comments, then a `Co-authored-by` trailer.

Defect: the finalize rule for the squash commit is "title, Summary section and one trailer". With `use_merge_queue=true` the platform queue builds the squash message from the PR body, so the rule cannot be met through the queue. The bot-added summary also lands in main's history.

Suggested direction, one of: set the repository's merge-queue / squash setting to use the PR title only (or title and commit details) if GitHub allows it for queued merges; have finalize trim the PR body to the Summary section right before enqueueing and keep the long text in a PR comment; or change the finalize rule to match what the queue produces. Also consider disabling CodeRabbit's in-description summary (its "Description Check" already reports it as enabled).

Component: plan-marshall:phase-6-finalize (branch-cleanup merge-queue route, squash-message rule), repository merge settings, CodeRabbit configuration.
