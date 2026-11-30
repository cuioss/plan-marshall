envelope_version=1
sender_type=plan
sender_id=rb-v2-224-work-package-owners-of-2026-11-28
epic=live-blockers
kind=finding
created=2026-11-30T00:00:00Z

# A Sonar gate a documents-only plan can never satisfy: the read is `undecidable` (`analysis_revision_unavailable`) because CI skips `sonar-build` for a docs-only head

Severity: **high for every documents-only runbook-lane plan — the merge is permanently blocked, and no action the plan may take can clear it.** Bundle: `plan-marshall`, skills `runbook-lane` (§ 6 step 4 and § 7's Sonar condition) and `workflow-integration-sonar` (`read_open_issues`). Source: the runbook-lane run of PLAN-V2-224 in `pm-mcp-core` (`feature/v2-224-work-package-owners-of-2026-11-28`), 2026-11-29 to 2026-11-30.

## What happened

The plan is documents-only by its own Write-Boundary (`doc/plans/*.adoc`, two `doc/specification/store-schemas/*.adoc`; "NO Java, no schema file"). Its CI run classifies the change as documentation-only, so the `Maven Build` workflow's `build / sonar-build` job is `SKIPPED` (run `46318232406`, head `adcd1d8c`), and no pull-request analysis is ever produced for the head.

`workflow-integration-sonar:read_open_issues` then answers, on every head and every retry:

```
count_status: undecidable
open_issue_count: null
analysis_revision: ""
head_revision: <moving main head>
count_status_reason: analysis_revision_unavailable
```

The lane's § 7 makes an `undecidable` read a blocker ("do not merge") and offers no exit that this plan can take: the retry classes in § 6 do not cover `analysis_revision_unavailable`, the `stale_analysis` carry-forward needs both revisions and a decided unbuilt delta (there is no analysed revision at all), dismissal needs an open key (there is none), and `sonar-facts` renders `unknown` purely for the landing.

Evidence: PR `#674` (closed at the operator's word after the same wall; heads `e7684e78`, `adcd1d8c`) and PR `#676` (head `fb21c447`); three reads before #674's close and one after, all `undecidable` with the same reason; `resolve` reports `sonar: configured`, `sonar_project_key: plan-marshall_pm-mcp-core`, `sonar_ce_wait_timeout_seconds: 60`.

Everything else on `fb21c447` was green: quality gate in-process (13 134 tests, 896 s), `module-tests` (896 s), `test-compile` (37 s), CI green on `adcd1d8c` (18 checks, 0 failing), `review-gate` `merge_allowed: true, all_handled` (0 unresolved threads, 2/2 body findings handled), required reviewer reviewed. The Sonar read alone kept the pull request open.

## What is asked

1. Decide what the Sonar condition means for a head the project's CI never analyses. Two shapes fit the existing vocabulary: `read_open_issues` returns a distinct status for "this head is never analysed because the project's CI skips it" (the mirror of the `stale_analysis` carry-forward, but with no analysed revision to license), or the lane treats a head whose own footprint rule classifies it as not built as `not_applicable` at the Sonar key.
2. Until then, state in the lane's § 7 whether a `configured` project with an `analysis_revision_unavailable` read is a blocker for a docs-only plan, or an operator decision with the count written `unknown`.
3. If the answer is "still a blocker", say what a documents-only plan is expected to do instead of stopping with an open PR — the lane has no other exit.

## Not asked

No change to the dismissal rule, to the operator's control of dismissals, or to the read's fail-closed behaviour on a head that IS analysed.
