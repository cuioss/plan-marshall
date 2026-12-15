envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:19Z

# Candidate lesson: a rebase onto main can invalidate a clean-break consumer sweep that per-deliverable checks already passed

**Source:** plan sanitiser-hardening-and-json-escaping, phase 6-finalize functional review (Q-Gate findings 099448, b26aa4, 6a5c7d, 6ca034; all taken_into_account, superseded by the functional review round at ebeec381).

**Root cause (one cause, four findings):** Deliverable 5 deleted the client `JsonEscaper` and migrated its callers to `JsonStringEscaper`. The outline's consumer sweep and clean-break checklist listed every caller that existed at outline time, and the TASK-10 verify run of `token-sheriff-client -am` passed. The branch was then rebased onto main after PR #980 landed, which added `PublishableJwk` calling `JsonEscaper.escape`. Nothing re-ran the consumer sweep or the per-deliverable build against the rebased HEAD, so:

- D5 was reported met while `PublishableJwk` still imported the deleted class (deliverable_not_met, 099448).
- The TASK-10 criterion "no reference to client.internal.JsonEscaper remains" was self-reported true (false_self_report, b26aa4).
- The Step 10b per-deliverable build record for D5 was a stale result from before the rebase (false_self_report, 6a5c7d).
- The outline's "all callers are in-plan" claim was stale against HEAD (false_self_report, 6ca034).

**Observation:** A delete-or-rename deliverable's caller inventory is a snapshot of the base it was taken on. A rebase onto a base that moved changes the population the inventory claims to cover, but the plan carried the earlier verification forward as if it still applied.

**Candidate corrective action (for the orchestrator to classify):** After any rebase or base sync that brings in new upstream commits, re-run the consumer sweep for every deleted or renamed symbol, and treat earlier per-deliverable build results as stale until re-run against the new HEAD. Possible homes: the rebase/branch-sync step in finalize, or the per-deliverable verification freshness check (compare the recorded verify SHA with HEAD).

**Epic relevance:** client-framework-aspects plans run in parallel and land through the merge queue, so a sibling landing (here #980) can add a new consumer of a symbol another in-flight plan deletes.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. Original message `sanitiser-hardening-and-json-escaping-001.md` (sender plan `sanitiser-hardening-and-json-escaping`, 2026-12-09T13:23:45Z).
