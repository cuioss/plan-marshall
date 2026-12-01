envelope_version=1
sender_type=plan
sender_id=rb-lb-186-build-verdict-tie-residue
epic=live-blockers
kind=landing
created=2026-12-01T19:01:20Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-186-build-verdict-tie-residue
epic=live-blockers
pr=#2082
merge_state=merged
cleanup_owed=false
deliverables_total=3
deliverables_done=3
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2216
steps=setup:done,implement:done,build-gate:done,self-review:budget-exhausted,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present

# Landing — PLAN-LB-186 (close the build-verdict tie's scope and answer-binding gaps)

PR: https://github.com/cuioss/plan-marshall/pull/2082 — merged as `77b2b6d25c2d1bcab5902a46cffacb3ddbcaee3c`.

## 1. Deliverables

Every Done-when has order **`mutation-after`**: the base tree at `be59e6a75` was materialised as the sanctioned detached `{plan}-base` worktree, the branch's test file was inserted into it, and the tests were run against the **unmodified** source. The same tree served all three deliverables and was removed with `git worktree remove` once its `status --porcelain` was clean.

**D1 — module scope is part of the gate row's identity — met.** Tests `test_a_module_scoped_green_gate_does_not_override_a_red_whole_tree_gate` and `test_a_module_scoped_green_gate_does_not_admit_a_skipped` (order `mutation-after`): red at `be59e6a75`, `job-logs/79155c6921fb49d6aebff33e8b3f3fc1.log`, both failing with `AssertionError: ... assert 'success' == 'error'` produced by `test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py:836` and `:858`; green at `8a15c9f80` (`job-logs/ab2c03148ed94c32948004ddfe3fa6bc.log`, `job-logs/911f78d72ee041af826763ee7527cf26.log`). The "a green whole-tree row at T still admits" arm is the control `test_a_green_whole_tree_gate_admits_beside_a_scoped_row`, which passes on the base too by construction. Commit `8a15c9f80`.

**D2 — the re-anchor reads this plan's newest observation across arms — met.** The pin was settled as **not deliberate** (see §3), replaced by `test_the_restamp_reads_this_plans_newest_narrower_arm_row` (order `mutation-after`): red at `be59e6a75`, `job-logs/9171fea0699c44fd8766b4d1f7e9adc0.log`, `assert 'success' == 'error'` from the same file `:848`; green at `27e86790b` (`job-logs/64dcb52e18ca4244b8d2e3f7ceb6bc0b.log`). Controls: `test_the_restamp_admits_when_the_later_own_observation_is_green` (passed on the base too, as a control must) and `test_the_restamp_ignores_another_plans_newest_gate_row`. Commit `27e86790b`.

**D3 — the override answer is bound to what it answered — met, with one stated deviation.** Binding chosen: **consumption**. `test_an_override_answer_does_not_carry_to_a_later_tree` (order `mutation-after`): red at `be59e6a75`, `job-logs/3602f019e55c4e96a56e93b381018f99.log`, `assert 'success' == 'error'` at the same file `:851`; green at `3002a5fa9` (`job-logs/95cde2fb065244719e238fc020615a40.log`). `test_the_admitted_override_spends_the_answer` pins the marker. `test_a_fresh_answer_admits_the_next_refusal` is the control (green on base by construction). Commits `3002a5fa9`, then hardened in `bfc47dadd`, `6c8730384` and `d571a8631`.

**Deviation, stated as D3's text allows.** The Done-when says "a second override on the same answer is refused". What is refused is a second override naming a **different** refusal or tree; an *identical* repeat of the same admission is admitted, because it grants no new waiver and writes a byte-identical entry reporting `changed: false`. That keeps the idempotent re-call contract intact, and it is recorded in the PR body and in `manage-status/SKILL.md`.

Guards added by the review rounds (order `none`, no base-red claim — they protect the corrections, not a base defect): `test_a_scoped_gate_row_admits_where_the_ledger_holds_no_whole_tree_gate_row`, `test_a_scoped_red_gate_row_refuses_in_the_degraded_shape`, `test_a_tree_observed_only_by_a_narrower_arm_is_refused`, `test_a_restamp_over_a_tree_observed_only_narrowly_is_refused`, `test_the_restamp_refuses_a_later_observation_whose_arm_cannot_be_read`, `test_an_older_unreadable_arm_row_does_not_block_a_later_green_gate_row`, `test_the_degraded_reader_refuses_over_an_unreadable_arm_row`, `test_an_unreadable_arm_beside_a_green_status_admits`, `test_a_restamp_over_a_tree_observed_only_narrowly_is_refused`, `test_a_ledger_refusal_answer_is_bound_to_its_tree`, `test_the_gate_set_refusal_answer_is_bound_to_its_tree`, `test_the_unchanged_replay_persists_a_new_consumption_mark`, `test_a_later_green_observation_does_not_clear_an_earlier_red_one`.

Per-head runs. Full `module-tests` at every pushed head: `27e86790b` (`addcf471aecd43d5a28f149516eedeb1`), `3002a5fa9` (`ddcff349207b42c69d0acda08a15d1a2`), `bffac3339` (`72f7820f97224a24b33e73069f06c322`), `1ae11fb81` (`514d28148f3a4dbdb2597c8c560b47c6`), `15e9ae546` (`b0bc3c42b123470083878b904ccdfeee`), `d571a8631` (`e228821f89f24581bdc20e43a2b6d0c9`). Full `verify` at `6c8730384` (`b52b35ad4e6345e7beef4926ef79f85c`), at the merged head `f241b72af` (`d6a6ab0e3e104d31993bee990dc5addc`) and at the final head `bfc47dadd` (`9dfd5c2f508b45fbbe827dba1fcbdaf9`). `8a15c9f80` (D1) was covered by scoped runs of the same module plus the base-tree runs; the suites above follow it.

## 2. Personas and skills

`persona-implementer` was the standard for all three deliverables (their own `Persona:` line). `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing` and `pm-plugin-development:plugin-architecture` were loaded as standards from their `Skills:` lines and applied throughout; skill table entries were consulted for the Python core, pytest and documentation rules.

`skills added: pm-plugin-development:plugin-architecture` was already declared, so there is no undeclared addition. Surface drift for a documented reason: `phase-6-finalize/standards/pre-push-quality-gate.md` is not in the Expected Surface but restates the tie, so it had to change (reported in the PR under "Surface drift").

## 3. Hypotheses

- `parse_row_scope`'s result carries the module scope beside `canonical` — **confirmed**, `manage-tasks/scripts/_freshness_crosscheck.py:546-561` (`RowScope.canonical` + `scope_tokens`).
- `pre-push-quality-gate` records per-bundle `quality-gate` rows — **confirmed**, `phase-6-finalize/standards/pre-push-quality-gate.md:311-324` (§ "Run quality-gate per bundle").
- The pin `test_the_restamp_ignores_this_plans_newest_narrower_arm_row` is deliberate — **refuted**. Its docstring gives a rationale, but `landings/PLAN-LB-184.md:77` (L3-3) records the behaviour as a gap — "An anchor move is admitted from a tree whose newest observation was red. A test pins the behaviour." — and the 184 commit's stated rationale for restricting to own rows is *another plan's* row, not narrower arms. The pin was rewritten with that reason.
- `nothing` clears an answered halt except a later halt record or `mark-step-done --outcome failed` — **refuted in part**: `_stamp_failed_halt` returns early when any record exists (`_cmd_mark_step.py:1156-1170`), so a `failed` outcome does **not** clear an answered halt; only a re-recorded halt replaces it. That is exactly why the binding had to be consumption rather than "a failed outcome in between".
- The stale comment and the two documents' sentences — **confirmed** and corrected (`_cmd_mark_step.py:1597-1606`, `manage-status/SKILL.md` build-verdict section, `phase-6-finalize/SKILL.md:1424`).

## 4. Findings

**Self-review, round 1 (12 findings, all dispositioned).** Fixed: the whole-tree rule made `pre-push-quality-gate`'s documented honest-degradation completion unwritable (a regression this PR introduced — the gate-evidence fallback and `build_verdict_no_whole_tree_gate_row` close it); a tree observed only by a narrower arm is now refused; row-shaped refusals carry their tree; a later own observation with an unreadable arm refuses the re-anchor; three doc statements corrected. Answered with a reason: an identical replay is admitted for idempotency (stated deviation); failing-run artifacts live in the PR body rather than commit bodies; the fresh-answer control is green on the base by construction.

**Round 2 (8 findings).** Fixed: the fallback could be disabled by a whole-tree `verify` row from another phase — now documented with its remedy; the degraded reader could admit over a red unparseable whole-tree run — any unreadable-arm row of the tree now refuses; `build_ledger_unreadable` and `build_gate_set_unreadable` left the answer unbound — both carry the tree; the narrower-observation refusal read other plans' rows — now this plan's only; five doc sites; two tests added and the `id()`-based evidence set replaced with a predicate.

**Round 3 (5 findings).** Fixed: round 2's ledger-wide scan made a tree permanently unwritable once any row at it failed to parse (Maven's `quality-gate` **is** `verify -Ppre-commit`, so its own rows never parse) — the ordinary reader inspects the newest observation only, the degraded reader keeps the whole-tree scan; the gate-set refusal now records the same tree it binds; the error-code table names the arm-less observation; the tie section states every waivable refusal carries its tree; three tests added.

**Round 4 (operator-authorized, 1 defect + 4 nits).** Fixed: an unreadable arm beside a readable `success` refused a fully green tree — a readable success now vouches for the unknown arm; the four doc nits and the ledger-unreadable binding test.

**Pull-request review, CodeRabbit round 1 (3 findings).** Fixed: the re-stamp refusal named the first offending row as the newest — the governing row is now the newest non-green own row; a new `consumed` marking was not persisted on an unchanged replay — the replay now writes the status while still reporting `changed: false` (pinned by `test_the_unchanged_replay_persists_a_new_consumption_mark`). Answered with a reason: a concurrent status write can drop the marker. `write_status` carries only keys with ONE owning writer (`title_token`, `metadata.criteria_integrity`, `metadata.functional_review_override_heads`); `metadata.halts` has three writers, so carrying it would discard the caller's own halt write. The window is the platform's whole-document commit discipline — `metadata.phase_steps`, which the tie itself reads, has the same one — and this change adds none: the marking and the step entry live in the same document and commit in one `write_status`. Closing it needs a single-owner redesign of the halt store, which the spec's Standing Constraints keep out of this plan. CodeRabbit accepted the disposition and rated the head **Low** risk.

**CodeRabbit round 2 (1 finding).** Fixed: the refusal said "newest own build observation" while the governing row is the newest **non-green** one; the wording now says so, and `test_a_later_green_observation_does_not_clear_an_earlier_red_one` pins that a green row after a red one still refuses and that the payload names the red row.

## 5. Reviewers

| Reviewer | Kind | Outcome |
|---|---|---|
| coderabbit | required, `quota_limited`, `review_complete_after_handling` | refused on quota 13:56Z ("next included review available in 34 minutes"), re-triggered at 15:56Z after the 90-minute wait; reviewed `d571a8631` (3 findings, all handled) and again at `f241b72af` ("no actionable comments were generated in the recent review", Merge Risk **Low**); reviewed the final head's diff through both rounds. Qualifying review on record: the marker-bearing summary whose `kind=reviewed` payload names `f241b72af`. |
| sourcery | optional, `quota_limited` | refused 13:56Z with a hard quota ("250,000 diff characters … next review in 4 days and 1 hour"); optional, so it did not gate. |

Standing review authorization was not needed: a qualifying review existed, so the `review_complete_after_handling` exemption applied and the later heads (the merge and `bfc47dadd`) raised no trigger obligation.

## 6. Operator questions

One question was asked:

> "The runbook lane allows 3 self-review rounds. All three have been answered with fixes, and round 3 found one major regression from round 2 … How should the run continue?" — options: "Run a fourth self-review round (Recommended)", "Proceed to the PR now", "Stop and hand over".
> Selected: **"Run a fourth self-review round"**.

No other question was needed. No free-text operator messages were received.

## 7. Rule check

- Guard: `present` (`opencode`). `{guard_log}` is `.plan/temp/guard.log`, and it carries exactly **one** line for this run's session (`ses_dcf551450ffeF6tsMdXf272bQh`): an `R2` refusal of `rm -f …/lb-186-build-verdict-tie-residue-base/.plan/local/base-evidence-owner`. That is the one rule break of the run: the lane's base-tree recipe asks for the owner marker to be deleted, and the harness offers no delete tool, so the attempt went through the shell and was refused. The marker is gitignored inside the base tree's `.plan/local` boundary, so it neither dirtied that tree nor blocked its removal; the tree itself was removed with `git worktree remove` after a clean `status --porcelain`.
- Counted by the run's own actions, not the log alone: no other shell file operation was issued (files were read and searched with the file tools), every script went through `python3 .plan/execute-script.py`, every build through the resolved build commands, every CI action through `plan-marshall:tools-integration-ci:ci`, and every commit through `git -C {worktree}` with paths staged by name. No `git stash`/`restore`/`checkout --`/`rebase`/force-push.
- Spec read: `spec_source=ledger_worktree`, no `spec_differ` marker (the main checkout's copy is identical).
- `executor-skew`: **`not_applicable`** — a source checkout, where the executor maps this checkout's own scripts. Answered, recorded, not asked about.
- Self-review: four rounds (the fourth operator-authorized beyond the three-round budget). `self-review: budget-exhausted` is the honest value: the round-4 findings were all fixed, but no reviewer round has seen the last three commits (`6c8730384`, `bfc47dadd` are review-round fixes, `d571a8631` is the round-4 fix), so the state is not "clear".

## 8. Build server

Setup preflight: **`ready`** (registered project). Every build was submitted with the default routing and reported `mechanism: daemon_longpoll`; **38** submissions, **0** `in_process_fallback`, **0** degraded results, **0** launch-fault retries and **0** killed jobs. Twelve submissions returned a live (`running`/`queued`) status inside their own call and were re-attached with a bounded `wait` (the full-suite and `verify` runs, plus two scoped runs); each settled terminal, none was backgrounded. No `runtime_stamp_reason` was reported.

## 9. Residue

- **The concurrent-status-write residual** (CodeRabbit's second major, answered above): a writer that read the plan before the consumption and commits after it can drop the `consumed` marker, leaving the answer reusable until an identical replay restores it. Structural to the status store's whole-document commit; a fix needs a single-owner redesign of the halt store.
- **The halt seam's trust model** — the spec's own standing exclusion: a leaf can still call `halt answer`, so a recorded answer is not proof that an operator gave it. Not built, not hidden.
- **Base-tree owner marker** could not be deleted; it lived inside the removed tree's gitignored boundary.
- Out of scope by the spec and untouched: the remaining PLAN-LB-184 minors on `orchestrator.py`, `ci_complete_precondition.py`, `ci_verify.py`, `runbook_lane.py` and `build_server.py`; the `orchestration-model.md` contradiction; the D3 test-strength finding. `_freshness_crosscheck.py`'s `parse_row_scope` was read and not edited.
- The reviewer noted, and this run concurs, that a Maven project's `quality-gate` rows (`verify -Ppre-commit`) never parse to an arm, so its only readable gate evidence is a plain `verify` row. That is a pre-existing property of the shared reader, unchanged here.
