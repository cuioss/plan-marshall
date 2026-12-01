# Landing Analysis: PLAN-LB-184 — Correct the six open MAJOR landing defects

epic: live-blockers
workstream: WS-05
pr: #2077 (https://github.com/cuioss/plan-marshall/pull/2077), merge commit `be59e6a75e0e1c49f00ac04e722c8fab6c245626`

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-184.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact. Source: the inbox message
> `rb-lb-184-open-major-defects-correction-001.md` (runbook lane, harness `opencode`, model
> `deepseek-v4.1-flash/high`, effort `high`, executor `0.1.2216`).

## Deliverable Fidelity vs Spec

The PR state was read through the CI abstraction: merged, merge commit as the lane states, head
branch `fix/lb-184-open-major-defects-correction`. The footprint was read from the merged tree by the
leaf: 51 paths (32 under `marketplace/bundles/plan-marshall/skills/`, 19 under `test/plan-marshall/`),
as the lane states. Commit `0ee6578e3`, where the lane's last `verify` ran, has the same tree as the
merge commit. The lane's per-deliverable red-on-base runs (`mutation-after`) were NOT re-run (not shown
by reading); two of its characterisation tests cannot be red on the base by construction (Layer 2).

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1 Build-verdict tie (182) | shipped-modified: paths 1 and 2 closed except the module-scope gap; path 3 tied to the halt's recorded answer, with two gaps | `_cmd_mark_step.py:637`, `:664`, `:670-689`, `:857-935`; Layer 3 L3-1, L3-2, L3-3 |
| 2 Merge authorization bound to foreign ids (180) | shipped-as-specified | `_cmd_merge_authorization.py:301` (subset direction, empty sets fail closed), `pre_merge_gate.py:1765`; the leaf read the coverage rule and confirmed it |
| 3 Wait ceiling (179), default 3 to 10 | shipped-as-specified, tests weaker than the Done-when | `_config_defaults.py` constant; the new tests pass the ceiling explicitly (Layer 2) |
| 4 `condense` leaf document (183) | shipped-as-specified | `standards/condense-leaf.md` with the ext-point frontmatter and return contract; `TestCondenseLeafSplit` |
| 5 `archive-plan` and ledger minors (183) | shipped-modified: code minors fixed, one documentation minor left, one rollback left unguarded | `_orchestrator_ledger.py:778` (guard confirmed); `orchestrator.py:3082`; `orchestration-model.md:565` |
| 6 `ci_verify.py` bot-only red run (177) | shipped-modified: the precondition's rule is weaker than `ci_verify`'s | `ci_complete_precondition.py:865`; `ci_verify.py:436-454` |
| 7 Symlinked/unreadable workflow directory (174) | shipped-as-specified for the leaf directory; a symlinked parent is still followed | `runbook_lane.py:1364-1369` |
| 8 Delegating-consumer follow-ups | shipped-as-specified (reproduced with a test checkout, classifier changed) | the lane's test; the leaf found a flow-style `uses:` missed (lead) |

## Three-Layer Analysis

The landing was read on three layers — the spec, the deliverable trace, and the merged code — by one
read-only leaf (`execution-context-level-5`, resolved on the `orchestrator.analyze` surface), and the
orchestrator re-read the points recorded as `checked` below at their `file:line`. A point not re-read is
named a lead. The reading is by reading, no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: the landing is a 51-path, eight-deliverable change on guard logic whose defects only show in the merged code; the leaf read the merge commit against its parent.
- **Verdict:** layer 1 findings (1 minor); layer 2 findings (documentation and test-strength gaps); layer 3 findings (2 major, several minor).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence |
|---------|-------|---------|----------|----------|
| L1-1 | The spec's Done-when for deliverable 1 (red build, another plan's green row, an edit, then `done` is refused) discriminates only on the re-stamp path; on a first completion after an edit the base already refused with `build_verdict_other_head`. "Red on base" holds only if the condition is read as a re-stamp, which the spec does not say. | checked (leaf; not re-read) | refutes | spec D1 Done-when |
| L1-2 | The Done-when conditions are consistent with each other and with `main`; D3 sends participation waits to the wait budget and fix-bearing targets to the fix budget. | checked (leaf) | confirms | spec, `_cmd_loop_back.py` |

**Layer 1 verdict:** findings — 1 (minor).

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `_cmd_mark_step.py:637`, `:664`, `:857` | the D1 tests | the in-code comment near `:1460` still describes the retired provenance (leaf, not re-read) | checked |
| 2 | `_cmd_merge_authorization.py:301` | covered / not-covered / empty tests | `branch-cleanup.md` is edited, which the spec listed as out of scope for wait-call text; the edit is for D2 only (leaf) | checked |
| 3 | `_config_defaults.py` | `test_lb179_wait_budget_and_plan_cap_probes.py:242` passes `ceiling=10` and `ceiling=2` to `_admit`, so only the constant assertion can fail on base; the configured-override test is green on base; the wait-exhaustion remedy of the eleventh refusal is not asserted | the narrative says the Branch C pairing is "enforced at its own site"; it is prose plus a `--loop-back-cause` template, no code checks target against cause (leaf) | checked |
| 4 | `condense-leaf.md`, `condense.md` | `TestCondenseLeafSplit` | `condense.md:55` states "the orchestrator performs every write" twice (leaf) | checked |
| 5 | `orchestrator.py`, `_orchestrator_ledger.py:778` | `TestArchivePlanCorrectnessMinors` | `orchestration-model.md:565` still says relocation needs operator confirmation, beside the no-gate bullet at `:155`; `condense.md` now names the torn-generation truncation as an exception to append-only while `orchestration-model.md:154-155` states append-only with no exception | checked |
| 6 | `ci_verify.py`, `ci_complete_precondition.py` | the bot-only tests | none | checked |
| 7 | `runbook_lane.py:1350` | the symlink / unlistable tests | none | checked |
| 8 | `runbook_lane.py` | the delegation test | none | checked |

Also: `manage-status/SKILL.md:501` keeps the "no signal" sentence the spec named (reworded to "gate row" only); `phase-6-finalize/SKILL.md:1424` lists the re-stamp refusals without `build_verdict_no_own_gate_row` and `build_verdict_no_gate_arm`; the lane's commit list omits two commits that are on the branch (`e6c663c61`, `7edb8c041`), which changes nothing about the merged tree. Two of the lane's "red on base" claims cannot hold by reading (`test_disposition_thread_routing` `TestReplacedPullRequestDelivery` and the configured-wait override probe are characterisation tests over unchanged code); not shown by reading for the rest.

**Layer 2 verdict:** findings — 7 (minor and info).

### Layer 3 — Correct

Re-read by the orchestrator at the cited lines unless marked **lead**.

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `_cmd_mark_step.py:526-537`, `:637`, `:664` | A whole-tree `quality-gate` row goes red at tree T, then a module-scoped run (`quality-gate <module>` or `verify <module>`) goes green at the same T. The arm is the row's `canonical` only (`parse_row_scope(...).canonical`); module scope is not compared. | `mark-step-done` `done`/`skipped` is admitted over the red whole-tree gate: the false-green class D1 closes for `module-tests`, left open for module scope. `pre-push-quality-gate` itself records per-bundle `quality-gate` rows. | major |
| L3-2 | `_cmd_mark_step.py:857-935`, `:1560` | The operator answers "Override the build verdict" for a red build at tree X; the step later re-fires and goes red at tree Y with no failed outcome recorded between; `mark-step-done --build-verdict-override` is called again. The check reads `answer.selected` and compares it to the closed labels; `answered_at` is recorded but never compared, and nothing clears an answered halt. | The override is admitted again on the old answer, so the recorded answer is not bound to the refusal, tree or time it answered. Separately, the lane's own residual: a leaf can call `halt answer` itself. | major |
| L3-3 | `_cmd_mark_step.py:670-689` | This plan's newest observation at the earlier tree is a red narrower-arm row. The re-stamp reads only gate-arm rows (`gate_rows`), so that row is ignored; the first-completion path refuses on the all-arm rule. | An anchor move is admitted from a tree whose newest observation was red. A test pins the behaviour. | minor |
| L3-4 | `orchestrator.py:3082` | `--restore` conflict rollback: `_move_ledger_file(spec_dest, archived_spec)` sits outside any `try`; the archive side was hardened. | An `OSError` escapes to the generic catch, dropping the completed `restored` spec entry (`files_moved` undercounted, view not regenerated); a refused rollback returns `[]` although the spec is live. | minor |
| L3-5 | `ci_complete_precondition.py:861-866` | A bot-only failing list with no workflow row observed. The precondition checks only that every failing row is a bot context, writes the success cache for this head, and returns `wait_succeeded`; `ci_verify` requires a passing workflow row (leaf: `population_verdict == passing`, not re-read). | Reads green where `ci_verify` would refuse `no_workflow_run`; the later calls short-circuit on the cache. | minor |
| L3-6 | `ci_verify.py:436-454` | A non-workflow commit-status context from real third-party CI whose folded name contains a configured bot token. Only a workflow marker exempts a row; the match is a substring. | That red now reads green in both modules (`bot_only_red`). Whether such contexts occur cannot be shown by reading. | minor |
| L3-7 | `runbook_lane.py:1364-1369` | A symlinked `.github` parent: `is_symlink()` is tested on the leaf `.github/workflows` only; the leaf is a real directory through the link. | A rule outside the checkout can still decide the delta. | minor |
| L3-8 | `build_server.py:462` (the reader's semantics: **lead**, leaf reading) | Any writer tears an interior ledger line after this plan's submit row; `_latest_job_id_for_plan` reads with `read_entries_recovering(after_last_gap=True)`, which the leaf reports discards every row before the last malformed line. | The running job's re-attach answers `NOT_FOUND` until a new submit: the spec minor is narrowed, not closed. | minor |
| L3-9 | **leads, leaf reading, not re-read:** `runbook_lane.py:1490` (a flow-style or quoted job-level `uses:` is missed and falls back to the architecture rule); `_cmd_mark_step.py:670` (the re-anchor needs gate rows stamped with this plan's id, a liveness regression if a gate path stamps none); `pre_merge_gate.py:1765` (the required set is the foreign ids only; a producer count larger than its id list gives an incomplete set, not traced); `orchestrator.py:2897` (control flow on a message substring); `ci_verify.py:874` (a dead second guard) | | | minor / info |

**Layer 3 not shown by reading:** L3-9 items; whether `Path.exists()` returns False for a permission error on an older interpreter (`runbook_lane.py:1366-1368`: the code also catches `OSError` from the probe), the unlistable-directory test monkeypatches `iterdir` only; whether every gate path stamps `plan_id`.

**Layer 3 verdict:** findings — 8 (2 major, 6 minor) plus the L3-9 leads.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md documentation standards | No version history, current state only | deviates | `_config_defaults.py:1262-1269` narrates the retired default; comments describing prior behaviour at `_cmd_mark_step.py:633-636`, `orchestrator.py:3352-3358` (leaf) |
| CLAUDE.md documentation standards | No duplication | deviates | `condense.md:53-56` (leaf) |
| `plan-marshall:ref-code-quality` | No control flow on message text, no dead branches | deviates | `orchestrator.py:2897`, `ci_verify.py:874` (leaf) |
| `pm-dev-python:python-core` | Narrow exception handling | deviates | `ci_complete_precondition.py` catches `Exception` around the roster read; fail-closed and commented (leaf) |
| `pm-dev-python:pytest-testing` | Fail-first test per fix, matched negative controls | deviates | the D3 probes bypass the config read; the override probe is green on base (leaf) |
| `pm-plugin-development:plugin-architecture` | Dispatch-target documents declare the ext-point and return envelope | conforms | `condense-leaf.md`, `handle-open-leaf.md` (leaf) |
| spec constraint | `automatic-review/SKILL.md` Bash-timeout statements not weakened | conforms | the diff touches the Branch 5, C and 1 prose only (leaf); the guard test's green status is not shown by reading |
| spec scope | Out-of-scope files untouched; companion minors only in files already edited | conforms | none of `merge_lock.py`, `_github_pr.py`, `_cmd_loop_back.py` is in the diff (leaf) |

## Metrics and Anomalies

- Tokens: `unknown` — the runbook lane has no metrics recorder. Recorded as an unobserved fact, not a zero; per the operator's ruling of 2026-10-23 item 4 a `total_tokens`-only `complete: false` is no defect.
- Duration: not reported.
- Anomalies: `steps` carries `self-review:budget-exhausted` although the three-round limit was not reached (the lane's vocabulary has no third value; finding 9 of round 2 stayed open as a recorded residual, which is L3-2's second half). Two guard refusals in the run's session (a `cp` into the base tree, and an `ls … | head`), both worked around with file tools. A claimed parallel target-generation flake was absent from every green run.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed at three heads (`73881b786`, `7623d86a5`, `25347de3a`); 19 review-body findings (15 inline, 4 outside-diff); one inline finding declined with a reason (a global loop-back target/cause pairing would mischarge fix rounds of other sources). Sourcery refused on a size cap (optional). Re-read at the merged PR: `review-gate` reports `unresolved_review_threads: 0` and `review_body_findings_total: 19`, both as the landing states. `review_body_findings_handled` (the landing says 19) is **not re-verified**: the gate returns 0 of 19 here because it takes no disposition record, and the lane's progress file was not read.
- CI/merge: merged by the merge queue at `be59e6a75` (merge-group run `46572454232`, success); the final `verify` was green at `0ee6578e3` with 34,771 tests, whose tree equals the merge commit's. No rebase conflicts.
- Sonar: `n/a` (Sonar is not enabled for this project).

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-184 --status shipped`
- [x] row `pr` stamped — `--field pr --value 2077`
- [x] row `landing` stamped — `--field landing --value landings/PLAN-LB-184.md`
- [x] row `plan_marshall_plan_id` stamped — `--field plan_marshall_plan_id --value lb-184-open-major-defects-correction`
- [x] epic.md narrative reconciled: the six Open Defects of the folded landings are relocated to the end of `history.md` with a pointer; one Open Defect for this landing's findings; the 184 annotation retired
- [x] inbox message consumed and `archive-plan --plan-id PLAN-LB-184` run
- [x] decision logged; resume anchor updated; `queue-view.md` regenerated

## Follow-Ups

- Layer-3 findings L3-1 and L3-2 are reported to the operator; a correction plan only on the operator's word, as one plan on `manage-status` (`_cmd_mark_step.py`), taking L3-3 and the documentation items of Layer 2 with it.
- L3-4 to L3-8 and the leads ride the next plan on those files (`orchestrator.py`, `ci_complete_precondition.py` and `ci_verify.py`, `runbook_lane.py`, `build_server.py`); they are minors and none fails open on an observed input except L3-5 and L3-6, which move a red run to green only in the shapes named.
- `orchestration-model.md:565` (relocation "needs operator confirmation") and `:154-155` (no confirmation; append-only without the torn-generation exception) still contradict each other. PLAN-LB-185 edits the same standard's Ledger-Compaction Stage and may carry them as companion minors; whether it does is the operator's call, since the spec does not name them.
