envelope_version=1
sender_type=plan
sender_id=rb-lb-211-review-and-skill-evidence-gaps-in-the-lane
epic=live-blockers
kind=landing
created=2026-12-16T17:49:25Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-211-review-and-skill-evidence-gaps-in-the-lane
epic=live-blockers
pr=#2146
merge_state=merged
cleanup_owed=false
deliverables_total=4
deliverables_done=4
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high,muse-ember-1.1-free/max
effort=unknown
plugin_version=0.1
executor_version=0.1.2266
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present — one guard-log line for this run's session tree (`.plan/temp/guard.log:1341`, an R1 shell-chaining refusal of my own probe command; section 7 below).

## 1. Deliverables

All four deliverables met as written; every test evidence line also appears in the PR body's **Test evidence** section (where a later reader checks the order after the branch is gone). Failing-run evidence for the D1–D3 new-behaviour tests: the test-first run at base `3476aa269` with the new tests uncommitted in the worktree, log `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-15-210129.log` (the run hit its learned 780s bound at 97%; the new-behaviour tests are recorded FAILED there). Order `test-first` below is that failing-then-passing evidence; `none` marks preserved behaviour asserted by control tests.

- **D1 — in-place bot discharge — met.** `test_an_edited_in_place_acknowledgement_discharges_a_resolved_thread` — order `test-first` — failing run `3476aa269`+tests `python-2026-12-15-210129.log` — commits `2a1f720c2` (+ follow-ups `4a5aaa09e`, `9fbb741c9`, `3a7745256`, `23d2e28a5`, `6e10d7197`). Edge tests: edited-in-place ack discharged (met, `test-first`), later bot comment without marker unchanged (met, `none`), restated defect answered by human/lane remains (met, `none`), thread with no bot comment carries no concern (met, `none`), marker appended after ack remains (met, `test-first`). Consumer fields `merge_allowed`, `reason` and the `threads` concern rows asserted.
- **D2 — post-resolution bot comment — met (spec minimum path).** `test_fetch_findings_reports_a_bot_reply_in_a_resolved_thread_with_no_resolution_time` — order `test-first` — failing run `3476aa269`+tests `python-2026-12-15-210129.log` — commits `6e430da32` (+ `4a5aaa09e`, `6e10d7197`). The current provider payload carries no thread resolution time (see Hypotheses), so per the spec's `(or, at minimum, reported in the result as a skipped follow-up with its comment id)` clause a bot reply in a resolved thread is reported in `post_resolution_followups` with comment id and `post_resolution_followup_limit` (that it cannot be placed and may pre-date the resolution), and counted as a survivor so `covered_clean` cannot stand beside it. The filing branch (`thread_resolved_at` vs posted stamp, complete ISO stamps required) and its refusal-stage classification are implemented and covered: `test_fetch_findings_files_a_bot_reply_posted_after_the_thread_resolution_time` (met, `test-first`), `test_fetch_findings_classifies_a_post_resolution_refusal_as_a_refusal_not_a_finding` (met, `test-first`), human reply after resolution and bot opening comment before resolution stay noise: `test_fetch_findings_keeps_a_human_reply_after_resolution_as_noise`, `test_fetch_findings_keeps_a_bot_opening_comment_before_resolution_as_noise` (met, `test-first`).
- **D3 — global skills — met.** `test_resolve_reports_global_skills_named_in_standing_constraints`, `test_a_bare_name_beside_a_qualified_global_skill_resolves_in_the_lane_bundle`, `test_a_wrapped_global_skill_bullet_probes_its_continuation_line` — order `test-first` — failing run `3476aa269`+tests `python-2026-12-15-210129.log` — commits `de177e179` (+ `4a5aaa09e`, `3a7745256`, `6e10d7197`). Edges: resolvable + unresolvable global skill stops `named_skill_not_found` with both outcomes (`test_resolve_fails_closed_on_an_unresolvable_global_skill_and_states_both_outcomes`, met, `test-first`); no declaration carries no rows and no stop (`test_resolve_with_no_global_skill_declaration_carries_no_rows_and_no_stop`, met, `none`); prose mention not probed; wrapped continuation and continuation-only declaration probed (`test_a_global_skill_declared_only_on_a_continuation_line_is_probed`, met, `test-first`); indented next-section heading ends the section (`test_an_indented_next_section_heading_ends_the_standing_constraints`, met, `test-first`); fenced example heading does not shadow (`test_a_fenced_example_heading_does_not_shadow_the_real_standing_constraints`, met, `test-first`).
- **D4 — coverage and SKILL statements — met.** Each behaviour above carries a matched control differing in the one variable; assertions read verdict rows and stored findings, not only counts. No pre-existing test assertion was removed or relaxed (all test diffs are additions). `runbook-lane/SKILL.md` states the recognised form, the `global-skill:` progress record, the resume reconciliation and the in-place discharge reading beside their probes (`test_the_lane_skill_states_the_global_skill_form_and_its_progress_record`, `test_the_lane_skill_states_the_in_place_discharge_reading`, both met, `test-first`).

Per-head test runs (module-tests at pushed heads; `test-compile` is not published by this project): `4a5aaa09e` 30,343 tests (`.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-16-220253.log`); `9fbb741c9` 30,343 (`python-2026-12-16-221514.log`); `c67b2bb2a` 30,401 (`python-2026-12-16-123942.log`); `3a7745256` 30,344 (`python-2026-12-16-025247.log`); `23d2e28a5` 30,344 (`python-2026-12-16-071124.log`); `6e10d7197` 30,403 (`python-2026-12-16-132737.log`); `444fd1c6c` 30,419 (`python-2026-12-16-144019.log`); `22a6c4059` 30,419 (`python-2026-12-16-161817.log`). Every pushed head also passed CI `verify/verify` (`9fbb741c9` run 49663068566; `c67b2bb2a` run 49800702767; `3a7745256` run 49705264451 after reruns; `23d2e28a5` run 49741420438; `6e10d7197` run 49807319883; `444fd1c6c` run 49826123836 after a rerun; `22a6c4059` run 49848104704).

## 2. Personas and skills

- Setup/resolve, hypothesis confirmation, implementation of D1–D3 and fixes: `persona-implementer` (plus its quality ref `plan-marshall:ref-code-quality`); D4 tests and review-round test additions: `persona-module-tester` (with `pm-dev-python:pytest-testing`); self-review rounds 1–3 and PR-comment triage: `persona-code-reviewer`; all loaded as standards only per the lane.
- Per deliverable declared skills (from `resolve`): D1, D2, D3 — `plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture` (persona `implementer`); D4 — `plan-marshall:ref-code-quality, pm-dev-python:pytest-testing` (persona `module-tester`). All were checked present and loaded before their deliverable's work.
- Surface drift: `skills added: none beyond the already-loaded set — the touched module is plan-marshall/script-shared (marketplace/bundles/plan-marshall/skills/script-shared/scripts/spec_skills.py, not named in the Expected Surface); the project's `skill_domains` configure general-dev (plan-marshall, always_on), python (pm-dev-python, `**/*.py`) and plan-marshall-plugin-dev (pm-plugin-development, always_on), whose skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core` and `pm-plugin-development:plugin-script-architecture` were already loaded for D1–D3`, reason: `spec_skills.py` was edited for D3 and D1.

## 3. Hypotheses

- HYPOTHESIS 1 ("the Sourcery original comment matched a concern marker because its defect wording contains one — confirm/refute at outline … the matching marker was not identified"): **confirmed for the mechanism, specific marker not identified.** `_thread_concern_remains` tested the whole lower-cased last-bot body against `_CONCERN_REMAINS_MARKERS` (`marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py` at base, `_thread_concern_remains` and `_CONCERN_REMAINS_MARKERS`); no consumer payload exists in the checkout to name the matched marker. Fixed by positional discharge (D1).
- HYPOTHESIS 2 ("the provider's comment payload carries a usable `updated_at` and the thread's resolution time"): **`updated_at` confirmed, resolution time refuted.** `github_ops.py` (`fetch_pr_comments_data`) sets `created_at`/`updated_at` on every record; the review-thread query (`github_ops.py` `REVIEW_THREADS_QUERY` / `_THREAD_NODE_FIELDS`) selects `isResolved` only and no `resolvedAt`/`resolvedBy`/resolution timestamp exists in the tree. D2 therefore implements the filing branch behind `thread_resolved_at` and reports unplaceable bot replies with the stated limit for the real payload.

## 4. Findings

Self-review (sub-agent, `persona-code-reviewer`, report-only; 3 rounds):
- Round 1: F1 reported follow-up left `covered_clean` possible → fixed `4a5aaa09e`; F4 negation window read only the immediate predecessor → fixed; F5 wrapped `Skills:` continuation dropped → fixed; F7 unmatched controls/docstring → fixed; F8 global-missing check masked deliverable miss → fixed; F9 timestamp comparison unvalidated → fixed; F2 (filing unreachable with this provider) and F3 (unplaceable reported replies) accepted per spec verify-first fallback, limit text states replies may pre-date resolution.
- Round 2: F1/F7/F8/F9 confirmed fixed; N1 same-statement false veto accepted (fail-closed); N2a line-wrap negation, N2b greedy prose continuation, N3 survivor-over-`unreachable` precedence (pre-existing), N4 stale zero-state docstring → N2a/N2b/N4 fixed `9fbb741c9`, N3 accepted (pre-existing, non-clean state).
- Round 3: `open: none` — self-review clear; accepted residuals recorded (F2, F3, N1, N3).

CodeRabbit (required; 3 reviews on record):
- Review 1 (2026-12-16T02:50:36Z on `9fbb741c9`): inline negation-after-acknowledgement → fixed `3a7745256`; inline fenced-heading selection → fixed `3a7745256`; architecture resume re-load → fixed `3a7745256`; architecture quoted-acknowledgement text → answered (spec-settled D1 positional contract) in PR comment 7757635635; architecture report-only follow-up handoff → answered (D2 producer-result contract per spec verify-first fallback) in 7757635635.
- Review 2 (2026-12-16T07:08:38Z on `3a7745256`): Major withdrawal after a genuine acknowledgement → fixed `23d2e28a5`; Minor resume with older/reconstructed record → fixed `23d2e28a5`; re-raised quoted-ack and follow-up handoff → already answered in 7762403982.
- Review 3 (2026-12-16T12:59:43Z on `c67b2bb2a`, the merged-main head): inline complete-SHA token → fixed `6e10d7197`; inline Unicode apostrophes → fixed `6e10d7197`; inline continuation-only Skills declaration → fixed `6e10d7197`; inline indented next-section heading → fixed `6e10d7197` (all four threads replied and resolved); architecture withdrawal after an intervening statement → fixed `6e10d7197`; architecture resume historical rows vs current resolve → fixed `6e10d7197`; quoted-acknowledgement text and report-only follow-up handoff → answered in 7772298724.
- All 6 inline review threads are replied to with commits and resolved (`unresolved_review_threads=0`, `review_body_findings_total=0`, `review_body_findings_handled=0` at merge head `22a6c4059`).

CI: the known flaky `test_the_printed_command_recovers_the_executor` timed out (>300s) under CI load at `3a7745256` (twice; rerun passed on third attempt) and at `444fd1c6c` (rerun passed); it passes locally at the same heads. Disposition: rerun, recorded.

## 5. Reviewers

- **coderabbit** (required; `quota_limited=true`, `review_complete_after_handling=true`): triggers, all posted as PR comments via `ci pr reply`: `@coderabbitai review` at 2026-12-15T22:26:33Z → refused on quota (next included 29 min); 2026-12-16T00:24:48Z → refused (next 14 min); 02:42:27Z → **reviewed** at 02:50:36Z on `9fbb741c9` (COMMENTED, 2 inline threads + architecture findings); 07:03:55Z → **reviewed** at 07:08:38Z on `3a7745256` (COMMENTED, architecture findings); 07:40:27Z escalated `@coderabbitai full review` → quota refusal at 07:40:33Z (next 23 min; 90-minute policy wait); 09:11:59Z → refused 09:12:14Z (next 28 min); 10:42:37Z → refused 10:42:47Z (next 1 min). Subsequent push-triggered bot notices (13:25Z, 14:57Z) were quota notices, not lane triggers. A third review landed at 2026-12-16T12:59:43Z on `c67b2bb2a` (COMMENTED; 4 inline threads + architecture findings; findings dispositioned above). Its last review covers head `c67b2bb2a`, **not** the merged head `22a6c4059`; a qualifying review is on record and `review_complete_after_handling` covers the currency demand. Its architecture finding about `review-gate` `thread_concern_remains` on three resolved threads whose bot comments quote the marker phrase "still applies" was left as the known gate state and overridden by operator selection (section 6).
- **sourcery** (optional; `quota_limited=true`): trigger `@sourcery-ai review` at 2026-12-15T22:26:45Z → refused on quota (free open-source lines exhausted until 2027-01-01), no review; optional, does not gate.

## 6. Operator questions

Question-tool calls, in order:
1. "Review-gate block" (PR #2146 at head `23d2e28a5`; review-gate `thread_concern_remains` on the bot's own quoted marker; coderabbit last reviewed `9fbb741c9`, complete-after-handling) — options {Re-trigger CodeRabbit (Recommended), Stop unmerged}; selected **"Re-trigger CodeRabbit (Recommended)"**.
2. "PR #2146 at head 23d2e28a5… review-gate merge_allowed=false (thread_concern_remains on resolved thread PRRT_kwDOQ3xasM7ExMwh; coderabbit last reviewed 9fbb741c9)" — options {Merge overriding the gate, Wait and re-trigger CodeRabbit, Stop unmerged}; selected **"Merge overriding the gate"**.
3. "Reach: head moved PR #2146" (selection was at `23d2e28a5`; merge head `6e10d7197`; production code + docs + tests moved via origin/main merge and review-fix commit) — options {Merge overriding the gate, Wait and re-trigger CodeRabbit, Stop unmerged}; first ask was dismissed (no answer), re-asked; selected **"Merge overriding the gate"**.
4. "Reach again: head moved" (selection at `6e10d7197`; merge head `444fd1c6c`; moved paths incl. `github_pr.py`, `ci_complete_precondition.py`, docs/tests/uv.lock) — options {Merge overriding the gate, Wait and re-trigger CodeRabbit, Stop unmerged}; selected **"Merge overriding the gate"**.
5. "Reach again: ledger moved main" (selection at `444fd1c6c`; merge head `22a6c4059`; 9 ledger paths incl. 3 `.json` files) — options {Merge overriding the gate, Wait and re-trigger CodeRabbit, Stop unmerged}; selected **"Merge overriding the gate"**.

Free-text operator messages (not selections): "retry with current model" (model switch recorded), "Ignore CodeRabiit, continue with merge and finalize" (treated as free text; put to the question tool as call 2), "re-ask" (question was re-asked as call 3).

## 7. Rule check

- **Guard:** `guard: present` on this harness (`opencode`); guard log `.plan/temp/guard.log`. Lines for this run's session tree (`ses_d84829f86ffew6X6q4RJOpVWkS` plus sub-agent `ses_d844dbe7fffeQ6xFblveEvtGOs`): **one** line, line 1341 — the run's own probe command `python3 .plan/execute-tool 2>/dev/null; true` was refused by rule R1 (shell chaining). No other guard line; no shell file-operation line; sub-agent had none. The refusal was a mis-typed probe, not a workaround; the command was not retried. Counts from the log alone are labelled as such.
- **Rule bends taken with operator selection:** merge proceeded on PR #2146 with `review-gate` `merge_allowed=false` (`thread_concern_remains` on 3 resolved threads whose bot comments quote "still applies") and with the required reviewer's last review on `c67b2bb2a`, not the merge head — each on an explicit question-tool selection naming the exact gap and head (section 6, calls 2, 3, 4, 5). `review_complete_after_handling` and a qualifying review on record satisfied the reviewer currency condition; the unresolved gate condition was overridden only by those selections.
- **Spec read facts:** `resolve` read the spec from `spec_source: ledger_worktree`; no `spec_differ` marker was reported.
- **Executor-skew verdict:** `not_applicable` (source checkout; executor 0.1.2266); recorded, never asked about.
- **Model/effort stamp:** landing-time resolve reports `model: deepseek-v4.1-flash/high,muse-ember-1.1-free/max`, `effort: unknown`; the switch from the initial `muse-ember-1.1-free/max` to `deepseek-v4.1-flash/high` during the run is recorded in the progress file; the two-element stamp is that model list kept per the landing stamp form.

## 8. Build server

- Setup preflight: `down` (reason `unreachable`); the build daemon stayed unreachable through the run.
- Per-mechanism build count: `in_process_fallback` — every build (each `quality-gate`, `module-tests`, and targeted test run) resolved `requested=auto, resolved=in_process, mechanism=in_process_fallback, reason=unreachable`; `daemon_longpoll` 0.
- Fallbacks: every build degraded to in-process for `unreachable`. The red test-first `module-tests` run hit the learned 780s bound (`timeout`, `timeout_source=learned`) at 97%; subsequent full runs passed explicit `--timeout 2245` (or default routing with 1715s learned value) and recorded `success`. One targeted filter expression with unquoted `or` failed as an argparse rejection (build-failed, not a test failure) and was re-run with a quoted filter. No `killed` job.
- No `runtime_stamp_reason` was carried by resolve.

## 9. Residue

- Accepted residuals (recorded at self-review rounds 2–3): D2's filing branch is unreachable with the current GitHub payload (report-only path plus stated limit is the spec's verify-first fallback); unplaceable reported replies may pre-date resolution; N1 fail-closed same-statement negation false-veto; N3 survivor-over-`unreachable` precedence (pre-existing). `review-gate` still reports `thread_concern_remains` on three resolved threads because the bot's own finding comments quote the marker phrase; the merge was authorized by the operator selections in section 6.
- CodeRabbit has not reviewed the merged head `22a6c4059` (quota-limited; `review_complete_after_handling` exemption and qualifying review on record). Sourcery (optional) refused on quota until 2027-01-01.
- Repair of the two CI reruns for the flaky executor-recovery test and the `uv.lock` build churn (reverted from file edits in the worktree) are unreported elsewhere; build logs are in `.plan/local/plans/NO_PLAN/build-results/plan-marshall/`.
- The PR was enqueued and merged by the platform merge queue; the branch and remote ref were pruned and the main checkout switched-and-pulled to `8a843ff` (cleanup done; no base worktree existed, so `cleanup_owed=false`).
