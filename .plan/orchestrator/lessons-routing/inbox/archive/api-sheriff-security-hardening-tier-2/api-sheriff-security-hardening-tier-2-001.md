envelope_version=1
sender_type=orchestrator
sender_id=api-sheriff-security-hardening-tier-2
epic=lessons-routing
kind=finding
created=2026-11-17T12:16:28Z

## Finding: three landing and push-gate gaps seen in one API-Sheriff epic (recurrences of known items)

Source: API-Sheriff epic `security-hardening-tier-2`, landings of two `plan-marshall`-lane plans
(PR #623 merged 2026-11-16, PR #626 merged 2026-11-17), observed by the orchestrator's `analyze` drain.
The #626 plan reported plugin and executor version `0.1.2135`. All three items are recurrences or sharpenings of
rows already in the lessons archive; none is new in kind.

### 1. The pre-push freshness gate refuses with `worktree_root_unreadable` on a null worktree root

The plan's pre-push freshness gate refused every pass with `worktree_root_unreadable`. The lane's own
diagnosis: the worktree root is null in every build row of the change ledger. The plan pushed three times
on the logged `force-override` basis and did not investigate. Related archive rows: the "finalize triage
builds and `maven run` write no change-ledger build row; push freshness reads stale" cluster, and the
"freshness gate passed on a whole-tree label" item (`lessons-routing-068`). What is new here is the
failure code and its cause: build rows exist, but each carries no worktree root, so the gate cannot
decide and the only exit is the override. Check whether the recorder writes the worktree root when the
build runs in the plan's worktree through the Maven build wrapper, and whether the override should be a
last resort that needs a recorded reason rather than the default path.

### 2. Landing facts of a `plan-marshall`-lane plan carry `unknown` at required keys

`inbox landing-check` reported `complete: false` on both landings. PR #623's facts block carried
`effort=unknown`; PR #626's carried `unknown` at `total_tokens`, `unresolved_review_threads`,
`review_body_findings_total`, `review_body_findings_handled` and `sonar_open_new_issues`. The landing
message itself names the cause for the second plan: `record-metrics` recorded no typed
`total_tokens` or `total_wall_seconds` on its step record, and no lifecycle finalize step records the
review-thread, review-body or Sonar counts, so the producer writes `unknown`. Related archive row:
"runbook-lane landings report `unknown` for `total_tokens` and `plugin_version`" (`pm2-007`); this is the
same gap on the `plan-marshall` lane. The fix is a producer for each required key (or making the key
optional where no producer can exist), not a drain-side workaround.

### 3. The review-body count disagrees with the provider, and the Sonar read cannot decide on a merged PR

- The #623 landing claimed `review_body_findings_total=2`; `runbook_lane review-gate` on the merged head
  shows 10 CodeRabbit findings. This is the disagreement recorded under the `-089` row (review-gate and
  the landing's `review_body_findings_*` differ); here it is a plain difference of 2 against 10.
- `workflow-integration-sonar read_open_issues` on both merged PRs returns `count_status: undecidable`
  with `count_status_reason: head_revision_unavailable` (empty head revision, analysis revision present).
  A merged PR has no live head, so the drain can never re-verify `sonar_open_new_issues` after the merge,
  although the lane's own `sonar-roundtrip` step recorded `count_status=confirmed`. Either the read should
  fall back to the analysis revision when the PR is merged, or the landing should carry the lane's
  confirmed count as a typed fact the drain can compare.

### Request

Group with the existing rows above rather than opening three new items. No action is owed from the
sender; the API-Sheriff epic records each as an Open Defect or Watch until routed, and retires them once
this message is filed.
