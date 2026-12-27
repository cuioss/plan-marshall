envelope_version=1
sender_type=plan
sender_id=rb-lb-231-execute-phase-leftovers-and-build-queue-residue
epic=live-blockers
kind=landing
created=2026-12-27T17:29:06Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-231-execute-phase-leftovers-and-build-queue-residue
epic=live-blockers
pr=#2215
merge_state=merged
cleanup_owed=false
deliverables_total=8
deliverables_done=4
total_tokens=unknown
harness=claude
model=unknown
effort=unknown
plugin_version=0.1
executor_version=0.1.2350
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present (resolve). The guard log `.plan/temp/guard.log` carries no line for this run's sessions (its last line is dated 2026-12-18); the rule check below is therefore the run's own count, not the guard's.

Merge commit `7c078c214714951a07436d2ce7df8f1709efbda4`, PR #2215, merged through the merge queue (merge_group run 52140878937 success). `resolve` reported model and effort as `unknown`; the session's harness named the model `claude-fable-5-2`.

## 1. Deliverables

All eight deliverables are implemented and merged. `deliverables_done=4` counts D1, D2, D3 and D5; D4, D6, D7 and D8 each carry at least one test of a changed behaviour that was never seen failing, so the closing clause "each test of a changed behaviour fails without the change" is **not met as written** for them. The order of every line survives in the PR body's **Test evidence** section. Log ids are files under `.plan/local/marshalld/job-logs/` of the plan's worktree, which is removed; the ids are in the PR body.

| Done-when clause | Verdict | Order | Test | Failing run | Commit |
|---|---|---|---|---|---|
| running hand-back red each time is `blocked` after exactly `max_iterations`; no counter without the counted call (D1) | met | test-first | `test_owned_failure_rounds.py` | b0a75e269 + tests, `a87191cddc38440c9e128c937c06ae53` | e11cb5992 |
| a `pending` owner is not counted (D1) | met | test-first | `test_owned_failure_rounds.py::test_a_pending_owner_is_neither_reset_nor_counted` | same | e11cb5992 |
| blocked task: guard permits no clean exit, boundary refuses; after the recorded decision both let the phase end (D2) | met | test-first | `test_blocked_task_holds_phase.py`, `manage-status/test_blocked_task_boundary.py` | e11cb5992 + tests, `0dbf91dfbd504d178cb68b22a72a1130` | bcd207e18 |
| no document tells the leaf to set `blocked` (D1) | met | test-first | `test_owned_failure_rounds.py::test_no_shipped_document_has_a_reader_set_a_task_blocked` | `a87191cddc38440c9e128c937c06ae53` | e11cb5992 |
| skipped-module build does not close an owed task as planned (D3) | met | test-first | `test_planned_failure_scope.py` | e11cb5992 + tests, `979b9c23afd040f5bf067861ae820e0c` | bcd207e18 |
| triage over planned failures and one regression creates one fix task (D3) | met | test-first | `test_planned_failure_scope.py` | same | bcd207e18 |
| owed task not closed as done without `--verification-complete` (D4) | met | test-first | `test_manage_tasks_owed_close.py` | e11cb5992 + tests, `480a5195cd244cf29b78382b591d425f` | bcd207e18 |
| missing-commit baseline and earlier failed step each close after a reset and a green run (D4) | met | test-first | `test_manage_tasks_baseline_missing_commit.py`, `test_manage_tasks_reset_failed_steps.py` | same | bcd207e18 |
| several workers start one generation (D5) | met | test-first | `test_target_tree_generation_lock.py` | e11cb5992 + tests, `44553b3b37304fd99689f056b184456b` | 2a43ce587 |
| a full test run in a fresh worktree leaves `git status` clean (D5) | met by observation | none for the whole-run statement (causes test-first: `e344e4366531437badc194c077f0c7b4`, `60fcadf1ba734d1f8d0c3c9ad869a6fa`) | `test_close_reads_own_repository.py`, `test_uv_lock_matches_pyproject.py`; `git status --porcelain` empty after the full runs `47afa9de35914c4d802b4d4229639f16` and `aa916c052cca4302b236a7689644ceef` in the plan's own worktree (created for this run, not a second fresh one) | — | 2a43ce587, d9844a635 |
| each command line the changed documents print is parsed by the real parser (D8) | met, with limits | none (no document defect existed to fail on; control `test_the_parser_check_reports_a_command_the_parser_does_not_take`) | `test_shell_safe_free_text.py::test_each_command_a_changed_document_prints_is_one_the_parser_takes` over 20 documents | — | bcd207e18, 460a1a0cb, fa93eadfc |
| compile error in a planned test file closes as planned; one also naming a production file goes to triage (D3) | met | test-first | `test_planned_failure_scope.py` | `979b9c23afd040f5bf067861ae820e0c` | bcd207e18 |
| recovery on a plan that must not push only raises the number of envelopes (D6) | met | test-first | `test_manage_tasks_update_envelope_count.py` | e11cb5992 + tests, `78aa1f04c8fe42259416a8982c827cff` | bcd207e18 |
| outline with blank lines gives the same deliverables (D7) | met | test-first | `test_plan_parsing_list_reading.py` | `f29288acacb9416fa8d5f5633b897af9` | 512264298 |
| a sentence "depends on PLAN-…" is admitted; a malformed declaration refused with its line (D7) | met | test-first | `test_epic_spec_parser_dependency_reading.py`, `test_orchestrator_corpus.py` | `f26d60f748364397be6a09e1bd80879c`, `f6994ccd1b844b389b51b16c06029310` | 512264298 |
| `pr create` template passes backticks, `$` and a single quote through a real shell (D8) | met | test-first | `test_shell_safe_free_text.py::test_the_pr_create_template_passes_the_title_unchanged_through_a_real_shell` | `0a13ebd833264a9d92dfab3365d2cf14` | bcd207e18 |
| reversed "All owned" order, dropped stop at the limit, dropped stop on a refused call each fail a test (D1) | met | test-first | `test_owned_failure_rounds.py` | `a87191cddc38440c9e128c937c06ae53` | e11cb5992 |
| every refusal named has a test showing nothing was written | met | test-first | byte-equality tests in the owed-close, baseline, boundary, owned-rounds and envelope tests | per deliverable | per deliverable |
| each test of a changed behaviour fails without the change and has a matched control | **not met as written** for D4, D6, D7, D8 | none for: the tests added in the review rounds (counted remedy in the baseline refusal, quiet `manifest_missing`, continuation line with separator, the real-guard join), two `validate` tests of D7 written after the fix, one D8 route-table control relaxed after its failing run | — | — | 460a1a0cb, fa93eadfc |

Per-head full test runs (each `verify` = quality gate + all tests): bcd207e18 red twice, d9844a635 result not read (superseded), 460a1a0cb red (2 failed), fa93eadfc green (`47afa9de…`), 8583c8ad5 green (`aa916c05…`). CI green on fa93eadfc and on the merge head 8583c8ad5.

D2, D3, D4, D6 and D8 share one commit (bcd207e18): they edit the same files and no hunk staging was available.

## 2. Personas and skills

`persona-implementer` for every deliverable (the spec's `Persona:` lines); `persona-code-reviewer` for the three self-review rounds and the comment triage. Skills as the spec named them per deliverable: `plan-marshall:ref-code-quality`, `pm-documents:ref-documentation`, `pm-plugin-development:plugin-architecture`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`, `pm-plugin-development:plugin-script-architecture`. skills added: `plan-marshall:build-pyproject`, reason: the narrow test target form. No global skills declared.

## 3. Hypotheses

- D1: no script but the counted reset sets `blocked` — confirmed (`_tasks_crud.py` `cmd_update`).
- D2: `infeasible` can record the operator's decision — confirmed (`_tasks_crud.py` `cmd_update`, blocked → infeasible).
- D3: the build stops early — refuted for the parsed result, confirmed for the raw log (`_maven_cmd_parse.py:71/:200`, `_pyproject_cmd_parse.py:41/:78/:792`).
- D5: Dependabot's `uv` ecosystem and its keys — confirmed against the uv and GitHub documentation; "one rejected key disables all" was not found stated there.

## 4. Findings

- Self-review round 1: no high finding; F1–F7 fixed in 460a1a0cb (parser-check document list, boundary test without real guard output, `manifest_missing` WARNING on the normal path, remedy dropping `--count-verification-round`, wrapped-sentence dependency line refused, vacuous force test, conftest isolation missing `_cmd_step`); F8 loader-bound retune kept (the guard's own message asks for it at 99/1102), F9 Dependabot keys kept, F10 git probe kept.
- Self-review round 2: no high finding; five fixed in fa93eadfc (`planning-compliance.md` missing from the parser check, conftest isolation too broad, three fixes untested, `plan-spec.md`/docstring wording, phase-5 SKILL wording).
- Self-review round 3: nothing open; three cosmetic preferences not acted on.
- Build findings fixed on the way: mypy `str-bytes-safe` in a new test, the loader blind-spot ratio bound (retuned 9–14 % → 8–13 %), a registration collision of two build parsers (`register=False`), and a conftest fixture that patched `file_ops`.
- PR comments: sourcery-ai line-limit notice (no review); coderabbitai "Review skipped" by the `skip-bot-review` label. No thread, no review body, nothing to dispose of.

## 5. Reviewers

| Reviewer | Result | Head | Trigger history |
|---|---|---|---|
| coderabbit (required) | not requested — the spec's standing constraint "no code review on this plan"; skipped by label | none | never triggered; `review-gate` called without `--required-reviewer` |
| sourcery (optional) | refused (line limit 2,500, PR 6,352 lines) | none | never triggered |

No standing review authorization was used.

## 6. Operator questions

1. "PR #2215 is merged (7c078c214), and the worktree and branch are removed. The last cleanup step, updating the main checkout to the new main, was refused: the main checkout has an uncommitted change to uv.lock … How should I finish?" — options: Leave it, report owed (Recommended) / I'll clear it, then retry / Discard the uv.lock edit. No option selected; free text: "land it use well. use skip-bot-review for the pr".
2. "The uv.lock edit in the main checkout needs no PR of its own: it is byte-identical to the uv.lock that just landed with #2215 … May I discard that now-redundant local edit so the checkout can be updated?" — options: Discard and update / Leave it, report owed. Selected: "Discard and update".

Free-text operator messages: the answer to question 1 above. It was not acted on as written, because the read showed nothing left to land.

## 7. Rule check

Not all kept. The run's own count:

- Lane: one `git -C {worktree} grep -n` call (git grep is forbidden); read-only, not repeated.
- Lane: one `git restore uv.lock` in the main checkout — forbidden by the Git rule, done on the operator's selection in question 2.
- Lane: one `git log -L` call to read a test helper (plain log form).
- Lane: routed builds that were moved to the background by the harness were re-attached with a bounded `build_server wait`; job logs were read with the Read tool.
- Sub-agents: D7 one `rm` of its own probe file and one run of the worktree's executor; D8 read job logs and task output files outside the repository's tracked tree, and used one invented `--lines` flag; round-1 reviewer one shell parse error; round-2 reviewer `git diff -G`, `git log -L` and two main-checkout executor calls.
- Five context compactions; the lane text was re-read after each (the third and fourth share one re-read). No restart, no killed sub-agent, no re-dispatch.
- Guard log: no line for this run's sessions.
- Spec read: `spec_source: ledger_worktree`, no `spec_differ` marker. `executor-skew`: `not_applicable` (source checkout).
- Mailbox: four reads, each `mailbox_state: no_mailbox`, `never_delivered`, 0 items — the mailbox was never present, so this is "no mailbox existed", not "an empty mailbox was read".

## 8. Build server

Setup preflight `ready`. Every build was submitted with the default routing and ran as `daemon_longpoll`; no `in_process_fallback`, no degraded build, no launch-fault retry, no killed job (the builds were not counted one by one; the order is about 45). Queue waits were long throughout: 5 to 12 minutes per job (for example 698 s and 715 s queued for 32–34 s jobs, 536 s for the last verify), from other sessions' builds on the machine.

## 9. Residue

- The free-text detector covers eight documents; `phase-5-execute/SKILL.md` and `execute-task/SKILL.md` still carry double-quoted templates (an existing test pins one).
- The parser check does not parse optional `[--flag …]` groups or the second member of a `(--a | --b)` group; three scripts without a parser seam are exempt (`scope_creep_check`, `reversal_check`, `assert_test_identifiers`).
- A dependency declaration that opens a continuation line without a separator is read as prose.
- D3 is documents only; its decisions are exercised by an evaluator inside the test that applies the rules the documents state.
- The tests named in the last row of section 1 were never seen failing.
- Harness installs are not synced with the merged bundle changes (`/sync-harnesses` or `/apply-changes` is the operator's step).
