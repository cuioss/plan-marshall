envelope_version=1
sender_type=plan
sender_id=rb-lb-227-asciidoc-validate-names-new-findings
epic=live-blockers
kind=landing
created=2026-12-26T02:12:30Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-227-asciidoc-validate-names-new-findings
epic=live-blockers
pr=#2193
merge_state=merged
cleanup_owed=false
deliverables_total=2
deliverables_done=1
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

guard: present (as `resolve` reports it; see section 7 for what that means for this run)

Merge commit: `16affe78cc63edf8f08660186c0f382096423ce2`, merge-queue run 51879701898 green. `asciidoc validate --baseline-ref REF` is on main.

`deliverables_done` is 1 because one clause of D1's Done-when is not met as written. The feature itself is complete; section 1 names the clause.

## 1. Deliverables

The PR body's **Test evidence** section carries the same order and verdict per Done-when. Tests are in `test/pm-documents/ref-asciidoc/`: B = `test_asciidoc_validate_baseline.py`, U = `test_asciidoc_validate_baseline_unusable.py`.

Failing run for every `test-first` line: the test files on unchanged code at `1341a1938`, 53 of 54 cases failing, the default-output pin passing. Job `f32ecf04707d434d88a5eb0536c1af8f`, log `.plan/local/plans/NO_PLAN/build-results/pm-documents/python-2026-12-25-234357.log`. An earlier red run of the first draft, taken before the implementation, is job `fe64f56e1d6a4043b69f389187d7f56a` (45 failed). The failures come from the parser rejecting the option: they show that the tests need the change, not what each one detects on its own.

**D1, `--baseline-ref` on `asciidoc validate`: not fully met.** Commits `68b830e3a`, `42e0d1770`, `82b340f17`.

| Done-when | Verdict | Order | Test |
|---|---|---|---|
| exactly the new findings, with total and new count | met | test-first | B `test_only_findings_absent_at_the_ref_are_reported`, `test_the_comparison_reads_the_named_commit` |
| a moved old finding is not new | met | test-first | B, the two `…-moved-by-an-insertion-is-not-new` cases |
| a second copy is new | met | test-first | B `a-second-copy-of-an-old-finding-is-new` |
| an unreadable file is named, the answer is not clean | met | test-first | U `test_findings_of_a_file_unreadable_at_the_ref_are_undecided`, `test_an_unreadable_file_without_findings_is_still_named` |
| an unknown ref is an error | met | test-first | U `test_a_ref_that_names_no_commit_is_an_error`, `test_a_refused_ref_prints_an_error_whatever_it_contains` |
| a path outside a repository is an error | met | test-first | U `test_a_path_outside_a_git_repository_is_an_error` |
| output without the option unchanged | met | none (pin, passes before and after) | B `test_without_the_option_every_finding_is_reported_in_the_plain_shape` |
| each edge has a test and a matched control | met | none | B and U |
| a control and a pin pass before the change too | pin met; controls **not met as written** | none | a control differs from its test in one variable, so it uses `--baseline-ref` too, and the unchanged parser rejects it |

Three later cases in U (two timeout paths, the one-line error message) have order `none`: they were written after the code they cover. U in its final form does not load on the unchanged code, because it imports the new module.

**D2, documentation in `ref-asciidoc/SKILL.md`: met.** Commits `7b544017f`, `42e0d1770`. Order `none` (documentation).

Test runs on the heads pushed to the PR:

- `dfb7109ad`: `verify` **failed**, locally and in CI (one mypy error in the new test helper).
- `9a196b532`: `verify` green, 36096 tests; CI green.
- `353513499` (merged head): `verify` green; CI green.

The branch was also pushed at `7b544017f`, before the PR existed. No test run was made on exactly that commit.

## 2. Personas and skills

- D1: persona-implementer; ref-code-quality, python-core, pytest-testing.
- D2: persona-documenter; ref-code-quality, ref-documentation, plugin-architecture.
- Self-review: persona-code-reviewer.
- Skills added: none. No global skill was declared.

## 3. Hypotheses

- "The per-file check can run on content that is not on disk": **confirmed**. `check_file_compliance` read the file only in its first line, `_cmd_validate.py:81` at `1341a1938`. The check now lives in `check_content_compliance`.

## 4. Findings

Self-review, three rounds, nothing open at the end:

- Round 1, blocking, fixed: a line break in the ref could forge a `status: success` line in the printed result; no test proved that the ref is used and not HEAD.
- Round 1, minor, fixed: a missing CRLF-in-the-blob case, two inaccurate sentences, an untested lost tree, a wrong error code when git cannot be run.
- Round 1, noted, no change: the tests with option-like refs do not by themselves prove `--end-of-options`.
- Own finding, fixed: the test module was over the 400-line budget and was split.
- Round 2, minor, fixed: a docstring, the wording on timeouts, and tests for the timeout paths and the one-line message. It also reported the missing commit trailer (section 7).
- Round 3: no new defect. It raised the control clause from section 1.

CI: the mypy error above, fixed in `82b340f17`. `quality-gate` does not type-check the tests, so only `verify` found it.

PR comments: two, both bot notices that no review was made. Nothing to handle.

Design decisions:

- A renamed file counts as a new file; there is no rename detection. This is documented.
- The status is `undecided` when a file could not be read at the ref and no finding is new.

## 5. Reviewers

No reviewer was triggered or waited for, as the spec's Standing Constraints say. The PR was created with `skip-bot-review`, and `review-gate` was called without `--required-reviewer`.

| Reviewer | Result |
|---|---|
| coderabbit (required) | skipped because of the label; no head reviewed |
| sourcery (optional) | did not review; its notice names its monthly line limit; no head reviewed |

Standing review authorization: not used.

## 6. Operator questions

None asked.

## 7. Rule check

Rules not kept:

- **Commit trailer:** no commit of this plan carries the `Co-Authored-By` line. A session instruction forbids attribution lines and says it overrides CLAUDE.md.
- **Shell file reads:** several `grep`, `sed`, `cat`, `ls`, `wc` and `tail` calls, before and after the context compaction.
- **Shell file writes:** one inline `python3 -` heredoc edited `_cmd_validate.py` and `asciidoc.py`; `cp` put test files into the base tree and `rm` removed them again.
- **Late re-read:** after the compaction the lane text was read again in full only when the PR was already open.
- **One executor call** with a wrong notation, `manage-build-server:manage-build-server`.
- **Sub-agent:** two borderline read-only git calls in round 1 (`git diff --no-index --stat`, `git log -L`) and two `git log` calls in round 2 that failed on shell quoting.

Guard: `{guard_log}` has no line for this session. The shell calls above were not refused, so an empty log is not evidence that the rules were kept.

Spec read: `spec_source: ledger_worktree`, no `spec_differ`. `executor-skew`: `not_applicable` (source checkout).

One context compaction. No restart, no killed job or sub-agent. The same sub-agent did all three review rounds. No operator message after the start command, and no model switch.

## 8. Build server

- Setup preflight: `ready`; build-routing: `auto`.
- 13 builds, all `daemon_longpoll`; `in_process_fallback`: 0.
- Fallbacks: none. Killed jobs: none.
- Queue waits were up to about 17 minutes.
- `resolve` returned `model` and `effort` as `unknown`, with no `runtime_stamp_reason`. The model in the facts block comes from the session itself.

## 9. Residue

Nothing is owed by this plan. Three things seen on the way, none caused by it:

- **Race in a test setup.** `test_target_tree_foundational_skill_freshness.py` runs `./pw generate` when the target trees are missing. In a fresh worktree, parallel test workers do that at the same time and collide while creating the Python 3.12 `.pyprojectx` environment. The cause is read from the log and the code, not reproduced. One `verify` ended red on it with 36066 passed and 0 failed (log `python-2026-12-26-005014.log`); the next run was green.
- `ref-documentation/workflow/review-orchestration.md:365-375` says the validator exits with code 1 on format errors. It exits with 0 and reports the status in its output.
- `ref-asciidoc/SKILL.md`, validate-format Step 4, tells the reader to parse `Line [0-9]+`, which the output does not contain.
