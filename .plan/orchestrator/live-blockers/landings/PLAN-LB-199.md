# Landing Analysis: PLAN-LB-199 — a consumer repository's lane can show a plan's test-first order

epic: live-blockers
workstream: WS-04
pr: #2106 (https://github.com/cuioss/plan-marshall/pull/2106), merge `9a71a32401b2b7a4eef29d8f75bf56fa1b94fa17`

> Landing record for one shipped plan. Written by the `analyze` verb after verifying claims against ground truth (the merged code at the merge commit, PR state through the CI abstraction, the lane's progress file) — a pasted claim is a lead, never a fact. Source: inbox message `rb-lb-199-consumer-base-evidence-and-order-001` (runbook lane, OpenCode, `deepseek-v4.1-flash/high`, effort `high`, executor `0.1.2241`).

## Deliverable Fidelity vs Spec

PR state read through `ci pr queue-state`: `merged`, `merge_commit_sha` `9a71a32401b2b7a4eef29d8f75bf56fa1b94fa17`, merge-group run `47555791589` `success`. The merge commit's parent is `d976b9e8c` (the ledger land #2107). Twelve files changed (+798 −124): four bundle files and eight test files.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 detached base tree gets its executor from the installed plugin cache, no copy, source reported, both-empty reports `absent` with a reason each | shipped-as-specified, with one defect (L3-1) | `prepare_execute.py:709-715` (no-copy enforced in the seam), `:721-750` (anchored attempt, then the unanchored attempt for a detached tree, reasons joined), `:506-508` (source vocabulary), `git-workflow.py:2826`, `:2896`, `:2909-2919` (payload carries `executor_in_worktree`, `executor_source`, `executor_produced`, `executor_reason`) — re-read |
| D2 PR body carries one line per Done-when with its order; base-sha recipe states the new source and that `absent` after both attempts is a blocker | shipped-as-specified | `runbook-lane/SKILL.md:873-878` (Test evidence section), `:482-494` (source vocabulary, blocker), `:1292-1294` (landing names the PR-body section) — re-read through the merge diff |
| D3 lane reads the spec's commit-order constraint at the start and writes `commit-order:`; `order: none` and "test-first not possible here" rules | shipped-as-specified, one tension with a standing constraint (L1-5) | `runbook-lane/SKILL.md:415` (progress line), `:462-472` (Commit-order rule), `:385-386` — re-read through the merge diff |
| D4 tests pin D1 to D3 | shipped-as-specified | `test_prepare_execute_execute_core.py` (+360), `test_runbook_lane.py` (+65); the leaf read both and found each seam test calls `produce_worktree_executor(..., detached=True)`, which raises `TypeError` at the base; two items not shown by reading (L2-1, L2-2) |

The Done-when's four clauses are all graded `met` by the lane under order `mutation-after`; the spec asks for "fails at `066de9e7b`" (L1-4).

## Three-Layer Analysis

The landing was read on three layers — the spec, the deliverable trace and the merged code — by one read-only leaf (`execution-context-level-5`, resolved through `orchestrator.analyze`), and the orchestrator re-read every point recorded below as re-read before writing it. The reading is **by reading, no build, no test run, no write**: what only a run could show is tagged `not shown by reading`.

- **Dispatch:** one read-only leaf per landing — reason: reading merged code across twelve files, including a 343-line seam change and its restore logic, is the depth the Dispatch Decision Rule exists for, and this landing's read must not share context with another's.
- **Re-read by the orchestrator:** `prepare_execute.py:243-249`, `:500-789` (the attempt helper, the path regex, the cache-bundle check, snapshot and restore, the seam body); `generate_executor.py:2365-2399` (the byte-identical skip); `marketplace_paths.py:1040-1067`; `execute-script.py.template:506-519`; `git-workflow.py:2820-2845`, `:2890-2919`; `runbook-lane/SKILL.md:436-497`, `:1280-1295`, and the merge diff of that file. **Not re-read, recorded as the leaf's lead:** `git-workflow.py:2959` (payload asymmetry), `prepare_execute.py:709-715` beyond the lines above, the test files and every line number inside them, `marketplace_paths.py:966-970`, `file_ops.py` (output path), the 3-tuple fallout in five test files.
- **Process note on the leaf:** it reports four deviations of its own, all outside the repository and none touching the ledger: one `git grep` through Bash, two `git show --output` files in the session scratchpad, the workflow document read from the worktree copy rather than through `resolve-workflow`, and no work-log line. Nothing was written under the repository or `.plan/`.
- **Verdict:** layer 1 findings (one tension re-scoped to minor, one minor); layer 2 clean on the trace, two points not shown by reading; layer 3 findings — **one major (L3-1)**, six minors, four infos.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | Hypothesis (i): generation with the cwd pinned to the base tree and `--marketplace-root` unset resolves the installed cache and writes into the base tree | checked | confirms | `marketplace_paths.py:1050-1063` (cache first when no explicit anchor; the anchored path raises `FileNotFoundError` at `:1056-1060`), `prepare_execute.py:548-563` — re-read. Persisted `corroborated` |
| L1-2 | Hypothesis (ii): a cache-generated executor is acceptable base evidence because it names the installed bundles, not main's paths | checked | confirms | `execute-script.py.template:510-519` — re-read. Persisted `corroborated`, with the caveat that it dispatches the INSTALLED version's scripts, not the base sha's (see L3-1) |
| L1-3 | Hypothesis (iii): `test-first` is satisfied by an uncommitted test | checked | confirms | `runbook-lane/SKILL.md:444-445` — re-read; only the new Commit-order rule (`:462-472`), under `required`, demands a separate commit. Persisted `corroborated` |
| L1-4 | The Done-when asks "fails at `066de9e7b`"; the lane graded all four clauses met under `mutation-after`, and the lane text disagrees with itself on whether that satisfies the wording | checked | refutes | `runbook-lane/SKILL.md:448` rejects only `order: none`; `:473` says such a Done-when "is proved on a detached base worktree"; `:1284-1285` calls a "fails at" clause that "was not seen failing" not met as written; the failing runs mutated fix commits `2d496e93b`, `b01e8825e`, `14ef9e397` and none ran at `066de9e7b`. **Severity: the leaf said major; kept here as minor** — the three sentences are unchanged by this merge (not in its diff), so this is pre-existing lane-text ambiguity plus a spec wording that a literal base run could not usefully satisfy (a base run fails trivially on the missing `detached` keyword). Not persisted: it names a Done-when, not a corpus claim |
| L1-5 | D3 vs the standing constraint "no change to how the lane grades `mutation-after` or `none`": under `commit-order: required` a deliverable whose first commit mixes test and fix is reported `order: none` "however its test was run", which moves a deliverable with `mutation-after` evidence to `none`; the rule does not say which order a "test-first not possible here" deliverable then reports | checked | refutes | `runbook-lane/SKILL.md:462-472` — re-read |
| L1-6 | Hypothesis: the reported failure is a consumer repository with no vendored `marketplace/bundles` | not_shown_by_reading | none | The lane's progress file calls it confirmed from `prepare_execute.py` at the base; the consumer repository is not reachable. No verdict persisted (the leaf returned no finding on it, and a reproduction is the only settlement) |
| L1-7 | Done-when (c) "holds at `066de9e7b`" is consistent | checked | confirms | at the base both detach call sites already passed `allow_copy=False` (`test_git_workflow_worktree_core.py:768`, `:865`, unchanged) — the leaf's point, not re-read |

**Layer 1 verdict:** findings — 2 (L1-4 minor, L1-5 minor); L1-6 not shown by reading.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `prepare_execute.py:709-764`, `git-workflow.py:2826`, `:2896` | `TestDetachedBaseTreeExecutor` tests in `test_prepare_execute_execute_core.py` (each raises `TypeError` at the base) | none | checked |
| D2 | `runbook-lane/SKILL.md:482-494`, `:873-878`, `:1292-1294` | `test_the_pr_body_carries_one_line_per_done_when_with_its_order`, `test_the_base_sha_recipe_names_the_plugin_cache_source_and_keeps_absent_a_blocker` | none | checked |
| D3 | `runbook-lane/SKILL.md:415`, `:462-472` | `test_the_lane_records_the_spec_commit_order_constraint_in_the_progress_file` | none | checked |
| D4 | the tests above | whether a REAL cache-generated executor passes `_names_only_cache_bundles` end to end is not shown (L2-1); whether removing the `order: none` sentence alone fails a test is not shown (L2-2) | six undeclared test files (below) | checked, two points not shown |

- **L2-1 (minor, not shown by reading)** `test_the_template_marker_does_not_look_like_a_marketplace_landing` uses a made-up executor body. If the executor template ever gains a path literal with a leading component before `/marketplace/bundles/`, every real cache generation would be rejected as a walk-up and no test fails. The lane itself reports no end-to-end test (its residue (1)).
- **L2-2 (minor, not shown by reading)** the leaf checked that `ONE LINE per Done-when`, `squash merge`, `commit-order: {required|none}`, `test-first not possible here` and `after BOTH attempts` are new with these sentences; it did not check that `order: none` does not appear elsewhere in section 1.
- **L2-3 (info, the lane's report does not bear out the diff)** the lane names "six further test files" as mechanical fallout of the seam signature. The diff shows six test files outside the spec's Expected Surface, but not the lane's six: it lists `test_prepare_execute_worktree_setup.py`, which the spec DID declare, and omits `test_prepare_execute_execute_core.py` (+360), the file that carries the new seam tests and was never declared. The other five (`test_git_workflow_worktree_core`, `test_lane_worktree_executor`, `test_prepare_execute_cli`, `test_prepare_execute_prepare_core`, `test_worktree_move_lifecycle`) are signature fallout with no assertion changed (read in full for three, diffstat only for two).
- **L2-4 (minor)** the landing's claim that Done-when (a), (b) and (d) are `met` rests only on the Evidence rule's acceptance of `mutation-after`; with no run at `066de9e7b`, the Base-sha rule and section 8 read them as not met as written (the same ambiguity as L1-4).

**Layer 2 verdict:** clean on the trace; findings — 2 minors (L2-3 info, L2-4 minor), 2 not shown by reading.

### Layer 3 — Correct

All rows re-read at the cited line unless marked.

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `prepare_execute.py:579-586`, `:724`; `generate_executor.py:2380-2386` | `worktree-create --detach` reusing an existing base tree whose marketplace-generated executor is byte-identical to what generation renders, in a checkout that vendors `marketplace/bundles` and has a plugin cache installed | The generator leaves a byte-identical executor untouched (`executor_action: unchanged`, mtime unchanged), so `_executor_generation_attempt` reports `wrote nothing new` (`:579`, `:586`) and the seam, treating that as an empty slot (`:724`), runs the plugin-cache attempt. The base sha's marketplace-generated executor is overwritten by one that names the INSTALLED bundles and is reported as `plugin_cache_generation`, so a base run then dispatches the installed version's scripts rather than the base sha's. This breaks the spec's trigger ("leaves the slot empty") and the lane text's own mapping of `marketplace_generation` to vendoring checkouts (`SKILL.md:482-486`). In a consumer project the same cause makes every reuse report `executor_produced: false` (the cache attempt is also unchanged), so the lane always rejects a reused tree as present-but-unverified and has to recreate it | major |
| L3-2 | `prepare_execute.py:570-578`, `:586` | the generator exits 0 with a JSON `status: error` (no cache installed, `discovery_coverage_incomplete`, `cross_checkout_generation`) | stdout is never read, so both attempts can report the identical generic reason `generation exited 0 but wrote nothing new`; ADR-019 gets a reason per attempt but not the real cause, and the comment at `:748-749` (tell an empty marketplace tree from a non-cache one) is not achieved | minor |
| L3-3 | `prepare_execute.py:595` | a walk-up executor under a path containing a space, `/home/u/my repo/marketplace/bundles/...` | the regex needs a whitespace-free component directly before `marketplace`, so the path does not match, is accepted and is labelled `plugin_cache_generation` | minor |
| L3-4 | `prepare_execute.py:610-614`, `:744-747` | an `OSError` reading the new executor | `_names_only_cache_bundles` returns `False`, the slot is restored and the failure is reported as "resolved a marketplace tree through the cwd walk-up" — a read failure under the wrong reason | minor |
| L3-5 | `prepare_execute.py:640-649` | a kill during the restore, or two sessions on one base tree | `write_bytes` is not the generator's tmp-plus-`os.replace`, so a kill leaves a truncated executor that the next `_executor_landed` accepts as present; an `OSError` is swallowed, so a failed restore leaves the rejected walk-up executor in place while the detail still says it was rejected; nothing in the code guards two sessions, only the lane's owner-marker convention | minor |
| L3-6 | `prepare_execute.py:248` | the generator stalls on an unavailable cache | 900 s per attempt, up to 1800 s over two attempts, is above the 600000 ms Bash ceiling the lane's `worktree-create` call runs under, so the bound cannot fire before the caller's call is killed; the timeout also applies now to the non-detached phase-5 move-in, which changes behaviour beyond the order | minor |
| L3-7 | `prepare_execute.py:554-569` | generator output not valid in the locale encoding (`text=True`) | `UnicodeDecodeError` is not caught, the restore is skipped and the seam's "NON-FATAL, never raised" contract breaks; the pattern existed before this change and the new helper keeps it | minor |
| L3-8 | `prepare_execute.py:573-576`, `:620-622` | a non-zero exit after the write | the comments say a late failure leaves a "partial artifact"; the generator writes atomically (`generate_executor.py:2390-2397`), so a complete new executor is left and the restore discards it — conservative, the stated reason is inaccurate | info |
| L3-9 | `prepare_execute.py:627-644` | the pre-existing slot is a symlink or unreadable, then an attempt replaces it and fails | the snapshot is `None`, so the restore deletes the replacement and the original non-usable file is lost; if the anchored attempt exits 0 with an empty new file nothing restores it and the cache snapshot captures that empty state; both unlikely behind the generator's guards | info |
| L3-10 | `prepare_execute.py:709` | a future caller of the seam that does not pass `detached` | the no-copy guarantee holds only when the caller passes the flag; the seam does not check whether HEAD is detached; both base-tree call sites pass it and `worktree-executor-refresh` never resolves the `-base` tree (the call-site half re-read at `git-workflow.py:2826`, `:2896`) | info |
| L3-11 | `git-workflow.py:2959` | a fresh non-detached `worktree-create` | reports `executor_source` but not `executor_produced`, while the reuse path (`:2839`) and both detached payloads report both; the documentation promises `executor_produced` only for `--detach` — leaf lead, not re-read | info |
| L3-12 | `prepare_execute.py:718` | the generator file is missing for a detached tree | one reason and no cache attempt, where the documentation says "a reason for each attempt"; correct (no attempt ran) but not covered by a test — leaf lead, not re-read | info |

**Layer 3 not shown by reading:** whether the seam behaves as read when the generator actually runs against a real cache in a vendoring checkout (L3-1's effect depends on the generator's `unchanged` skip, which was read, and on a plugin cache being installed, which is this machine's normal state) and whether the unanchored attempt in a consumer project reaches the cache leg — only a run shows either. The lane reports no end-to-end test.

**Layer 3 verdict:** findings — 1 major (L3-1), 6 minors, 4 infos.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| ADR-019 | an executor the seam could not produce is `absent` and never read as present | conforms | `prepare_execute.py:840-850` takes `present` from the file on disk; detached payloads carry `executor_produced` |
| ADR-019 | `absent` carries the reason of every attempt | conforms | `prepare_execute.py:750` joins both details; the reasons are generic (L3-2) |
| ADR-019 | an order the lane could not show is `none`, never `test-first` | conforms | `runbook-lane/SKILL.md:448-453`, `:466-468` |
| spec standing constraint | copy-from-main stays disabled for a detached tree | conforms | `prepare_execute.py:709-715`, `:757-759`; `git-workflow.py:2826`, `:2896` |
| spec standing constraint | a non-detached worktree keeps today's order exactly | conforms | `prepare_execute.py:721-723` then `:761-764`; the order is unchanged, but the 900 s timeout and restore-on-failure also apply to non-detached calls (L3-6) |
| spec standing constraint | no change to the `landing-facts` required keys | conforms | `runbook_lane.py` is not in the diffstat |
| spec standing constraint | `order` vocabulary unchanged | conforms | `runbook-lane/SKILL.md:417`, `:442` |
| spec standing constraint | no change to how the lane grades `mutation-after` or `none` | deviates | the new Commit-order rule changes which order is assigned under `required` (L1-5) |
| spec deliverable 1 | the cache attempt runs when marketplace-anchored generation leaves the slot empty | deviates | `prepare_execute.py:579-586` also treats a byte-identical unchanged executor as empty (L3-1) |
| `pm-dev-python:python-core` | no bare `except`; specific exception types | conforms | `prepare_execute.py:564`, `:567`, `:612`, `:629`, `:648` catch `TimeoutExpired` or `OSError` only |
| `pm-dev-python:python-core` | subprocess argv list, no shell | conforms | `prepare_execute.py:549-563` |
| `plan-marshall:ref-code-quality` | errors are not swallowed silently | deviates | `prepare_execute.py:629-630` and `:648-649` `except OSError: pass`; a failed restore is invisible in the verdict (L3-5) |
| CLAUDE.md § Documentation Standards | no timestamps or version history | conforms | the added lane text and `workflow-integration-git/SKILL.md` text carry no dates or changelog |
| CLAUDE.md § Documentation Standards | cross-reference instead of duplicating | deviates | `runbook-lane/SKILL.md:482-494` repeats the source vocabulary and production order from `workflow-integration-git/SKILL.md` (the leaf read `:591-595`) instead of linking to it — leaf's reading of the second location, not re-read |

## Minors kept here (no deliverable)

Under the `default` plan profile the minors and infos below stay in this record and are not staged.

| Finding | Severity | File:line |
|---------|----------|-----------|
| L1-4 lane text and spec wording disagree on whether `mutation-after` satisfies "fails at {sha}" | minor | `runbook-lane/SKILL.md:448`, `:473`, `:1284-1285` |
| L1-5 Commit-order rule moves `mutation-after` to `none` against a standing constraint | minor | `runbook-lane/SKILL.md:462-472` |
| L2-1 no test with a real cache-generated executor | minor (not shown) | `test_prepare_execute_execute_core.py` |
| L2-2 `order: none` sentence not shown to be pinned alone | minor (not shown) | `test_runbook_lane.py:3420` |
| L2-3 the lane's list of drifted test files names a declared file and omits `test_prepare_execute_execute_core.py` | info | the PR body |
| L3-2 generic reason hides the generator's real error | minor | `prepare_execute.py:586` |
| L3-3 path with a space is not recognised as a marketplace tree | minor | `prepare_execute.py:595` |
| L3-4 a read failure is reported as a walk-up | minor | `prepare_execute.py:612` |
| L3-5 non-atomic, silent restore | minor | `prepare_execute.py:640-649` |
| L3-6 timeout above the harness ceiling | minor | `prepare_execute.py:248` |
| L3-7 uncaught decode error | minor | `prepare_execute.py:554` |
| L3-8 to L3-12 | info | as in the table above |
| duplicated source vocabulary | info | `runbook-lane/SKILL.md:482-494` |

## Metrics and Anomalies

- Tokens: `unknown` (the harness measured none; recorded as unobserved, not zero).
- Duration: not reported by the lane.
- Model: `deepseek-v4.1-flash/high`, harness `opencode`, effort `high`.
- Anomalies: the executor version the lane reports (`0.1.2241`) is older than the registry pin at the time of the analysis (`0.1.2243`). The `landing-check` verb reports `complete: false` on `total_tokens` alone: no defect (ruling 2026-10-23 item 4). One routed build failed on a wrong test path and was re-issued (a red build, not a launch fault). Guard refusals recorded by the lane: one `Edit` of a bundle `SKILL.md` in the main checkout (R7, refused, redone in the worktree), one shell heredoc (R1, refused), one `mkdir -p` under `.plan/temp` (R2, refused); one read-class `grep -c` of the guard log was not blocked and is the lane's own admitted rule break. `guard.log` itself was not read by this analysis, so the refusal count is the lane's account.

## Routing and Merge Behavior

- Review: CodeRabbit (required, quota-limited) refused the first trigger on quota at 15:29, then reviewed `557114fee` on its own allowance at 16:32 with 4 findings (all fixed at `61fd540c7`, each thread replied and resolved; one first reply was mis-posted and corrected); Sourcery (optional) reviewed `b76e0a8ff` with 4 findings (fixed at `557114fee` / `61fd540c7`) and approved `61fd540c7`. The lane relied on the `review_complete_after_handling` exemption for later heads, and no re-trigger was posted. Re-read of the three review numbers with `runbook_lane review-gate --pr-number 2106` at the time of this analysis: `unresolved_review_threads: 0`, `review_body_findings_total: 0`, `merge_allowed: true`, `reason: all_handled` — equal to the landing's 0 and 0. The landing's `review_body_findings_handled: 0` is **not re-verified** against the progress file's eight `finding:` lines, which are inline threads and sit outside the body count.
- CI/merge: `verify` failed once on `61fd540c7` on an unrelated flaky teardown (`test_executor_recovery.py`, `shutil.rmtree` over 300 s, 35121 passed) and was green on re-run and at the merge head `05525aae6`; merged through the merge queue. Merge-group run `47555791589` concluded `success`. Cleanup: done (`cleanup_owed=false`).
- Sonar: the landing's `sonar_open_new_issues` is `n/a`; Sonar is not enabled for this project and is ignored (decision 2026-10-28).
- Collision: PLAN-LB-198 (WS-03) is running; its surface (`orchestrator.py`, `epic_spec_parser.py`) is disjoint from this plan's. No rebase conflict or re-verify signal was recorded.
- Surface declaration: six test files outside the declared surface (L2-3); the main new-test file `test_prepare_execute_execute_core.py` was the one that would have been missed by the gate. No other staged spec of this epic declares any of them, so no correction is owed to another spec.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-199 --status shipped`
- [x] row `pr` stamped — `orchestrator queue --set-row PLAN-LB-199 --field pr --value 2106`
- [x] row `landing` stamped — `orchestrator queue --set-row PLAN-LB-199 --field landing --value landings/PLAN-LB-199.md`
- [x] row `plan_marshall_plan_id` stamped — `orchestrator queue --set-row PLAN-LB-199 --field plan_marshall_plan_id --value rb-lb-199-consumer-base-evidence-and-order`
- [x] layer-1 verdicts persisted — `corpus set-verdict` for claim indexes 6, 7 and 9 (done before this report was written)
- [x] epic.md narrative reconciled against the queue rows (queue annotations, the consumer Open Defect, the new layer-3 Open Defect, a Decisions entry)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated
- [x] inbox message `rb-lb-199-consumer-base-evidence-and-order-001.md` archived, then `archive-plan --plan-id PLAN-LB-199`

## Follow-Ups

Routing applied under the `default` plan profile (`standards/plan-profiles/default.md`, Handling leftovers and Creating plans):

- **L3-1 (layer-3 major) is reported to the operator at once and is NOT staged.** A fix plan only on the operator's word. If asked, the surface is `prepare_execute.py` (`_executor_generation_attempt`: tell "unchanged" from "wrote nothing" by reading the generator's `executor_action` rather than the mtime), `runbook-lane/SKILL.md` and two test files; the same plan would carry L3-2 and L3-4, which sit in the same function.
- Minors L3-2 to L3-7, L1-4, L1-5, L2-1, L2-2 stay in this record.
- `/apply-changes` is owed before the installed bundles carry this plan: `workflow-integration-git` and `runbook-lane` changed bundle source, and the executor does not regenerate on its own.
- PLAN-LR-08 and PLAN-LR-09 (lessons-routing) still wait for PLAN-LB-198, not for this plan.
