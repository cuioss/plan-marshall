# Landing Analysis: PLAN-LB-179 — A required bot's quota wait has its own budget and one cap across replacement PRs, and an account-scoped refusal goes straight to the operator

epic: live-blockers
workstream: WS-05
pr: #2055 (merge `7c5cb1bd0cafbcb76679a2c10113733a8b016d34`, merge queue, 43 files, +2160 −448)

> Landing record for one shipped plan. Source: inbox message `rb-lb-179-review-quota-wait-budget-001` (landing-check `complete: true`, no missing key). The lane's report is a lead; the PR state, the merge commit and the merged code were read independently below.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. The wait budget | shipped-modified | `await` rounds are admitted against `{source}#await` through the existing `loop-back admit` / `grant` verbs (`_cmd_loop_back.py:259`), `mark-step-done` persists the cause (`_cmd_mark_step.py`), `phase-6-finalize` item 7b picks the budget and ceiling and renders a refusal prompt per cause (`phase-6-finalize/SKILL.md:1687-1692`, `1725-1737`). Modified against the spec: the work was done at the `phase-6-finalize` admit site (item 7b), not at `automatic-review/SKILL.md`, which holds no admit call, and a new config knob `max_wait_iterations` was added (`_config_defaults.py:1264`) where the spec said to add no counter. |
| 2. The cap across replacement PRs | shipped-as-specified | The ledger is `attempts_by_plan`; release keeps `plan_id` (`merge_lock.py:941-948`); a takeover carries the whole ledger (`merge_lock.py:883`); `check` publishes `attempts_for_plan`. One migration gap, L3-1. |
| 3. The account-scoped refusal | shipped-modified | The only `close_and_reopen` return is guarded by the account scope (`github_re_review.py:1116-1122`); the scope is a new axis `refusal_quota_scope_patterns` / `refusal_quota_scope` (`_github_pr.py:957-959`); the spec's verify-first (c) found no existing classification to reuse. Modified: the spec's title says "straight to the operator", the code lets the elapsed claim's window be waited out first (L1-3). |
| 4. Tests pin it | shipped-as-specified | Six probes plus per-deliverable tests (`test/plan-marshall/test_lb179_wait_budget_and_plan_cap_probes.py` and the files the diff names). One probe does not cover the incident path (L2-2). |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, the `orchestrator.analyze` surface, `[DISPATCH]` recorded at the resolve). Reason for its own leaf: every full-ship landing gets one, because reading 43 changed files of merged code is the depth the dispatch rule exists for. The leaf returned 27 findings and 10 conformance rows. The orchestrator re-read the points marked below at their `file:line` in the checkout at the merge commit; reading is by reading only, no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: 43 files across five skills, a ledger migration and a cause-keyed budget store, none of which the lane's report can vouch for.
- **Verdict:** layer 1 findings (2 major, 1 minor); layer 2 findings (3 minor); layer 3 findings (8 minor, no blocker, no major).

**Re-read by the orchestrator at file:line (held):** L1-1 (`phase-6-finalize/SKILL.md:2039` and the diff hunk showing the fixed source `wait-region-unified-triage` unchanged except for `--cause fix`; `automatic-review/SKILL.md:1569-1571`), L1-2 (`_config_defaults.py:1257-1264`, `automatic-review/SKILL.md:1571`), L1-3 and the item 7b admit site (`phase-6-finalize/SKILL.md:1691-1692`), L1-4, the account guard (`github_re_review.py:1116-1122`), the migration (`merge_lock.py:746-763`), claim, takeover and release (`merge_lock.py:860-950`), the plan-id guard (`merge_lock.py:2759`), admit (`_cmd_loop_back.py:228-284`), the stale-cause echo (`_cmd_mark_step.py:1224`, `1323`), the scope default (`_github_pr.py:957-959`), the contradictory prose (`automatic-review/SKILL.md:516-520`, `591-598`, `715-722`), the stat (43 files, 2160 insertions, 448 deletions), the boundedness reading (`_cmd_loop_back.py:266-267`). **Not re-read, recorded as unverified leads:** that the parent had no scope classification (L1-5, only the post-merge side was re-read), the `mark-step-done` cause validation at `_cmd_mark_step.py:973-986`, that `manage-status.py` carries no `quota_scope`, and that admit and grant write status without a lock (L3-6; the `_load_entry` / `_store_entry` bodies were not opened).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | The spec's HYPOTHESIS that a wait loop-back and a fix loop-back are admitted under the same source today. At the parent the fix rounds of the unified triage already ran under the fixed source `wait-region-unified-triage`, and `automatic-review` recorded only Branch C loop-backs (participation waits and UNKNOWN-gate retries), so the `plan-marshall:automatic-review` budget the incident exhausted never held a fix round. The premise that waits starved fix-and-recheck rounds does not hold. | checked | refutes | `phase-6-finalize/SKILL.md:2039`, `automatic-review/SKILL.md:1569-1571` |
| L1-2 | D1's outcome ("waiting on an external quota is bounded by its own budget and its own operator question"). `automatic-review` records every Branch C loop-back as `await`, the wait ceiling defaults to 3, so the incident (four wait loop-backs, ceiling 3) still refuses round 4 and still needs an operator grant. The key name, the prompt text and a separately tunable knob changed; the halt did not. | checked | refutes | `_config_defaults.py:1264`, `automatic-review/SKILL.md:1571` |
| L1-3 | The spec contradicts itself: D1 tells the outline to read "the admit call sites in `automatic-review/SKILL.md`" while its own OBSERVED label says that file holds no `loop_back_budgets` reference. The only step admit site is `phase-6-finalize` item 7b, which the spec declared adjacent and read-only (and named as item 7a). The lane's edit there was required. | checked | refutes | `phase-6-finalize/SKILL.md:1691` |
| L1-4 | The spec's HYPOTHESIS that the rate-window counter is keyed by PR number. | checked | confirms | `merge_lock.py:866` (parent: `attempts_by_pr`) |
| L1-5 | Verify-first (c): the parent cause axis separated size from quota, not account from per-PR scope; nothing existed to reuse. | checked | confirms | `_github_pr.py:957` |
| L1-6 | The spec title and D3 say an account-scoped refusal "goes straight to the operator"; the Done-when only requires "does not take close-and-reopen". The code displaces only the elapsed-claim arm, so the quota is claimed and waited out for one full window before it escalates. The Done-when is met, "straight" is not. | checked | refutes | `github_re_review.py:1116-1122`, `automatic-review/SKILL.md:591-594` |

**Layer 1 verdict:** findings — 6 recorded (2 major, 1 minor, 1 minor, 2 confirming). No corpus verdict is persisted: PLAN-LB-179 is a landed spec and no longer belongs to the staged corpus, so `corpus set-verdict` has no claim to address; the verdicts stay in this report.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `_cmd_loop_back.py:259`, `_cmd_mark_step.py:973-986` (not re-read), `phase-6-finalize/SKILL.md:1687-1737` | `test_loop_back_admit.py`, `test_mark_step_done_loop_back_cause.py`, `test_loop_back_wait_budget_contract.py` | L2-1 | checked |
| 2 | `merge_lock.py:866-892`, `941-948` | `test_merge_lock_rate_window_plan_key.py`, the ledger suite | none | checked |
| 3 | `github_re_review.py:1116-1122`, `_github_pr.py:957` | `test_account_scoped_quota_recovery.py` | none | checked |
| 4 | `test_lb179_wait_budget_and_plan_cap_probes.py:67-81` | the probes | L2-2 | checked |

- **L2-1 (minor).** Changed lines no deliverable explains: the `is_valid_plan_id` guard on every rate-window action including release and wait (`merge_lock.py:2759`); `bot_registry.LITERAL_NOTICE_FIELDS` and `test_structural_refusal_cap.py`, a review-round fix for the Sourcery cap; the "corroboration, not ratio" rewording of the cap comparison in three documents (visible in the `phase-6-finalize` diff at the structural-refusal prompt); and `phase-6-finalize/SKILL.md:1696`, which reverses a documented rule ("the admitted round is not spent" becomes "the round is already spent"). The new `max_wait_iterations` knob explains the `manage-config`, `marshall-steward` and `plan-marshall` standards edits, but it is a new config surface where the spec said to add no counter.
- **L2-2 (minor).** `test_lb179_probe_a_wait_round_does_not_spend_the_fix_budget` admits three `await` rounds and then one `fix` round on a source that never recorded a fix round (`probe:71-81`). It proves the two keys are isolated and does not touch the incident path (L1-2). At the base tree the probes failed with `KeyError: 'cause'` (a missing field, the lane's own PR table), so the base-tree failure shows the verb lacked the flag, not that a wait spent a fix round.
- **Lane claims the diff bears out:** 43 files, +2160 −448, nothing under `.plan/`. **Not shown by reading:** the lane's 5-of-6 failing and 6-of-6 passing probe runs and their job ids.

**Layer 2 verdict:** findings — 2 minor, 1 not shown by reading.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `merge_lock.py:746-763` | a RELEASED legacy rate-window record (holder `''`, no `plan_id`) at upgrade time; the recovery releases between attempts, so this is the normal in-flight state | `plan_id` resolves to `None`, nothing is seeded, and that plan gets a fresh cap once. A legacy ledger also seeds only the record's own PR entry (`:758-759`), so counts the same plan spent on earlier PR numbers are dropped, which contradicts the function's own docstring. The effect is a one-time cap reset, never a double count. The test `test_a_released_pre_ledger_record_charges_no_plan` pins this as intended. | minor |
| L3-2 | `github_re_review.py` scope read, `_github_pr.py:957-959` | a CodeRabbit "Rate limit exceeded" notice recognised only by the structural fallback | scope is classified only from the registry's literals, so it defaults to `per_pr` and takes close-and-reopen, while `coderabbit.md:488` says that bot's quota notices are account-scoped. When the wording drifts, the code fails open toward the recovery D3 removes. | minor |
| L3-3 | `automatic-review/SKILL.md:1571` | the UNKNOWN-verdict gate retry and the 5-execute participation-gap target ("requiring fix-task re-execution") | both are recorded as `await`, so a fix-bearing round spends the wait budget. This is the reverse leak of what D1 removes, and it is wider than D1's stated scope. | minor |
| L3-4 | `_cmd_loop_back.py:266` | a dispatcher passing the wrong ceiling for the cause | admit trusts the caller's `--ceiling` for either cause. Nothing binds `await` to `max_wait_iterations` or `fix` to `max_iterations`; the pairing is prose only (`phase-6-finalize/SKILL.md:1692`). A grant extends the key its own `--cause` names, so a grant cannot raise the other budget. | minor |
| L3-5 | `_cmd_mark_step.py:1323` | an outcome change on a legacy `loop_back` record that carries no cause | the payload echoes `previous_loop_back_cause: None` while the idempotence comparison (`:1224`) and the firing trail normalise the same absence to `fix`. Cosmetic. | minor |
| L3-6 | `automatic-review/SKILL.md:597` against `:520` and `:715-722`; `:516` against `:594` | an operator reading the Branch 1 text | Branch 1 says the post-release pass "posts the bot's ordinary trigger and then claims the window, so the wait is armed", where the `trigger_stale_notice` row and arm say that claim does not hand the wait back; the table says `escalate_not_awaitable` means "do not await" where Branch 1's account case offers "Wait another" as productive. | minor |
| L3-7 | `phase-6-finalize/SKILL.md:1630` against `:1499` | the dispatcher routing the "Wait another" prompt | the text routes on `class_not_awaitable`, an inner selector reason the envelope does not publish (the same diff states it does not), so the dispatcher cannot read it. | minor |
| L3-8 | `phase-6-finalize/SKILL.md:770` | the first wait round of a step | the `{iteration}` rule picks the budget key "from the persisted `loop_back_cause`", but the dispatcher forwards `{iteration}` before the step records its cause, so on round 1 which key is read is left open. | minor |

The bounded-wait constraint holds by reading: admit refuses past ceiling plus granted and grants come only from the operator (`_cmd_loop_back.py:266-267`); the `rate_window_await` re-dispatch spends no loop-back round but is bounded by the per-plan attempt cap (`merge_lock.py:866-876`), the claim expiry and the operator-gated "Wait another". Claim, takeover and release mutate inside `rmw_json` and carry `plan_id` and the ledger (`merge_lock.py:883`, `941-948`); no reset, double count or lost update was found on those paths.

**Layer 3 not shown by reading:** L3-9: whether a pre-existing `marshal.json` without the field resolves `max_wait_iterations` to 3 for the `--ceiling` item 7b needs; L3-10: whether any consumer branches on the new `renewed` versus `claimed` verdict for a same-plan claim on a replacement PR (`merge_lock.py:895-898`); L3-11: residual readers of `attempts_for_pr`, `attempts_by_pr`, or code iterating `loop_back_budgets` that would mishandle a `{source}#await` key (the leaf could not search content); L3-12: concurrency of the status writers (admit and grant read and write status without `rmw_json`, which predates this change).

**Layer 3 verdict:** findings — 8 minor (L3-1 to L3-8), not shown by reading — 4.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Commit Trailer | assistant commits end with the plan-marshall trailer | conforms | the squash message ends with it; the second co-author line is GitHub's human co-author |
| CLAUDE.md § Commit Trailer | PR bodies carry no attribution footer | conforms | PR #2055 body ends with the CodeRabbit summary |
| CLAUDE.md § Documentation Standards | current state only, no transitional narrative | deviates | `automatic-review/SKILL.md:1050` ("that is why the selector now refuses"); `github_re_review.py:1114` ("the observed cycle of four PR numbers and three escalations") |
| Spec standing constraints | no change under `.plan/orchestrator/`; a required bot is never demoted | conforms | the diff lists no `.plan` path and no `required_bots` reclassification |
| ref-code-quality § Naming and documentation accuracy | no two statements in one document contradict | deviates | L3-6 |
| ref-code-quality § Contract and doc drift | code matches the rule its governing document states | deviates | L3-2 |
| ref-code-quality § Error handling and fail-closed | a migration must not report a clean fresh budget for state it could not attribute | deviates | L3-1 |
| ref-code-quality § Test quality | a test can fail for the defect it is named for | deviates | L2-2 |
| pm-dev-python:python-core | type hints and Google docstrings on public functions; no broad except | conforms | the read hunks |
| ref-code-quality § Resource lifecycle | read-modify-write of shared state under a lock or atomic replace | not_shown_by_reading | L3-12 |

## Metrics and Anomalies

- Tokens: `total_tokens=0` is the measured subset only (a plan-less lane writes no phase metrics), recorded as unobserved, not as a zero.
- Harness `opencode`, model `deepseek-v4.1-flash/high`, effort `high`, executor 0.1.2183 (`not_applicable`, source checkout). Tests at the merge head: 34577 (the lane's own figure; the PR body names 34500 at the candidate head). Not re-run.
- Anomalies: the plan's base-evidence worktree is still on disk (`cleanup_owed=true`, see Follow-Ups). The guard fired R1 ×3, R2 ×1, R7 ×1 and each was re-issued the sanctioned way; the lane also reports read-class shell file operations beyond the guard (`tail` on build logs ×3, `git status --porcelain` ×2, `git worktree list`, `wc -l`) and one shell redirect, which it counts as violations of the no-shell-file-operations rule. One operator question on the `uv.lock` rebase blocker, superseded by a free-text correction ("This should already be on main. REbase"); nothing committed for the lock.

## Routing and Merge Behavior

- Review: CodeRabbit (required) refused on quota three times (01:37Z, 03:41Z, 05:13Z), each waited at least 90 minutes, one escalated trigger, then reviewed; Sourcery (optional) refused structurally on the 150k-character diff ceiling and was never demoted. **Re-read against the provider (`review-gate` at analysis time):** `unresolved_review_threads` 0, as claimed; `review_body_findings_total` 17, as claimed. `review_body_findings_handled` is the number the provider cannot reproduce: the lane's progress file records 10 `finding:` dispositions (inline-1 to inline-7 and outside-diff-1 to outside-diff-3, all at `66707bf41`), the other 7 rest on the narrative's commit list, so **7 of 17 are not re-verified**, and that is not recorded as a difference. The gate's own `merge_allowed: false` (`body_findings_undisposed`) reads the provider alone and cannot see the lane's dispositions; the PR had merged, and the verdict is not read as a contradiction of the landing.
- CI/merge: merged through the queue (`merge_group` run 46276303667, success), parent `3a1c454ed` (the previous ledger land). PR state `merged`, merge commit `7c5cb1bd0` re-read through the CI abstraction.
- Sonar: `sonar_open_new_issues=n/a`, the project has none.
- Collision: none reported against a running plan (the lane names none and the analysis found none); the ledger landings keep advancing `main` under a long lane run (the lane's note), which the queue re-tested.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-179 --status shipped`
- [x] row `pr` stamped — `2055`
- [x] row `landing` stamped — `landings/PLAN-LB-179.md`
- [x] row `plan_marshall_plan_id` stamped — `rb-lb-179-review-quota-wait-budget`
- [x] epic.md narrative reconciled against the queue rows
- [x] defects and watches opened (below)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated
- [x] row and spec archived as a pair after the stamps (interim practice until PLAN-LB-183 ships), then `compact`

## Follow-Ups

- **Operator decision (layer 1, major, unstaged):** the incident D1 was written for still halts. With defaults, four wait loop-backs against a wait ceiling of 3 refuse round 4 and need an operator grant (L1-2), and the premise that waits starved fix rounds does not hold at the parent (L1-1). What the plan did deliver is the cause-keyed store, a separately tunable `max_wait_iterations`, a per-cause prompt and grant remedy, the per-plan cap and the account-scope rule. Whether to stage a correction (raise the wait default, or take participation waits out of the loop-back budget) is the operator's call; none is staged.
- **Layer-3 minors L3-1 to L3-8** are reported at once and not fixed inline. The ones worth a plan are L3-2 (fail-open scope classification) and L3-3 (a fix-bearing round on the wait budget), both of which touch `automatic-review/SKILL.md` and `github_re_review.py` and so belong behind PLAN-LB-180 and PLAN-LB-181, under the module-grouping ruling. L3-1, L3-4 to L3-8 stay as digests in `epic.md`.
- **Watch, `cleanup_owed`:** the base-evidence worktree `.plan/local/worktrees/lb-179-review-quota-wait-budget-base` (detached at `5ad617abd`) holds a modified `uv.lock` and an untracked probe copy and cannot be removed without force. Retire it once removed.
- **PLAN-LB-180** sat behind this plan. Its spec edits Branch 5 of `automatic-review/SKILL.md`, which 179 changed (Branch 5 now accepts only a per-PR or unobserved scope), so its claims are re-grounded before its emit.
- **Owed:** `/apply-changes` and harness sync for the new `max_wait_iterations` knob and the changed skills.
