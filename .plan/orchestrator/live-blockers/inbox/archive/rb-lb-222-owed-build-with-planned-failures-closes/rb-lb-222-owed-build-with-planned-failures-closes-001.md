envelope_version=1
sender_type=plan
sender_id=rb-lb-222-owed-build-with-planned-failures-closes
epic=live-blockers
kind=landing
created=2026-12-25T18:53:43Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-222-owed-build-with-planned-failures-closes
epic=live-blockers
pr=#2181
merge_state=merged
cleanup_owed=false
deliverables_total=3
deliverables_done=3
total_tokens=unknown
harness=claude
model=unknown
effort=unknown
plugin_version=0.1
executor_version=0.1.2304
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

Merge commit: `a2200156b1bd3885cdc960b9a727b2a6520662bb`. Merge head: `04b10f23a`.

guard: present, as `resolve` reported it. The guard log has no line from this run's dates, but that is not evidence of a clean run: the rule breaks in section 7 were not refused.

`model` and `effort` are `unknown` because the runtime seam did not measure them. The session itself states its model as claude-opus-5-6; its effort level was not stated.

## 1. Deliverables

The PR body's **Test evidence** section (kept in the squash commit message) is where a later reader checks the order of each line.

Red run for every `test-first` line: the new test file, uncommitted, on the unfixed documents at `d0db30a8e`; job `ff47578c772e487d86dd28267d851678`, 7 failed. Its raw log survives at `.plan/local/plans/NO_PLAN/build-results/plan-marshall/manage-tasks/python-2026-12-25-155446.log`. The daemon job logs went with the worktree.

| Done-when | Verdict | order | Test | Commit |
|---|---|---|---|---|
| D1: the `error` row tests the three cited conditions before triage and names the close | met | test-first | `test_error_row_states_the_whole_planned_failure_branch`, `test_error_row_tests_the_exception_before_it_triages` | dab79fed8, ef6f3756e, 4329fbd60 |
| D1: failure outside the set, no test identity, missing edge, missing test task go to triage | met | test-first | `test_error_row_states_the_whole_planned_failure_branch`. No-identity is pinned by its own phrase; the other three follow from "any condition does not hold" plus the cited conditions | dab79fed8 |
| D1: `timeout`, `killed`, `indeterminate` keep their rows | met | test-first | `test_a_build_that_did_not_finish_never_reaches_the_exception`; the red came from its control on the `error` row, the three rows were never wrong | dab79fed8 |
| D2: the section names both evaluators and says the build is not a green gate | met | test-first | `test_exception_section_names_both_evaluators_and_denies_a_green_gate` | 1140e6ae6 |
| D3: a test fails when either document loses its half | met | test-first | the tests above and the `..._losing_one_element_is_reported` controls | 5f9e22085, 2862edbbd, 4c73cc1a3 |
| D3: the dependent task becomes selectable after the owed close | met | none | `test_the_owed_close_releases_the_dependent_task`; it passed before the change because the close script is unchanged | 5f9e22085, 2862edbbd |
| D3: each new test has a matched control | met | none | checked in self-review round 3 | 4c73cc1a3 |

`test_the_procedure_states_every_step_the_close_depends_on` was written after the text it pins, so it has no red run.

Full test runs at pushed PR heads, both through `verify`:

- `4c73cc1a3`: job `77a36a59169646048a40df6ff72c806e`, 35818 tests, green. It ran on the identical tree just before the commit.
- `04b10f23a` (merge head): job `f2028907a6f742e2904aed4c8f449144`, 35818 tests, green.

## 2. Personas and skills

- D1, D2: persona-documenter; ref-code-quality, ref-documentation; plugin-architecture for D1.
- D3: persona-module-tester; ref-code-quality, pytest-testing.
- Self-review: persona-code-reviewer.
- skills added: none.

## 3. Hypotheses

- **H1 confirmed.** `manage-tasks next` does not select the dependent task while the implementation task is owed (`_tasks_query.py:49-61`, `:221-264`). Reproduced by `test_the_dependent_task_waits_while_the_build_is_owed`.
- **H2 refuted in part.** The routed result's `errors[]` cannot serve as the failing set. It has no test-name column, is collapsed by root cause and is capped at 20 (`_build_shared.py:815-842`), and a daemon-routed build loses the `truncated` marker. The procedure therefore reads the raw test log and triages when the full set cannot be established.

## 4. Findings

Self-review, three rounds by one sub-agent; rounds 2 and 3 resumed the same agent instead of dispatching a fresh one.

| # | Severity | Finding | Disposition |
|---|---|---|---|
| 1 | medium | The decision-log line changes the state a stored reversal verdict is bound to, so a close reusing it is refused (`_cmd_step.py:663-668`) | fixed, ef6f3756e |
| 2 | low | The commit paragraph demanded a re-run that the planned-failure close forbids | fixed, ef6f3756e |
| 3, A | low | Planned findings stay pending, and a triage for a sibling task could act on them | fixed, ef6f3756e, 4329fbd60 |
| 4 | low | The incomplete-set clause was pinned by the wrong phrase | fixed, 2862edbbd |
| 5 | low | The behaviour control differed in two flags | fixed, 2862edbbd |
| 6, 7 | preference | Pin the procedure; name `owed_ids` | taken, ef6f3756e, 2862edbbd |
| B | low | Two document tests lacked a one-variable control | fixed, 4c73cc1a3 |
| 8 | low | Script help text and a comment still tie the close to a green build | not fixed, see section 9 |

Local `verify` also caught a type error in the new test file (job `094699e55e044c21ae5cc28058c93ebd`); fixed before 4c73cc1a3. CI had no findings. No PR comments needed handling.

File outside the expected surface: `manage-tasks/SKILL.md`. One sentence there said every red build goes to triage, which this change made false.

## 5. Reviewers

- coderabbit (required): skipped by the `skip-bot-review` label. Not triggered, not waited for.
- sourcery (optional): skipped by the same label.

This follows the spec's Standing Constraints. `review-gate` was called without `--required-reviewer` and answered `merge_allowed: true` on the merge head. Standing review authorization: not used.

## 6. Operator questions

none asked.

## 7. Rule check

Not all kept:

- **Shell file reads:** 14 (one `ls`, eight `grep`, three `sed`, one `cut`, one `tail`), all read-only. The session's system instructions allowed shell reads; the lane does not.
- **Commit trailer:** the resolved trailer was not added to any commit, because the session's system instructions forbid attribution lines. GitHub added its own co-author line to the squash commit.
- **Lane re-read after the second compaction:** sections 4 to 8 were read again from the file; sections 0 to 3 were taken from the copy already in the session.
- **Reads outside the repository:** the installed skill file and the harness's own output files for background commands.
- **Quality gate before a Python commit:** 4c73cc1a3 was gated by the full `verify`, which includes the lint and type checks, rather than by a separate `quality-gate` run.
- **Sub-agent:** no rule break reported. One search call failed on a misplaced flag and was re-issued.

Spec read: `spec_source` ledger_worktree, no `spec_differ`. `executor-skew`: not_applicable (source checkout), not asked about.

Two context compactions; no killed sub-agent and no killed job.

## 8. Build server

- Setup preflight: ready. `build-routing`: auto.
- Nine builds, all `daemon_longpoll`; `in_process_fallback` 0. No degraded build, no launch-fault retry, no killed job.
- Six succeeded or were red for a stated reason; the three that were not a verdict on the change or needed a fix are: job `85204d4f780b46eda9d840d239b8542a` (wrong test path, my mistake), job `318d2102628d4a769d0279a7fb2229ce` (setup error, section 9) and job `094699e55e044c21ae5cc28058c93ebd` (type error, fixed).
- Queue waits were long, up to 1484 seconds, because other sessions were building.

## 9. Residue

- **Script wording:** `manage-tasks.py:335-339` and `:350`, and the comment at `_cmd_step.py:511-512`, still say the owed close follows a green build. The spec bars script changes here; PLAN-LB-221 is open in the same area.
- **First-use race in a fresh worktree:** the first full test run there passed 35811 tests but had one setup error in `test_target_tree_foundational_skill_freshness.py`: `OSError 26 Text file busy` on `.pyprojectx/pyprojectx/3.3.2-py3.12/bin/python3.12`. The likely cause is two parallel test workers bootstrapping `./pw` at once. It did not recur once the environment existed, and it is not caused by this change.
- **Harness installs:** this run did not sync them, so the installed bundles do not carry the change until a sync runs.
