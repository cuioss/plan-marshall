envelope_version=1
sender_type=plan
sender_id=rb-lb-230-red-fix-task-runs-again-within-a-limit
epic=live-blockers
kind=landing
created=2026-12-26T22:24:32Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-230-red-fix-task-runs-again-within-a-limit
epic=live-blockers
pr=#2206
merge_state=merged
cleanup_owed=false
deliverables_total=2
deliverables_done=2
total_tokens=unknown
harness=claude
model=claude-opus-5-6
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

guard: present. The model is the one this session states; `resolve` answered `unknown` for model and effort.

PR #2206, merge commit f254fe477bcee204b2af3adac8b3719c6cf4f3dd, merged head 0a8d7e7020c6826daa97ace3d6601c67f05bf281, base 6a15481ceb538405a254a5d24ed0da39e8a4c214.

## 1. Deliverables

The PR body's "Test evidence" section holds the order per Done-when for a later reader.

**D1, the round limit is real: met.** Commits f5cff3af5 (red tests) and e6aab0bfd.
**D2, the "All owned" branch runs its owner again: met.** Commits a7999f063 (red tests), a4960ac5b, and the review fixes 1f7a02c3f, f297f8e27, 2f04753f1, b9c84d157, 0a8d7e702.

"D1 red" is the run at f5cff3af5, job dba61b8e1acf4ce59743aa625f2d2ead: 32 failed, 5 controls passed. "D2 red" is the run at the base 6a15481ce, job c4f47575f8334d74b87f771dabbb1267: 26 failed, 26 passed. Both logs were removed with their worktrees; the PR body quotes the failing output.

| Done-when | Verdict | Order | Test and failing run |
|---|---|---|---|
| Repeated owned failure, documented calls, `next` returns the fix task | met | test-first | `test_the_counted_reset_makes_the_owner_of_a_repeated_failure_run_again`; D2 red. Written after D1, seen failing at the base commit |
| Without the counted call no task is runnable | met | none | A pin that passes before the change too: assertions before the call in the same test |
| `blocked` after exactly `max_iterations` rounds, `next` no longer returns it | met | test-first | `test_the_task_is_blocked_after_exactly_the_configured_number_of_rounds` (D1 red), `test_a_failure_that_never_goes_away_ends_with_a_blocked_owner` (D2 red) |
| The uncounted reset still runs it again | met | none | A pin that passes before the change too: `test_a_reset_without_the_option_counts_nothing_and_has_no_limit` |
| No document tells a reader to raise or read a counter by hand | met | test-first | `test_no_shipped_document_has_a_reader_keep_the_counter`; D2 red |
| Every refusal has a test that shows nothing was written | met | test-first | `test_manage_tasks_verification_rounds.py`, byte comparison; D1 red |
| Changed behaviour fails without the change, with a matched control | met for the behaviour the spec names | test-first | D1 red and D2 red |

The checks for the additions made during the self-review have order `none`: they were written after the text.

**Full test runs per pushed head**

| Head | Job | Result |
|---|---|---|
| a4960ac5b | 1f6d899b455b45a5b192a1ab70843b3a | failed: my unguarded parametrize (fixed) and one environment fault (`pw` could not create its venv; the module passes alone, job 78240b29bf8b4078bb16687b42482e5e) |
| 1f7a02c3f | 42b310b0aa8c4904b63a057201410a3e | failed and not usable: I edited files while it ran |
| f297f8e27 | none | only the manage-tasks tests, job 8f03b08030384e3698c37380ab1d634b, green |
| 2f04753f1 | ea6863d98b8b4985becfc28077c8a4e8 | green, 36346 tests, run on the staged tree of this commit |
| b9c84d157 | none | only the manage-tasks tests, job 9e1cb3d3a3c644c99077e8539fd7f532, green |
| 0a8d7e702 (merged) | 9c3bd2c8ba364d3f8efb5fe7e9df5e94 | green; quality gate e3bf178d72694746bdb02be88267e3f8 green |

The PR was opened at 0a8d7e702 only.

## 2. Personas and skills

- D1: persona-implementer, persona-module-tester; ref-code-quality, python-core, pytest-testing, plugin-script-architecture.
- D2: persona-implementer, persona-documenter; ref-code-quality, ref-documentation, plugin-architecture.
- Self-review: persona-code-reviewer in each of the four agents.
- skills added: none. No global skill declared.
- Files outside the Expected Surface: `_tasks_rounds.py`, `test_manage_tasks_verification_rounds.py` and `test_owned_failure_rounds.py` keep the 400-line module budget. `marshal-json-reference.md` names the new consumer of the limit.
- The four test files the spec listed were not changed.

## 3. Hypotheses

- `manage-tasks` can read the limit through a shared reader: confirmed, `manage-config/scripts/_config_core.py:127`; precedent `phase-5-execute/scripts/scope_creep_check.py:212`.
- An existing route of `execution.md` reports a blocked fix task: refuted, `execution.md:313-326` and `manage-tasks/SKILL.md:107` at the base. The new section "Ending the rounds of a task" reports it.
- The main checkout's executor refuses the new flag before the merge: confirmed (exit 2).

## 4. Findings

- **Round 1:** no code finding. Fixed: an iteration number without a source, the `done` row of the state table, the queue peek reading a blocked owner as a clean exit, the reader list of `max_iterations`, two test gaps, the report of leftover fix tasks. Declined: the commit trailer (section 7). Residue: section 9.
- **Round 2:** 5 findings. Four handled by tying the exception to a pending finding and its owner. Declined: the "triage-driven `blocked` outcome" sentence in `phase-5-execute/SKILL.md`, which is still true.
- **Round 3:** 3 minor, 4 trivial, all fixed. The first was fixed after the operator chose a further round: a task whose findings are already resolved `fixed` still holds the phase.
- **Round 4** (approved by the operator): all Done-when met, nothing important, no assertion removed; 2 minor and 3 trivial, all fixed. The main one: Step 12a of phase-5-execute did not know the rule.
- `self-review: budget-exhausted`: no finding is open, but the round-4 fixes (0a8d7e702) were not reviewed again.
- CI: green at the merged head and in the merge queue (run 52014677361). No PR finding.

Additions beyond the spec's letter:

- A failed task that owns none of the findings and has an open step is reset with the counted call, because `next` would select it before the owner.
- `failed` and `infeasible` owners end the rounds like `blocked` ones.
- An empty queue is no clean exit while a task whose rounds ended holds the phase. The queue peek, the boundary fence and Step 12a follow this.

## 5. Reviewers

| Reviewer | State |
|---|---|
| coderabbit | not requested, by the spec's operator instruction; skipped by the label `skip-bot-review`, set in the create call |
| sourcery | not requested; its notice says it did not review and names a used-up monthly line quota (until 1 January 2027) |

No trigger was posted and nothing was waited for. `review-gate` was called without `--required-reviewer` and answered `merge_allowed: true`, `all_handled`. Standing review authorization: not used.

## 6. Operator questions

1. "PLAN-LB-230: the self-review has used its 3 allowed rounds and the last one still had findings (3 minor, 4 trivial, none important). I fixed six; those fixes pass the full tests but were not reviewed again. One minor finding is open: … How should I continue?" Options: "Fix it, one more round", "Open the PR now", "Stop here". Selected: "Fix it, one more round".

No free-text message.

## 7. Rule check

The guard log has no line for this run. By my own count these rules were not kept:

- **Commit trailer:** the commits carry none. The session's own instruction forbids attribution lines even where CLAUDE.md asks for them.
- Shell `ls` once and `git grep` once, early in the run.
- `rm` twice on my own files in the base worktree (the test copy and the owner marker).
- The main executor was called once with the new flag to see its refusal; nothing was written.
- One progress line said "re-read" before the lane text had been read; corrected. After the last compaction sections 4 to 8 were re-read late, after round 3.
- Files were edited while a full test run was going (job 42b310b0…); that run is not used as evidence.
- Two pushed heads had no full test run of their own (section 1).
- Round-1 agent: backticks in a double-quoted search pattern; the shell tried to run a word, nothing changed.
- Round-4 agent: read the persona's lens file in the installed plugin cache, outside the repository.
- The harness stored oversized command output outside the repository in rounds 3 and 4; it was not opened.

spec_source: ledger_worktree, no `spec_differ`. executor-skew: `not_applicable` (source checkout). The session was compacted several times and resumed from the progress file. No agent was killed.

## 8. Build server

`ready` at setup. 26 builds, all `daemon_longpoll`, none in-process, no fallback, no retry for a launch fault, no killed job. Queue waits grew to 28 minutes. One quality gate (b3362b9bfc2e428da9562d8ac11df2ad) failed on the format of one line and wrapped it.

## 9. Residue

- **The main checkout's executor and the harness installs do not have the new option until they are regenerated and synced (`/apply-changes`).** Until then a workflow that uses the new text with the old executor gets an argparse refusal.
- Paths that repeat without counting a round: an owner with an open step (as the spec orders), a red final sweep (belongs to no task), the RETRY after `verification_mismatch` or `no_changes_detected`, and a triage that deferred findings.
- `test_unmeasured_rung_owed_hold.py` compares two digests of the live worktree, so it fails when a file in the tree changes during the run.
- Every build rewrites `uv.lock` in a fresh worktree: the committed lock is behind the project's own version specifiers.
