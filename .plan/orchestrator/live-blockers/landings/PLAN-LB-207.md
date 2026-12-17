# Landing Analysis: PLAN-LB-207 — A refused reversal check hands the task back, and the diff recipe and its tests close the remaining silent-clean edges

epic: live-blockers
workstream: WS-01
pr: #2152 (https://github.com/cuioss/plan-marshall/pull/2152)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-207.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2152 is `merged` through the CI abstraction: merge commit `b8a71a7da1296cb3d66a22b7eedc678f62704a22`, parent `25fece51a` (the #2153 ledger land), head branch `fix/lb-207-reversal-check-error-disposition-and-recipe-hardening`. `git show --stat` reads 4 files, +367/-62, exactly the four declared. The lane's progress file (`.plan/temp/rb-lb-207-…/progress.md`) matches the message: D1 `8ffbd3125`, D2 `9c2074f58`, D3 `70f5c1ad2`, D4 `944cd01ab`, review fixes `b89716e60`/`9543647cd`/`c73a5ebd3`/`c6e05b52c`, base merge `d8b695f93`, merge queue run `49853050611`. The guard-log line the message cites reads exactly as stated: `.plan/temp/guard.log:1342`, `rule=R5`, `python3 .plan/execute-tool.py …ci checks wait --pr-number 2152 --timeout 540`, 2026-12-16T15:07:54Z. It is a runbook-lane message from harness `opencode`, model `deepseek-v4.1-flash/high`, effort `high`.

`inbox landing-check` reports `complete: false` on `total_tokens` alone, `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured` (neither side supplied), so the declared-versus-realized comparison above is the orchestrator's own `git show --stat`.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. State the hand-back for a refused diff, once | shipped-as-specified | `execute-task/SKILL.md:67` carries the `status: error` disposition in one sentence and names the three outcomes (re-read); the cross-reference at `workflow.md:86` and the reachable-refusal test `test_a_content_line_separator_is_refused` (`test_reversal_check.py:839-850`, re-read) |
| 2. Close the recipe's silent edges in the documents | shipped-modified | `--no-color` pinned at `workflow.md:79`, producer exit-status sentence `:82`, plain-`git` statement `execute-task/SKILL.md:30` (leaf). The snapshot-state paragraph at `:62` (re-read) goes beyond "name the read or state what the leaf does instead": it adds a SHA-256 comparison and a decision-log corroboration rule, both from CodeRabbit review-body findings (`b89716e60`, `c6e05b52c`); the SHA-256 step has no sanctioned way to be performed (L3-2) |
| 3. Make a directory decision readable or refused | shipped-modified | `reversal_check.py:790-815` (re-read): a directory `path_preserved` is read as a prefix over the CHANGED files, line kinds over a directory are `not_checkable`; the spec's wording was "a deletion of every file under it", which a diff cannot decide (L1-1, L3-1) |
| 4. Repair the tests, cover D2 and D3 | shipped-modified | every named repair exists with a matched control (`test_reversal_check.py:578-586`, `:617-645`, `:792-860`, `:1052-1210`, `:1226-1290`); two lane claims are not borne by the diff (L2-2, L2-3) |

## Three-Layer Analysis

The landing was read on three layers by one read-only `execution-context-level-5` leaf, dispatched for this landing alone as the dispatch rule requires for every full ship. The orchestrator re-read the points marked "re-read" at `b8a71a7da` (the main checkout was on that commit's descendant `8a843ff70`, which does not touch these files); every other point is an unverified lead. The reading is by reading: no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: the change spans a checker script, its 327-line test file and two normative documents whose statements must agree with the code.
- **Verdict:** layer 1 findings (1 minor, infos); layer 2 findings (3 minors, 1 info); layer 3 findings (**2 majors**, 4 minors, 1 info). No blocker.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-0 | Every OBSERVED premise holds at the parent: `SKILL.md:67` named only a reversal and `not_checkable`; the recipe had no `--no-color` and no exit-status rule; an empty diff text is not refused; the decision path was looked up exactly | checked (leaf) | confirms | `execute-task/SKILL.md:67`, `workflow.md:79`, `reversal_check.py:677`, `:790` (leaf; `:790-815` re-read at the merge) |
| L1-1 | D3's chosen reading "deleting every file under the directory is a reversal" cannot be decided from a diff, which lists only changed files; the landing substituted "every changed file" and says so only in the docstring | checked | refutes | `reversal_check.py:749-753` and `:796` re-read; consequence in L3-1 |
| L1-2 | The two spec HYPOTHESES are refuted as the lane says: no `manage-*` verb reports the four-way snapshot state (`snapshot_state` is internal, `_criteria_snapshot.py:727`), and a line kind over a changed directory is `not_checkable`, never a prefix match | checked (leaf) | confirms | `_criteria_snapshot.py:727-753`, `reversal_check.py:806-809` (`:806-809` re-read) |
| L1-3 | The exact source vocabulary `review_support open-criteria` emits (`snapshot`, `none`, `frozen_tampered`, `frozen_deleted`), which `SKILL.md:62` states, was not read | not_shown_by_reading | none | `phase-6-finalize/scripts/review_support.py` |

**Layer 1 verdict:** findings — 1 minor, 2 infos; 1 not shown by reading. Layer-1 verdicts are not persisted onto the spec: it is archived in this same reconciliation.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `execute-task/SKILL.md:67` (re-read), `workflow.md:74,86` (leaf) | `test_a_content_line_separator_is_refused` asserts the separator detail (`:850`, re-read) | none | checked |
| 2 | `workflow.md:79,82`, `execute-task/SKILL.md:30,62` | the recipe test reads its flag list from `workflow.md` and every flag is load-bearing (`:1226-1290`, diff re-read; the `index` assertion uses `re.search`, so it holds if one index line has full width, leaf); the prose at `SKILL.md:62` has no test, as documents do not | the SHA-256 and decision-log rules at `:62` exceed the spec's "name the read" (scope expansion, from review findings, info) | checked |
| 3 | `reversal_check.py:784-823` (re-read) | seven directory tests, each with counts asserted (`:1052-1210`, five re-read) | **`:786-788` (a path that is empty after normalising `/`, `./` or `//` is now `not_checkable`) is reached by no test**: the only `./` test (`:501`) uses a prefixed real path | checked |
| 4 | the test file | see rows 1 to 3 | **L2-2** the lane says "no pre-existing assertion removed or relaxed" besides two `startswith` → `in` changes; the diff (re-read) shows the separator control `test_the_same_content_line_without_a_separator_is_read` previously matched the whole line `olddiff --git a/phantom.py b/phantom.py` (proving the content was captured) and now matches `keep-me`, so the captured-content property is no longer asserted (rewritten with a docstring reason, not deleted). **L2-3** the copy control `_COPY_DIFF_WITHOUT_COPY_DETECTION_CONTROL` differs from `_COPY_DIFF` in the header, the mode line, the index line, the file headers and the hunk (re-read), so it is not the "single-variable" control the lane states | checked |

**Layer 2 verdict:** findings — 3 minors (unreached `:786-788`, relaxed separator-control assertion, multi-variable copy control), 1 info (scope expansion at `SKILL.md:62`). Every touched file is explained by a deliverable. Not shown by reading: the `mutation-after` failing runs and the 35489-test pass at the final head.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `reversal_check.py:796` (re-read), `test_reversal_check.py:1145-1159` (re-read) | `path_preserved` `src/pkg`; the diff deletes only `src/pkg/a.py` while `b.py` and the rest of the directory are unchanged | `all(changes[key].deleted …)` is true over the one changed file, so `reversal_count` is 1 ("deleted every changed file under the preserved directory") and the leaf must hand a legitimate task back. The test pins this single-file case as a reversal. The direction is fail-closed (over-reports), never a silent pass | **major** |
| L3-2 | `execute-task/SKILL.md:62` (re-read); no digest or hash verb in `manage-files` or `manage-status` scripts (re-read by search: the only hit is a docstring) | any task whose plan recorded a criteria freeze | the leaf must compare the SHA-256 of the exact snapshot bytes with `snapshot_digest`, but no sanctioned verb computes a digest, `.plan/` reads go through `manage-*` scripts, shell hashing and inline Python are forbidden, and stdout of `manage-files read` is not an exact-byte channel (leaf). The step is skipped (the tamper check silently absent) or the rules are broken, or the leaf hands every such task back; reading cannot show which | **major** |
| L3-3 | `reversal_check.py:790-823` (re-read) | `path_preserved` `x` where `x` was a directory; the diff deletes every `x/*` file and creates a file `x` | the exact match at `:790` takes the file branch, so the result is touched-not-reversed although the directory is gone; the leaf documents it at `workflow.md:84` (leaf), but it is a silent miss | minor |
| L3-4 | `reversal_check.py:784-815` (re-read) | `path_preserved` `.`, `/src/x` or `src//x` over a diff that deletes the whole tree or that file | after normalisation no key equals the path and none starts with `path + '/'`, so the decision counts as untouched, a pass on an unreadable spelling | minor |
| L3-5 | `reversal_check.py:677-681` (leaf) | an empty diff file from a zero-exit cause (wrong working directory, a `diff.relative` setting) | `status: success` with every decision untouched; the only guard is the producer exit-status sentence at `workflow.md:82` | minor |
| L3-6 | `execute-task/SKILL.md:44` (leaf) | reading "the plain `git` statement in the bullet above" | the nearest bullet above is the ATTEMPT logging rule at `:42`, not the statement at `:30` | minor |
| L3-7 | `execute-task/SKILL.md:67` (leaf) | a repository whose files legitimately carry a form feed, U+2028 or a non-UTF-8 byte | the `status: error` hand-back gives no resolution path and blocks every task touching them on every retry; the separator refusal is the PLAN-LB-206 trade-off the spec keeps | info |

**Layer 3 not shown by reading:** whether leaves in practice skip, stall on, or work around the digest step (L3-2).

**Layer 3 verdict:** findings — 2 majors, 4 minors, 1 info. Confirmed by the leaf and not re-read: the prefix test is sound (`startswith(path + '/')`, trailing `/` and `//` normalised at `:784-785`), the replacement fix clears a deletion on a same-path creation (`:619-624`), `checkable_count` keeps its meaning (`:754-757` re-read), the success envelope fields and error taxonomy are unchanged (`:888-900`), and the directory keys are sorted.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Documentation Standards | No version history, no timestamps, current state only | conforms | no dated or transitional wording in the changed docs (leaf) |
| CLAUDE.md § Documentation Standards | No duplication | deviates | the directory-prefix reading is stated three times: `reversal_check.py:49-53` (leaf), `:749-753` (re-read), `workflow.md:84` (leaf); the spec named two |
| plan-marshall:persona-plan-marshall-agent | `.plan/` access only through `manage-*` scripts | deviates | `execute-task/SKILL.md:62` asks for a SHA-256 no `manage-*` verb provides (L3-2) |
| pm-dev-python:python-core | Type annotations, no silent except | conforms | no new `except`; annotations kept (leaf) |
| pm-dev-python:pytest-testing | Determinism, isolation | conforms | `tmp_path`; the recipe test isolates git config (leaf) |
| pm-dev-python:pytest-testing | Matched controls differing in one variable | partially | mnemonic, directory, line-over-directory and separator controls exist; the copy control varies several things (L2-3) |
| plugin-script-architecture | TOON output contract and error taxonomy | conforms | `status: error` at exit 0 through `_emit_error`; no new code (leaf) |
| plugin-script-architecture | Every new branch has a test that reaches it | deviates | `reversal_check.py:786-788` (re-read) |

## Minors kept here (no deliverable)

| Finding | Severity | File:line |
|---------|----------|-----------|
| L1-1 D3's prefix reading cannot be decided from a diff | minor | `reversal_check.py:749-753`, `:796` |
| L2-1 empty path after normalisation has no test | minor | `reversal_check.py:786-788` |
| L2-2 the separator control's captured-content assertion was replaced | minor | `test_reversal_check.py:853-860` |
| L2-3 the copy control is not single-variable | minor | `test_reversal_check.py:617-625` |
| L3-3 a directory replaced by a file reads touched-not-reversed | minor | `reversal_check.py:790-823` |
| L3-4 `.`, `/src/x` and `src//x` spell an untouched pass | minor | `reversal_check.py:784-815` |
| L3-5 an empty diff from a zero-exit cause reads clean | minor | `reversal_check.py:677-681` |
| L3-6 an ambiguous "bullet above" pointer | minor | `execute-task/SKILL.md:44` |

## Metrics and Anomalies

- Tokens: `unknown` (the harness measured none; no defect).
- Duration: not supplied. The lane's own times: PR opened about 14:15+01:00, CodeRabbit reviewed at the first head, merged by queue run `49853050611`.
- Anomalies: the build server preflight read `down` (`unreachable`) for the whole run, so all 28 builds ran `in_process_fallback` (the fourth lane in a row after 212, 214 and 211); the routed `verify` at `8c372cbb3` hit its learned bound (`timeout_used_seconds` 1881) and the lane continued with `quality-gate` plus `module-tests`; the lane merged `main` into its branch once (`d8b695f93`) after the #2153 ledger land. **Rule check of the lane (its own report, the R5 line re-read at `guard.log:1342`):** one guard refusal (R5, a typo `execute-tool.py` for `execute-script.py`, corrected at once); no other session-tree guard entry; the "four inline threads" in the Reviewers paragraph is three in the Findings list (the review gate reads 0 unresolved either way). The lane's free-text operator message about merging past a CodeRabbit quota refusal was not used, as a qualifying review existed.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed `8c372cbb3` and `d8b695f93`; three inline threads fixed and replied and resolved, two review-body architecture findings answered (`b89716e60`, `c6e05b52c`), no re-trigger for later heads under `review_complete_after_handling`. Sourcery (optional) refused on quota. `review-gate --pr-number 2152` re-read for this analysis: 0 unresolved threads, 0 body findings, `merge_allowed: true`, `all_handled` — equal to the landing's three numbers; `review_body_findings_handled` 0 of 0 is trivially equal, and the two body findings the lane answered are not counted by the parser.
- CI/merge: merged through the merge queue (run `49853050611` success); CI green on `c6e05b52c`.
- Sonar: `n/a` (the project does not enable Sonar here); the lane's `sonar-roundtrip` read `not_configured`.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-207 --status shipped`
- [x] row `pr` stamped — `2152`
- [x] row `landing` stamped — `landings/PLAN-LB-207.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-207-reversal-check-error-disposition-and-recipe-hardening`
- [x] epic.md narrative reconciled: a Decisions entry (with the two reported layer-3 majors); no new Open Defect (nothing high or critical)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated and committed with the row change

## Follow-Ups

Routed per the `default` plan profile (`standards/plan-profiles/default.md`, Handling leftovers), with the operator's focus rule for this epic (only high and critical items are tracked in `epic.md`):

- **Two layer-3 majors are reported to the operator at once and NOT staged**: L3-1 (a directory `path_preserved` decision reads one deleted file as a reversal) and L3-2 (the SHA-256 comparison `execute-task/SKILL.md:62` demands has no sanctioned way to be performed). Both are fixes on the surface PLAN-LB-217 already declares (`execute-task/SKILL.md`, `workflow.md`, `reversal_check.py`, `test_reversal_check.py`); PLAN-LB-217 is staged with 3 of 8 deliverables and its dependency on this plan is now met, so on the operator's word they join it through `corpus append-deliverable` while it is staged, ahead of its emit.
- The layer-2 and layer-3 minors are reported and NOT staged; they would join the same plan or the next reusable leftover plan.
- Lane-level observations, recorded here and not tracked: the learned build timeout bound expired again on a full `verify`; and a ledger-only move of `main` (#2153, nine `.plan/orchestrator` paths) cost the waiting lanes of both 207 and 211 a fresh override question, because the lane reads any moved `.json` path as new logic.
- Bundle source changed (`execute-task`, `phase-5-execute`), so `/apply-changes` is owed for 207 as for 211, 212 and 214.
