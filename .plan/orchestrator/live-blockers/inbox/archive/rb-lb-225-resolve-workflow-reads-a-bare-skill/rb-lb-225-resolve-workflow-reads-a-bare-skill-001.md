envelope_version=1
sender_type=plan
sender_id=rb-lb-225-resolve-workflow-reads-a-bare-skill
epic=live-blockers
kind=landing
created=2026-12-26T00:29:21Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-225-resolve-workflow-reads-a-bare-skill
epic=live-blockers
pr=#2188
merge_state=merged
cleanup_owed=false
deliverables_total=3
deliverables_done=3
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

guard: present (as `resolve` reported it; see Rule check for what the log shows)

Merge commit: `1b896acc90acf0dbd9b20848e81ea40d9d35a141`. Merged head: `27aa0652f`.

## 1. Deliverables

The failing run for every `test-first` line is build job `85728f1a90b744bcae658274e03d69fb`, taken on `41260903e` plus the new tests, before any source or document edit: 8 failed, 47 passed. Its log is `.plan/local/plans/NO_PLAN/build-results/plan-marshall/extension-api/python-2026-12-25-205854.log`. The same selection passed after the change in job `97afc091383c48e9b821bd7b5544bdcd`: 55 passed, log `python-2026-12-25-210132.log` in the same directory. The order of each line also stands in the PR body's **Test evidence** section.

**D1, the verb reads the bare form: fully met** (commit `4989289ed`)

- Bare notation resolves from the worktree: met. `test_skill_forms_resolve_from_the_worktree[bare]`. order: test-first
- Bare notation resolves from the installed copy: met. `test_skill_forms_resolve_from_the_installed_copy[bare]`. order: test-first
- A missing skill is `workflow_not_found` with the probes named: met. `test_skill_forms_of_a_missing_skill_name_the_probes[bare]`, `test_skill_forms_reach_no_other_document[bare]`. order: test-first
- `detail` names both accepted forms: met. `test_malformed_detail_names_both_accepted_forms`. order: test-first
- Path-like and empty segments are refused as before: met. `test_malformed_notation_is_refused_before_any_probe`. order: none (pin of unchanged behaviour)
- Every explicit form resolves as before: met. The `[explicit]` cases and the untouched resolution tests. order: none (pin of unchanged behaviour)

**D2, the finalize roster's skill steps resolve: fully met** (commit `623d2550d`)

- Every bundle-prefixed skill step resolves as written: met. `test_every_bundle_skill_step_of_the_roster_resolves[as-written]`. order: test-first
- An empty derivation fails: met. `test_a_roster_without_a_bundle_skill_step_is_reported`. order: none (guard inside the new test)

**D3, the accepted forms are documented: fully met** (commits `26bef87f8`, `a574ff995`)

- Both documents name the bare form: met. `test_the_addressing_documents_name_every_accepted_form[standard-bare]`, `[skill-bare]`. order: test-first

After the merge, `resolve-workflow` was run on main at `1b896acc9` for `plan-marshall:plan-retrospective` and `plan-marshall:automatic-review`. Both answered `status: success` with the skill's `SKILL.md`.

Two existing test details changed. `b:s` left the malformed list because it is now well-formed, and `test_skill_md_form_resolves` was folded into the parametrised test, which compares the whole payload.

**Per-head runs of the full `module-tests`**

| Head | quality-gate | module-tests | CI |
|---|---|---|---|
| `a574ff995` | success | error, then success on a full repeat (35967 tests) | green |
| `875f2be58` | success | success (36011) | green |
| `5f1a1f97e` | success | success (36011) | green |
| `27aa0652f` (merged) | success | success (36011) | green |

The error at `a574ff995` (job `42b8a75f540a4694a30cc7c78e4e109c`) was one setup error in `test_target_tree_foundational_skill_freshness.py`: pip crashed while a virtual environment was being created. No test failed. That module passed alone (job `88cab8446c384460ae1fde22b82a118e`), then the full suite passed (job `6c83fdb4d5cd4057b05d99b29ddcebb3`). `26bef87f8` was also pushed, before the PR existed; no completed test run is claimed for it. The project publishes no `test-compile`.

`verify` was run as its split parts, `quality-gate` and `module-tests`, because its timeout is longer than the shell limit. CI ran the full `verify` on every PR head.

## 2. Personas and skills

- D1: `persona-implementer`; `ref-code-quality`, `python-core`, `pytest-testing`
- D2: `persona-module-tester`; `ref-code-quality`, `pytest-testing`
- D3: `persona-documenter`; `ref-code-quality`, `ref-documentation`, `plugin-architecture`
- Self-review: `persona-code-reviewer`, in the sub-agent
- Global skills: none declared. Skills added: none.

## 3. Hypotheses

- The two reported steps answer `workflow_not_found` for the bare notation: **confirmed for the verb**. On the unfixed code both were refused as malformed with no probe; the parser returned nothing without a path part (`extension_api.py:229-241` before the change).
- That real finalize runs forwarded the bare notation was **not observed** in this run.

## 4. Findings

- Self-review round 1 (`26bef87f8`): 1 low finding. `ref-workflow-architecture/standards/agents.md:231-233` listed the notation forms without the bare one. Fixed in `a574ff995`; it now points at the addressing table.
- Self-review round 2 (`a574ff995`): nothing open.
- CI: no failing check on any PR head.
- PR comments: two notices that a review was skipped or refused. No findings, no threads.
- Files outside the Expected Surface: `agents/execution-context.md` and `ref-workflow-architecture/standards/agents.md`. Both listed the accepted forms and would have become incomplete.

## 5. Reviewers

The spec asks for no code review on this plan. The PR carried `skip-bot-review`, no reviewer was triggered or waited for, and `review-gate` was called without `--required-reviewer`.

| Reviewer | Result | Head reviewed |
|---|---|---|
| coderabbit (required list) | skipped by the label | none |
| sourcery (optional) | refused, monthly quota | none |

Standing review authorization: not used. `review-gate` on the merge head: `merge_allowed: true`, `all_handled`.

## 6. Operator questions

None asked. The operator sent no message after the start command.

## 7. Rule check

Not kept, or kept differently:

- **Commit trailer omitted.** The session's system instruction forbids attribution lines in commit messages, even where a project rule asks for them. It outranks the lane, so none of the run's own commits carries `Co-Authored-By: plan-marshall <noreply@cuioss.de>`. The squash commit carries a co-author line that the run did not write.
- **Shell rule, by the self-review sub-agent.** Backticks inside a double-quoted search pattern caused one command substitution by accident. It had no effect.
- **Order of gate and push.** The PR was opened while the repeat of the local test run was still pending; the quality gate was green. The three merges of main were pushed before their local gates had finished, so that CI and the local builds could overlap. Every gate was green on the merged head before the enqueue.
- **Background waits.** The harness moved two bounded waits to the background; neither was requested that way.

Recorded facts:

- Guard: the newest entry in `.plan/temp/guard.log` is from 2026-12-18, before this run, so the log holds no line for it. That is a count from the log alone. Whether the guard was active for this harness was not checked, so this is not a claim that every rule was enforced.
- `spec_source`: `ledger_worktree`; no `spec_differ`. The spec was archived nowhere and edited nowhere by this run.
- `executor-skew`: `not_applicable` (source checkout).
- Mailbox: read at setup, before self-review and before each enqueue check. Every read answered `no_mailbox`, which means nothing was ever delivered.
- Main moved three times during the gate: #2185 and #2186, then #2187, then #2190 and #2191. Each was merged without conflicts and the gate was repeated.
- The session's context was compacted during the run. The run resumed from the progress file and redid no recorded step.

## 8. Build server

- Preflight at setup: `ready`.
- 15 builds, all `daemon_longpoll`; `in_process_fallback`: 0.
- Fallbacks: none. Launch-fault retries: none. Killed jobs: none.
- 3 builds ended in an error besides the intended failing run: a filter argument that was split wrongly, so no test ran; a format-only quality gate, fixed automatically; and the setup error at `a574ff995`.
- `resolve` returned `model: unknown` and `effort: unknown` and no `runtime_stamp_reason`. The model in the facts block comes from the harness's own statement of the model in use.

## 9. Residue

- The worktree is removed, the local and remote branch are pruned, and the main checkout is at the merge commit. This plan created no base worktree.
- The installed harness copies were not synced by this run. The lane has no such step, so they keep the previous `resolve-workflow` text until the next `/apply-changes` or `/sync-harnesses`.
- Nothing else is open.
