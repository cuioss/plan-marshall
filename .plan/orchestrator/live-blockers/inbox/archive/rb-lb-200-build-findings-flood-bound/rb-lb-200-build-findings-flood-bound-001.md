envelope_version=1
sender_type=plan
sender_id=rb-lb-200-build-findings-flood-bound
epic=live-blockers
kind=landing
created=2026-12-08T05:59:08Z
revision=1
amended=2026-12-08T06:00:19Z

# Landing — PLAN-LB-200: bound the build-findings ingest and add a bulk resolve

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-200-build-findings-flood-bound
epic=live-blockers
pr=#2113
merge_state=open
cleanup_owed=true
deliverables_total=3
deliverables_done=3
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2247
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:n/a
unresolved_review_threads=0
review_body_findings_total=1
review_body_findings_handled=1
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

The run stopped before the merge on the operator's selection (`Stop; leave the PR open`). The PR is open and unmerged; cleanup is owed.

## 1. Deliverables

D1 — bounding stage between parse and store. Persona: implementer. Tests: `test/plan-marshall/build-pyproject/test_build_findings_bound.py`.
- Identical issues (same type, normalised signature, location) collapse into one finding with an `occurrence_count` — **met**, order `test-first`; test `test_duplicate_issues_collapse_to_one_finding_carrying_the_occurrence_count` (plus whitespace, single, distinct-location, distinct-type variants); failing run `cc012ebf`, log `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-06-230347.log` (12 failed / 4 passed); commit `5069b8c3d`.
- Per-producer-and-command cap stops the store and writes ONE summary naming the suppressed count and why — **met**, order `test-first`; `test_over_cap_stores_the_cap_and_one_summary_naming_the_suppression` + `test_the_cap_bounds_each_run_not_the_store`; failing run `cc012ebf`, same log; commit `5069b8c3d`.
- Producer-mismatch check accounts for grouped and capped issues, never reporting a mismatch for a bound it applied — **met**, order `test-first`; `TestProducerMismatchAccountsForTheBound` (no mismatch over-cap or collapsed; a rejected store call still mismatches); failing run `cc012ebf`, same log; commit `5069b8c3d`.
- Consumer-visible fields and edges (occurrence count, suppressed count; empty / single / duplicate / exactly-at-cap / over-cap) — **met**, order `test-first`; `TestCollapseIdenticalIssues` + `TestPerProducerAndCommandCap` (the empty edge in `test_store_zero_issues`); failing run `cc012ebf`, same log; commit `5069b8c3d`.
- Refinements found in review, each verified by its test: fold-in accumulation across runs, the pre-field default of one, the unwritable-accumulation failure branch, summary type/severity inheritance with its tie rule, the suppressed-set identity, the current-run refresh on a fold, the atomic+locked store writes, and the routed single-writer — commits `bd3eaebc3`, `9f88b124e`, `216209945`, `222ae0e23`, `f2c63dd1b`, `497f27e22`, `c02547fca`.

D2 — bulk-resolve verb on `manage-findings`. Persona: implementer. Tests: `test/plan-marshall/manage-findings/test_findings_store_bulk_resolve.py`.
- Selects pending findings by producer and category (and type), takes the resolution and its detail, reports the resolved count beside the population so a zero says which case it is — **met**, order `test-first`; `TestBulkResolveSelection`, `TestBulkResolvePopulation`, `TestBulkResolveCli`; failing run `cc012ebf`, log `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-06-230511.log` (13 failed); commit `6f2b16e32`.
- Refuses an empty selector; never resolves another producer's or category's finding — **met**, order `test-first`; `TestBulkResolveRefusals` + `test_resolves_only_pending_findings_of_the_named_producer_and_category`; failing run `cc012ebf`, same log; commit `6f2b16e32`. Later review added `redundant_resolution`, exact-value matching, `corrupt_files`, `rejected_count` and the partial-write behaviour, all tested (`222ae0e23`, `497f27e22`, `f2c63dd1b`).

D3 — tests and documentation. Persona: module-tester.
- Both verbs tested, the `manage-findings` SKILL.md invocation entry present, the build-wrapper cap documented (and cross-referenced from the maven/gradle/npm wrappers) — **met**, order `test-first` (the tests were written and seen red at `cc012ebf` before any implementation commit; the docs landed with them); failing runs `cc012ebf` (both logs above); commits `6f3dc6f4d`, `436edbaa8`, plus the doc updates in the review commits.
- Standing constraints: the cap and the collapse rule are stated once (`BUILD_FINDINGS_STORE_CAP`, `BUILD_FINDINGS_CAP_RULE`) and read by the tests; the bulk resolve is a new verb on the existing script (no new script) and follows the argument-naming standard (a canonical-form row is added); the bound is visible in the returned TOON and in the stored summary; every existing verb and store field stays readable — **met**, order `test-first` for the TOON-visibility and constant-reading tests (red at `cc012ebf`), suite-level for the unchanged surfaces (the store-state roster derives the Shape-A population and includes `bulk_resolve_findings`).

Per-head test runs: filtered `module-tests` at `436edbaa8` (roster 136), `9f88b124e`, `216209945`, `c02547fca` (67–81 tests in the bound suite), and full `verify` green at `f2c63dd1b` (35,215), `497f27e22` (35,215), `c02547fca` (35,218); full `module-tests` green at `9f88b124e` (35,191). CI `verify` green on the final head `c02547fca` (after one re-run for a 300s teardown timeout in an untouched executor test).

## 2. Personas and skills

Personas applied: implementer (D1, D2), module-tester (D3), code-reviewer (all four self-review rounds and every review-comment triage), plus the doc lens when editing standards. Domain skills loaded per the spec for every deliverable: `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-plugin-development:plugin-architecture`. Skills added for surface drift: none — the change stayed in `plan-marshall` (script-shared, manage-findings, build wrappers' docs, tools-file-ops).

## 3. Hypotheses

- "The store function and the bulk-resolve verb belong in `_findings_core.py` and `manage-findings.py`" — **confirmed**: `add_finding` and `resolve_findings_by_type` are in `_findings_core.py`, the CLI handlers in `manage-findings.py`.
- "The build-store tests sit in `test_build_findings_store.py` and the resolve tests in `test_findings_store_resolve_findings_by_type.py`" — **confirmed**, both files exist and were used.
- Verify-first clause — settled: the store carried `reobserved_count` (a CROSS-call re-detection counter the short-circuit guard reads, documented at `manage-findings/standards/jsonl-format.md`), but no within-run occurrence field and no producer-and-category index. The new fields extend that record (`occurrence_count`, `suppressed_count`, `suppressed_types`, `dedup_key`) and the bulk resolve reuses the store scan rather than a second index.

## 4. Findings

Four CodeRabbit reviews produced 24 inline threads and 4 review bodies: round 1 (8 threads), round 2 (9), round 3 (5), round 4 (2), plus the body-level items (structured-field roster, concurrent accumulation, mixed partial-write test, changed-overflow test). Every finding was fixed and every thread answered with the fixing commit and resolved; two early replies were corrected with a follow-up after they named the wrong thread's fix. The round-1 fix of real note: two pre-existing mocks still returned the old 3-tuple store result, so `cmd_run_common` raised into its broad handler and those tests stayed green while the path they name aborted — corrected, and the relevant `[:3]` assertions were strengthened with bound assertions rather than left relaxed.

Self-review: 4 rounds (the fourth authorised by the operator past the lane's 3-round cap); round 4 reported **nothing open**. The self-review caught the same 3-tuple defect and several others before the bot did.

## 5. Reviewers

| Reviewer | Class | Reviews on this PR | Head reviewed | Refusals / silences |
|---|---|---|---|---|
| coderabbit | required, quota-limited, review_complete_after_handling | 5 qualifying reviews (formal review with commit id) on `216209945`, `222ae0e23`, `f2c63dd1b`, `497f27e22`, `c02547fca` | current head `c02547fca` | one re-trigger refused ("already reviewed the last commit"); the escalated `@coderabbitai full review` was accepted |
| sourcery | optional, quota-limited | none | — | quota refusal at 05:44Z: "10,000 reviewed lines for this month; reviews resume 8 December 2026" |

Standing review authorization: not needed — the required reviewer's review is on the current head.

## 6. Operator questions

1. "The self-review has used its 3 automatic rounds. Round 3 closed every should-fix; its two remaining nits plus a narrowed assertion are now fixed and committed (216209945) but not re-reviewed. How should I proceed?" Options: run a fourth review round (Recommended) / proceed with budget-exhausted / stop. **Selected: run a fourth review round.**
2. "Merge gate is blocked by one resolved thread (PRRT_kwDOQ3xasM7AexUQ, _build_shared.py:525): CodeRabbit's 07:22 comment says the overflow-summary identity concern remains, but its own later annotation says '✅ Addressed in commit f2c63dd' and its latest review of the current head calls that concern addressed and rates the PR 'Minimal · safe to merge'… How should I proceed?" Options: stop and leave the PR open / accept the stale read and merge / resume reviews and wait. **Selected: stop; leave the PR open.**

No free-text operator messages were sent.

## 7. Rule check

- **Guard:** `present` on this harness (opencode). The run's own session `ses_db26cafe7ffezO6OqbFcGPtSK9` has two refusals in `.plan/temp/guard.log`: `R1` for a heredoc attempt (`call_6d37a1f124b74b66a1f920ab`) and `R5` for a mistyped `execute-call` (`call_00_j3qlciv9xisaslhvdkkg22n1`); both were retried in the correct form and no workaround was used. One further file-copy attempt was refused by `R2` while staging the amendment (`cp`), then done with the Write tool.
- **Own actions the guard does not cover:** two read-class shell file operations — `tail -n 30 <build log>` and `grep -n -A 30 <build log>`, both inspecting build result logs. These are violations of the Shell rule and are reported as such.
- **Spec read:** `spec_source=ledger_worktree`; no `spec_differ` marker was reported (the main copy was either identical or absent).
- **executor-skew:** `not_applicable` (source checkout; the lane text maps this checkout's own scripts).
- Git: every commit carries exactly the resolved trailer; no stash, restore, rebase or force-push; the branch was pushed normally. No merge was performed.
- Build gate: quality-gate green on the final head; the full `verify` was green locally on the final tree; CI `verify` green on the final head.

## 8. Build server

Setup preflight: **down** (reason `unreachable`). The daemon came up mid-run; every build before that ran with `mechanism=in_process_fallback` and reason `unreachable`, and every build after it was submitted with `mechanism=daemon_longpoll` — **12 daemon builds** (4 filtered suites, 4 quality-gates, 3 verifies, 1 jsonl suite), the rest in-process. The exact in-process count was not reconciled: the shared `NO_PLAN` build-results directory also holds the review sub-agent's runs. Two routed verifies returned a live `running` status at their bound and were re-attached by job id (`build_server wait`), both reaching success; there was one bound expiry (`timeout`, `timeout_used_seconds=1820`, explicit) on an early in-process verify, continued with the split form. No killed job, no launch fault, no `directory_busy`.

## 9. Residue

- PR #2113 is **open and unmerged** at `c02547fca` (operator's stop). The branch `fix/lb-200-build-findings-flood-bound` and its worktree remain — the owed cleanup.
- The merge gate's only refusal is `thread_concern_remains` on resolved thread `PRRT_kwDOQ3xasM7AexUQ`: the bot's last separate comment (07:22, before the fix) says the concern remains, while its own annotation on the finding says "✅ Addressed in commit f2c63dd" and its final review of the head calls it addressed. To settle it: trigger `@coderabbitai review` once its allowance renews (its re-trigger was refused as "already reviewed the last commit"), then re-run `runbook_lane review-gate`.
- CodeRabbit's automatic reviews are paused on this branch after the many commits (`@coderabbitai resume` re-enables them).
- Sourcery has no review and is quota-limited until 2026-12-08 (optional, not gating).
- The local build server is up; earlier fallbacks were recorded per build.
- `inbox landing-check` reports this landing **incomplete** with `missing_keys=[total_tokens]`: this plan-less run recorded no metrics, and the check rejects `unknown` at that key even though the payload spec defines `unknown` as the zero-phases-measured answer. The figure is genuinely unmeasured, not omitted.
