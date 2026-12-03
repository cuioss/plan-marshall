# Landing Analysis: PLAN-LB-189 — Close the fail-open edges the PLAN-LB-187 landing left in the build-verdict tie

epic: live-blockers
workstream: WS-05
pr: #2091 (merge `f3892e1da6aa79b6618e7c153373c249a9433a25`, parent `e291b7a51`)

> Landing record for one shipped plan. Written by the `analyze` verb after verifying the
> lane's claims against ground truth: the PR state through the `ci` abstraction, the merge
> commit through git, and the merged code through one read-only leaf whose `checked` points
> the orchestrator re-read at `file:line`.

## Deliverable Fidelity vs Spec

Eight files changed, all inside the declared Expected Surface (the seven declared plus the
new test module the spec named as a hypothesis). No file is unexplained.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 an unreadable row is never cleared by a row that cannot cover it | shipped-modified | `_unsuperseded_indexes` (`_cmd_mark_step.py:633-655`): an unreadable row is cleared only by a later readable success that covers the whole tree, tested on SCOPE alone (`:650`). The narrower-scope case the Done-when names is closed; a whole-tree row of any arm still clears it (L3-1 below). The goal-set companion is fixed through `RowScope.goal_tokens` (`:598-613`) |
| D2 the degraded re-stamp reads what first completion reads | shipped-modified | Degraded shape reads every own row through `_unsuperseded_failure` (`:950-954`); the inline comparison is replaced by `_completion_is_unchanged` (`:2057-2060`). The whole-tree-gate shape still reads only the rows after the newest gate row (`:950-951`), as the spec's own fourth Done-when requires (L3-2 below) |
| D3 the tests can fail | shipped-modified | New module `test_mark_step_done_build_verdict_unreadable.py`; the fixture's answer helper builds through `conftest.parse_ns`. The repeated-literal clause is not met: `_GATED_STEP`, `_MOVED_TREE_SHA` and `_UNREADABLE_GATE_ARGS` are redefined beside the existing module's (L2-3) |
| D4 the comments and documents state the rule once | shipped-modified | `phase-6-finalize/SKILL.md` links correctly; the comments and one document still narrate or restate (L2-4, L3-5) |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (level 5, `orchestrator.analyze`)
over the merge commit, and the orchestrator re-read every point recorded as `checked` below
at its `file:line` in the merged tree (HEAD equals the merge commit): `_cmd_mark_step.py:574-613`,
`:633-679`, `:880-962`, `:1282-1292`, `:2050-2094` and `_freshness_crosscheck.py:838-867`. The
reading is by reading: no build, no test run, no write. What only a run could show is tagged
`not shown by reading`.

- **Dispatch:** one read-only leaf per landing — reason: reading merged code is the depth the dispatch rule exists for, and this landing's read shares no context with PLAN-LB-190's.
- **Verdict:** layer 1 findings (two spec ambiguities); layer 2 findings (test and narrative gaps); layer 3 findings (two majors, four minors).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | D1 reads "a later readable success whose arm covers the whole tree" and "a narrower or unknown-arm row never clears it", but every Done-when exercises a SCOPE-narrow row only, so a lane may read "narrower" as scope alone | checked | refutes | `_cmd_mark_step.py:650`, `:574-590` |
| L1-2 | D2's objective is "the re-stamp reads what first completion reads" while its fourth Done-when keeps the whole-tree re-stamp reading unchanged; the two cannot both hold for a whole-tree-shape ledger | checked | refutes | `:950-951` |
| L1-3 | Hypothesis (a): a real tool can record a row `parse_row_scope` reads as `None` (`verify -Ppre-commit`) | checked | confirms | `_freshness_crosscheck.py:852-854` |
| L1-4 | Hypothesis (b): two rows of different goal sets share one identity at base. The identity helper is `_build_row_identity` in `_cmd_mark_step.py`, not in `_freshness_crosscheck.py` as the spec names | checked | confirms | `_cmd_mark_step.py:598-613` |
| L1-5 | Hypotheses (c) override clears an unreadable-row tree, and (d) the superseded wording sat at the three documents | checked | confirms | `_cmd_mark_step.py:1282-1292`; merge diff |

Hypotheses (a) to (d) are persisted on the spec as `corroborated` verdicts (claim indexes 5 to 8,
producer `live-blockers/analyze`). The spec is archived with this landing.

**Layer 1 verdict:** findings — 2 (L1-1, L1-2), both of which the layer-3 majors below follow from.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `_cmd_mark_step.py:633-655` | `test_a_narrower_green_never_clears_an_unreadable_red` (done, skipped); red at base by reading | none | checked |
| D1 degraded case | `_unsuperseded_failure` takes no `degraded` parameter (`:658`) | the degraded test clears with a whole-tree `module-tests` success, so it PINS the narrower-arm clearing; its docstring names a negative control (test 1) that is not in the degraded shape (L2-2) | none | checked |
| D2 | `:950-954`, `:2057-2060` | degraded re-stamp, cross-tree and parity tests; red at base by reading | none | checked |
| D3 | fixture helper through `conftest.parse_ns` | spy test | repeated literals not removed (L2-3) | checked |
| D4 | `phase-6-finalize/SKILL.md` links | pin `test_the_tie_is_stated_once_and_the_others_link` | the narrative says no changed file narrates old behaviour; false (L2-4) | checked |

- L2-1: the lane's claim that only the whole-tree regression pin is green at base, and that no assertion of the existing module was removed or relaxed, are borne out by the diff (checked, confirms).
- L2-2: see the table.
- L2-3 (minor): the new module redefines three constants and repeats "gate green at the committed head" four times (`test_mark_step_done_build_verdict_unreadable.py:31`, `:171`, `:199`, `:226`, `:252`).
- L2-4 (minor): the diff ADDS "exactly as before" (`_cmd_mark_step.py:946`, re-read) and the new test adds "exactly as it does without this change" (`:209`); old-behaviour narration remains at `:797-799` and `:892-893` (re-read), and `:886-888` and `:187` still describe a whole-tree-only rule.
- Not shown by reading: the 11-failed/26-passed base run, the 1230-test count and the test-first commit order (a squash merge hides it).

**Layer 2 verdict:** findings — 3 minors (L2-2, L2-3, L2-4); the trace itself holds.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `_cmd_mark_step.py:650` | Maven rows at the current tree: `verify` success, then `verify -Ppre-commit` error (unreadable), then `clean test` success (canonical `clean`, whole tree) | `_build_row_covers_whole_tree` tests scope only, so any whole-tree arm clears the unreadable possible red gate; `done` or `skipped` is written over a red pre-commit run (ADR-019). In the degraded shape every clearing row is necessarily a non-gate arm | major |
| L3-2 | `_cmd_mark_step.py:950-951` | A done record from T0; own rows at T1: `module-tests` error, then `quality-gate` success; current tree T2 with no rows | With any whole-tree gate row the re-stamp reads only own rows AFTER the newest gate row, so the earlier red is never read; first completion at T1 refuses `build_verdict_not_success` and the re-stamp at T2 admits the anchor move. `test_the_whole_tree_restamp_reading_is_unchanged` pins it | major |
| L3-3 | `:953` | Degraded shape, an own red at an earlier tree whose identity is never re-run | Blocks every later anchor move until an override, though first completion never reads it; errs closed but is asymmetric with the whole-tree shape | minor |
| L3-4 | `:2060` and `:1290` | A field added to the override record | The override half is still compared in two places by two expressions, so one comparison does not decide both | minor |
| L3-5 | `pre-push-quality-gate.md:542`; `_unsuperseded_failure` docstring `:658-670` | — | The sentence restates part of the rule and gets it wrong (an unreadable, narrower-arm or other-goal-set row also refuses); the docstring defers the unreadable clause instead of stating the one rule | minor |
| L3-6 | `_freshness_crosscheck.py` goal tokens (applied on both sides through `_build_row_identity`) | — | Applied consistently and also fixes npm `run lint` against `run test`; goal order is not normalised, matching Maven | info |

**Layer 3 not shown by reading:** the override path's full replay behaviour end to end, and whether a real build wrapper records `verify -Ppre-commit` in the `command_args` form the trigger assumes — only a run shows either.

**Layer 3 verdict:** findings — 2 major, 3 minor.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md Documentation Standards | No version history | deviates | `_cmd_mark_step.py:946` "exactly as before" (added by this diff); the new test `:209` |
| CLAUDE.md Documentation Standards | No timestamps | conforms | no dates or versions in any changed doc or docstring |
| CLAUDE.md Documentation Standards | Current state only | deviates | `:797-799`, `:892-893`; `:886-888` and `:187` |
| CLAUDE.md Documentation Standards | Cross-reference instead of duplication | deviates | `manage-status/SKILL.md` restates the rule in two code tables (lane residual R10); `pre-push-quality-gate.md:542` partly restates it; test constants duplicated across two modules |
| ADR-019 | An input the reader could not read never produces a clean verdict | deviates | `:650`, `:950-951` |
| Spec constraint | The operator override path stays | conforms | `:1282-1292`, `_override_provenance` unchanged apart from the shared `entry_unchanged` input |
| Spec constraint | Companion minors only in files a deliverable edits | conforms | `_freshness_crosscheck.py` changes for `goal_tokens` only |
| Spec constraint | Every fix test-first | not_shown_by_reading | squash merge hides commit order |

## Metrics and Anomalies

- Tokens: `unknown` (the lane measured none; recorded as unobserved, never zero). The landing is `complete: false` on `total_tokens` alone: no defect (ruling 2026-10-23 item 4).
- Duration: not measured in the message.
- Anomalies: `self-review: budget-exhausted` after three rounds (S1 to S7 fixed or refreshed in the final head with no fourth round); the guard log records two refusals for the run (R7 an edit in the main checkout, re-issued against the plan worktree; R2 a `cp` replaced by file tools); five reads outside the repository root of the run's own daemon job logs; base-tree cleanup by `git clean` because no delete tool exists. Build server: 25 routed jobs, all `daemon_longpoll`, no fallback, no killed job; seven non-success results, five authoring or gate-iteration failures and two intentional red runs.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed on the first trigger, a marker-bearing summary covering head `be9ab8bbd`, no actionable comments; Sourcery (optional) refused on its review quota. The three review numbers were re-read at the merged PR with `runbook_lane review-gate --pr-number 2091`: 0 unresolved threads and 0 body findings, as the landing states (`merge_allowed: true`); the handled count is not re-verified, and with 0 findings it is trivially 0. `sonar_open_new_issues` is `n/a` (Sonar is not enabled).
- CI/merge: PR #2091 `merged` at `f3892e1da` through the merge queue, merge-group run `47019263934` concluded `success`; the merge commit is one squash on top of `e291b7a51`.
- Collision: none observed; PLAN-LB-190 ran beside it on a disjoint surface.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-189 --status shipped`
- [x] row `pr` stamped — `2091`
- [x] row `landing` stamped — `landings/PLAN-LB-189.md`
- [x] row `plan_marshall_plan_id` stamped — `rb-lb-189-build-verdict-tie-fail-closed` (the sender, as for PLAN-LB-187)
- [x] epic.md narrative reconciled against the queue rows (Open Defects: the PLAN-LB-187 entry replaced by the PLAN-LB-189 one; queue annotations; decision)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated

## Follow-Ups

- The two layer-3 majors (L3-1, L3-2) and the minors ride one Open Defect in `epic.md`, reported to the operator at once and NOT staged: a fix plan only on the operator's word. Both follow from the two spec ambiguities (L1-1, L1-2), so a fix plan decides first what "covers the whole tree" means for an unreadable gate row and whether the whole-tree re-stamp reads the rows before the newest gate row; the spec's fourth D2 Done-when would have to be reversed.
- The `total_tokens=unknown` incompleteness is no defect (standing ruling).
