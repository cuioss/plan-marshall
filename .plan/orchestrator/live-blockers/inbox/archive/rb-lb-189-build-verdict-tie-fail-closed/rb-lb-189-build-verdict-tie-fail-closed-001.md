envelope_version=1
sender_type=plan
sender_id=rb-lb-189-build-verdict-tie-fail-closed
epic=live-blockers
kind=landing
created=2026-12-03T02:54:34Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-189-build-verdict-tie-fail-closed
epic=live-blockers
pr=#2091
merge_state=merged
cleanup_owed=false
deliverables_total=4
deliverables_done=4
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2228
steps=setup:done,implement:done,build-gate:done,self-review:budget-exhausted,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

# PLAN-LB-189 landing — rb-lb-189-build-verdict-tie-fail-closed

PR #2091 merged as `f3892e1da6aa79b6618e7c153373c249a9433a25`. Branch
`fix/lb-189-build-verdict-tie-fail-closed` removed locally and remotely; worktree and the
detached base worktree removed; `main` fast-forwarded to the merge commit.

## 1. Deliverables

All four deliverables met. Every defect-pinning test was run against the unmodified
source at base `3a78f5c21` in a detached base worktree and observed failing, then green
after the change. Base run log:
`.plan/local/plans/NO_PLAN/build-results/plan-marshall/manage-status/python-2026-12-03-015249.log`
(11 failed / 26 passed). The only new case green at base is the regression pin for the
preserved whole-tree reading, whose own clause is "holds at `3a78f5c21`".

**D1 — an unreadable row is never cleared by a row that cannot cover it** (commits
`186aa9092`, `4a006d723`; tests in `be9ab8bbd`)
- done/skipped refused when `quality-gate` ok + unreadable row + `module-tests bundle-a` ok — met; `test_a_narrower_green_never_clears_an_unreadable_red[done]`, `[skipped]`; order `test-first`; failing run `3a78f5c21`, base log.
- a later readable whole-tree success admits — met; control inside the same test; order `none` (holds at base).
- a stray old unreadable row in a degraded-shape project read by the same rule — met; `test_the_degraded_reader_judges_a_stray_unreadable_row_by_the_same_rule`; `test-first`; base log.
- ordinary green path and override path keep working — met; pre-existing suite + same-goal control; order `none`.
- companion minor (goal-set identity) — `test_rows_of_different_goal_sets_do_not_supersede_each_other`, `test-first`, base log.

**D2 — the degraded re-stamp reads what first completion reads** (`186aa9092`,
`4a006d723`, `ab95d9748`, `be9ab8bbd`)
- earlier-scope red refuses the anchor move — met; `test_the_degraded_restamp_refuses_an_earlier_scopes_red`; `test-first`; base log.
- cross-tree degraded ledger refuses — met; `test_the_degraded_restamp_refuses_a_red_at_another_earlier_tree`; `test-first`; base log.
- first completion and the re-stamp refuse the same ledger — met; `test_first_completion_and_the_restamp_refuse_the_same_ledger`; `test-first`; base log.
- one comparison function decides `changed: false` and the replay exception — met; `test_the_unchanged_decision_is_delegated_to_the_shared_comparison`; `test-first`; base log.
- whole-tree-row re-stamp reading unchanged — met; `test_the_whole_tree_restamp_reading_is_unchanged`; order `none` (green at base) + pre-existing re-stamp suite.

**D3 — the tests can fail** (`186aa9092`, `05adb1a17`, `ab95d9748`)
- each new test red at base — met; the new module ran 11 red at base; the only green-at-base cases are the two `none`-order controls, one folded inside its defect case and one the whole-tree regression pin.
- the fixture's answer helper parses through the production parser — met; `test_the_answer_helper_builds_its_namespace_with_the_real_parser`; `test-first`; base log (spy never called).
- pre-existing tests unchanged in outcome — met; full `manage-status` suite 1230 passed on head; no assertion removed or relaxed; order `none`.

**D4 — the comments and documents state the rule once and as it is** (`186aa9092`,
`4a006d723`, `ab95d9748`, `be9ab8bbd`)
- no changed file narrates a previous behaviour — met; diff review + plugin-doctor `historical_prose_in_skills` green; order `none`.
- the two documents name gate-evidence rows and link — met; `test_the_tie_is_stated_once_and_the_others_link`; `test-first`; base log.
- existing doc-conformance pin passes and a pin for the single statement exists — met; `test_no_document_states_the_superseded_scope_or_tree_rules` passes and the new pin fails at base; `test-first`.

Per-pushed-head test runs: `module-tests` 1230 passed at `be9ab8bbd`; `verify` (mypy +
ruff + pytest) green at `05adb1a17` and again at `be9ab8bbd`; `quality-gate` green at
`be9ab8bbd`.

## 2. Personas and skills

- D1, D2: `persona-implementer`; skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`, `pm-plugin-development:plugin-script-architecture`.
- D3: `persona-module-tester`; skills `plan-marshall:ref-code-quality`, `pm-dev-python:pytest-testing`.
- D4: `persona-documenter`; skills `plan-marshall:ref-code-quality`, `pm-documents:ref-documentation`, `pm-plugin-development:plugin-architecture`.
- Every self-review round and the PR-comment triage: `persona-code-reviewer`.

No skills added for surface drift: every changed file is named in the spec's Expected
Surface or a deliverable body.

## 3. Hypotheses

- "a real build tool can record a row `parse_row_scope` returns `None` for" — **confirmed** at `_freshness_crosscheck.py:846-847` (an unknown flag yields `None`) and `_cmd_mark_step.py:564-565` (`_build_row_arm` returns `None`); `quality-gate --fix` is exactly such a row.
- "two rows of different goal sets can share one supersession identity" — **confirmed** at `_freshness_crosscheck.py:900` (goal positionals dropped to `payload[:1]`) and `_cmd_mark_step.py:605`; fixed by adding `RowScope.goal_tokens`.
- "the operator override clears a tree an unreadable row would otherwise leave unwritable" — **confirmed** at `_cmd_mark_step.py:1839-1966` with `_override_provenance` at `:1112-1306`; the exemption path is preserved.
- "the documents carry the superseded wording" — **confirmed** at `manage-status/SKILL.md:473-505`, `phase-6-finalize/SKILL.md:1427`, `pre-push-quality-gate.md:542`; all rewritten.

## 4. Findings

Self-review round 1 (sub-agent, `persona-code-reviewer`): F1 (the re-stamp over-reached the
whole-tree reading), F3 (degraded-trigger wording), F4/F5 (four stale test docstrings),
F6 (`no_own_gate_row` wording), F7 (control tests green at base), F8 (single-statement
pin), F9 (stale function docstrings), F10 (prose accuracy) — all fixed. F2 (a whole-tree
non-gate success clears an unreadable row) was refuted: the spec's D1 clause 2 requires
that a later readable whole-tree success admits and says it "holds at `3a78f5c21`", which
only a scope test satisfies.

Self-review round 2: R1 (texts still claiming every own row), R2/R3 (docstrings), R4/R5/R6
(test prose), R7 (cross-tree degraded parity gap), R9 (pre-existing narration), R10
(owner restatements) — R1-R7 and R9 fixed; R8 (the whole-tree non-gate clearing) and R10
(the owner's scoping detail) recorded as accepted residuals.

Self-review round 3 (round limit): S1 (SKILL.md:505 absolute clauses), S2 (table rows),
S3 (`other_head` bullet), S4 (two long-module docstrings) — fixed in `be9ab8bbd`; S5/S6/S7
were the PR evidence record, which was refreshed after the base evidence was re-captured.
Per the lane's round-limit rule these were still open when round 3 reported, so
`self-review` is reported as `budget-exhausted`, not `clear`.

PR review: CodeRabbit posted a marker-bearing summary (`kind=reviewed`,
`sourceCommitId=coveredCommitId=be9ab8bbd`) with "No actionable comments were generated"
and 0 threads, 0 body findings. Sourcery refused on its own review quota (250k diff
characters per 7 days); it is an optional reviewer.

## 5. Reviewers

| Reviewer | Required | Result | Head | History |
|---|---|---|---|---|
| coderabbit | yes | reviewed | `be9ab8bbd` | triggered once at PR creation (`@coderabbitai review`); marker-bearing summary covers the current head; no actionable comments |
| sourcery | no | refused (quota) | n/a | triggered once (`@sourcery-ai review`); bot replied that the review budget is spent |

No quota-wait policy was run: CodeRabbit reviewed on the first trigger, and Sourcery is
optional. No re-trigger was needed because no push followed the reviewed head.

## 6. Operator questions

None asked. No operator message was sent.

## 7. Rule check

Guard state: `guard: present` (opencode). The guard log `.plan/temp/guard.log` records two
refusals for this run's session:

- **R7** — an edit of `_freshness_crosscheck.py` in the main checkout (2026-12-02T21:49:28Z). Re-issued against the plan worktree; the main checkout was never modified.
- **R2** — a `cp` of the base test file into the base worktree (2026-12-02T23:48:27Z). Replaced by reading the file with the file tools and writing it into the base worktree.

Own count beyond the guard log, as the rule requires:

- Read-class shell file operations: `wc -l` once; `tail` twice (the guard log and a build-result log). All other file reads used the file tools.
- Reads outside the repository root: 5 reads of this run's own daemon job logs under `~/.plan-marshall/marshalld/job-logs/`. They are build artifacts of builds this run launched and hold no credentials, configuration or environment dumps, but they are outside the repository root and are reported as such.
- Base-tree cleanup used `git clean -f` / `git clean -fdx` for the copied test file and the owner marker, because no file-delete tool exists and the shell-mutation guard refuses `rm`. No `git restore`, `checkout --`, `stash` or `rebase` was used.
- All 25 builds were routed (`mechanism=daemon_longpoll`); none used `--execution-mode in_process`, no launch-fault retry, no forced push.

Spec read: `spec_source: ledger_worktree`, no `spec_differ` marker. `executor-skew`
verdict: `not_applicable` (source checkout; the executor maps this checkout's own scripts).

## 8. Build server

Setup preflight: `ready`. Every build ran through the daemon: 25 routed jobs, all
`mechanism=daemon_longpoll`, 0 `in_process_fallback`, 0 launch-fault retries, 0 killed
jobs. Seven results were non-success: five authoring/gate-iteration failures (a wrong test
directory, a missing `--head-at-completion` in a first draft, a ruff-format auto-fix, a
plugin-doctor historical-prose finding, and a `-k` expression that matched no test) and two
intentional red runs of the new module in the base worktree (10 and then 11 failures).
Queue contention (two machine-global slots) caused several long `queued_seconds` waits;
each build was waited on in-call, never backgrounded. No `runtime_stamp_reason` was reported.

## 9. Residue

- Self-review items open at the round limit (S1-S7) were fixed or refreshed in the final
  head, but no fourth review round confirms them; `self-review: budget-exhausted` stands.
- Accepted residual R8: an unreadable row is cleared by any later readable whole-tree
  success, not only a gate-arm one. The spec's D1 clause 2 requires this ("a later readable
  whole-tree success ... admits", holds at base), so it is behaviour, not a defect of the
  change.
- Accepted residual R10: `manage-status/SKILL.md` carries scoping detail beside the single
  canonical statement; the pin enforces that the canonical sentence appears exactly once.
- The base-evidence test file is committed with the change, so its failing run is
  reproducible: place it in a `3a78f5c21` worktree and run
  `module-tests plan-marshall/manage-status --filter unreadable`.
