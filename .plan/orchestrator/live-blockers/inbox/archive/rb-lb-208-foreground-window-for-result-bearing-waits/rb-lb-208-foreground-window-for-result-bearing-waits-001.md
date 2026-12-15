envelope_version=1
sender_type=plan
sender_id=rb-lb-208-foreground-window-for-result-bearing-waits
epic=live-blockers
kind=landing
created=2026-12-15T19:51:11Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-208-foreground-window-for-result-bearing-waits
epic=live-blockers
pr=#2139
merge_state=merged
cleanup_owed=false
deliverables_total=4
deliverables_done=4
total_tokens=unknown
harness=opencode
model=muse-ember-1.1-free/max
effort=max
plugin_version=0.1
executor_version=0.1.2266
steps=setup:done,implement:done,build-gate:done,self-review:budget-exhausted,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present

# Landing — PLAN-LB-208 foreground window for result-bearing waits

PR #2139 merged: merge commit 138cee3cb46b772028696989f5482ebfc2d51d29. Worktree removed, branch pruned local+remote, main checkout switched and pulled to the merge commit. Cleanup owed: false.

## 1. Deliverables

Per-Done-when verdicts (order and failing-run identifiers survive in the PR body's Test evidence section):

- D1 Claude window 180 beside ceiling 600 — met; order `test-first`; test `test_claude_states_its_foreground_window_beside_the_ceiling`; failing at roster commit df3aad40b, log `python-2026-12-15-162900.log`; commit e7c831d07.
- D1 target without backgrounding reports ceiling as window (OpenCode 120, Antigravity 600, never missing) — met; order `test-first`; tests `test_opencode_reports_its_ceiling_as_the_window`, `test_antigravity_reports_its_ceiling_as_the_window`; failing at df3aad40b, same log; commit e7c831d07.
- D1 ceiling unchanged (name/value/shape) — met; order `test-first`; pre-existing ceiling tests intact plus window tests asserting 600; failing at df3aad40b (window field absent), same log; commit e7c831d07.
- D1 edges: unknown target refused at seam CLI, unreadable seam fails closed consumer-side, window > ceiling refused never returned — met; order `test-first`; `test_window_larger_than_the_ceiling_is_refused_never_returned`; failing at df3aad40b, same log; commits e7c831d07, 9a4cbc848 (raising/malformed seam).
- D2 `execution_tier`/`bash_timeout_seconds` keep meaning; at window per_task, 1 s above orchestrator — met; order `test-first`; `test_arch_tier_at_and_above_the_window_with_matched_control` (180 vs 181, exceeds false both sides); failing at df3aad40b, same log; commit e7c831d07.
- D2 command with no timeout (unmeasured) fails closed — met; order `test-first`; `test_arch_unmeasured_command_fails_closed_regardless_of_window`; failing at df3aad40b, same log; commit e7c831d07.
- D2 seam cannot be read resolves orchestrator — met; order `test-first`; no-window stub, error stub, raising stub, rewritten no-op case; failing at df3aad40b, same log; commits e7c831d07, 90a664a1a, 9a4cbc848.
- D3 sizing sentence (window − margin replaces ceiling clamp) — met; order `none` (prose; verified by reading automatic-review §202 and the wait-statement guard rewritten in 92b599985); commit 121e58f1d.
- D3 margin stated once, cross-referenced elsewhere — met; order `none`; verified by grep (single 60-second teardown margin statement in automatic-review; six call sites plus branch-cleanup-rereview cross-reference it); commits 121e58f1d, 90a664a1a.
- D3 over-window behaviour shortened and named; edges at/above/below window — met; order `none`; §202 states window − margin with the shortening named in the decision log; commit 121e58f1d.
- D4 window per target, ceiling unchanged, tier at/above/below with matched control — met; order `test-first`; tests above; failing at df3aad40b, same log; commits f7d678cec, 92b599985.
- D4 altered assertions rewritten with reason, never deleted — met; order `none` for the rewrite discipline itself (each rewritten test states its REWRITTEN reason in its docstring); commits f7d678cec, 92b599985.

Per-head test runs: filtered module-tests clusters green at their heads (window 296 at 173057.log, ceiling 143, execution_tier 69, cmd_resolve 80, timeout_truthfulness 38, seam 163, poll_until 7, runnable_slice 7 at 185342.log, review_wait_bash_timeout 22 at 185414.log); full `verify` in CI green at merge head 92b599985 (run 49620969461, verify/verify success), which is the gate of record.

## 2. Personas and skills

- D1/D2: persona-implementer; skills plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture.
- D3: persona-documenter; skills plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture.
- D4: persona-module-tester; skills plan-marshall:ref-code-quality, pm-dev-python:pytest-testing.
- Self-review and PR-comment triage: persona-code-reviewer.
- skills added: none beyond the spec's declarations. Surface-drift doc fixes (tier-contract docs in manage-architecture, manage-execution-manifest, phase-5-execute, phase-6-finalize, plan-marshall workflow) rode the D2/D3 commits as consistency corrections for statements the tier change made false.

## 3. Hypotheses

- Ceiling constant 600 at claude_runtime.py:91 — confirmed (`HARNESS_BASH_TIMEOUT_CEILING_SECONDS = 600`).
- automatic-review bounds the wait by the resolved ceiling (SKILL.md:202 at base) — confirmed at outline.
- Tier decided in _cmd_client_build.py from the ceiling alone — confirmed at outline (base `_compute_execution_tier_fields` compared stamp to `HARNESS_BASH_CEILING_SECONDS`; manage-execution-manifest only consumes the field).
- Host backgrounds a synchronous result-bearing call at about 180 s on Claude — neither confirmed nor refuted by measurement in this repo (no Claude host here); DECLARED as 180 s from the consumer reports the lesson cites, per the verify-first clause's settle-at-outline. No local measurement is claimed.

## 4. Findings

Self-review (3 rounds, budget-exhausted): round 1 F1–F8 (doc survivors, seam exception path, tier conjunct, false universal, test gaps) fixed in 90a664a1a; round 2 R1–R5/N1/N2 (secondary repetitions in swept docs, int-conversion guard) fixed in 9a4cbc848; round 3 verified those fixed and found one major doc line (manage-execution-manifest SKILL:782/784) — operator selected fix-then-PR over proceed-open; fixed in 3c96c0ca8 without a round-4 dispatch, hence `self-review: budget-exhausted` (fixed after the limit, not re-reviewed by a sub-agent).

CodeRabbit review (COMMENTED on c4b0643dd; marker kind=reviewed covering c4b06; review_complete_after_handling so later heads required no re-trigger):
- inline wait-loop overrun — fixed 7c8cbb0dc (poll_until sleep clipped to remaining budget + test); thread replied then resolved.
- inline compile/test-compile handback (major) — reason stated on thread and resolved: pre-existing gap (unmeasured and over-ceiling compile already had no resolvable handback before this diff), composer carve-out untouched and explicitly unchanged by adjacent PLAN-LB-209; this spec changed only the tier predicate it mandated. See Residue.
- inline hint roster mirroring — reason stated on thread and resolved: contract doc states wire tokens for consumers; values pinned via production `_HINT_*` constants in tests.
- inline await-long-running in-process fallback — fixed 7c8cbb0dc (one sentence naming the wrapper-level run_in_background fallback, no job_id/re-poll); resolved.
- inline pin runtime in Claude-specific tests — fixed 7c8cbb0dc; resolved.
- inline boundary test target dependence — fixed 7c8cbb0dc (both bounds pinned); resolved.

CI findings: ruff format failure at first head (fixed by the format commit c4b0643dd's predecessor run — committed and re-gated); three test failures at 7c8cbb0dc (runnable-slice x2, review-wait statement) rewritten with reasons in 92b599985; CI then green at 92b599985.

## 5. Reviewers

- coderabbit (required, quota_limited, review_complete_after_handling): triggered `@coderabbitai review` at PR open; reviewed head c4b0643dd (COMMENTED 2026-12-15T18:12Z, summary marker kind=reviewed naming coveredCommitId c4b0643dd). That review is the review under the flag: no re-trigger posted for later heads (7c8cbb0dc, 92b599985); all six inline findings disposed as above. review-gate at merge head: merge_allowed true.
- sourcery (optional, quota_limited): triggered `@sourcery-ai review`; refused twice on diff size (per-PR 150,000-character limit, cause=size). Optional, non-gating; no retry succeeded and none was required.

## 6. Operator questions

- One question-tool call: "Self-review limit ..." — options "Fix it, then PR (Recommended)" / "Proceed with item open"; selected "Fix it, then PR (Recommended)". No other question was needed; no free-text operator instruction bearing on the merge was given or acted on.

## 7. Rule check

- guard: present (resolve reported `guard: present`; guard log `.plan/temp/guard.log` was read). One refusal attributable to this run: an early `mkdir -p` shell file operation refused under R2, corrected by using the Write tool (which creates parent directories). No other guard-log line was attributable to this run's session tree; the log as a whole contains many historical lines from other sessions (a count taken from the log alone would be labelled as such and is not relied on here).
- Shell discipline: one command per call throughout; file reads/searches via file tools; builds only via resolved build commands; CI only via the `ci` executor; no direct gh/pytest/ruff/python -c. The executor-skew verdict was `not_applicable` (source checkout; executor 0.1.2266) — recorded, not asked about.
- Spec read: `spec_source: ledger_worktree`; no `spec_differ` marker was reported.
- `uv.lock` build churn (types-pyyaml specifier) was never staged; it was reverted line-by-line with the edit tool at cleanup (no git restore/checkout used), leaving the worktree clean for removal.
- Restart/killed-subagent note: none. Three self-review sub-agents ran to completion; no re-dispatch of a killed agent occurred.

## 8. Build server

- Setup preflight: `down` (reason: unreachable). Every build ran with default routing and resolved in-process: mechanism `in_process_fallback` on each build (quality-gate, filtered module-tests clusters, verify attempt, full module-tests attempt), fallback reason `unreachable` (daemon down) recorded per build in progress; no launch-fault retry was needed and no build was killed. `build-routing` answered `auto` (executor present in worktree) before the first build.
- Local full `verify` hit its explicit 1428 s bound in-process (log python-2026-12-15-164244.log) and full `module-tests` its learned bound (1155 s, 171019.log); continued in split form (quality-gate + filtered module-tests) per the lane, with CI verify green at the merge head as the full-suite gate.
- No `runtime_stamp_reason` was carried by the resolve result.

## 9. Residue

- Compile/test-compile orchestrator handback: a measured `compile`/`test-compile` now tiers `orchestrator` on Claude (floor stamps 330/360 s > 180 s window) while the manifest composer keeps such commands on the task (no `verify:compile` step resolves) — the pre-existing structural gap CodeRabbit's major finding names, widened in population by D2. A resolvable handback for build-phase canonicals needs manifest step-composition design beyond this spec (PLAN-LB-209 leaves the carve-out unchanged); recorded here and on the PR thread rather than silently absorbed.
- Sibling result-bearing waits outside D3's named scope (bot_completion 480 s clamp, ci_complete ceiling clamp, runbook-lane Sonar CE budget at ceiling−margin) remain ceiling-sized; self-review rounds 2–3 recorded them as observations for a follow-up spec, not defects against this spec's Done-whens.
- Mailbox: all three reads returned `mailbox_state: no_mailbox` (count 0, never delivered) — no delivered items existed to disposition; stated here rather than read as an examined empty mailbox.
