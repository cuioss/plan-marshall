envelope_version=1
sender_type=plan
sender_id=rb-lb-228-owed-task-reset-and-waiver-proof
epic=live-blockers
kind=landing
created=2026-12-26T15:28:02Z

# Landing: PLAN-LB-228 owed-task reset and waiver proof

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-228-owed-task-reset-and-waiver-proof
epic=live-blockers
pr=#2202
merge_state=merged
cleanup_owed=false
deliverables_total=4
deliverables_done=4
total_tokens=unknown
harness=claude
model=claude-opus-5-6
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

guard: present. The resolve result reports it; see "Rule check" for what its log shows.

Merge commit: `5e227e105d516b79c7f55fcb91aff237cf8c2f99`. The PR was enqueued at head `3c074806d`. The resolve result reports `model: unknown`; the model above is the one the session itself states.

## 1. Deliverables

All four are met. The PR body's **Test evidence** section carries the same lines with the failing runs' identifiers. The job logs themselves were in the plan's worktree and went with it, so the identifiers and counts are what remains.

| Done when | Verdict | Order | Test | Failing run |
|---|---|---|---|---|
| (a) reset owed task: fix task, reset task, later task | met | test-first | `test_a_reset_owed_task_runs_after_its_fix_and_before_later_tasks` | on `f22840b62`, `ce9698b972a24e20944fd8b1a327dc6b`, 8 failed |
| (b) waiver only with the matching recorded answer; the printed calls pass the gate | met | test-first | `test_the_calls_the_refusal_names_admit_this_head_and_no_later_one`, `test_loop_back_waive_refire_answer.py` | on `306d0e42d`, `57ecd02f46af4f0880b89ee4e80cc1bd` (16 failed), `1e7053befd0c4ceea2ed8e12c1c6c794` (3 failed) |
| (c) owed task with a `not_checkable` decision closed by the recipe | met | test-first | `test_the_recipe_closes_a_task_whose_decisions_only_a_reading_can_judge` | on `ad233e835`, `2c4668d6eb984cd08db776dbe256af22`, 4 failed |
| (d) lost baseline recovered, the check reports the reversal | met | test-first | `test_the_named_recovery_makes_the_check_report_a_committed_reversal` | on `6e8e27817`, `a001ab1182c347da921ad571cbf6b0c4`, 19 failed; follow-ups `b8f3c1c0f42447a4ab3c98363801e612`, `b870a8b9777a47c68b0a741290e3685e` |
| (e) every named refusal is tested and writes nothing | met | test-first | refusal tests in `test_manage_tasks_baseline_recovery.py`, `test_loop_back_waive_refire_answer.py`, `test_manage_tasks_infeasible_terminal.py` | same runs, plus `d191d5c2c481482191b422a903a27d48` |
| (f) each changed-behaviour test fails without the change and has a matched control | met | test-first | all of the above | same runs |

Limit on (f): the control of the D3 recipe test failed before the change too, because the section it reads did not exist yet. A few tests added with the review fixes appear in no failing run; the reviewer judged them from the diffs. Tests that pin behaviour that was already there are marked `none` in the PR body.

Commits: D1 `6e8e27817`, D4 `ad233e835`, D3 `306d0e42d`, D2 `31cd3e0a2`; review fixes `22248ddb4`, `b2569f599`, `0e20d0587`, `1e90d64eb`, `2c7cd9355`, `3c074806d`; base merge `4f3f41339`.

**Added beyond the spec, at the operator's choice** (test-first, `d191d5c2c481482191b422a903a27d48`, 10 failed; `5fb3a4d0baab41729557913257e9dea7`, 2 failed):

- An `infeasible` task cannot be taken back: `update --status` with another status and `finalize-step` answer `task_infeasible_is_terminal` and write nothing.
- A malformed `task_start_sha` counts as none and is replaced by the start of the plan's branch.
- `next-tasks` names a pending task without an open step in `tasks_without_open_step` instead of listing it as ready. The spec named only `next`.

Full `verify` per head: `31cd3e0a2` failed (one collection error, see Findings); `b2569f599`, `4f3f41339`, `1e90d64eb`, `2c7cd9355` and `3c074806d` succeeded. The PR was created at `1e90d64eb`, so every head pushed to the PR was tested. CI was green on `1e90d64eb` and `3c074806d`, and the merge-queue run 51964955370 succeeded.

Existing assertions that changed, all listed in the PR body: the late-baseline retry test expects the branch start instead of HEAD; the explicit-baseline test with a non-existent commit is replaced by one on a real branch; the recovery doc test expects the merge base; the waiver tests record the answer first, and the gate test runs three printed calls.

## 2. Personas and skills

- D1, D2, D4: persona-implementer and persona-module-tester; ref-code-quality, python-core, pytest-testing, plugin-script-architecture, plugin-architecture.
- D3: persona-documenter; ref-code-quality, ref-documentation, plugin-architecture.
- Self-review: persona-code-reviewer, in a separate sub-agent per round.
- Skills added: none. Global skills: none declared.

## 3. Hypotheses

- H1 "the red-build path is the only one that resets a task to `pending`": **refuted**. The RETRY branches at `phase-5-execute/SKILL.md:1057` and `:1062` reset one too.
- H2 "the waiver question's halt belongs to branch-cleanup, and an answered halt does not stop that step's later done": **confirmed**, `_cmd_halt.py:215-234`, `halt_continuation.py:184-187`, `_cmd_mark_step.py:1865-1945`.
- H3 "the base branch is readable from the plan's references": **confirmed**, `_references_core.py:29-30, 53-60`.
- H4 "a changed argument surface reaches the installed executor only after regeneration": no flag or verb was added. Help text, output fields and one error code changed. The installed bundles need the usual sync before the new behaviour is active. This run did none.

## 4. Findings

- Round 1 (on `31cd3e0a2`): F1 major (a reset or reopened task without a baseline took HEAD), F2-F4 minor, F5-F7 nits: all fixed.
- Round 2 (on `b2569f599`): N1 minor (blocking a running task lost the fact that it had run), N5, N6 and D1-D5: fixed. N2: residue. N3 declined: the merge base is the spec's own definition of the branch start. U1 refuted.
- Round 3 (on `4f3f41339`): six nits. R3-1, R3-2 and R3-6 fixed; R3-3, R3-4 and R3-5 put to the operator and then fixed.
- Round 4 (on `2c7cd9355`): one nit R4-1 (a malformed baseline survived on a record without a finished step), fixed in `3c074806d`. The same reviewer checked that commit: open none.
- Local builds: the quality gate failed twice (historical wording in a skill doc, an unused variable), both fixed. The verify on `31cd3e0a2` failed on one `ensurepip` error while a test helper created its environment; it did not repeat.
- PR comments: two notices without findings (see Reviewers). No threads.

## 5. Reviewers

The spec sets this plan to no code review: label `skip-bot-review`, no reviewer triggered, none waited for, `review-gate` called without `--required-reviewer`.

| Reviewer | Result |
|---|---|
| coderabbit | skipped because of the label; no review |
| sourcery | refused, monthly quota used up; no review |

`review-gate` on `3c074806d`: `merge_allowed: true`, `all_handled`. The standing review authorization was not used.

## 6. Operator questions

One question. "PR #2202 (PLAN-LB-228): self-review used its 3 allowed rounds and three small findings are still open. Continue the review, or merge now?" Options: Merge, list the three | Fix all three first | Fix only the first | Stop, do not merge. Selected: **Fix all three first**. No free-text messages.

## 7. Rule check

- **Commit trailer:** no commit carries the lane's trailer line. The session's own instruction forbids attribution lines in commits and overrides the lane rule.
- **Shell file operations:** `ls` once, and `grep` twice on repository files.
- **Shell quoting:** two patterns with backticks stood in double quotes (one search call, one of the two `grep` calls), so the shell tried to run words from them as commands. Not found, no effect.
- **Background builds:** the harness moved the wait of three verify runs to the background. Each job was re-attached with `build_server wait`.
- **Late re-reads of the lane text:** after the third to tenth context compaction the lane text was re-read only after some work had been done.
- **Sub-agents:** round 2 used one invented flag (`--context-lines`, rejected) and `git log -L` twice. Rounds 1, 3 and 4: no break recorded.
- **Guard log:** its last entry is from 2026-12-18, before this run, so it holds no line for this run. That is no proof of compliance; the list above is from the run's own record.
- **Spec read:** `spec_source: ledger_worktree`; no `spec_differ`.
- **executor-skew:** `not_applicable` (source checkout, executor 0.1.2304).
- **Mailbox:** four reads, each `no_mailbox` / `never_delivered`, count 0.

## 8. Build server

Preflight `ready`. 52 builds, all `daemon_longpoll`: 34 filtered module-tests, 12 quality gates, 6 verify. No fallback, no launch-fault retry, no killed job. Every verify and several shorter builds outlasted the first wait and were re-attached.

## 9. Residue

- A reset `done` task keeps `outcome_emitted: true`, so its repeated run logs no `[OUTCOME]` or `[ARTIFACT]` line, although `task-contract.md` says a reopened run re-reports its files. Older mechanism, outside the spec.
- A well-formed baseline that names a commit which does not exist is not replaced by the recovery.
- A record stored as `blocked` before this change, with no baseline and no finished step, does not say whether the task has run. It still opens at HEAD.
- `phase-6-finalize/SKILL.md:620` names only `loop-back close` as the writer of `refire_waiver`. Older and incomplete.
- `task-contract.md`, "Write path" row: it defines "has run before" by status or finished step only; the paragraph above it also names the malformed baseline.
- `uv.lock` on main still pins the older `ruff` and `types-pyyaml` specifiers than `pyproject.toml`, so every local build rewrites it. This run never committed that change and reverted it by hand before the cleanup.
