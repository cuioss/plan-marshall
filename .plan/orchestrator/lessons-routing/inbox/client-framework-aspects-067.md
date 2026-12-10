envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=finding
created=2026-12-10T07:37:32Z

# Finding: `land` says never to route through review-bot steps, but review bots do review ledger PRs

`plan-orchestrator/workflow/land.md` forbids routing the land PR through the review-bot steps. On TokenSheriff PR #988
Sourcery reviewed the ledger diff and opened six threads (all six were real stale lines in the ledger). The project's
rules forbid merging with an unresolved reviewer comment, and `land` has no step that reads the comments: following the
workflow to the letter would have enqueued the PR with six open threads. CodeRabbit skipped the PR by its `.plan/**`
path filter.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`.
