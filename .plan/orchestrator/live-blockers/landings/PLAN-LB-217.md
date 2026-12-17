# Landing Analysis: PLAN-LB-217 — The reversal check's verdict is recorded at close, a recorded decision check is accepted, and a directory reversal is decided from the whole directory

epic: live-blockers
workstream: WS-01
pr: #2160 (https://github.com/cuioss/plan-marshall/pull/2160)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-217.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2160 is `merged` through the CI abstraction: merge commit `d8a83ed536a8f010b8daa8105a03c62626e7bbb4`, parent `7dbc815f9` (the #2156 merge), head `a962f00e8`. `git show --stat` reads 20 files, +2457/-188, against 9 declared. The leaf lists every file outside the declared surface as explained: the existing close-flow tests and two fixture modules gained verdict flags (fallout of deliverable 1), `manage-tasks.py` gained the argparse flags, `_task_artifacts.py` moved `is_object_id` into `script-shared`, `decision_check.py` and `worktree_digest.py` are the new shared modules, and three SKILL.md files gained the canonical blocks for the new flags and verbs. The lane's progress file (`.plan/temp/rb-lb-217-…/progress.md`) matches the message: D1 `470aa7054`, D2 `6833da6f0`, D3 `dfb98a89e`, D4 `de3397067`, D5 `a843230aa`, merge-queue run through #2160. `review-gate --pr-number 2160` re-read at the merged PR: 0 unresolved threads, 0 body findings, `review_body_findings_handled_complete: true`, `merge_allowed: true`, `reason: all_handled`. The guard-log lines the message cites read as stated: `guard.log:1351` (`rule=R5`, `python3 -c "print(1)"`) and `:1352-1358` (seven `rule=R2` `cp` attempts into the `-base` worktree). It is a runbook-lane message from harness `opencode`, model `deepseek-v4.1-flash/high`, effort `high`.

`inbox landing-check` reports `complete: false` on `total_tokens` alone, `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured` (neither side supplied), so the declared-versus-realized comparison above is the orchestrator's own `git show --stat`.

**Halt-answer provenance:** none to read. A runbook lane has no halt store, and the message records no halted step and no operator question. Nothing is flagged.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Record the check's verdict at the closing `finalize-step` and refuse to close without one | shipped-modified, objective partly unmet | the verdict is stored on the task record and the close refuses missing, stale, reversal, error, not-checkable-unconfirmed and decisions-changed states (`_cmd_step.py:298-376`, re-read). The gate binds a digest of the live worktree to the close, not the verdict to the check: **L3-1 to L3-3** below |
| 2. Accept a recorded check on an approved decision | shipped-as-specified | `criteria-authorize` carries the `check` key as an optional entry field with no schema migration, the digest is re-recorded over the new bytes, and a legacy entry reads as `check: null` (leaf, `_criteria_snapshot.py:2238`) — the spec hypothesis is confirmed |
| 3. State the contract once and cover it with tests | shipped-modified | `execute-task/SKILL.md:62-67`, `workflow.md:113` carry the contract (leaf); the rewritten tests keep their assertion change with a stated reason and none is deleted (leaf). **L2-1** the orchestrator's owed close is left undocumented for the new gate; **L2-3** several refusal branches have no test |
| 4. Decide a directory `path_preserved` reversal from the whole directory | shipped-as-specified | `_BaseTree` reads the base tree with `--full-tree`, a root-relative lookup, `--literal-pathspecs` and an object-id base ref; partial deletion is `touched_not_reversed`, full deletion or replacement by a file is a reversal, an unreadable base is `not_checkable` (leaf, `reversal_check.py:766`). The criterion counts a directory whose files were all renamed inside it as a reversal (`:907`, leaf), which fails toward hand-back |
| 5. Give the snapshot digest comparison a sanctioned verb | shipped-as-specified | `criteria-decisions` is the decision authority with a single read and an exact-bytes digest; `criteria-state` is diagnostic only; the unperformable manual comparison is gone (leaf, `execute-task/SKILL.md:62`) |

## Three-Layer Analysis

The landing was read on three layers by one read-only `execution-context-level-5` leaf, dispatched for this landing alone as the dispatch rule requires for every full ship. The orchestrator re-read the points marked "re-read" at the checkout HEAD `d8a83ed53` (the merge itself); every other point is an unverified lead. The reading is by reading: no build, no test run, no write. The leaf skipped logging and read the workflow document straight from `marketplace/bundles` instead of through the resolve-workflow call (its own disclosure, harmless for a read).

- **Dispatch:** one read-only leaf per landing, dispatched together with the 216 and 218 leaves — reason: the change spans a close gate, a reversal check, two new shared modules, a criteria-snapshot verb surface and a test fixture set whose statements must agree with the code.
- **Verdict:** layer 1 findings (1 minor, 1 info); layer 2 findings (**1 major**, 4 minors, infos); layer 3 findings (**4 majors**, 8 minors, infos). The close gate proves a check ran after the last edit, not what it reported.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | D1's edge "a plan with no approved decisions closes with verdict `none`" names no authority establishing that there are none, and D2 keeps enumeration on the leaf side, so the Done-when can be met without closing the objective's omitted-decision gap at the gate | checked | refutes | `execute-task/SKILL.md:65` (leaf) |
| L1-2 | D4's criterion counts a directory whose files were all renamed or replaced inside it as a reversal (`--no-renames` makes it delete plus add) while the directory still exists, so the criterion and "keeps the path in the tree" disagree; it fails toward hand-back | checked | refutes | `reversal_check.py:907` (leaf) |
| L1-3 | The spec hypothesis that `criteria-authorize` carries `check` without a schema migration holds | checked | confirms | `_criteria_snapshot.py:2238` (leaf) |

**Layer 1 verdict:** findings — 1 minor (L1-1, and it is the root of L3-3). Layer-1 verdicts are not persisted onto the spec: it is archived in this same reconciliation.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `_cmd_step.py:298-376` (re-read) | the finalize tests monkeypatch the digest (leaf); the narrative's claims about the stored verdict and the refusal codes hold (leaf). **L2-1 (major)** the orchestrator's owed close is still documented as `finalize-step --step {last} --outcome done --verification-complete` with no verdict flags, and the same row tells the orchestrator to stage and commit gate-rewritten files before it (`execution.md:443`, re-read; the file is not in the diff). With no supplied verdict the close takes the stored-verdict arm (`_cmd_step.py:343-364`, re-read) and refuses `reversal_verdict_stale` when the digest differs from the one recorded at the leaf's owed call. A build that rewrote files changed the worktree content, so the close refuses; the lane's rollout note ("the hand-back must supply a fresh verdict") appears in no changed document and nothing names who runs the check (leaf for the no-rewrite caveat is the orchestrator's own reading) | none | partly |
| 2 | `criteria-authorize` | the schema and legacy-entry tests (leaf) | none | checked |
| 3 | docs and tests | **L2-2** the docs say the check outputs "the worktree_digest of the evaluated state" (`phase-5-execute/SKILL.md:1634`, `execute-task/SKILL.md:65`, `workflow.md:86`, leaf) while the code hashes the live worktree and never the diff it evaluated (`reversal_check.py:1059`, re-read). **L2-3** no test reaches `reversal_status_invalid` (`_cmd_step.py:93-116`), `criteria-decisions` `frozen_snapshot_deleted`/`snapshot_absent` (`_criteria_snapshot.py:852-868`), or a verdict `none` supplied on a plan with `authorized_changes`; no test asserts the check's digest equals `finalize-step`'s for one tree; the fifo digest is asserted non-`None` only (leaf). **L2-4** the fixture default `reversal_status='clean'` hashes the real repository checkout inside a broad `except` that returns `None` (`_manage_tasks_fixtures.py:216`, leaf), so every close test depends on the live repo's untracked state | docs and fixtures explained | partly |
| 4 | `reversal_check.py:766` | directory tests (leaf) | none | checked |
| 5 | `_criteria_snapshot.py`, `execute-task/SKILL.md:62` | digest tests (leaf) | none | checked |

**Layer 2 verdict:** findings — 1 major (L2-1), 3 minors (L2-2 to L2-4), infos. Not shown by reading: the lane's mutation-after runs and its 35691-test pass.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `_cmd_step.py:299-341` (re-read) | the leaf closes with `--reversal-status clean` plus the `worktree_digest` of ANY `reversal_check` run on the current tree (for example one over an empty decisions document) | the status, count and not-checkable flags are free leaf flags and the only binding is `supplied_digest == digest` (`:327`); the gate shows that some check ran after the last edit, not what it reported, so a reversal can close as `done` | **major** |
| L3-2 | `reversal_check.py:1046`, `:1059` (re-read) | a stale diff from before a later edit, an empty diff, or a diff missing untracked files (no `git add -N`) | the digest hashes the live worktree at check time and is independent of the `--diff` file read at `:1046`, so such a diff yields `clean` or `none` with a digest that matches at close. The lane calls this a narrow stale-patch window; no diff is bound to the digest at all, and the script already carries `--base-ref` and `--repo-root` and could produce the diff itself (leaf for the producer-side claim) | **major** |
| L3-3 | `_cmd_step.py:298`, `reversal_check.py:1021` (`:1021` re-read; `_reversal_refusal` body not re-read) | an empty decisions document on a plan whose outline carries `authorized_changes` | the check returns verdict `none` whenever the leaf's own decisions document is empty (`:1021`) and nothing compares it against `criteria-decisions` or `authorized_changes`, so an omitted decision is still invisible at the gate — the objective's own headline (L1-1) | **major** |
| L3-4 | `worktree_digest.py:131-137` (recursion re-read; the `rev-parse` step above `:95` leaf only) | a repository with an uninitialized submodule (an empty gitlink directory, as `git worktree add` leaves it) | `is_dir()` is true so the digest recurses; `rev-parse --show-toplevel` from the empty directory resolves to the parent worktree and `git diff` against the gitlink sha fails there, so the digest is `None` and every close refuses `reversal_verdict_unobserved` with no stated recovery. It fails closed, but it blocks the close completely in a consumer repo that uses submodules with plan worktrees | **major** |
| L3-5 | `_cmd_step.py:143`, `:333`, `:377-380` (leaf; `:333`, `:377-380` re-read) | an unrelated decision-log append between recording and reuse; a non-closing or owed call with a supplied verdict | `decisions_digest` hashes all of `logs/decision.log`, so any append (for example the `budget_yield` entry) refuses `reversal_decisions_changed`; on the supplied path the decisions digest is taken at close time and not when the check ran, so a `criteria-authorize` between check and close goes undetected; and an unobserved decisions digest is stored as `None` and later reported as `reversal_decisions_changed`, the wrong code | minor |
| L3-6 | `phase-5-execute/standards/workflow.md:82`, `_cmd_step.py:253`, `:321` (leaf; `:253`, `:321` re-read) | a baseline-less `in_progress` task told to use literal `HEAD` | `HEAD` fails the object-id pattern, so the digest is `null` and the close refuses unobserved permanently, because an already-opened task never captures a baseline at finalize; the only recovery (move the status away and back) is undocumented. This is the lane's own rollout note, and is what a task already running when the gate landed will hit | minor |
| L3-7 | `_criteria_snapshot.py:908`, `:899` (leaf) | a non-dict `authorized_changes` entry; a snapshot with a foreign schema | the entry is dropped with a bare `continue` and a non-list reads as `[]`, both returning success with the decision silently omitted (ADR-019, and the docstring at `:843`); `criteria-decisions` refuses a foreign schema as `snapshot_unreadable` while `criteria_state` reports the same file `frozen`, and the freeze classification now exists three times with different words | minor |
| L3-8 | `reversal_check.py:950`, `worktree_digest.py:119`, `:24` (leaf) | a `path_preserved` path absent at a readable base whose diff only creates files under it; untracked non-regular entries and file modes; unpinned `diff.context`/`diff.algorithm`/`core.autocrlf` | the first is reported `not_checkable` with the false detail "base contents could not be read" and forces a confirm-by-reading; an untracked nested repository's contents and a `chmod +x` change no digest bytes; the unpinned config is stable on one machine (not shown mid-task) | minor, info |

**Layer 3 not shown by reading:** whether the digest config can change mid-task, and whether the CI flake on the fixture-driven tests is independent of it.

**Layer 3 verdict:** findings — **4 majors** (L3-1 to L3-4), 4 minors, infos. Confirmed by the leaf and not re-read: the duplicated `_OBJECT_ID_RE` and the redundant branch (the lane's own self-review residue), and the base-tree lookup properties (`reversal_check.py:766`).

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md | current state only | conforms | the doc edits state present behaviour (leaf) |
| CLAUDE.md | no duplication | deviates | `_OBJECT_ID_RE` in `reversal_check.py:738` and `worktree_digest.py:22`, the freeze classifier three times in `_criteria_snapshot.py`, the digest helper copied into three test modules (leaf) |
| pm-dev-python:pytest-testing | docstrings state the invariant, no superseded behaviour | deviates | "Rewritten reason:" docstrings at `test_manage_tasks_finalize_step.py:622`, `test_reversal_check.py:1111` and a "(deliverable 2)" header at `:1540` (leaf) |
| pm-dev-python:pytest-testing | a test fails when the behaviour is removed | deviates | L2-3 |
| pm-dev-python:pytest-testing | a matched control differs in one variable | deviates | `test_manage_tasks_finalize_step.py:1168` changes status and count together; the `criteria-state` test uses different seeds (leaf) |
| pm-dev-python:pytest-testing | no real paths outside `tmp_path` | deviates | L2-4 |
| pm-dev-python:python-core | no broad `except` without re-raise | deviates | `_cmd_step.py:140` and the fixture's, both failing closed downstream (leaf) |
| ADR-019 | an unobserved value is unknown and fails closed | deviates | conforms at `_cmd_step.py:313` and `:321`; deviates at `_criteria_snapshot.py:908-910` (L3-7) |
| plugin-script-architecture | status-error TOON with exit 0, a canonical block per new verb, shared code in `script-shared` | conforms | leaf |
| spec standing constraints | the check stays deterministic, an unevaluable decision is `not_checkable`, separator strictness unchanged | conforms | `reversal_check.py:1019-1027`, `_diff_lines` untouched (leaf) |

## Metrics and Anomalies

- Tokens: `unknown` (harness measured none).
- The first four deliverable heads had no whole-tree module-tests run; D3's documenter and tester skills were loaded late (both disclosed by the lane). CodeRabbit (required) reviewed; the one open thread, the stale-diff-versus-worktree window, was answered with a stated reason and is the same window as L3-2, which this analysis finds wider than that reply states. Two hygiene preferences stayed as residue (a redundant branch in `reversal_check._evaluate`, and the `snapshot_state` versus `criteria_state` classifier duplicate).
- Build server `down`; every build ran through the in-process fallback.
- Lane process: eight guard-logged refusals (`:1351` R5, `:1352-1358` seven R2 `cp` attempts into the `-base` worktree, corrected through file tools); own read-class shell calls not guard-logged (`wc -l`, `tail -n 80`).
- **Rollout note (the lane's, kept):** a task already `in_progress` with no recorded `task_start_sha` now fails closed as `reversal_verdict_unobserved` at close. See L3-6 and L2-1.
- `/apply-changes` is owed (bundle source changed).

## Collisions with plans in flight

- PLAN-LB-216 and PLAN-LB-218 share no file with this plan's merge diff (re-read file lists).
- This plan's own gate applies to the plans that run after it. L2-1 and L3-6 describe how the next plan's owed close meets it.

## Reconciliation Actions

- [x] row `status` → `shipped`; `pr` 2160; `landing`; `plan_marshall_plan_id` `lb-217-reversal-check-verdict-record-and-recorded-decision-checks`
- [x] epic.md: one Decisions entry for the 216, 217 and 218 round
- [x] inbox message archived; row and spec moved to the archive directories
- [x] resume anchor updated; `queue-view.md` regenerated

## Follow-Ups

- **Reported to the operator and NOT staged** (default profile): the layer-3 majors L3-1 to L3-4 and the layer-2 major L2-1, with the layer-1 minor L1-1 that is the root of L3-3; the minors L2-2 to L2-4 and L3-5 to L3-8. L2-1 and L3-6 matter immediately, because they are what the next plan's close meets.
- OWED: `/apply-changes` for 207, 211, 212, 214, 215, 216, 217 and 218.
