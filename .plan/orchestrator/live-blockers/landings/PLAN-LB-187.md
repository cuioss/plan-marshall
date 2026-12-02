# Landing Analysis: PLAN-LB-187 — close the degraded-reader gap and the residue the PLAN-LB-186 landing left in the build-verdict tie

epic: live-blockers
workstream: WS-05
pr: #2086 (https://github.com/cuioss/plan-marshall/pull/2086), merge commit `9f4bd919d94a3d0f13fd7548584b9df1b8848342`

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-187.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

Source: inbox message `rb-lb-187-build-verdict-tie-degraded-reader-001.md` (runbook lane, harness `opencode`, model `deepseek-v4.1-flash/high`, effort `high`, executor 0.1.2216). Lane evidence read: the message body (its own deliverable table, findings and rule check), the PR through the CI abstraction, the merge commit and its stat through git. The lane's progress file and `.plan/temp/guard.log` were not opened: the lane removed its worktree and the message carries the guard record it cites (one R2 refusal at 2026-12-01T22:07:02Z, on an `rm` of a probe file, replaced with `git clean -f`).

## Deliverable Fidelity vs Spec

Merge `9f4bd919d` touches exactly six files, the six the spec's Expected Surface declares (the conditional `pre-push-quality-gate.md` included); no unexplained file.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 degraded reader reads every scope's newest row | shipped-modified | First completion: `_unsuperseded_failure(..., degraded=True)` blocks on any unreadable row, then reads each arm and scope's newest row (`_cmd_mark_step.py:648-676`, `:991-992`), as specified. The re-stamp still decides on the newest own gate-evidence row, which in the degraded shape is a scoped row, so another scope's earlier red is not read (`:891-947`). The lane reports D1 MET without a re-stamp case; see L3-2. |
| D2 an unknown tree is never the same tree | shipped-as-specified | `_completion_is_unchanged` is the non-override half of the replay comparison (`:1070-1098`); the lane's two CodeRabbit fixes are present. The soundness of the consumption comparison at `:1274-1290` is the leaf's reading and was not re-read (an unverified lead). |
| D3 one rule decides which rows count | shipped-modified | `_unsuperseded_indexes` is the one predicate (`:625-645`) and both readers call it. The spec says a row is superseded only by a later row of the same arm and scope and is silent on an unreadable row; the code supersedes an unreadable row by ANY later row (`:639-640`), a rule the spec does not state and the one that opens L3-1. First completion and the re-stamp still read different row sets (all rows at the tree, against this plan's rows after the newest gate row; `:943`), so "one predicate" holds for supersession only. |
| D4 refusal list and pins | shipped-as-specified | The leaf read the pin test, the `cmd_halt_answer` fresh-answer test and the three tests as present; the test file was read by the leaf only. |
| D5 documents state the decided rules once | shipped-modified | The rule is stated once in `manage-status/SKILL.md`, but `phase-6-finalize/SKILL.md:1427` and `pre-push-quality-gate.md:542` restate it beside the link and say "whole-tree gate row" where the code reads gate-evidence rows (leaf finding, not re-read). |

## Three-Layer Analysis

Read on three layers by one read-only leaf (`execution-context-level-5`, resolved on `orchestrator.analyze`), because every full-ship landing gets its own leaf. The orchestrator re-read the points it records as `checked` at their `file:line` in `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py`: `:592-676`, `:740-875`, `:875-982`, `:984-1030`, `:1070-1098`, `:1792-1803`, `:2034-2049`. Points not re-read are tagged below as unverified leads. The reading is by reading: no build, no test run, no write; the 81 passed tests, the test-first failing runs at `77b2b6d25` and the 930 s `verify` are run claims and are **not shown by reading**.

- **Dispatch:** one read-only leaf per landing — reason: reading merged code is the depth the dispatch rule exists for, and this landing's read must not share context with another's.
- **Verdict:** layer 1 findings (3 minors, premises hold); layer 2 findings (D1 partly met; 3 test gaps, unverified); layer 3 findings (2 major, 7 minor).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | Premise: at `77b2b6d25` the degraded reader took `matching[-1]` across scopes, so another scope's red was hidden | checked | confirms | `_cmd_mark_step.py:848`, `:991-992` (post-change; the pre-change reader is in the diff) |
| L1-2 | Premise: `None == None` compared an unresolved tree as the same tree | checked | confirms | leaf, `:1274` at base; not re-read |
| L1-3 | D1 says a row whose scope cannot be read blocks; D3 says a readable success with an unreadable arm vouches for itself. Neither is qualified, so a degraded-shape unreadable success has two specified outcomes; the code picked D1 | checked | refutes | `:661-667`, `:614-622` |
| L1-4 | D1 done-when 3 ("one whole-tree gate row anywhere keeps reading the whole-tree row only") conflicts with D3 done-when 1, where a scoped red beside a green whole-tree row refuses | checked | refutes | leaf; the ordinary reader now reads every arm and scope at the tree (`:991-992`) |
| L1-5 | D3 never says how an UNREADABLE row is superseded; read literally it never is and must be a success. The implementation added "superseded by any later row" | checked | refutes | `:630-640` |
| L1-6 | The degraded reader requires only scopes that have a row at tree T; a bundle never run at T is not required, and the reader has no affected-bundle set to enumerate | checked | none | `:991-992` (information; the spec premise cannot be met by this reader) |

**Layer 1 verdict:** findings — 5 minors and 1 info; the premises hold and the spec's own tensions (L1-3 to L1-5) produced L3-1.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `_cmd_mark_step.py:648-676`, `:991-992` | the two-bundle and same-scope-rerun tests (by reading, fail or flip at base) | the lane's "D1 MET" does not bear out for the re-stamp: see L3-2 | checked, partly refuted |
| D2 | `:1070-1098` | the three unresolved-tree tests, including the CodeRabbit new-anchor test | none | checked (tests read by the leaf only) |
| D3 | `:625-645` | the four re-stamp and reorder tests | no negative control for an unreadable red superseded by a narrower non-gate green; the degraded unreadable test uses `status='error'` only, so the D1-mandated change for an unreadable SUCCESS has no test | checked, refutes (L2-1, L2-2) |
| D4 | phase-6 list and `_mark_step_done_fixtures.py` | the table-versus-list pin; the `cmd_halt_answer` test | `_answer_via_production` builds a `Namespace` by hand (`_mark_step_done_fixtures.py:144`), where the project's test rule asks for the real parser | checked (leaf only) |
| D5 | the six docs | the D5 doc-conformance pin | the docs restate beside the link (see conformance) | checked, refutes |

"Round-2 self-review reported nothing open" is **refuted** by L3-1 and L3-2 (both sit in the merged text round 2 reviewed). L2-3: no test covers a degraded re-stamp across scopes. L2-4: the test module runs past 1900 lines and its literals repeat.

**Layer 2 verdict:** findings — 4; the test findings are leaf readings, not re-read.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `_cmd_mark_step.py:639-640`, `:630-633` (re-read) | rows at tree T: `quality-gate` success, then a row whose arguments `parse_row_scope` cannot read (the leaf names `quality-gate --fix`, status error), then `module-tests bundle-a` success | the unreadable row is superseded by ANY later row, so every unsuperseded row is green and `done`/`skipped` is admitted over a red build of unknown arm, possibly the whole-tree gate; the re-stamp applies the same rule (`:945`). The docstring states the choice (an old unparseable row must not make a tree permanently unwritable) and the spec was silent, so this is a design decision with a fail-open edge, not a slip. The input form that produces the unreadable row was not re-run | major |
| L3-2 | `:891-892`, `:911`, `:943-947` (re-read) | no whole-tree gate row anywhere in the ledger; an already-done record; own rows at T0 `quality-gate bundle-a` error then `quality-gate bundle-b` success; no rows at the current tree T1 | `gate_positions` are scoped rows in this shape, `gate_index` is the newest, only rows after it are inspected, so bundle-a's red is never read and the anchor move is admitted with no override. First completion refuses the same facts. No test covers it | major |
| L3-3 | `:605` (re-read), leaf cite `_freshness_crosscheck.py:900` (not re-read) | Maven-style rows `clean test` error then `clean compile` success (both identity `('clean', ())`), or two tools' `verify` | a later row of a different goal set or tool supersedes the red; reachability depends on how the tools record `command_args` | minor |
| L3-4 | `:661-667` (re-read) | one stray unparseable `kind=build` row at the tree in a degraded-shape project | the degraded branch blocks on ANY unreadable row, old, successful or another plan's, so the tree is unwritable without an override; stricter than base, and at odds with the `_unsuperseded_indexes` docstring | minor |
| L3-5 | `:1796-1798` (re-read) | comment text | "the change-ledger's LAST build row for the CURRENT tree" still describes the newest-row rule the landing replaced (D3 asked for current-state rewrites) | minor |
| L3-6 | `:2041-2048` against `:1070-1098` (re-read) | a field added to one comparison only | the inline idempotency comparison repeats `_completion_is_unchanged` field by field instead of calling it, so the replay exception and the `changed: false` path can drift | minor |
| L3-7 | `phase-6-finalize/SKILL.md:1427`; `manage-status/SKILL.md:505` (not re-read) | text | "newest whole-tree gate row" where the code reads gate-evidence rows, which are scoped in the degraded shape; the base text said "gate evidence row" | minor |
| L3-8 | `:987`, and the module docstring near `:164` and `:199` (`:984-990` re-read; the docstring lines not) | text | comments narrate history ("Reading only matching[-1] hid…", "no longer admits"), against the current-state documentation standard | minor |
| L3-9 | `:891-947` against `:991-992` (re-read) | at T0 `quality-gate plan-marshall` error then `quality-gate` success, no row at T1 | first completion reads every row at the tree, any plan; the re-stamp reads this plan's rows after its newest gate row, so the pre-gate scoped red is ignored at the re-stamp. "One predicate" holds for supersession only | minor |

**Layer 3 not shown by reading:** L3-1's reachability: whether `parse_row_scope` returns `None` for the quoted row, and whether a real build tool records such a row, needs the parser run. The leaf's D2 conclusion (no path where an unresolved tree admits a second override, `:1274-1290`) rests on a reading the orchestrator did not repeat.

**Layer 3 verdict:** findings — 9 (2 major, 7 minor).

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Documentation Standards | No version history, no timestamps | conforms | no changelog or dated section in the landed documents (leaf) |
| CLAUDE.md § Documentation Standards | No duplication, cross-reference instead | deviates | `phase-6-finalize/SKILL.md:1427`, `pre-push-quality-gate.md:542` restate the rule beside the link; `manage-status/SKILL.md` states it in four places (leaf, not re-read) |
| CLAUDE.md § Documentation Standards | Current state only | deviates | code comments and test docstrings narrate old behaviour (L3-5, L3-8) |
| `ref-code-quality` | an unread input must not yield a clean verdict | deviates | L3-1, L3-2 |
| `ref-code-quality` | one rule stated once | deviates | L3-6 |
| `ref-code-quality` | comments match the code | deviates | L3-5, L3-7 |
| `ref-code-quality` | negative cases in tests | deviates | L2-1 to L2-3 |
| `pytest-testing` | real parser, not a hand-built `Namespace` | deviates | `_mark_step_done_fixtures.py:144` (leaf, not re-read) |
| `pytest-testing` | module budget and repeated literals | deviates | the test module passes 1900 lines (leaf) |
| `pytest-testing` | docstrings state the invariant | deviates | docstrings narrate old behaviour (leaf) |
| `python-core` | type hints, no broad `except` | conforms | the four new helpers are typed and documented (leaf; `:592-676` re-read, typed) |
| `plugin-architecture` | script errors exit 0 with a `status: error` TOON; codes documented | conforms | the new refusals return error dicts; `build_gate_set_unreadable` is listed and pinned (leaf) |
| CLAUDE.md § Workflow Discipline | no `git grep` | deviates | the leaf's own process: one `git -C … grep` call on `_freshness_crosscheck.py`; every other read used `git show`, `git diff` and Read. Read-only, nothing written |

## Metrics and Anomalies

- Tokens: `unknown` — the harness measured none (no defect, ruling 2026-10-23 item 4).
- Duration: about three hours by the message's own records (first guard record 22:07Z on 2026-12-01, the message at 01:10Z on 2026-12-02); the lane's start was not read.
- Anomalies: the lane ran on `deepseek-v4.1-flash/high` with no model switch; the local `verify` first failed on `test_target_tree_foundational_skill_freshness` in a fresh worktree, reproduced at the base sha and unrelated (the lane's residue note); one guard R2 refusal, recovered.

## Routing and Merge Behavior

- Review: CodeRabbit (required, quota-limited) reviewed `dd477c7b4` with 2 findings (one major, one minor), both fixed at `b708d82ee` and both threads resolved with replies; Sourcery (optional) refused on a seven-day quota. The numbers were re-read at the merged PR through `runbook_lane review-gate --pr-number 2086 --required-reviewer coderabbit` (0 unresolved review threads, 0 review-body findings, `merge_allowed: true`, `all_handled`), matching the landing's 0, 0 and 0. Every comment record's `created_at` precedes the merge (the last, a thread reply, 2026-12-02T00:08:11Z); no difference to classify. `review_body_findings_handled` is **not re-verified** (the lane's progress file was not opened). `b708d82ee` was not re-reviewed (the done exemption): a note, not a finding (ruling 2026-10-25).
- CI/merge: PR merged at `9f4bd919d`; the lane reports CI `verify` green on `b708d82ee`; the PR's `mergeable` and `merge_state` read `unknown` after the merge, which is the post-merge shape, not a gap (`merge_state=merged` in the message). `cleanup_owed=false`.
- Sonar: `n/a` (Sonar is not enabled for this project, ruling 2026-10-28).

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-187 --status shipped`
- [x] row `pr` stamped — `--field pr --value 2086`
- [x] row `landing` stamped — `--field landing --value landings/PLAN-LB-187.md`
- [x] row `plan_marshall_plan_id` stamped — `--value rb-lb-187-build-verdict-tie-degraded-reader` (the sender's `{plan}`, never re-derived)
- [x] epic.md narrative reconciled: the closed PLAN-LB-186 Open Defect moved to `history.md`, a new Open Defect for this landing, the queue annotation retired, the apply-changes note extended
- [x] message archived, then the pair moved with `archive-plan`
- [x] resume anchor and `queue-view.md` updated

The landing's `complete: false` on `total_tokens=unknown` alone is no defect (ruling 2026-10-23 item 4); no Open Defect is recorded for it. No corpus verdict persisted: no layer-1 finding names a claim of a staged spec in this epic's corpus, and the plan's own spec is archived with its row.

## Follow-Ups

- The two layer-3 majors (L3-1, L3-2) and the seven minors are one new Open Defect; reported to the operator in the same turn and NOT staged: a fix plan only on the operator's word. One fix surface (`_cmd_mark_step.py`, its tests and the documents), so one plan if staged.
- The trust-model residual and the concurrent status write, out of scope of the spec, stay in no plan.
- The leaf's process deviation (one `git grep`) is recorded here and not repeated.
- PLAN-LB-188's PR (#2087) is on `main` at `3a78f5c21`; its inbox message is not filed yet and is reconciled when it arrives.
