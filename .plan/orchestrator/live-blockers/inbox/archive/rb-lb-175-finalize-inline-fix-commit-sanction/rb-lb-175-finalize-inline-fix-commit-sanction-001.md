envelope_version=1
sender_type=plan
sender_id=rb-lb-175-finalize-inline-fix-commit-sanction
epic=live-blockers
kind=landing
created=2026-11-29T01:01:35Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-175-finalize-inline-fix-commit-sanction
epic=live-blockers
pr=#2051
merge_state=merged
cleanup_owed=false
deliverables_total=3
deliverables_done=3
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2183
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=2
review_body_findings_handled=2
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present (opencode pre-tool-use guard; one refusal line for this run's session tree, listed under Rule check)

## Deliverables

| # | Done-when | Verdict | Test | order | Failing run | Commit |
|---|---|---|---|---|---|---|
| D1 | prefixed and bare step sanction the same commit | met | `test_every_spelling_of_a_composed_step_sanctions_the_commit` (bare / `default:` / bundle), `test_a_bundle_prefixed_manifest_step_is_matched_by_its_bare_spelling`, `test_pure_gate_canonicalises_both_sides_of_the_membership_test` | test-first | `940ec4b71` (branch base), job `376f7d21311b4d71a0130eb45fe04e93`, log `/home/oliver/.plan-marshall/marshalld/job-logs/376f7d21311b4d71a0130eb45fe04e93.log` — refused `no_sanction` | `27af800b`, extended by `be59625b`, `346d2210` |
| D1 | `no_sanction` refusal carries the accepted ids as structured data beside the three routes | met | `test_the_refusal_carries_the_accepted_ids_as_structured_data`, `test_a_prose_only_refusal_is_not_what_the_gate_returns`, `test_pure_gate_refusal_lists_the_canonical_accepted_ids`, `test_the_diagnostic_reports_the_ids_a_manifest_actually_offers` | test-first | `940ec4b71`, `KeyError: 'accepted_ids'` in job `376f7d21311b4d71a0130eb45fe04e93` | `27af800b` + `346d2210` |
| D2 | unified-triage, functional-review-correction and verification-feedback inline-fix dispatches forward the owning manifest step id as `--step` | met | `test_the_unified_triage_commit_forwards_the_producer_step_id`, `test_the_functional_review_correction_names_its_owning_step_id` | test-first | `940ec4b71` (doc assertions failed in job `376f7d21…`) | `48287dff` |
| D2 | `triage.md` and `verification-feedback.md` document the sanction before the commit call | met | `test_triage_documents_the_sanction_before_the_commit_call`, `test_verification_feedback_documents_the_sanction_before_the_commit_call` | test-first | `940ec4b71` | `48287dff` |
| D3 | both halves pinned, three-route behaviour unchanged, forwarding asserted per dispatch site | met | the file's new tests plus the retained section-6 / plan-only / fix-task tests | test-first | `940ec4b71` (red set incl. `KeyError: 'accepted_ids'`) | `f94774bb`, `be59625b`, `73970ac9`, `346d2210` |

The red run was produced with the new test file present and no production change (branch base `940ec4b71cbf67381c1fc6a396cecfb48acfbc85`, the `merge-base` with `origin/main`); the tests were authored before the fix. `accepted_ids` exists only after the change, so the failure is one a green HEAD run cannot produce.

Per-head test runs: `3487b945` and `8ac02c3d` @ 29 422 tests (pre-review heads), `66ef1e6b` @ 29 422, `cea01b32` and `6c531ebc` @ 29 424 (after the two new pins). Every pushed head was tested; `verify / verify` was also green in CI on the two heads it reached completion on.

## Personas and skills

- D1 — persona `implementer`; declared skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `plan-marshall:workflow-integration-git`. Loaded as standards: `persona-implementer`, `ref-code-quality`. `python-core` and `workflow-integration-git` were read directly as source (the script and its SKILL.md are the subject matter).
- D2 — persona `implementer`; declared `ref-code-quality`, `plan-marshall:phase-6-finalize`, `pm-documents:ref-documentation`. `phase-6-finalize` was read directly as source (the authoritative dispatch items); `ref-documentation` was not loaded as a skill. Skills: none added for surface drift.
- D3 — persona `module-tester`; declared `ref-code-quality`, `python-core`, `pm-dev-python:pytest-testing`. `persona-module-tester` and `pytest-testing` loaded as standards.
- Every self-review round and every PR-comment triage applied `persona-code-reviewer`.
- Deviation, reported rather than hidden: not every declared skill was loaded through the skill tool; the two large ones were read as source instead.

## Hypotheses

- HYPOTHESIS "no dispatch in triage.md, verification-feedback.md or the functional-review-correction path forwards the owning step id" — **confirmed**. `phase-6-finalize/SKILL.md:1959` (pre-fix) instructed the unified-triage commit to pass **no** `step`; `triage.md`/`verification-feedback.md` said only "the caller commits", naming no id; `functional-review.md` named none.
- HYPOTHESIS "each of the three dispatches has exactly one owning manifest step" — **confirmed**. The unified triage runs inside the `FOR {step_id} in manifest.phase_6.steps` loop, so its owner is the wait-region producer whose completion fired it; the correction replays own `default:functional-review` / `default:code-review`.
- Verify-first (a): `canonicalize_step_key` is importable by bare name from `script-shared/scripts/_step_key_canonical.py` — **confirmed** at `git-workflow.py:105`, the same seam `_plan_state_exemption` uses.
- OBSERVED "`:533` compares verbatim" — **confirmed** in the pre-fix file.

## Findings

- self-review round 1 (persona-code-reviewer): 6 items — docstring over-claim, paragraph splitting a sentence from its code block, ledger docs saying the row id comes "from `--step`", a two-route test asserting one, the `finalize-commit` row id unpinned, and the evidence classification. All fixed in `be59625b`.
- self-review round 2: nothing open.
- CI at `be59625b`: `verify / verify` failed — mypy `no-any-return` in the new test doc reader (the local `quality-gate` does not type-check the test tree). Fixed in `73970ac9`.
- CodeRabbit `inline-1` (git-workflow.py:860) — the diagnostic verb resolved no manifest, so its refusal reported `accepted_ids: []`. Fixed in `346d2210`; thread replied and resolved.
- CodeRabbit `inline-2` (git-workflow.py:1298) — a step-less verdict fell back to the caller's raw `--step`. Fixed in `346d2210`; thread replied and resolved.
- Both findings were reproduced as tests (`test_the_diagnostic_reports_the_ids_a_manifest_actually_offers`, `test_a_plan_only_commit_records_the_canonical_owner`) before the fix.

## Reviewers

- `coderabbit` (required) — `reviewed`: formal review COMMENTED at `be59625b`, plus its marker-bearing summary whose `final_review_risk_coverage` names `kind=reviewed` covering `73970ac9`. Re-triggered twice (`@coderabbitai review` at 19:42 and 21:30); the second answered "Already reviewed the last commit". On the later heads it reported NEUTRAL (its included review allowance was spent). The merge gate was satisfied through `review_complete_after_handling` with that qualifying review on record, and `review-gate --required-reviewer coderabbit` answered `all_handled` on the merge head.
- `sourcery` (optional) — `refused` on its own review budget ("used your own review budget of 250,000 diff characters for the last 7 days"), initial and re-trigger alike. Optional, so no gate impact.

## Operator questions

None asked. No `question` tool call was made; no free-text operator message arrived during the run.

## Rule check

- `guard: present` (opencode). The guard log at `.plan/temp/guard.log` carries ONE line for this run's session tree: `ses_ddc6f3f40ffe0IyhHgxSEmMgv7` (the self-review sub-agent) at 19:13:39Z, `rule=R1`, `git -C … lb-175… ls-files .claude | head -20` — a pipe plus `head`, a forbidden shell shape. Its rule breaks count as the run's; reported here as a break.
- The run's own shell file operations, read-class included: `ls .plan/local/worktrees/` (a shell directory listing) and `ls ~/.claude/plugins/cache/plan-marshall/` — the second also breaks "stay inside the repository root" (a directory listing outside the root; no file content was read). Every other file read and search used Read / Grep / Glob. Reported, not excused.
- Routed builds: 15, all `daemon_longpoll` (7 quality-gate, 7 module-tests, 1 verify). The one `verify` hit the daemon's supervisory bound (`timeout_used_seconds: 1271`, `timeout_source: explicit`) after 1914 s queued, so the gate continued in the project's split form rather than re-submitting the same bound.
- Restarts: none. Killed sub-agents: none. One re-dispatch: the code reviewer's round 2 (same session, re-ran only the diff review over `origin/main...HEAD`).
- Spec read: `spec_source=ledger_worktree`; no `spec_differ` marker (both copies present and equal).
- `executor-skew`: `not_applicable` — a source checkout, where the executor maps this checkout's own scripts. Recorded, not asked.
- One deliberate deviation from the letter of the Git rule is NOT claimed: `uv.lock` was committed rather than discarded (see Residue).

## Build server

- Setup preflight: `ready` (registered). `build-routing`: `executor_in_worktree: present`, `execution_mode: auto`.
- Per-mechanism count: `daemon_longpoll` 15, `in_process_fallback` 0.
- Fallbacks and retries: one bound expiry (the `verify` above) — the split form ran instead; no `degraded` routing, no `executor_absent_from_worktree`, no launch fault, no `killed` job.
- `runtime_stamp_reason`: absent (the stamp resolved).

## Residue

- `uv.lock` carries a re-lock commit (`8f5f2ce9`): the committed lock predated `pyproject.toml`'s `ruff>=0.17.6` pin, so every `uv run` in the gate rewrote it. Disclosed in its own commit and in the PR body; outside the spec's surface, kept so the worktree could end clean.
- CodeRabbit did not review the last two heads (its allowance was spent); the merge rested on its qualifying review plus the `review_complete_after_handling` exemption, with `review-gate` clean on the merge head.
- Sourcery's quota refusal is recorded, unremedied, and carries no gate weight.
- `main` advanced twice during the run; the last was merged into the branch before the enqueue and the whole gate re-run on the resulting head `09728d28`.
