envelope_version=1
sender_type=plan
sender_id=rb-lb-220-review-gate-reads-new-review-body-and-quotes
epic=live-blockers
kind=landing
created=2026-12-25T19:51:22Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-220-review-gate-reads-new-review-body-and-quotes
epic=live-blockers
pr=#2183
merge_state=merged
cleanup_owed=false
deliverables_total=3
deliverables_done=3
total_tokens=unknown
harness=claude
model=claude-opus-5-6
effort=unknown
plugin_version=0.1
executor_version=0.1.2318
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present (the OpenCode guard; it recorded nothing for this Claude run, see Rule check)

Merge commit: `adb12b149df6c9c12ef03d792f3abd24e35d6926`. Merged head: `2b56194328b0c028b3923d5efdfbaa6b00863490`.

The review numbers come from the installed `review-gate`, not from the changed one. No bot reviewed the PR, so they say nothing about whether the change works.

## 1. Deliverables

The PR body's **Test evidence** section is the place to check each order now that the branch is gone. Commits on the branch: `7afac8420` (red tests), `8e037136e` (partly-read tests and controls), `27017314e` (fix for D1, D2 and D3, one file), `4fe595135` (controls for the guard tests, two wording corrections).

**D1, the current layout is read: met**
- Count per group name and per count spelling: met. Order `test-first`. `test_a_badge_named_group_yields_its_declared_count_under_its_name`, `test_every_count_spelling_after_a_badge_declares_the_count`. Failing run `7afac8420`, `python-2026-12-25-155345.log`.
- Older layouts yield today's counts: met. Order `mutation-after`. `test_an_older_section_counts_the_same_with_and_without_the_layout_marker` plus the untouched existing review-gate tests. Failing run `d0db30a8e`, `python-2026-12-25-181552.log`. The older counts themselves are the same on both sides; the failure comes from the test's matched control.
- Entry with a counted inline thread is not counted twice: met. Order `test-first`. `test_an_entry_whose_thread_is_in_the_read_is_not_counted_twice`. Failing run `7afac8420`, `python-2026-12-25-155345.log`.

**D2, unread findings stop the gate: met**
- Marker and no parsed finding is undecidable with a reason: met. Order `test-first`. `test_a_findings_marker_with_no_parsed_finding_is_undecidable`. Failing run `7afac8420`, `python-2026-12-25-155345.log`.

**D3, a concern is read from the reviewer's own words: met**
- Quoted concern is discharged, own text still blocks: met. Order `test-first`. `test_a_marker_only_in_a_quoted_learning_is_discharged`, `test_a_marker_only_in_a_block_quote_is_discharged`, `test_a_marker_in_the_reviewers_own_text_beside_a_quote_blocks`. Failing run `7afac8420`, `python-2026-12-25-155345.log`.

**All three**
- Every edge has a test, and each new test fails without the change and has a matched control: met. Order `mutation-after`. All 68 new tests fail on the unfixed base `d0db30a8e` and the 265 existing tests of the folder pass, `python-2026-12-25-181552.log`. Eight of the 68 were guards that passed on the base until their controls were added in `4fe595135`.
- Altered assertions are rewritten, never deleted: met. Order `none`. No existing test file was changed.

**Read over real pull requests:** the installed gate reported 0 body findings on #2156, #2157, #2160 and #2163. The changed gate reported 5, 4, 7 and 8, equal to a hand count of each body.

**Test runs at pushed heads:** `verify` succeeded at `0d485728a` (35852 tests, `python-2026-12-25-175225.log`), at `4fe595135` (35852, `python-2026-12-25-182215.log`; run on the same tree just before the commit) and at the merged head `2b5619432` (35938, `python-2026-12-25-190109.log`).

## 2. Personas and skills

- D1, D2, D3: `persona-implementer` for the code and `persona-module-tester` for the tests; domain skills `ref-code-quality`, `python-core`, `pytest-testing`, as the spec names them.
- skills added: none. No global skill is declared.

## 3. Hypotheses

- The sampled title, the layout marker and the group names are the reviewer's current output: confirmed on #2156, #2157, #2160 and #2163. One addition: a sixth badge name, `Trivial`, exists on #2157 and #2163 and is not in the spec.
- Bodies that hold findings read as total 0: confirmed on the same four pull requests. The three consumer pull requests the spec names are outside this repository and were not read.
- Section table, declared count and heading reader work as the spec states: confirmed, `runbook_lane.py:3108-3124`, `3890-3904`, `3928-3943` (line numbers before the change).
- Concern and negation tests run over the whole body: confirmed, `runbook_lane.py:4665-4728` (before the change).

## 4. Findings

- Self-review round 1: not clear, 8 items. All fixed with tests.
- Self-review round 2: not clear, 4 defects. All fixed with tests.
- Self-review round 3 at `0d485728a`: clear. Not reviewed after that: `4fe595135` (test controls and two SKILL.md sentences) and the merge of #2181 and #2182, which touches none of the plan's files.
- CI: green at `4fe595135`, at `2b5619432` and in the merge group.
- PR comments: 2, a Sourcery quota notice and a CodeRabbit "review skipped" notice. Neither holds a finding.

**Decisions made in the run**
- `Trivial` was added to the known badge names.
- An unknown badge name counts in full as `unclassified`, with no entry left out for a thread.
- A group that declares 0 and holds no entry counts as 0.
- The tests are in three new files, not in the two files of the expected surface, to stay inside the 400-line module budget.

## 5. Reviewers

- coderabbit (required): not triggered, by the spec's operator constraint. It skipped the PR because of `skip-bot-review`. No head reviewed.
- sourcery (optional): not triggered. It posted a quota notice and skipped. No head reviewed.
- Standing review authorization: not used. The merge rests on the spec's order to run without code review.

## 6. Operator questions

none asked. No free-text operator message in the run.

## 7. Rule check

- Spec copy read: `spec_source=ledger_worktree`, no `spec_differ` marker.
- `executor-skew`: `not_applicable` (source checkout). The executor was 0.1.2304 at setup and 0.1.2318 at landing.
- Guard: the log has no line for this run; its last entry is older than the run. The list below is the run's own count.

Rules not kept:
- **Commit trailer:** no commit of this branch, the merge commits included, carries the `Co-Authored-By` line. A harness instruction in this session forbids attribution lines and says it overrides the project rule.
- **Re-read after compaction:** the lane text was re-read only after the merge had settled. The last merge-gate steps ran from the session summary. Checked against sections 7 and 8 afterwards: no gate condition was missed.
- **Shell file operations:** one `ls` at setup; `cp` three times to move the plan's test files between the base tree and the worktree; one `rm` for the base tree's test copies and owner marker, where the recipe asks for file tools.
- **git grep:** two calls.
- **Command substitution:** one, from unquoted backticks in an architecture search argument.
- **Reads outside the repository:** this session's own saved tool results and background-task output files. Nothing else.
- **Undocumented probe:** one `manage-files --help`.
- **Reads beyond the spec:** two plans of the lessons-routing epic and four consumer reports in the ledger worktree, read only.
- **Working directory:** after a `cd` into the worktree, executor calls ran from there and not from the main checkout until the merge gate.
- **Self-review sub-agent:** `git diff --no-index` to print a file, `git blame -L`, a failed `git log -L`, and two `git log` calls that failed on unquoted parentheses.

No restart, no killed sub-agent and no re-dispatch.

## 8. Build server

- Setup preflight: `ready`.
- 13 builds are recorded in the progress file, all `daemon_longpoll`: 3 `verify`, 3 `quality-gate`, 1 bundle `module-tests`, 3 folder `module-tests`, 3 folder runs on the base tree.
- Fallbacks: none. Launch-fault retries: none. Killed jobs: none.
- One quality gate failed on a formatting slip and was auto-fixed.
- The folder runs reported 3 import errors (`_ledger_fixtures`, folder scope only) and the bundle run 1 setup error (tool environment creation). Neither occurs in the full `verify`.
- Runtime stamp: `resolve` returned `unknown` for model and effort with no reason. The model above is the one the session itself reports; the effort was not measured.

## 9. Residue

- The harness installs were not synced by this run.
- Known limits of the parser, none seen in a captured body:
  - A nested group whose count is not smaller than the outer group's is taken as covered by it. An unmarked finding of the outer group beside a fully threaded nested group is then not counted. This is the only one that can under-count.
  - A layout body that also carries an older bold heading over an untitled block with a marker stops the gate, and no disposition clears it.
  - A layout-body section with more markers than it declares stops the gate.
  - After a middle-dot count, the rest of a non-finding block is skipped.
  - A quote inside a list item, or an HTML `<blockquote>`, is read as the reviewer's own text and still blocks.
  - A body with thousands of unclosed `<details>` tags is scanned in quadratic time.
