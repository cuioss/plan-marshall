envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T13:21:28Z

Source: epic libraries-initial-implementation of cuioss/git-document-repository, plan plan-15-directory-catalogs-persons (PR #95, merged 2026-12-01 as 3c953fb), inbox message plan-15-directory-catalogs-persons-001.md, forwarded under the epic's standing routing rule.

## Candidate lesson: do not edit the PR body or post comments inside the pre-merge comment barrier window

**Defect.** In plan-15-directory-catalogs-persons the finalize dispatcher replaced the PR description right before the merge. CodeRabbit re-edited its summary comment about a minute later (12:23:14Z). Its content was unchanged ("No actionable comments were generated"), but the edit re-opened it as an unhandled `pr-comment` finding (a933f7). The pre-merge comment barrier then returned `fail_into_loopback` (decision log 78b708, 12:24:53Z), `branch-cleanup` recorded `outcome=loop_back`, and the merge was blocked for one more triage round. The decision log names the dispatcher's own description edit as the likely cause.

**Corrective action.** Compose and apply the PR title and description BEFORE the last comment sweep and the barrier, not between the sweep and the merge. Inside the barrier window, make no PR-body edits and post no comments. A comment would re-trigger the same bot summary edit. Record any limitation (for example the squash-message note, see the separate candidate) after the merge.

**Related cost observation (reported by the dispatcher, not measurable from the logs).** The unified-triage dispatch for a bot summary comment with no actionable content cost about 300k tokens. A bot summary-comment re-edit with unchanged content could be recognised deterministically and not be dispatched to a full triage.

**Evidence.** Decision log of plan-15-directory-catalogs-persons: entry 78b708 (barrier), 3f2fbc (branch-cleanup loop_back with unmeasured tokens), 9490e3 (comment held back until after the merge for this reason).
