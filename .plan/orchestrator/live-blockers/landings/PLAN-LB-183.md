# Landing Analysis: PLAN-LB-183 — Orchestrator ledger hygiene: archive on landing, `cleanup` always archives, a `condense` verb, two orchestrator defects

epic: live-blockers
workstream: WS-03
pr: #2064 (merge `ebb110e3f17575f91ad404b43bd856e4dff4af3a`, merge queue, 22 files, +2683 −100)

> Landing record for one shipped plan. Source: inbox message `rb-lb-183-condense-verb-forward-facing-ledger-001` (landing-check `complete: false`, missing key `total_tokens`; the OpenCode harness measured none, so the lane wrote `unknown`: no defect, ruling 2026-10-23 item 4). The lane's report is a lead; the PR state, the merge commit and the merged code were read independently below.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. The workflows (`condense` router entry, `condense.md`, the archive step in `analyze.md`) | shipped-modified | `condense.md` exists with Phase A/B/C; `analyze.md` item 8 is the last reconciliation step, deferred under inbox scan to just after `inbox archive`; `decompose`, `cleanup` and `handle-open` end their terminal acts with the same call (leaf). Modified: the spec's "four read-only leaves" became ONE internally-iterating envelope, which is what the Dispatch Decision Rule on `main` requires (L1-3); and the dispatch names the verb doc as the leaf's document (L3-1). |
| 2. `orchestrator archive-plan` (`--plan-id`, `--sweep`/`--apply`, `--restore`, `--dry-run`) | shipped-modified | The verb is declared (`orchestrator.py:8966-9003`, leaf) and ran live in this very reconciliation: `--dry-run` then apply for PLAN-LB-178 (row, spec and the emptied WS-01 charter moved) and PLAN-LB-180 (row and spec; WS-05 stayed, 181 is live), `view_written: true`, population counts consistent. Modified: five refusal reasons the code emits are in no document (L2-1). |
| 3. The readers stay correct | shipped-as-specified | `create_row` refuses an archived id or slug and allocates `seq` above the live and archived maximum; `mutate_row` answers `archived`, which `queue` turns into `plan_archived` naming the archive path and the `--restore` form (`_orchestrator_ledger.py:712-732`, `:760-763`, leaf); the duplicate-work read includes `plans/archive/` only (`orchestrator.py:6485-6501`, leaf); no `--include-archived` flag, as the lane says. |
| 4. The standard and neighbouring workflows | shipped-modified | The layout block, persist contract and Ledger-Compaction Stage name the archive and `history.md`; `close.md` appends. Two statements the change left stale (L1-5). |
| 5. `compact` verifies the new target | shipped-as-specified | `relocated_pointer_reachable` is anchored on the pointer marker, captures the file named, skips fenced matches, and resolves `settled.md` against any heading and `history.md` against `##` headings (`orchestrator.py:1057-1061`, `:7892-7917`, leaf). |
| 6. `restart-check` reads the store checkout | shipped-as-specified | `_worktree_signal` takes `store_checkout`; an absent directory or unreadable HEAD or porcelain is `indeterminate`, never `ready`; the call site passes the same root `resolve-path` publishes (`orchestrator.py:7181-7193`, `:7392`, leaf). |
| 7. `handle-open` separates the verb from the leaf | shipped-modified | The leaf's instructions are `standards/handle-open-leaf.md` (under `standards/`, not `workflow/`, so the router closure holds). The new document lacks the `implements:` frontmatter and return contract its extension point requires (L2-2). |
| 8. Tests pin it | shipped-modified | `test_orchestrator_archive_plan.py` (798 lines) covers the D8 list; the fail-first evidence is the 3-test probe only, so the order is `mutation-after`, which the lane states; "8/8 met" overstates D8 (L2-3). |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, the `orchestrator.analyze` surface, `[DISPATCH]` recorded at the resolve). The leaf returned 37 findings and 9 conformance rows. The orchestrator re-read the points marked below at their `file:line` in the checkout (the analysed files are unchanged on `main` since the merge); the reading is by reading only, no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: the largest landing of the epic (22 files, +2683), a new state-moving script verb with rollback arms and a changed shared reader, where only a read of the error paths shows whether a half-moved pair can be reported as whole.
- **Verdict:** layer 1 findings (4 minor, 3 info, 4 confirming); layer 2 findings (3 minor); layer 3 findings (1 major, 6 minor, several info and not-shown rows). No blocker.

**Re-read by the orchestrator at file:line (held):** the condense dispatch naming the verb doc (`condense.md:34-50`); the row-move rollback and its swallowed `OSError` and unchecked rollback result (`orchestrator.py:2862-2912`, in particular `:2874-2888`); the sweep's per-candidate re-read of workstream membership and the dry-run view (`:3205-3242`) against `_charter_after_move` at `:2892-2893`; the `mutate_row` read-then-write on a row that can be moved in between (`_orchestrator_ledger.py:750-778`); the stale "operator confirmation" prohibition (`orchestration-model.md:565`) beside the no-gate bullet (`:550`); the live behaviour of the per-plan form (this run). **Not re-read, recorded as unverified leads:** the `_retry_charter` unreadable-row bypass (`orchestrator.py:3201`, `:3344`), `_restore_one_plan`'s uncaught `OSError` and hard-coded `queue` path (`:2954-3052`, `:2984`, `:3005`), `rmw_json`'s missing-file semantics, `orchestration-model.md:200` against `:550`, the generation-marker and truncate rules (`condense.md:115-134`), `close.md:64`, the unreadable-archive counting differences (`:2549-2557` against `:1919-1934`, `:6513`), `_SECTION_HEADING_RE` (`:7942`), the `handle-open-leaf.md` frontmatter, the probe's text-presence assertion (`test_orchestrator_archive_plan_probe.py:41-43`), and the `git mv` arm (never exercised: the fixture tree is not a git checkout, so every test takes the `os.link` fallback).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | OBSERVED: `restart-check` read the cwd checkout, not the ledger worktree, so it said "clean" beside ~700 pending paths. | checked | confirms | `orchestrator.py:7163-7195` (leaf, pre-change `_worktree_signal()` ran git with no `-C`) |
| L1-2 | OBSERVED: the old `cleanup` Step 8 relocated only on operator confirmation, to `settled.md`, with a backticked pointer. | checked | confirms | `workflow/cleanup.md:180` (leaf) |
| L1-3 | The spec's "four read-only leaves" conflicts with the Dispatch Decision Rule (one internally-iterating envelope, never one per section); the lane followed the rule. | checked | refutes | `condense.md:38-50` (re-read) |
| L1-4 | "Replace line 1" so no cited line moves, against "`history.md` gains lines only at its end" once `history.md` exists; and `condense.md`'s generation marker "appended first" on the MOVE path either inserts a line or takes line 1, and its recovery step "truncate `history.md`" removes bytes from an append-only file (`close.md:62`, `orchestration-model.md:548`). | checked | refutes | `condense.md:115-134` (leaf, not re-read) |
| L1-5 | `orchestration-model.md:565` still says relocation "needs its own positive account and operator confirmation" beside the new no-gate bullet at `:550` (re-read); the same contract bounds `handle-open` to four acts while `handle-open.md` now ends with an `archive-plan` move. `:200` against `:550` on whether `cleanup` relocates `## Decisions` (not re-read). | checked | refutes | `orchestration-model.md:550`, `:565` (re-read) |
| L1-6 | `close.md:64` tells the orchestrator to read `queue/archive/` "under the queue guard"; no verb exposes the guard or reads archived rows. | checked | refutes | `close.md:64` (leaf, not re-read) |

**Layer 1 verdict:** findings — 4 minor (L1-4 to L1-6 and the L1-5 pair), plus the L1-3 tension (info); 3 confirming. No corpus verdict is persisted: PLAN-LB-183 is a landed spec and no longer belongs to the staged corpus.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `condense.md`, `analyze.md:242-248`, `decompose.md`, `cleanup.md`, `handle-open.md` | contract tests (`test_cleanup_contract.py`, the dispatch pin) | none | checked |
| 2 | `orchestrator.py:2675-3296` | `TestPerPlanForm`, `TestPairInvariant`, `TestLiveRowsStay`, `TestSweepRefusals`, `TestCharterMove`, `TestIdempotenceAndConflicts`, `TestRestore` | none | checked |
| 3 | `_orchestrator_ledger.py:712-763`; `orchestrator.py:6485-6501` | `TestReaders`, `TestArchivedCount` | none | checked |
| 5, 6 | `orchestrator.py:1057-1061`, `:7181-7193` | `TestCompactPointerTargets`, `TestRestartCheckStoreCheckout` | `_SECTION_HEADING_RE` changed (`:7942`) and no deliverable names it; it also changes how `compact` parses `abstained[]` titles | checked |
| 7 | `standards/handle-open-leaf.md` | `TestHandleOpenLeafSplit` | the leaf document lacks `implements:` frontmatter and a return contract | checked |
| 8 | `test_orchestrator_archive_plan.py:176-799` | the module | probe test 3 asserts the literal `'plan_archived'` appears in the source (text presence, not behaviour) | checked |

- **L2-1 (minor).** The refusal table, the `cmd_archive_plan` docstring and the `analyze`/`cleanup`/`decompose`/`handle-open` refusal lists name six reasons; the code also emits `ambiguous_spec`, `archive_unlistable`, `move_failed`, `row_unreadable` and (restore) `already_live` (`orchestrator.py:63-70`, `:2915-3052`). A workflow told to surface "a refusal" has no guidance for them; the lane's own refusal list repeats the incomplete set.
- **L2-2 (minor).** `handle-open-leaf.md` carries none of the frontmatter the extension point requires for a dispatch target, and `TestHandleOpenLeafSplit` checks neither; its sibling `three-layer-analysis.md` has both.
- **L2-3 (minor).** D8 asked for the tests against the unfixed tree first; only the 3-test probe ran at base (`3a1c454ed`), and probe test 3 is a text-presence check. The lane states `mutation-after` honestly, so "8/8 met" overstates D8.
- **Not covered by the tests (leaf):** a `stream-end` refusal, the fenced and prose-mention pointer guards, D5's "writes nothing to `epic.md`/`history.md`", a multi-row sweep dry run against its apply (which would expose L3-2), the rollback arms, the `git mv` arm.
- **Lane claims the diff bears out:** the leaf under `standards/`, the dispatch index grown to ten, no `--include-archived`, `relocation_target` `history.md` with `legacy_relocation_target` `settled.md`. The spec's hypothesised `_orchestrator_inbox.py` change did not land (`orchestrator.py:183` imports `_row_identities` from it instead, a private cross-module import). **Not shown by reading:** the base run (3 failed) and every green head run.

**Layer 2 verdict:** findings — 3 minor.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `condense.md:42` | A `condense` run dispatches its Phase A leaf with `--workflow plan-marshall:plan-orchestrator/workflow/condense.md`. | The convention D7 introduces is that `--workflow` names the document the leaf loads (`test_handle_open_contract` `DISPATCH_WORKFLOW_DOC`); here that is the verb document, which carries `git mv epic.md`, the `epic.md` write, `archive-plan --sweep --apply`, `compact` and `manage-status` writes. It re-creates, in the same PR, the exact defect D7 removes from `handle-open`, and no test pins it. The leaf's prompt still carries the S1 read-only instruction, so whether a leaf follows a write step is not shown by reading; the line itself is re-read. | major (per the leaf) |
| L3-2 | `orchestrator.py:3226-3242`, `:2892-2893` | `archive-plan --sweep` over a workstream holding two terminal stamped rows and a charter. | Each candidate re-reads membership from disk (`:3226-3228`); in a dry run nothing has moved, so the sibling terminal row still looks live and `_charter_after_move` returns nothing; the `live_rows` update at `:3242` is never passed in. The dry run lists four files, the apply moves five (the charter too), against the docstring (`:2781-2784`) and `condense.md:182` ("its moved set reconciles with the dry run's"). (Re-read.) | minor |
| L3-3 | `orchestrator.py:2874-2883` | The row move raises `OSError`, then the spec's rollback also raises `OSError`. | The inner `except OSError: pass` swallows the rollback failure and the report still says "the spec was returned": a live row beside an archived spec is reported as rolled back. The comment promises to say whether the rollback landed. (Re-read.) | minor |
| L3-4 | `orchestrator.py:2885-2888` | A destination appears between the precheck and the row move (`archive_conflict`). | The rollback `_move_ledger_file(spec_dest, spec)` runs outside any `try` and its result is ignored; an `OSError` escapes `cmd_archive_plan` mid-sweep, earlier plans' moves stay on disk unreported, and the view is not regenerated. (Re-read.) | minor |
| L3-5 | `_orchestrator_ledger.py:760-777` | A `--set-row` or `--transition` races `archive-plan` on the same plan: the row is read at `:765`, then moved, then `rmw_json` runs. | `mutate_row` takes only the per-row guard, `archive-plan` the queue-level one, so they do not exclude each other; the missing file reads as `{}`, `_mutate` returns the pre-read row and `rmw_json` writes it back to `queue/PLAN.json`: a live row beside its archived copy and archived spec (`half_archived`). (Code re-read; `rmw_json`'s missing-file semantics not re-read.) | minor |
| L3-6 | `orchestrator.py:3201`, `:3344` | Repeat `archive-plan --plan-id PLAN-01` while a live row of the workstream has an unreadable file. | The `already_archived` retry builds `live_rows` from the assembled view (which omits unreadable rows) and runs outside the queue guard, bypassing the first call's `charter_allowed` guard: the charter moves while a live row of its workstream exists. (Leaf, not re-read.) | minor |
| L3-7 | `orchestrator.py:2954-3052`, `:2984`, `:3005` | `--restore` where the spec moves back and the row move raises. | `_restore_one_plan` catches no `OSError`: the verb errors out with no report, leaving spec live and row archived (a rerun repairs it); the rollback result is ignored; the queue path is hand-built instead of `queue_dir`/`row_path`. (Leaf, not re-read.) | minor |
| L3-8 | `_orchestrator_ledger.py:693-694`; `orchestrator.py:2549-2557` against `:1919-1934`; `:6513` | n/a | A docstring says the archive is listed only when its directory exists (the code always lists it); two surfaces count an unreadable archived row differently; an unlistable sibling archive reads as empty with no `unreadable[]` entry. (Leaf, not re-read.) | info |

**Layer 3 not shown by reading:** the `git mv` arm (a tracked move reaching the index as a rename, and its interaction with `land snapshot`); the land snapshot body size after a large backlog sweep (the spec's ~80 KB rename-storm body against a 65,536-character limit; nothing in the diff bounds it); how a missing archive total renders (`SKILL.md:273` says `unknown`, the code returns `None`). Function size and complexity of `cmd_archive_plan` (~230 lines), `_archive_one_plan` (~145) and `_restore_one_plan` (~150) deviate from the code-quality thresholds (leaf).

**Layer 3 verdict:** findings — 1 major (L3-1), 6 minor, 1 info row. No blocker. Held: the pair invariant's prechecks, the status guard on every form, no-overwrite publishing on every arm, archived id/slug and `seq`, `plan_archived`, the `restart-check` store checkout, and the anchored, fence-aware pointer regex.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Documentation Standards | Current state only | deviates | historical narration in changed docs and docstrings: `SKILL.md:484`, the layout comment in `orchestration-model.md`, `_worktree_signal` ("the fail-open this signal used to carry"), `_retry_charter` ("That branch used to do nothing"), `_orchestrator_ledger.py:689-690` (leaf) |
| CLAUDE.md § Documentation Standards | No duplication | conforms (with L2-1) | refusal semantics defined once in `SKILL.md`; the workflow docs repeat only the incomplete reason list |
| pm-dev-python:python-core | no private cross-module imports | deviates | `orchestrator.py:183` imports `_row_identities` (a precedent exists at `:171-176`) |
| plan-marshall:ref-code-quality | no silent swallow; report the real outcome | deviates | `:2878-2879` (re-read), `:2887`, `:3027`, `_retry_charter` `except OSError: return` |
| plan-marshall:ref-code-quality | function size and complexity | deviates | the three functions above |
| plan-marshall:ref-code-quality | single source of truth for path resolution | deviates | `:2984`, `:3005` |
| pm-dev-python:pytest-testing | behavioural assertions | conforms with one exception | probe test 3 asserts source text |
| extension-api execution-context workflow | a dispatched leaf document declares `implements:` frontmatter and a return contract | deviates | `handle-open-leaf.md`; the condense dispatch has no leaf document (L3-1) |

## Metrics and Anomalies

- Tokens: `unknown` (the harness measured none; recorded as unobserved, not zero).
- Duration: not measured by the landing.
- Anomalies: five self-review rounds (rounds 4 and 5 operator-authorized), ending `clear`; the first round found a blocking defect, the per-plan form archiving a live row, fixed with a `live_row` refusal and a test; one `verify / verify` CI run failed on an untouched executor test (a 300 s timeout) and was re-run green; one stray `execution-context` dispatch with a placeholder prompt failed its contract check and did nothing; a commit trailer typed wrong once was amended before the push. Four guard refusals of its own are disclosed.

## Routing and Merge Behavior

- Review: `coderabbit` (required) reviewed `1fab1265` (nine inline major, twenty minor body findings) and `681d8288e` (sixteen further), all fixed or answered with a reason; `sourcery` (optional) refused on PR size. Re-read at the merge: `review-gate --pr-number 2064` reports 0 unresolved threads and 45 body findings, matching the landing. `review_body_findings_handled` is **not re-verified**: the progress file carries no per-finding `finding:` lines (it states that every one was answered with a commit or a reason); recorded as not re-verified, not as a difference. `merge_allowed: false, reason: body_findings_undisposed` is the gate's own blindness to the progress file.
- CI/merge: merged through the merge queue; `ci pr view` reports `state: merged`, merge commit `ebb110e3f`, which matches the landing. No rebase conflict.
- Sonar: `n/a` (not enabled; ruling 2026-10-28).

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-183 --status shipped`
- [x] row `pr` stamped — `2064`
- [x] row `landing` stamped — `landings/PLAN-LB-183.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-183-condense-verb-forward-facing-ledger`
- [x] epic.md narrative reconciled: the interim hand-archive practice retired, the layer-3 major opened as an Open Defect with the minors
- [x] inbox message consumed (`inbox archive`), then the row and spec archived with `archive-plan` (the verb's first live per-landing runs were PLAN-LB-178 and 180 above)
- [x] resume anchor updated; `queue-view.md` regenerated

## Follow-Ups

- **L3-1 is reported to the operator at once and is not staged.** A correction is small and on one module (`plan-orchestrator`): a leaf document for the condense Phase A section classification, with its frontmatter and return contract, the dispatch pointed at it, and a test beside `TestHandleOpenLeafSplit`; the layer-3 minors (L3-2 to L3-7) and the stale statements (L1-4 to L1-6, L2-1, L2-2) would ride it under the module-grouping ruling (2026-11-18). Only on the operator's word.
- The `condense` verb has not been run on a live epic yet; the first run goes through the L3-1 dispatch as written.
