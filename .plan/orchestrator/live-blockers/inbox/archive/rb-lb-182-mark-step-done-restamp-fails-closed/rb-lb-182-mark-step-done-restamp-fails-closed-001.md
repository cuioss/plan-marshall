envelope_version=1
sender_type=plan
sender_id=rb-lb-182-mark-step-done-restamp-fails-closed
epic=live-blockers
kind=landing
created=2026-11-29T20:55:16Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-182-mark-step-done-restamp-fails-closed
epic=live-blockers
pr=#2061
merge_state=merged
cleanup_owed=false
deliverables_total=5
deliverables_done=5
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2183
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=5
review_body_findings_handled=5
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present (one R2 refusal, recorded below).

## 1. Deliverables

Base-sha evidence: a detached `lb-182-mark-step-done-restamp-fails-closed-base` worktree at `fe2f7a32b` with the plan's two test files copied in, module-tests run there, tree removed afterwards. Failing run: `fe2f7a32b`, 14 failed (all in the plan's test module), output identifier `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-11-29-100654.log`. One environment error in that run (`test_target_tree_foundational_skill_freshness.py`, a target-tree generation race) is in a different module and reproduces on the unmodified base sha.

| Deliverable | Done-when | Order | Test | Failing run | Verdict | Commit |
|---|---|---|---|---|---|---|
| D1 | re-stamp over a red newest row refuses | test-first | `test_a_restamp_over_a_red_newest_row_at_another_tree_is_refused`, `test_a_recorded_waiver_does_not_admit_a_red_newest_row_restamp` | fe2f7a32b, log above | met | 892f5266a |
| D1 | re-stamp over a green newest row is admitted (item-5f keeps working) | test-first | `test_a_restamp_of_a_recorded_done_moves_the_anchor_over_an_unbuilt_tree` (positive control, passes at base), `test_an_admitted_anchor_move_preserves_the_recorded_waiver` | fe2f7a32b, log above | met | 892f5266a |
| D1 | unreadable / status-less / hashless newest row refuses with its own code | test-first | `test_a_restamp_over_a_status_less_newest_row_is_refused`, `test_a_restamp_over_a_hashless_newest_row_is_refused` (hashless RED row) | fe2f7a32b, log above | met | 892f5266a |
| D1 | the comment states the rule the code enforces | none | n/a (comment) | n/a | met | 892f5266a |
| D2 | override without provenance refuses; with it is recorded | test-first | `test_an_override_without_operator_provenance_is_refused`, `test_an_override_with_only_one_provenance_half_is_refused`, `test_an_override_answer_that_is_not_the_option_label_is_refused`, `test_a_free_text_provenance_pair_is_refused`, `test_operator_override_admits_a_red_row_and_is_recorded` | fe2f7a32b, log above | met | c5d1da054, ef623efad |
| D3 | `skipped` held to the same tie | test-first | `test_skipped_over_a_red_build_row_is_refused_like_done`, positive control `test_skipped_over_a_green_build_row_is_recorded` | fe2f7a32b, log above | met | 892f5266a |
| D3 | hashless row is unknown, never an earlier green row | test-first | `test_a_restamp_over_a_hashless_newest_row_is_refused` | fe2f7a32b, log above | met | 892f5266a |
| D3 | `other_head` carries the log file | test-first | `test_the_other_head_diagnostic_carries_the_newest_rows_log_file` | fe2f7a32b, log above | met | 892f5266a |
| D4 | docs state what the code does | none | n/a (documentation: `manage-status/SKILL.md`, `phase-6-finalize/standards/pre-push-quality-gate.md`, `phase-6-finalize/SKILL.md`) | n/a | met | fe37976fb … ef623efad |
| D5 | every named case pinned with a positive control | test-first | the module above plus `test_the_strict_reader_turns_a_non_utf8_byte_into_a_coded_refusal`, `test_the_tolerant_reader_swallows_a_non_utf8_byte`, `test_the_strict_reader_refuses_a_torn_final_line`, `test_the_strict_reader_refuses_a_json_line_that_is_not_an_object`, `test_the_documented_override_label_matches_the_accepted_population` | fe2f7a32b, log above (the non-UTF-8 case fails there as a bare `UnicodeDecodeError`) | met | 892f5266a, d1c4f79b7, ef623efad |

Tests added after the base run (the free-text provenance pair, the non-gated override, the doc-label pin, the non-object JSON case) are review-round additions; the base-run clause rests on the single committed test file that was copied into the base tree, and the later additions are pinned by the green head runs.

Per-head test runs against pushed heads: module-tests `29493 passed, 7 skipped` at `892f5266a`; the full `verify` green at `c5d1da054`, `d1c4f79b7` and `3dad7eaa8`; after the base merge, quality-gate green and module-tests green at `bc7f419ec` (1132 s) and at `ef623efad` (917 s); CI `verify / verify` green on `3dad7eaa8` and `ef623efad`.

## 2. Personas and skills

- D1, D2, D3: `persona-implementer`; skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `plan-marshall:manage-status` (+ `plan-marshall:manage-change-ledger` on D1).
- D4: `persona-documenter`; skills `plan-marshall:ref-code-quality`, `pm-documents:ref-documentation`, `plan-marshall:manage-status`.
- D5: `persona-module-tester`; skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`.
- Every self-review round and every PR-comment triage used `persona-code-reviewer`.
- Surface drift: `build-server-client` (`build_server.py` comments, one test) — reason: the shared ledger reader's decode behaviour changed under it, so its claims and its latest-job recovery had to follow. No domain skill was added; the module ships no separate standards set.

## 3. Hypotheses

- The finalize dispatcher's real arm order produces the blocker's input at runtime — confirmed at the handler level (the base run records `done` for a re-stamped red newest row); the dispatcher's arm order itself was not run, as the spec's verify-at-outline clause allows.
- The merge-authorization override's provenance mechanism — confirmed: `--operator-answer` / `--override-label`, normalized-equal, persisted on the record (`_cmd_merge_authorization.py:130-205`).
- `skipped` at the push gate — confirmed: `_push_gate.py:109-121` passes on an absent or matching head and never reads a build verdict.
- Every in-repo caller of `--build-verdict-override` — confirmed and corrected (`manage-status/SKILL.md`, `pre-push-quality-gate.md`).

## 4. Findings

Self-review (5 rounds, `persona-code-reviewer`): 17 findings, 15 fixed, 2 declined with reasons (one of them later withdrawn by the reviewer as a deliberate contract). Round 5 reported nothing open → `self-review: clear`; the operator authorised a fourth round when the three-round limit was reached, and a fifth round confirmed the last two fixes.

CodeRabbit (5 inline findings, all resolved):
1. latest-job recovery used the tolerant reader — accepted, fixed `b040d0443`.
2. the documented override label was not tied to `BUILD_OVERRIDE_LABELS` — accepted; test added `b040d0443`, strengthened `ef623efad` after the bot's follow-up.
3. the item-5f re-anchor and a no-build re-fire are indistinguishable from the record — declined with reason (the spec's admission condition is exactly "stored done, no row for this tree, newest row green"); the bot accepted the decision and the residual is documented in `manage-status/SKILL.md`.
4. the strict reader skipped a torn line — accepted, fixed `b040d0443`.
5. the strict reader dropped a non-object JSON line — accepted, fixed `ef623efad`.

Sourcery (optional): refused on its own budget (250 000 diff characters per 7 days); optional, does not gate.

## 5. Reviewers

| Reviewer | Kind | Outcome | Head reviewed | Trigger / wait history |
|---|---|---|---|---|
| coderabbit | required, quota-limited, `review_complete_after_handling` | reviewed (`COMMENTED`, commit id on the review) | 3dad7eaa8 | triggered 13:24Z → refused (limit); re-triggered 15:33Z (≥90 min later) → refused; escalated `@coderabbitai full review` at 17:05Z (≥90 min later) → full review published 17:13Z; its findings handled at b040d0443 / ef623efad, so the review stands at every later head |
| sourcery | optional, quota-limited | refused | n/a | triggered 13:24Z → budget refusal (6 days) |

Standing review authorization was not needed: the qualifying review exists and every finding of it is handled, which is the `review_complete_after_handling` done-exemption.

## 6. Operator questions

1. "Self-review has used its 3 permitted rounds. Round 3 reported one blocking evidence gap and two editorial nits; all three are fixed in commit d1c4f79b7 and the full `verify` … is green on that tree, but no fourth round has confirmed the fixes. How should the run proceed?" Options: "Run a fourth round (Recommended)" / "Proceed as budget-exhausted". Selected: "Run a fourth round (Recommended)".

No free-text operator messages were received.

## 7. Rule check

- Guard: `present`. The guard log holds one line for this run's session — rule `R2`, the `cp` used to seed the base tree with the plan's test files (`2026-11-29T10:05:39Z`); the guard refused it and the run copied the files with Read/Write instead. No other refusal for this session; the restarted session added none.
- `executor-skew`: `not_applicable` (source checkout; the executor maps this checkout's own scripts). Recorded, not asked about.
- Spec read: `spec_source: ledger_worktree`, no `spec_differ` marker.
- Restarts: one server restart mid-run (during the review cycle); the lane text was re-read and the progress file was resumed from the review cycle.
- One shell-workaround attempt (the `cp` above) is the only rule friction; every other script call used the executor, every build the resolved canonicals, every CI action the `ci` abstraction.
- Build-bound records: the routed `verify` hit the daemon's supervisory bound at `1131 s` (`timeout_used_seconds: 1131`, `timeout_source: explicit`), and the first unfiltered `module-tests` hit the same bound; both continued in the split form — quality-gate plus module-tests — and the later `module-tests` runs used an explicit `--timeout 1800` (1132 s, 917 s), which the daemon bound permits a caller to raise.

## 8. Build server

Setup preflight: `ready`. Every build was routed: `mechanism=daemon_longpoll` for all of them, no `in_process_fallback`, no degraded result, no launch-fault retry, no killed job. Queue waits were long (up to ~15 min behind other sessions) but the client re-attached each time. Two `timeout` results are recorded above; both were settled by the split form / a raised bound rather than by re-submitting the same bound.

## 9. Residue

- The item-5f exemption still admits a re-fire that moves the anchor over an edited tree with no build of its own when the newest row is green; the record carries no signal that separates that from the legitimate re-anchor. The spec defines the boundary this way and `manage-status/SKILL.md` states the residual; CodeRabbit accepted the decline.
- The base branch moved while the PR waited (PLAN-LB-179 landed); the branch was merged with `origin/main` and the gates were re-run on the merge head before enqueue.
- Nothing else is open: the worktree is removed, the branch is deleted locally and remotely, and the main checkout is switched to `main` at the merge commit.
