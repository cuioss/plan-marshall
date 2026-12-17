# Landing Analysis: PLAN-LB-215 — Execution-manifest, status and executor-refresh correctness leftovers

epic: live-blockers
workstream: WS-01
pr: #2154 (https://github.com/cuioss/plan-marshall/pull/2154)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-215.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2154 is `merged` through the CI abstraction: merge commit `282ca6802c19c3e89f584f0293546d3e4018c350`, parent `27c6106c4` (the #2155 ledger land), head branch `fix/lb-215-manifest-and-status-correctness-leftovers`. `git show --stat` reads 42 files, +2577/-344, against 18 declared paths: 15 of the declared files were touched, 3 were not (`_criteria_snapshot.py`, because D4 chose a refusal over re-hashing at the reviewed head, and the two test files `test_compose_execution_tier_resolve.py` and `test_compose_execution_tier_orchestrator.py`, which hold neither cited class: `TestResolveCommandTierUsesCanonicalIdentity` lives in `test_parse_verification_command.py` and `TestBuildPhaseCanonicalHandback` in `test_compose_execution_tier_build.py`, so the spec's declared test homes were stale and the landing message names them wrongly), and 27 files beyond the declared set are explained by the deliverables, the lane's review fixes and its self-review round 1 finding F2 (`progress.md:49`): docs for D1/D2/D4/D5/D8, `_manifest_core.py`, `_manifest_validation.py`, `_maven_execute.py` with its test (the `-c` arity fix), and `plan-orchestrator/workflow/analyze.md` and `templates/landing-analysis.md`, which the lane edited to give D8 a landing audit. The lane's progress file (`.plan/temp/rb-lb-215-…/progress.md`) matches the message line for line (D1 `d860231df` to D8 `ee05adfff`, review fixes through `0cce39cae`/`2f8d6f5fb`). The guard-log lines it cites read as stated: `.plan/temp/guard.log:1343-1349`, but one of the seven lines is not this plan's. **Correction recorded when the three following landings were analyzed:** line `1345` (`R1`, 18:42:31Z) is a `grep … | head -80` over `emit-landing.md` and `runbook_lane.py`, which is PLAN-LB-216's work (see `landings/PLAN-LB-216.md`), so this plan's own refusals are `1343` (16:14:21Z), `1344` (18:01:32Z), `1346-1348` (three at 19:37:50-51Z) and the `R5` at `1349` (`python3 .plan/execute-tool …`, 22:44:45Z): five `R1` and one `R5` in all. It is a runbook-lane message from harness `opencode`, model `deepseek-v4.1-flash/high`, effort `high`.

`inbox landing-check` reports `complete: false` on `total_tokens` alone, `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured` (neither side supplied), so the declared-versus-realized comparison above is the orchestrator's own `git show --stat`. `review-gate --pr-number 2154` re-read at the merged PR: 0 unresolved threads, 0 body findings, `merge_allowed: true`, `reason: all_handled`.

**Halt-answer provenance:** none to read. A runbook lane has no plan directory, so there is no halt store for this reconciliation to read; the lane's two operator questions were question-tool selections (the self-review round limit, twice), not halt answers, and the message records no halted step. Nothing is flagged as unenforceable consent.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Keep the Maven module identity and the routed e2e step | shipped-modified | the `-pl`/`--projects` identity is carried (`_manifest_rules.py:1165-1232` re-read; `manage-execution-manifest.py:1270-1296` re-read), a routed e2e step survives the pre-filter (`:842-844` re-read). Two things beyond the spec: an unresolved module now keeps the command on the task (L3-2), and the exemption is keyed on routing, not on the e2e role alone (L3-3) |
| 2. Route compile and test-compile through the orchestrator handback | shipped-as-specified | `_manifest_rules.py:1090-1091` and `_manifest_core.py:480-481` (leaf); the window, ceiling, no-ceiling and unreadable-seam edges are driven through the production resolver (`test_compile_test_compile_handback.py:110`, leaf) |
| 3. Match a criteria step with emphasis or a double-hyphen dash | shipped-as-specified | one normalisation on both sides (`_manifest_criteria.py:64`, `:94`, `:114`, leaf); the dash split is a design consequence (L3-7, info) |
| 4. Hash the accepted scope at the reviewed head | shipped-modified | the refusal branch of the spec's either-or: `accepted_scope_head_mismatch` and `accepted_scope_head_unreadable` precede the dirty check and the hash (`_cmd_loop_back.py:686-704`, leaf). A window between the refusal and the hash remains (L3-5) |
| 5. Fail closed on an unreadable row in the supersede | shipped-modified | the supersede is same-arm (`_cmd_mark_step.py:746-750` re-read) and the re-stamp reads every own row (leaf). "Arm" is the first positional token, so a profile-qualified row is cleared by the plain arm (**L3-1**) |
| 6. Byte-identical regeneration vs a write that did nothing | shipped-as-specified | `EXECUTOR_ATTEMPT_UNCHANGED` is a third outcome and the cache fallback runs only when the anchored attempt neither wrote nor confirmed (`prepare_execute.py:616`, `:772-776`, leaf); the tests stub the generator output (L2-3) |
| 7. Make the refresh verb's effect observable | shipped-as-specified | the matched pair `test_lane_worktree_executor.py:577-612` (leaf): without the refresh the nested notation fails to resolve, after it resolves through the worktree executor |
| 8. Record who answered a halt, and gate on it | shipped-modified (re-scoped by the spec's own clause) | the seam hypothesis is refuted as the lane says: `dispatch_context_from_seam` is a constant `unknown` (`_cmd_halt.py:147`, leaf), every production writer records `unknown`, so the `leaf` refusal is reachable only by a direct status edit and a leaf-given answer lands as `unknown` and passes with a warning, which is the stated unenforceable case |

## Three-Layer Analysis

The landing was read on three layers by one read-only `execution-context-level-5` leaf, dispatched for this landing alone as the dispatch rule requires for every full ship. The orchestrator re-read the points marked "re-read" at `282ca6802` (the main checkout's HEAD); every other point is an unverified lead. The reading is by reading: no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: the change spans two engine scripts, three status scripts, an executor-generation script, nine docs and 14 test files whose statements must agree with the code.
- **Verdict:** layer 1 findings (all eight deliverables trace to merged code; D5 partly); layer 2 findings (3 minors, infos); layer 3 findings (**1 major**, 6 minors, infos). No blocker. The leaf rated two layer-3 points major; the orchestrator kept one and lowered the other with the reason below.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | D1, D2, D3, D6, D7 deliver what the spec says: identity carried, routed e2e kept, compile and test-compile on the verb fast path, one normalisation, a third regeneration outcome, a matched refresh pair | checked | confirms | `_manifest_rules.py:1090-1091`, `_manifest_criteria.py:64,94,114`, `prepare_execute.py:616,772-776`, `test_lane_worktree_executor.py:577-612` (leaf; `manage-execution-manifest.py:842-844`, `:1270-1296` re-read) |
| L1-2 | D4 chose the refusal branch of the spec's either-or and the two refusal codes exist | checked | confirms | `_cmd_loop_back.py:686-704` (leaf) |
| L1-3 | D5 supersedes an unreadable row only by a later whole-tree success of the same arm, but the arm is the first positional token, not the arm plus profile, so the spec's "same-arm" holds at token level only | checked | refutes | `_cmd_mark_step.py:619-663`, `:746-750` re-read; consequence in L3-1 |
| L1-4 | D8's refutation of the seam hypothesis is honest: the only sub-agent identity reader works on a PreToolUse hook payload and `runtime-info` was not read | checked / not_shown_by_reading | confirms / none | `_cmd_halt.py:147`, `claude_pretooluse_capture.py:1-27` (leaf); `runtime-info` itself not read |
| L1-5 | The spec's declared test homes and one declared source are stale or unneeded: `test_compose_execution_tier_resolve.py` and `test_compose_execution_tier_orchestrator.py` are untouched and the two cited classes live in other files; `_criteria_snapshot.py` is untouched because D4 took the refusal branch | checked | confirms | `grep` of the test tree and `git diff --stat 27c6106c4 282ca6802` re-read |

**Layer 1 verdict:** findings — D5 partly (L1-3), spec premise drift on three declared paths (L1-5), the rest delivered. The layer-1 verdicts are not persisted onto the spec: it is archived in this same reconciliation.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `manage-execution-manifest.py:842-844` (re-read) | `test_routed_e2e_step_kept_on_empty_footprint` (`test_routed_e2e_prefilter.py:77-91`, re-read) **cannot fail**: `_apply_canonical_verify_inactive` returns at `:834-835` before the exemption on an empty footprint, so the step is kept with or without the exemption (**L2-1**). The non-empty cases (`:70-75`, `:102-111`) do reach it. The control `test_unrouted_e2e_step_is_still_dropped` (`:93-100`, re-read) calls with no routing pass and a different step list, so it differs in more than one variable (**L2-2**) | none | partly |
| 2 | as layer 1 | the edges are driven through the production resolver with a 180 s window, a window equal to a 120 s and to a 600 s ceiling, no ceiling and an unreadable seam, with a `per_task` control (leaf) | the known-canonical carve-out branch (`manage-execution-manifest.py:1793`) lost the only tests that reached it when they were rewritten to routing; whether any remaining test reaches it is not shown (**L2-4**) | partly |
| 3 | as layer 1 | 21 tests with the edges the spec names (leaf) | none | checked |
| 4 | as layer 1 | both codes reached, each with a matched control (detached at the reviewed head admitted); the later-commit case would have passed the close before the fix (leaf) | none | checked |
| 5 | as layer 1 | matched pairs in the ordinary and the degraded shape; altered assertions carry `REWRITTEN` reasons (leaf). `test_scope_flag_values_are_skipped_when_reading_an_unreadable_rows_arm` (`test_mark_step_done_build_verdict_unreadable.py:475-491`, re-read) pins `-pl module-a verify -Ppre-commit` (red) cleared by plain `verify` as intended | none | checked (see L3-1) |
| 6 | as layer 1 | the tests stub `subprocess.run` stdout with an `executor_action: unchanged` line, so the coupling to the real generator output is not exercised end to end (**L2-3**, leaf) | none | partly |
| 7 | as layer 1 | the matched pair is the deliverable | none | checked |
| 8 | as layer 1 | the `leaf`, `main` and unreadable gate branches are reached only by writing `answered_by` into the status directly, because no production writer emits them; the tests prove the branches and the legacy-reads-as-`unknown` case, not reachability (leaf) | none | checked |

**Layer 2 verdict:** findings — 3 minors (L2-1 a test that cannot fail, L2-2 a control differing in more than one variable, L2-3 stubbed generator output), L2-4 not shown. Two additions beyond any deliverable (leaf, info): a `record-step` executed marker on a successful handback (`plan-marshall/workflow/execution.md:443`) and a Step 11b already-completed sweep guard with a routed quality-gate bypass of the `not_necessary` skip (`phase-5-execute/SKILL.md:1132-1145`); both follow from the D1/D2 routing. Not shown by reading: that seven deliverables were test-first (the squash hides the commit order), and the CI timeout rerun.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `_cmd_mark_step.py:619-663` and `:746-750` (re-read); `test_mark_step_done_build_verdict_unreadable.py:475-491` (re-read) | an unreadable red build row whose arm token is `verify`, which is exactly the shape the docstring names (`verify -Ppre-commit`, `:622`), then a later readable whole-tree plain `verify` success | `_build_row_arm_token` skips scope flags, Maven value options and `-P`/`-D` tokens and returns the first positional, so the profile is not part of the arm; the plain `verify` supersedes the red row (`:747-750`), and the step can be marked `done` with the red gate row cleared by a build that did not run the profile's checks. The test pins the case as intended. The spec says "same-arm" and the docstring accepts the example, so the behaviour is design-bound; whether it is sound is the question. **Not shown by reading:** whether a plain `verify` omits the checks the `-Ppre-commit` row ran, which decides how far the hole reaches | **major** |
| L3-2 | `manage-execution-manifest.py:1275-1294`, `:1836-1837` (re-read), `_manifest_rules.py:1165-1232` (re-read), `_resolve_one_module_tier:1205-1220` (re-read) | an explicitly empty `-pl` selector, or a selector whose last path or coordinate segment is not an architecture module name | `_resolve_command_tier` returns `None` or a result with no tier and the routing pass leaves the command in place (`:1836-1837`), so a command the orchestrator tier would have held stays on the task, where the Claude window may not hold it. Before D1 the dropped identity resolved module-less and routed. The leaf rated this major; **lowered to minor** because the trigger needs a selector the architecture does not know (path and coordinate selectors are normalised to the last segment), the empty selector is deliberate fail-closed, the lane discloses the path-to-artifactId mapping as residue, and whether the leaf then re-resolves and hands back is not shown | minor |
| L3-3 | `manage-execution-manifest.py:1825-1826` (re-read), `_manifest_validation.py:1095` (leaf), `phase-5-execute/standards/canonical_verify.md:58` (leaf) | a footprint-inferred step the matrix already composed that a task also routes | `routed_steps.add` runs even when the step was already composed (`:1822-1826`), so it becomes "routed" and loses the runtime `not_necessary` skip and the verdict-check coverage; the exemption covers every routed step of any role, wider than D1's e2e scope | minor |
| L3-4 | `phase-6-finalize/scripts/halt_continuation.py:26-40` (docstring re-read; code leaf) | an escalation carrying any recorded answer | `retry` and `loop_back` are admitted once an answer exists and `answered_by` is not read; only `mark-step-done` refuses a leaf-sourced answer (`_cmd_mark_step.py:1788-1827`, leaf). With every production writer recording `unknown`, the refusal is unreachable either way | minor |
| L3-5 | `_cmd_loop_back.py:1009-1026`, `:1069` (leaf) | a worktree edit between the head and dirty refusals and the hash | the `mark-step-done` write sits between them, so an edit inside that window is hashed unchecked; the second writer, `review_support accept-scope` (`functional-review.md:306-311`), hashes live bytes with no head binding by design | minor |
| L3-6 | `manage-execution-manifest.py:1288` (leaf) | `-pl core -am` | the tier of `core` alone is resolved although `-am` also builds upstream modules, so a `per_task` verdict may under-cover the run; whether the measured module key includes `-am` is not shown | minor, not shown |
| L3-7 | `_manifest_criteria.py:94` (leaf) | `x--finalize-step-simplify` | the dash split makes any `{id}--X` or `X--{id}` name a registered `{id}`, while a single-hyphen prefix still does not; a design consequence of the spec's edge list | info |
| L3-8 | `plan-orchestrator/workflow/analyze.md:181` (re-read in the diff) | an analysis that finds a halt answer | the added paragraph names the halt-answer read without a sanctioned read verb and sits inside the leaf-dispatched section, whose leaf never opens `.plan/`; a runbook-lane landing has no halt store to read (this record states so above). The template line (`templates/landing-analysis.md:131`) is consistent. The gate semantics are restated in `manage-status/SKILL.md` and here, against the no-duplication standard (leaf) | minor |

**Layer 3 not shown by reading:** the reach of L3-1, the re-resolution after L3-2, the `-am` coverage in L3-6.

**Layer 3 verdict:** findings — 1 major, 6 minors, 1 info. Confirmed by the leaf and not re-read: `answered_by` never reads `unknown` as `main` (`_cmd_halt.py:179-186`), the completion warning is forwarded on success and `close_incomplete` and is not persisted (`_cmd_loop_back.py:1163-1165`), the `-c` change in `_maven_execute.py:165` is correct (`-c` is the boolean `--lax-checksums`) and tested.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| plan-marshall:ref-code-quality | fail closed on unreadable input (D4 head read, D8 context) | conforms | `_cmd_loop_back.py:686-694`, `_cmd_halt.py:179-186`, `_cmd_mark_step.py:1806-1821` (leaf) |
| ADR-019 | an unobserved value is unknown and fails closed (D5 unknown arm) | conforms | `_cmd_mark_step.py:747` lets no row supersede when the arm is `None` (re-read) |
| ADR-019 | an unobserved value fails closed (tier resolve) | deviates | an unresolved module keeps the command task-side rather than handing it back (L3-2, re-read) |
| ADR-019 | same-arm supersession must not equate different arms | deviates | the profile is not part of the arm (L3-1, re-read) |
| pm-dev-python:pytest-testing | a test fails when the behaviour is removed | deviates | `test_routed_e2e_prefilter.py:77-91` (L2-1, re-read) |
| pm-dev-python:pytest-testing | a matched control differs in one variable | deviates | `test_routed_e2e_prefilter.py:93-111` (L2-2, re-read); the other new pairs conform (leaf) |
| PLAN-LB-215 standing constraint | an altered assertion is rewritten with its reason, never deleted | conforms | `REWRITTEN` markers at `test_parse_verification_command.py:432`, `test_compose_execution_tier_unresolvable.py:55`, `test_compose_execution_tier_build.py:14`, `test_mark_step_done_build_verdict.py:1569`, `test_mark_step_done_build_verdict_unreadable.py:94` (leaf) |
| CLAUDE.md documentation standards | current state only (no transitional wording) | deviates | `decision-rules.md:563` "so they no longer satisfy it", `phase-4-plan/SKILL.md:817` "resolvable verify canonicals now", comments at `manage-execution-manifest.py:1791-1792` and in `_manifest_rules.py` (leaf) |
| CLAUDE.md documentation standards | no duplication | partly | the canonical-to-role table was removed from two docs in favour of `_CANONICAL_TO_ROLE`; the `answered_by` gate semantics are restated in `manage-status/SKILL.md` and `analyze.md:181` (leaf) |

## Metrics and Anomalies

- Tokens: `unknown` (harness measured none).
- Self-review ran six rounds against a three-round limit; the operator was asked twice and chose a further round both times. Round 1 found D1 and D8 not met (fixed), round 4 a real D1 edge (multi-goal `-pl` precedence), round 6 was clear. CodeRabbit (required) reviewed `e9c76c2a6` and auto-reviewed four later pushes, then paused at 00:03:58Z and skipped the last two heads; every inline thread was answered and resolved; Sourcery refused (150,000-character limit). The merge rested on a qualifying handled review, per the standing policy.
- CI failed twice at `2f8d6f5fb` on the same environmental timeout (`test_executor_recovery::test_the_printed_command_recovers_the_executor`, over 300 s, not touched by this branch) and passed on the third run. The same test timed out on PLAN-LB-211's landing: a recurring flake, reported and not staged.
- Build server `down` (`unreachable`); every build ran through the in-process fallback. No restarts or re-dispatches.
- The lane's own residue: routed non-e2e Maven integration-check transfer stays pre-filtered; compile and test-compile use a whole-tree handback; the Maven path-selector-to-artifactId mapping is not exposed by the architecture resolve contract; the task/manifest handoff is a two-write non-atomic step.
- `/apply-changes` is owed (bundle source changed).

## Collisions with plans in flight

- PLAN-LB-217 shares `_criteria_snapshot.py` with the spec (declared overlap); the merged 215 did not touch it, so the overlap is gone.
- PLAN-LB-216 and PLAN-LB-218 declare none of the 42 files. The merged `analyze.md` and `landing-analysis.md` edits are the orchestrator's own verb documents, now on main.

## Reconciliation Actions

- [x] row `status` → `shipped`; `pr` 2154; `landing`; `plan_marshall_plan_id` `lb-215-manifest-and-status-correctness-leftovers`
- [x] epic.md: Decisions entry; the PLAN-LB-208 (c) Open Defect line narrowed (its carrier shipped); the other Open Defects whose fix this plan carries are left for `handle-open`, each needing its own positive account
- [x] inbox message archived; row and spec moved to the archive directories
- [x] resume anchor updated; `queue-view.md` regenerated

## Follow-Ups

- **Reported to the operator and NOT staged** (default profile): the layer-3 major L3-1 (a profile-qualified unreadable build row is cleared by the plain arm); the minors L2-1 to L2-4, L3-2 to L3-6 and L3-8; the info points.
- L3-1 sits on `_cmd_mark_step.py`, a file no staged plan declares, and belongs to the build-verdict tie family (PLAN-LB-176, 182, 187). If the operator reads it as high, it becomes an Open Defect and a fix plan; otherwise it joins the next reusable leftover plan.
- The minors on `manage-execution-manifest.py` and its tests (L2-1, L2-2, L3-2, L3-3, L3-6) and on `analyze.md` (L3-8) would join the next reusable leftover plan on the operator's word.
- OWED: `/apply-changes` for 207, 211, 212, 214 and 215.
