# Landing Analysis: PLAN-LB-186 — Close the two gaps the build-verdict tie still has

epic: live-blockers
workstream: WS-05
pr: #2082 (https://github.com/cuioss/plan-marshall/pull/2082), merge commit `77b2b6d25`

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-186.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact. See
> `persona-plan-orchestrator/standards/orchestration-model.md` for the analysis and
> reconciliation contract.

## Deliverable Fidelity vs Spec

Source: inbox message `rb-lb-186-build-verdict-tie-residue-001.md` (runbook lane, OpenCode,
`deepseek-v4.1-flash/high`), corroborated against the merged PR, the merge commit's diff, the lane's own
progress file (`.plan/temp/rb-lb-186-build-verdict-tie-residue/progress.md`) and the code at `77b2b6d25`.
`landing-check` reports `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23
item 4). The merge is one squash commit on `70eea8afb` (the spec named `be59e6a75` as the base; the commits
between touch none of the six files). The diff is 6 files, +1052/-142.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 module scope is part of the gate row's identity | shipped-modified | `_cmd_mark_step.py:560-581` (`_build_row_covers_whole_tree` reads `scope_tokens`; an empty tuple is the whole tree), `:766-779` (a whole-tree row speaks for the tree; a scoped row only where the ledger holds no whole-tree gate row at all), `:780-807` (new `build_verdict_no_whole_tree_gate_row`). The spec's options were "same scope only, or none"; the lane added a third, a degraded shape in which the newest scoped row decides across scopes (`SKILL.md:475`). That shape admits one bundle's green over another bundle's red (L3-1). The `manage-status/SKILL.md` "no signal" sentence is corrected (`:509`). |
| D2 the re-stamp reads this plan's newest observation across arms | shipped-as-specified, companion minor partly met | The pin was settled as not deliberate (its own landing records the behaviour as a gap) and rewritten; the re-anchor reads every own observation after the newest whole-tree gate row (`:822-912`). `phase-6-finalize/SKILL.md:1424-1441` now names `build_verdict_no_own_gate_row` and `build_verdict_no_gate_arm` but still omits `build_gate_set_unreadable` (L2-2). |
| D3 the override answer is bound to what it answered | shipped-modified | Binding chosen: consumption. `_override_provenance` compares `consumed = {refused, worktree_sha}` (`:1207-1235`); a different code or tree is refused as `build_verdict_override_answer_consumed`; the stale comment is corrected. The Done-when says a second override on the same answer is refused; an identical repeat of the same pair is admitted, which the lane states as a deviation. The deviation is sound for a resolvable tree and vacuous for an unresolved one (L3-2). |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, resolved through
`orchestrator.analyze`), and the orchestrator re-read the points recorded as `checked` below before writing
them here. The reading is by reading: no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: the landing is a 530-line change to the gate-row reader and the override provenance in one function family, which is the depth the dispatch rule exists for, and no other landing was in the drain.
- **Verdict:** layer 1 findings (2 minor, 3 info); layer 2 findings (1 major spec-fidelity, 4 minor, 2 info); layer 3 findings (1 major, 3 minor, 4 info).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | The Done-whens of D1 and D3 say "each red against `be59e6a75`" and also list "a green whole-tree row at T still admits" and "a fresh answer for the new refusal still admits". Both are positive controls and pass at base by construction, so the clause cannot hold as written. The lane handled it correctly (it marked them controls). | checked | refutes (the Done-when is not satisfiable as written) | spec D1 and D3 Done-when; the base side is leaf, not re-read |
| L1-2 | "A second override on the same answer is refused" conflicts with the idempotent re-call contract (`changed: false`); the spec never reconciled the two. | checked | refutes | `_cmd_mark_step.py:1207-1211` (re-read: an identical `(refused, tree)` pair passes the comparison) |
| L1-3 | The spec's hypothesis that nothing but a later halt record or a `failed` outcome clears an answered halt: refuted in part by the lane (`_stamp_failed_halt` returns early on any record); the lane's own correction is itself incomplete, because `halt answer` also replaces the answer wholesale and so clears `consumed`. | checked | confirms (the lane's refutation) and refutes (the lane's corrected statement) | `_cmd_mark_step.py:1436-1439`; `_cmd_halt.py:340-427` (re-read: no already-answered check, the answer dict is replaced at `:427`) |
| L1-4 | Premises: `parse_row_scope` carries `scope_tokens` beside `canonical` and an empty tuple is the whole tree; `pre-push-quality-gate` records per-bundle `quality-gate` rows. | checked | confirms | `_cmd_mark_step.py:560-581` (re-read); `_freshness_crosscheck.py:546-561` and `pre-push-quality-gate.md:311-324` (leaf; not re-read) |
| L1-5 | "Each test red against the unmodified source, green after" needs a run. | not_shown_by_reading | none | the lane's job logs were not opened |

**Layer 1 verdict:** findings — 2 minor (L1-1, L1-2), 3 info, 1 not shown by reading

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `_cmd_mark_step.py:766-807` | `test_mark_step_done_build_verdict.py` scoped-after-red tests (`:1069`, `:1089`) and control (`:1110`), leaf; not re-read | `pre-push-quality-gate.md` is outside the declared surface; its two paragraphs document the fallback, so D1 explains it | checked |
| D2 | `_cmd_mark_step.py:822-912` | rewritten pin (`:1350`), leaf; not re-read | the refusal list omits one code (L2-2) | checked |
| D3 | `_cmd_mark_step.py:1207-1235`, `_cmd_halt.py` (docstring only) | consumed tests (`:356`, `:436`, `:470`, `:1125`), leaf; not re-read | `_cmd_halt.py` is a docstring edit for the new record field; D3 explains it | checked |

- **L2-1 (major, spec-fidelity).** D1's recorded decision contradicts itself: `manage-status/SKILL.md:475` says a scoped row "speaks for its own scope only" and in the next sentences lets "the newest one at the tree decide" across scopes. The spec offered "same scope only, or none". The honest-degradation exception is a reasoned departure, but it is the code path that carries the layer-3 major below. Checked, re-read `SKILL.md:475`, `_cmd_mark_step.py:766-779`.
- **L2-2 (minor).** The re-stamp refusal list at `phase-6-finalize/SKILL.md:1424-1441` omits `build_gate_set_unreadable`, which `mark-step-done` returns before any build row is judged (`_cmd_mark_step.py:1789-1809`, re-read; whether that branch is reached for a re-stamp was not re-read above `:1780`). The Done-when says the list "names every code the re-stamp can return". Checked for the omission; lead for reachability.
- **L2-3 (minor).** The claim "every waivable refusal except `build_worktree_sha_unresolvable` carries the tree it observed" (`SKILL.md:477`) is not borne out. The tree is read first (`:696`), but when it is `None` the refusals at `:703`, `:716` and `:736` return `worktree_sha: None`, and `build_gate_set_unreadable` records a possibly-`None` tree (`:1810`). Checked, re-read.
- **L2-4 (minor).** The comment at `_cmd_mark_step.py:885-888` says an unreadable-arm `success` is "exactly the state the first-completion path refuses". It is not: `_build_row_conceals_a_red` admits a readable `success` with an unreadable arm (`:599-611`) and the ordinary reader uses it (`:970-974`). The re-stamp is therefore stricter than first completion on that input. The matching test docstring (`test_mark_step_done_build_verdict.py:1429`, `:1355-1357`) is a lead, not re-read. Checked, re-read the code.
- **L2-5 (minor, test strength).** `test_a_fresh_answer_admits_the_next_refusal` produces its fresh answer through the fixture writer (`_mark_step_done_fixtures.py:96-125` sets the answer dict itself), so `halt answer` (`_cmd_halt.py:427`), the production path that clears `consumed`, is never run; it passes at base too, so it is a control and not red-at-base evidence. Coverage gaps (leaf; not re-read): no test for the same tree with a different refusal code, none for an identical replay while a consumption already exists, none for two scoped bundles in the degraded shape. Checked, re-read the helper and the test head (`:405-436`).
- **L2-6 (info).** By reading, each new D1, D2 and D3 test can fail against the source (they assert behaviour the source writes, not a file their own helper wrote). The red-at-base job logs cannot be re-checked by reading. Not shown by reading.
- **Footprint.** The diff touched 6 paths against 6 declared hypotheses. `pre-push-quality-gate.md` is the one path outside the declared surface; the lane reported it as surface drift and it is explained by D1. `_mark_step_done_fixtures.py` was declared and not touched. No unexplained file. No collision with PLAN-LB-185 (disjoint paths), so no declared surface is corrected.

**Layer 2 verdict:** findings — 1 major (L2-1), 4 minor (L2-2 to L2-5), 1 info, 1 not shown by reading

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `_cmd_mark_step.py:779`, `:914`, `:970-974`, `:993-1023` | A ledger with no whole-tree gate row anywhere (the degraded shape) and, at tree T, rows `quality-gate bundle-a` with status `error` then `quality-gate bundle-b` with status `success` | `matching` holds both scoped rows, `row = matching[-1]` is bundle-b's green, the unreadable-arm scan finds nothing and the newest tree row is that green, so `done` or `skipped` is admitted over bundle-a's red. This is the scoped green speaking for a scoped red, the false green D1 set out to close. The trigger needs an out-of-order or partial rerun at one tree (the pre-push loop stops at its first red), so it is narrow; the tie still refuses every state it refused before. | major |
| L3-2 | `_cmd_mark_step.py:1210`, `:1234` | The tree is unresolvable (`resolve_plan_context` raises or `compute_worktree_sha` returns `None`) and an override is admitted on a refusal that carries no tree | `consumed = {code, None}` is stamped, and a later override with the same code compares `None == None` as "same tree", so one answer admits completions at any number of later trees while the tree stays unresolvable. A tree that could not be read is treated as the same tree (ADR-019). | minor |
| L3-3 | `_cmd_mark_step.py:970-973` | Rows at T: `quality-gate` success (whole tree), `quality-gate plan-marshall` error, then `module-tests` success | With a whole-tree gate row in the ledger, only the newest tree row is inspected (`:973`), so the scoped red is hidden behind a newer narrower green and `done` is admitted. Present at base, not a regression; it contradicts the invariant the comment at `:959-961` states. | minor |
| L3-4 | `_cmd_mark_step.py:870-877` | Own rows after the newest whole-tree gate row: `module-tests` error then `module-tests` success (or a green `quality-gate --fix`) | The re-stamp takes any non-green own row after the gate row even when a later green of the same arm superseded it, so it refuses (`build_verdict_restamp_not_success`) where first completion over the same facts admits. Fails closed; the step re-fires. | minor |
| L3-5 | `_cmd_mark_step.py:786-788` | Another plan's red scoped gate row at the current tree, with this plan's own history green | `observed_here` is filtered to this plan, so the foreign row no longer refuses the re-anchor; at base it matched as a gate row. The trigger needs another plan's row at an identical worktree hash (HEAD, diff and untracked files), so it is improbable. Re-read. | info |
| L3-6 | `_cmd_mark_step.py:1964-1965`, `:1997-2000` | A concurrent `halt answer` committed between this call's read and its write | The consumed stamp and the step entry commit in one `write_status` on the changed paths. The new write on the unchanged replay path runs only when a consumption mark was newly stamped, so it narrows the dropped-marker window for those records and adds one stale whole-document write where there was none; a concurrent fresh answer can be overwritten by the old answer plus `consumed`. The lane records the dropped-marker residual as structural. Re-read the call sites. | info |
| L3-7 | `_cmd_halt.py:340-427` | `halt answer` run again on an answered halt | The answer is replaced and `consumed` is cleared, so consumption binds only a caller that does not re-answer. This is the trust-model residual the spec leaves out on purpose. Re-read. | info |
| L3-8 | `_cmd_mark_step.py:696` | Every gated completion | `_build_current_tree_sha` now runs before the ledger read; the leaf reports it swallows `OSError` and `SubprocessError`, so there is no new crash path. The cost is three bounded git reads. The call site is re-read; the swallowing is leaf. | info |

**Layer 3 not shown by reading:** whether `metadata.halts` is among the protected status-metadata keys that `write_status` carries (`_status_core.py:252-264`, leaf; not read), which decides how far L3-6 reaches; the leaf's identical-replay abuse reading (halt records are per phase and step, so there is no cross-step replay; `--force` admits `done` to `skipped` at one tree; `done`, `failed`, `done` at one tree is re-admitted) stands as a leaf reading. The leaf's reading that an identical repeat is sound for a resolvable tree is consistent with the code re-read at `:1207-1211`.

**Layer 3 verdict:** findings — 1 major (L3-1), 3 minor, 4 info

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Documentation Standards | Current state only, no version history | deviates | `_cmd_mark_step.py:820-821` ("Reading only the gate arms let a plan re-anchor out of a tree whose newest observation was red") narrates the old behaviour; the test docstring at `test_mark_step_done_build_verdict.py:1352-1357` likewise (leaf; not re-read). Minor. |
| CLAUDE.md § Documentation Standards | Cross-reference instead of duplicating | conforms | `pre-push-quality-gate.md:349` links to the owner section; the refusal list in `phase-6-finalize/SKILL.md` duplicates codes the spec's D2 told it to name (leaf) |
| CLAUDE.md § Documentation Standards | AsciiDoc where the file is AsciiDoc | conforms | all six touched files are Markdown or Python (leaf) |
| ADR-019 (spec standing constraint) | A measured negative and an unobserved one are different facts | deviates | `_cmd_mark_step.py:1210`, `:1234` (re-read); elsewhere conforms: `_build_row_covers_whole_tree` returns false for an unreadable row (`:580-581`), `_build_row_conceals_a_red` refuses an unknown status (`:608-611`) |
| Spec standing constraint | `parse_row_scope` read, not edited | conforms | the merge diff does not touch `_freshness_crosscheck.py` (leaf; the stat shows six other files) |
| Spec standing constraint | Companion minors ride only in files a deliverable already edits | conforms | all six files are D1 to D3 files |
| Spec standing constraint | Touch only the declared Expected Surface | deviates | `pre-push-quality-gate.md` is not declared; D1 explains it and the lane reported it |
| `pm-dev-python:pytest-testing` | Non-vacuous controls | conforms | the control tests assert admission through the source (leaf); the one exception is L2-5 |
| `pm-dev-python:pytest-testing` | A test must be able to fail against production | not_shown_by_reading | the red-at-base logs were not opened; by reading the new assertions would fail at base |
| `pm-dev-python:python-core` | Typed, small functions; fail-closed error paths | conforms | new helpers are typed (`_build_row_covers_whole_tree`, `_build_row_readable_green`, `_build_row_conceals_a_red`, `_halt_consumption`) (`:560-611`, re-read) |

## Metrics and Anomalies

- Tokens: `unknown` (the harness measured none; no defect, ruling 2026-10-23 item 4).
- Duration: not measured from the message; the lane's self-review used four rounds (the fourth operator-authorized beyond the three-round budget), `self-review:budget-exhausted` in `steps`, and the round-4 fixes were reviewed by CodeRabbit only through the PR (3 findings, then 1).
- Anomalies: the full `module-tests` ran 852 to 1208 s; one `rm -f` of the base-tree owner marker was refused by guard R2 (the lane records it as its one rule break; the marker was gitignored inside the removed tree). `git worktree list` shows no lane worktree left, so the landing's `cleanup_owed=false` holds. CodeRabbit refused on quota at 13:56Z and was re-triggered at 15:56Z after the 90-minute wait, as the standing policy says.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed `d571a8631` (3 findings, all handled) and `f241b72af` (no actionable comments), 4 inline findings in the progress file in all. Sourcery refused on a hard quota (optional, not gating). Read back at the merged PR: `review-gate --pr-number 2082` gives `unresolved_review_threads: 0`, `review_body_findings_total: 0`, `merge_allowed: true`, as the landing says, so the re-read agrees and no classification by record time is needed. `review_body_findings_handled` is 0 of 0 and is not re-verified (the progress file's `finding:` lines list inline findings, a different count). The push times of the two heads CodeRabbit reviewed were not read; a qualifying review with every finding handled is on record, which is what the merge needed.
- CI/merge: all nine checks green or skipping (`verify / verify` 1321 s, `verify / conclusion`, `verify / gate`, `generate-check`, `dependency-review`; CodeRabbit neutral, Sourcery and auto-merge skipped), squash merge `77b2b6d25` on `70eea8afb`. No rebase conflict.
- Sonar: `n/a` (Sonar is not enabled, 2026-10-28). The SonarCloud check shows pass on the head; nothing is collected.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-186 --status shipped`
- [x] row `pr` stamped — `--set-row PLAN-LB-186 --field pr --value 2082`
- [x] row `landing` stamped — `--value landings/PLAN-LB-186.md`
- [x] row `plan_marshall_plan_id` stamped — `rb-lb-186-build-verdict-tie-residue`'s lane name `lb-186-build-verdict-tie-residue`
- [x] epic.md narrative reconciled: the 186 annotation retired, the closed parts of the PLAN-LB-184 defect moved to `history.md`, a new Open Defect opened for the layer-3 and layer-2 findings, the Decisions entry added
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated and committed with the row change; the inbox message archived; `archive-plan --plan-id PLAN-LB-186` after a dry run

## Follow-Ups

- **L3-1 (major) and the minors on `_cmd_mark_step.py`** (L3-2 to L3-5): reported to the operator at once, NOT staged; a fix plan only on the operator's word. They share one function family (`_build_verdict_at_head`, `_override_provenance`, `_restamp_anchor_refusal`), so one plan covers them together with the document and test minors (L2-1 to L2-5, `phase-6-finalize/SKILL.md:1424-1441`, `manage-status/SKILL.md:475` and `:477`, the history narration at `:820-821`).
- **The trust-model residual** (a leaf can call `halt answer`, and a second `halt answer` clears the consumption): still open and out of any plan; nothing in the repository tells an operator's answer from an agent's, so the fix is the operator's decision.
- **The concurrent-status-write residual** (the lane's own, CodeRabbit's second major): structural to the status store's whole-document commit; a fix needs a single-owner redesign of the halt store. Not staged.
- **The remaining PLAN-LB-184 minors** on `orchestrator.py`, `ci_complete_precondition.py`, `ci_verify.py`, `runbook_lane.py` and `build_server.py`, the `orchestration-model.md:565` contradiction and the 184 D3 test-strength finding stay open exactly as the spec left them.
