# Landing Analysis: PLAN-LB-176 — `mark-step-done` tied to the recorded build verdict

epic: live-blockers
workstream: WS-01
pr: #2054 (merge commit `631fe238d075a628463aee6d71b976b713f7aec2`)

> Landing record for one shipped plan. Written by the `analyze` verb after verifying claims against ground truth (actual code, PR state). A pasted claim is a lead, never a fact.

## Deliverable Fidelity vs Spec

Ground truth read by the orchestrator: `ci pr view` (merged), `git diff --stat 631fe238d^ 631fe238d` (16 files: `_cmd_mark_step.py` +392, `manage-status.py`, `manage-status/SKILL.md`, `_ledger_core.py`, `phase-6-finalize/SKILL.md`, `pre-push-quality-gate.md`, fixtures and six test files), `review-gate --pr-number 2054`, `inbox landing-check`.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 build-verdict tie with refusal codes and an explicit override | shipped-modified | `_cmd_mark_step.py:404-605`, `:1010-1108`; keyed on the worktree currency hash, not HEAD; an unrequested re-stamp exemption at `:1017-1033`, `:1079-1080` (see L3-1) |
| D2 re-fire trail | shipped-modified | the omission lives in dispatcher prose (`phase-6-finalize/SKILL.md` item 1's RE-FIRE/RETRY branches), not in `ci_verify.py`; the fix is prose, pinned by a phrase-presence test |
| D3 tests | shipped-as-specified, ordering `mutation-after` | `test_mark_step_done_build_verdict.py`, `test_refire_emits_step_start_line.py`; the lane states the order honestly |

Declared surface: `_cmd_mark_step.py`, `test_mark_step_done.py`, hypothesis `ci_verify.py`. `ci_verify.py` was NOT touched (the hypothesis is refuted, as the lane reports). Changed outside the declared surface: `manage-status.py` (the flag), `manage-status/SKILL.md`, `_ledger_core.py` (`read_entries_strict`), `phase-6-finalize/SKILL.md`, `pre-push-quality-gate.md`, shared fixtures and four existing test modules; each is explained by a deliverable.

## Three-Layer Analysis

- **Dispatch:** one read-only leaf (`execution-context-level-5`) — reason: every full-ship landing gets its own leaf.
- **Verdict:** layer 1 findings (1 major, 2 minor); layer 2 findings (1 major per the leaf, 4 minor, 2 not shown by reading); layer 3 findings (**1 blocker per the leaf**, 2 major, 5 minor).
- **Points re-read by the orchestrator at `file:line`:** `_cmd_mark_step.py:500-604` (the build-row reader), `:1010-1108` (the tie and the exemption); `manage-status.py:528-552` (the override flag); `manage-status/SKILL.md:448-455`; `_push_gate.py:86-123`. **Leaf-reported and NOT re-read (unverified leads):** the "eight versus ten branches" count, the freshness-gate predicate differences, the cwd-resolved ledger path, the torn-line and non-UTF-8 reader behaviour, `worktree_sha.py:99-116`, the exit-code table change at `manage-status/SKILL.md:2244-2280`, and the `_BUILD_GATE_PHASE` literal duplication.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence |
|---------|-------|---------|----------|----------|
| L1-1 | D1's "a row for another HEAD is always refused" clashes with the dispatcher's item-5f flow, which re-stamps `head_at_completion` at a commit no build observed; the spec did not foresee it, so the lane added an exemption the spec never authorised | checked (the exemption re-read) | refutes | `_cmd_mark_step.py:1017-1033`, `:1079-1080` |
| L1-2 | the spec keys the row on "the current HEAD"; ledger rows are keyed on the working-tree currency hash | checked (leaf) | refutes | `worktree_sha.py:99-116` |
| L1-3 | the spec ties only `--outcome done`; a `skipped` outcome on `pre-push-quality-gate` bypasses the tie, and the push gate passes on an absent or matching head regardless of outcome | checked (re-read) | refutes | `_cmd_mark_step.py:1028`, `_push_gate.py:109-121` |

**Layer 1 verdict:** findings — 3 (L1-1 major, L1-2 and L1-3 minor).

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `_cmd_mark_step.py:404-605` | `test_mark_step_done_build_verdict.py` (red, green, other-tree, absent, unreadable, override) | the narrative says the `other_head` diagnostic carries `log_file`; it does not (`:548-561`, `log_file` stays null) | checked |
| D2 | `phase-6-finalize/SKILL.md` item 1 | `test_refire_emits_step_start_line.py` checks only that the phrase "item 2" appears in each branch | the fix is prose; no code emits the line, so the guarantee rests on the dispatcher following the text (leaf) | checked |
| D3 | the test modules | n/a | D3's "written against the unfixed tree first" is met only in the `mutation-after` sense | checked |

Also reported by the leaf: the exit-code column of every existing `mark-step-done` error code changed from 1 to 0 in `manage-status/SKILL.md`; no deliverable explains it and only a run can settle its accuracy (not shown by reading). **Layer 2 verdict:** findings — 4 minor plus 1 major (the narrative's re-fire claim holds only while the tree is unchanged, see L3-1), 2 not shown by reading.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `_cmd_mark_step.py:1033`, `:1079-1080` | a step already recorded `done` (every final-round re-fire), a red build at one tree, any later change to the tree (a commit of the same content, an edit, a new untracked file), then `mark-step-done --outcome done` with no override | the exemption admits any `build_verdict_other_head` refusal on a re-stamp without reading the newest row's status (carried at `:553`); `done` is recorded, `head_at_completion` moves, and the push gate passes. The code comment at `:1017-1026` states the opposite. No test covers it | **blocker (leaf's grade)** |
| L3-2 | `manage-status.py:534-552` | a leaf that hits a refusal retries with `--build-verdict-override "flaky"` | the override takes any non-blank text with no operator-answer provenance (the merge-authorization override requires one); `done` is recorded over a red build and the override was never the operator's decision | major |
| L3-3 | `manage-status/SKILL.md:452` | n/a | says the tie uses `read_entries` and "the same predicate the push freshness gate applies"; the code uses `read_entries_strict` (`:504`) and takes the last row for the tree from any plan or scope; the freshness gate's extra checks were not re-read | major (doc drift) |
| L3-4 | `_cmd_mark_step.py:542` | a red build whose tree-hash capture failed (`worktree_sha` null) | a row with no hash never matches, so an earlier green row for the tree decides | minor |
| L3-5 | `_ledger_core.py:166-180` (leaf) | a torn final line or a non-UTF-8 byte | the strict reader still skips malformed lines; a non-UTF-8 byte raises instead of returning a coded refusal | minor |
| L3-6 | `_cmd_mark_step.py:145` (leaf) | n/a | docstring says `read_entries`, code uses the strict reader | minor |

**Layer 3 not shown by reading:** whether the real arm order of `pre-push-quality-gate` and the item-5f re-stamp produce the L3-1 input at runtime; only a run can show it. **Layer 3 verdict:** findings — 6 (1 blocker, 2 major, 3 minor).

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| ref-code-quality | fail closed: an unread or unknown input never yields a clean verdict | deviates | `_cmd_mark_step.py:1079-1080`, `:542` |
| ref-code-quality | tests include the input that must be refused | deviates | no test for a re-stamp over a red earlier-tree row |
| ref-code-quality | no contract or doc drift | deviates | `manage-status/SKILL.md:452`, `_cmd_mark_step.py:145` |
| pm-dev-python:python-core | no broad `except Exception` | deviates | `_cmd_mark_step.py:424` (documented fail-closed) |
| spec constraint | the gated set is reused, not restated | conforms | `_cmd_mark_step.py:423` |
| CLAUDE.md § Commit Trailer | plan-marshall trailer | conforms | the extra human co-author line is GitHub's squash |

## Metrics and Anomalies

- Tokens: `unknown`.
- Anomalies: 27 routed builds, all `daemon_longpoll`, queue waits up to about 33 minutes; two guard refusals (R2 `rm` of three files in the base worktree, R5 a mistyped executor form); the lane used `git clean`, `git checkout-index` and a base-tree detached worktree; one operator question (the `uv.lock` churn) answered "commit it as its own chore commit, land it separately".
- The PR body promises a separate follow-up PR for the `uv.lock` refresh; the landing says that PR is moot because the base merge already brought the lock current, and none was opened. The two texts disagree, and PLAN-LB-175's branch carries a `uv.lock` re-lock.

## Routing and Merge Behavior

- Review: CodeRabbit required, ten inline findings over two reviews, all fixed; the first trigger was rate-limited and the lane waited two 90-minute windows before the escalated trigger produced the review (the quota behaviour PLAN-LB-179 targets). Sourcery refused on its quota (optional). `review-gate --pr-number 2054` re-reads 0 threads and 10 findings, which agree; `handled` re-reads 0 and is **not re-verified**.
- CI/merge: merged through the queue as `631fe238d`; one base-branch merge during the run.
- Sonar: `n/a`.

## Reconciliation Actions

- [x] row `status` → `shipped`
- [x] row `pr` stamped `2054`
- [x] row `landing` stamped `landings/PLAN-LB-176.md`
- [x] row `plan_marshall_plan_id` stamped `rb-lb-176-mark-step-done-build-verdict`
- [x] `epic.md` narrative reconciled (Open Defect for L3-1)
- [x] resume anchor updated; `queue-view.md` regenerated

## Follow-Ups

- **L3-1 is reported to the operator at once and is NOT staged**; it becomes a fix-plan spec only on the operator's word. Suggested members when it does: require `build_status == success` on the newest named row before admitting a re-stamp (or key the exemption on the item-5f commit), a test for a re-stamp over a red earlier-tree row, operator provenance on the override (L3-2), and the doc corrections (L3-3, L3-6).
- `mark-step-done --build-verdict-override` is a new flag: **`/apply-changes` is owed** before a harness can pass it.
