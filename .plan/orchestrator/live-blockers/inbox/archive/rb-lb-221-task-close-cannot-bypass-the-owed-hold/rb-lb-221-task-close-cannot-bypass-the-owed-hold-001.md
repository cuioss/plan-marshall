envelope_version=1
sender_type=plan
sender_id=rb-lb-221-task-close-cannot-bypass-the-owed-hold
epic=live-blockers
kind=landing
created=2026-12-25T21:09:24Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-221-task-close-cannot-bypass-the-owed-hold
epic=live-blockers
pr=#2185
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
steps=setup:done,implement:done,build-gate:done,self-review:budget-exhausted,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

Merge commit: `841bee26add862b6c724b6146dbf4e3e4081b1a7`. Guard: present.

## 1. Deliverables

`manage-tasks update --status done` is refused. A task closes only through its closing `finalize-step`, and the shipped documents say so. The PR body's **Test evidence** section holds the order of each check.

- **D1, the refusal: met.** Order `test-first`. `test_manage_tasks_update_done_refused.py`; 14 failed on the code at `d0db30a8e` (job `aaeb3bd804c24e89865af0da99c3241d`). The owed wording: job `7649012c575e478592e03c69a8465d77`, 1 failed. The complete closing call: job `4360616e7bc5442b9c0754b0ce9b65fc`, on `051fd3cdb`. Commits `b8056d41f`, `3b8015f4f`; one message wording in `a9b06a925`.
- **D2, the three setup tests: met.** Order `none`, checked by review of the diff; no assertion was removed or relaxed. Commit `24393b25f`.
- **D3, the documents: met.** Order `test-first`. `test_task_close_doc_contract.py`; 5 failed on the documents at `d0db30a8e` (job `63c8bd49b4c449feaf721ce950836ef3`; 712 documents swept, 2 offenders). Later cases: job `4360616e7bc5442b9c0754b0ce9b65fc` on `051fd3cdb` and job `0ee3b8e5a25e4c9993108816a49b4cfb` on `99e25bd88`. Commits `051fd3cdb`, `99e25bd88`, `f3a06e29a`, `a9b06a925`, `c025cb582`.
  - The "pass at a HEAD before the current one" sentence was reworded after its red run, so the final wording has no failing run of its own.
  - The last sentence change (`c025cb582`) has no test of its own.
- **Each new test fails without the change and has a matched control: met.** Order `test-first`, the runs above. The document rules are substring checks, so a negated sentence that contains the phrase would still pass.

Full `verify` runs, all green:

| Content | Job |
|---|---|
| `051fd3cdb` | `dc5938e87bfe405eb472a31473f79fc7` |
| `99e25bd88` | `267ce7f5be9a4b6396989147ca20e750` |
| `f3a06e29a` | `0b530fc90d764dae8fad811c5b63af75` |
| `a9b06a925` | `e05d976160844ad8b41ee5981de5507a` |
| `c025cb582` (first PR head) | `8b0d1152c69f407a9ac0c999366ee9d6` |
| `816d5306f` (merge head) | `20d22a5c59e7449f99a85c4b4cced9ff`, 35,982 tests |

The first four ran on the working tree that was then committed unchanged. `cbfb026f3`, a base merge pushed before the PR existed, had no run of its own; `a9b06a925` directly follows it.

Files changed beyond the Expected Surface:

- `manage-tasks.py`: the `--status` help text.
- `test_manage_tasks_add.py` and `test_invariants.py`: they used the same bypass as setup.
- `test_manage_tasks_update_remove.py`: it expected `update --status done` to succeed, so `done` left its list. The refusal tests cover it.
- `phase-5-execute/SKILL.md`, its `standards/workflow.md`, `ref-workflow-architecture/standards/phases.md` and `plugin-plan-implement/SKILL.md`: they finalized every step before verification, which closes the task too early.
- `test_task_close_doc_contract.py`: new, for D3.

One test was renamed: `test_a_late_close_over_an_update_done_task_emits_the_missing_outcome` is now `test_a_late_close_over_a_done_task_emits_the_missing_outcome`.

## 2. Personas and skills

- D1: `persona-implementer`; `ref-code-quality`, `python-core`, `plugin-script-architecture`.
- D2: `persona-module-tester`; `ref-code-quality`, `pytest-testing`.
- D3: `persona-documenter`; `ref-code-quality`, `ref-documentation`, `plugin-architecture`.
- Self-review: `persona-code-reviewer`, in a sub-agent.
- Skills added for surface drift: none.

## 3. Hypotheses

- **No legitimate caller passes `done` to `manage-tasks update`: confirmed.** The search covered 3,802 files, with none unreadable. At the base it found only `execute-task/SKILL.md:177`, `execute-task-skills.md:186-191`, a comment in `_cmd_step.py` and test setups.
- **`phase-5-execute/SKILL.md:950` and `execution.md:392` name no `update` call: confirmed.** `execution.md` was not edited.

## 4. Findings

- **Self-review round 1 (`051fd3cdb`):** nothing blocking. Seven findings fixed in `3b8015f4f` and `99e25bd88`; one report only (finding 8, below).
- **Round 2 (`99e25bd88`):** the seven closed. Two new, both fixed in `f3a06e29a`: `plugin-plan-implement` closed its task before verification (this predates the plan), and a close on a red run did not cover several open steps.
- **Round 3 (`a9b06a925`), the last allowed round:** both closed, and no contradiction with #2181. One new nit: `phase-5-execute/SKILL.md:1130` did not cover an owed task, which has no open step. Fixed in `c025cb582`; no review round has seen that fix.
- **Still open, finding 8:** the comment at `_cmd_step.py:700-703` says a task can be closed through `update --status done`. This plan must not change that file.
- **CI:** green on both PR heads and in the merge queue. No failure.
- **PR comments:** two, both bot notices that the review was skipped. No finding in either.

## 5. Reviewers

The plan's Standing Constraints exclude bot review. The label `skip-bot-review` was set in the `pr create` call, no reviewer was triggered, and `review-gate` ran without `--required-reviewer`.

- `coderabbit`: skipped because of the label. No head reviewed.
- `sourcery`: skipped; its notice names a used-up monthly allowance. No head reviewed.

`review-gate` at `816d5306f`: `merge_allowed: true`, `all_handled`.

## 6. Operator questions

None asked. No free-text operator message bore on the run.

## 7. Rule check

Deviations:

- **Self-review limit.** The lane says to ask the operator whether to continue when round 3 still lists findings. The run did not ask: it fixed the nit, left finding 8 as report only and went on to the merge. Self-review is therefore reported as `budget-exhausted`, not `clear`.
- **Commit trailer.** No commit carries the `Co-Authored-By: plan-marshall` line. A system instruction of the harness forbids attribution lines in commits and PR bodies, even where the project asks for them.
- **Late re-read.** After the fourth context compaction, the lane text was re-read only after the PR was open, not before the next step. It was re-read before the merge.

Guard log: no entry falls in this run; the newest is from 2026-12-18. This count comes from the log alone.

Spec read: `spec_source: ledger_worktree`, no `spec_differ`. `executor-skew`: `not_applicable` (source checkout; executor 0.1.2304, lane text 0.1.2318). Mailbox: every read answered `no_mailbox`, 0 items.

## 8. Build server

- Setup preflight: `ready`; `build-routing`: `auto`. The daemon ran a stale binary at setup.
- 22 recorded builds, all `daemon_longpoll`. No fallback, no launch-fault retry, no killed job.
- Two gate builds failed and were fixed: `e06936eb` (formatting, fixed by the gate itself) and `41933bf2` (plugin-doctor wording rule, sentence reworded).
- `75baea65` also hit a virtual-environment failure in `test_target_tree_foundational_skill_freshness.py`. It did not recur in any later full run.
- `model` and `effort` are `unknown` in the resolve result.

## 9. Residue

- **For a later plan, `_cmd_step.py` and `manage-tasks.py`:** the comment at `_cmd_step.py:700-703` is false now. A `_cmd_step.py` comment and the `--verification-complete` help text still say the close follows a green build; since #2181 it can also follow a planned failure. PLAN-LB-222 landed without script changes, so no open plan of this run's knowledge covers them.
- **Job logs:** the build server's job logs named above were in the plan's worktree and were removed with it. The counts are recorded here and in the PR body.
- **Harness sync:** the installed plugin copies do not have this change until the next sync.
