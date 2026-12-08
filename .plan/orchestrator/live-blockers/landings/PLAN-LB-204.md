# Landing Analysis: PLAN-LB-204 — An accepted unrequested change is carried forward while its content is unchanged

epic: live-blockers
workstream: WS-01
pr: #2120 (merge commit faf6e5c06f81a160235676faecd1e8a449c60cf9, merge queue, base main)

> Landing record for one shipped plan. Runbook lane, sender `rb-lb-204-accepted-unrequested-change-carries-forward`,
> inbox message `-001`. The landing narrative was treated as a lead and corroborated against git, the CI abstraction and
> the merged code.

## Deliverable Fidelity vs Spec

PR state read through the CI abstraction: `state: merged`, merge commit `faf6e5c06`, base `main`, committer date
2026-12-08T00:22:49Z (the message was filed 26 minutes later, so no clock skew). `git show --stat` shows 13 files,
+1185/-22. Review numbers re-read from the provider with `runbook_lane review-gate --pr-number 2120 --required-reviewer
coderabbit`: 0 unresolved threads, 0 review-body findings, `merge_allowed: true` — equal to the landing's claims, so there
is no difference to classify. `review_body_findings_handled` is 0 of 0, so there is nothing to re-verify.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 accepted-scope set keyed by path + content hash; both writers record; entry fields path and hash | shipped-modified | Entries are `{path, content_hash}` with a 64-hex pattern (`_criteria_snapshot.py:560-594`); reader `:619`, union writer `:647` through the same `_merge_metadata` guard; the key is the fourth `PROTECTED_STATUS_METADATA_KEYS` member; a new `review_support accept-scope` verb (`review_support.py:662`) and the `loop-back close --accept` arm (`_cmd_loop_back.py:695-734`) both record. Beyond the spec: head-validated, head-not-reviewed and worktree-dirty refusals on the close. The storage is in `_criteria_snapshot.py`, which the spec marked read-only unless the outline settled otherwise |
| D2 delta round consults the set | shipped-as-specified | `_review_support_attribution.py:285-296` — a still-matching narrowed-out path is carried forward in `carried_forward_accepted`, one whose accepted content moved is raised; grading matches the acceptance before the consequence grade (`_review_support_validate.py:771-778`) |
| D3 rubric + workflow rule beside `weakened_test`, and the tests | shipped-as-specified | `review-rubric.md:40,42`, `functional-review.md:287,306-313`, `phase-6-finalize/SKILL.md` verb inventory; new `test_lb204_accepted_scope.py` (345 lines) and +230 lines in `test_review_support.py` |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, resolved on the
`orchestrator.analyze` surface), and the orchestrator re-read the `checked` points listed below at their `file:line`
before writing them here. The reading is **by reading, no build, no test run, no write**.

- **Dispatch:** one read-only leaf per landing — reason: reading roughly 1,200 merged lines across six scripts and two
  skill documents, and comparing four call sites that must share one matcher, is the depth the dispatch rule exists for,
  and one landing's read must not share context with another's.
- **Re-read by the orchestrator:** `_cmd_loop_back.py:641-734` and `:855-990`; `_criteria_snapshot.py:556-655`;
  `review_support.py:660-705`; `_review_support_integrity.py:529-618` (with the raise sites at `:170-198`, `:544`, `:561`,
  `:688-700`); `functional-review.md:300-315`. Points not re-read are marked below.
- **Verdict:** layer 1 findings (1 minor); layer 2 findings (3 minor); layer 3 findings (1 major, 5 minor) — a layer-3
  defect is present.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | The spec's OBSERVED premises hold at the base: the unrequested-change bullet is `review-rubric.md:40`, the delta copy-forward is `functional-review.md:287`, the accepted-removal paragraph is `:304` | checked | confirms | `functional-review.md:304` re-read (the paragraph is there); the other two lines not re-read |
| L1-2 | The storage HYPOTHESIS (`_review_support_validate.py`, `_cmd_loop_back.py`) was partly wrong: storage is `_criteria_snapshot.accepted_test_removals` (`:404`) and `record_accepted_removals` (`:516`); matching for removals is `review_support._row_is_accepted` (`:338`); the landing's correction holds | checked | confirms | `_criteria_snapshot.py` re-read near `:556-655`; `:404`, `:516` and `review_support.py:338` not re-read |
| L1-3 (minor) | The spec contradicts itself: the Adjacent clause marks `_criteria_snapshot.py` read-only, while the standing constraint (reuse the removal store) forces a change to the file that holds that store; the spec's own verify-first clause anticipated it | checked | refutes | not re-read |

L1-2 settles a HYPOTHESIS the spec marked verify-at-outline; the plan is shipped, so no `corpus set-verdict` call was
made — the spec leaves the live corpus with this reconciliation.

**Layer 1 verdict:** findings — 1 (L1-3, minor)

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `_criteria_snapshot.py:560-655`, `_cmd_loop_back.py:641-734`, `review_support.py:662-704` | `test_lb204_accepted_scope.py`, `test_review_support.py` — every edge the spec lists (unchanged, changed, renamed, deleted, read at a later head) fails if the feature is removed (leaf, not re-read) | `_review_support_integrity.py` (+25) is not named by the landing: it adds `dirty_paths` (`:688`), used only by the close's `accepted_scope_worktree_dirty` refusal (`_cmd_loop_back.py:678`) — re-read; explained by D1's "only the content hash it was recorded at" and the verify-first clause | checked |
| D2 | `_review_support_attribution.py:285-296` | `test_a_delta_round_carries_an_accepted_narrowed_out_candidate_forward` and its stale twin (leaf, not re-read) | `_review_support_attribution.py` is not in the declared surface; it is D2's real home | checked |
| D3 | `review-rubric.md:40,42`, `functional-review.md:306-313`, `phase-6-finalize/SKILL.md:2411` | n/a (documentation) | verb names, payload fields and refusal codes match the code, except the doc's refusal list (L2-3) | checked |

- **L2-1 (minor):** the landing describes the `_criteria_snapshot.py` change as "one protected-key tuple entry plus the
  scope reader/writer"; the diff is +152 lines (no deletions) and also adds `file_content_hash` (`:563`),
  `_normalized_scope_entry` (`:586`), `_scope_key` (`:597`), the shared matcher `accepted_scope_match` (`:602`), the
  documented key constant and three `__all__` exports. Additive, but the description is short of the content. Re-read.
- **L2-2 (minor):** test gaps — untested: two entries with one path and different hashes, an absolute or tree-escaping
  path, a symlink pointing inside the tree, and HEAD moving past the reviewed head before the close (which is exactly
  L3-1); `test_a_previous_blocking_entry_for_an_accepted_unchanged_path_is_not_raised` builds no delta round and
  duplicates the first D1 test. Not re-read.
- **L2-3 (minor):** `functional-review.md:313` lists three refusal codes and omits `accepted_scope_tree_unreadable`,
  which the close emits at `_cmd_loop_back.py:668`, `:674` and `:681`; for a `use_worktree=false` plan with any dirty
  file `_evidence_root` returns `(None, 'main_checkout_dirty')` (`_review_support_integrity.py:615-617`), so the refusal
  arrives under that code with "could not be resolved". Re-read.
- Not shown by reading: that the new and changed tests pass, that quality-gate passes, that the generated executor
  exposes `accept-scope`, and that `_status_core.write_status` carries the fourth protected key forward at runtime.

**Layer 2 verdict:** findings — 3 (L2-1..3); not shown by reading — 4

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `_cmd_loop_back.py:724`, guards `:862`, `:957-970`, `:678` | The review is validated at head A; a commit B then changes a file the accepted finding names; the operator closes with `--head A` (the value the review's record holds) | `file_content_hash(root, path)` hashes the live working tree, not the reviewed commit. The guards compare the operator's `--head` to the review's recorded head and look for uncommitted edits to the named files; nothing compares the checkout's actual HEAD to `--head`, and B is committed, so the file is not dirty. B's bytes are recorded as accepted content nobody reviewed, and the acceptance persists across rounds. The `weakened_test` arm of the same close reads from the committed tree at the head (`:1024`, leaf, not re-read) to avoid exactly this | major |
| L3-2 | `_cmd_loop_back.py:671`, `:718`; `_review_support_integrity.py:544`, `:561` | A `use_worktree=false` plan whose git status or ancestor check fails or times out | `_evidence_root` calls `_is_ancestor` and `_tree_is_dirty`, which raise `_GitFailure`, with no `try` around either; both close call sites are unguarded, so the close ends in a traceback and nonzero exit rather than a named `status: error`; at `:718` this happens after `cmd_mark_step_done` has recorded the step done (`:978`, leaf, not re-read). Re-read: the unguarded call sites and the raise sites | minor |
| L3-3 | `review_support.py:685-690`, `:697-704` | `accept-scope --path ./x` or `a/../x`; or a call where every path is rejected | the path is stored as typed (stripped only), so `./x` hashes successfully and reports success but never equals the candidate `x` in `accepted_scope_match` (`_criteria_snapshot.py:614`); a call where every path is rejected still returns `status: success` with `accepted_count: 0`. It also binds nothing to reviewed or committed content (no head or dirty check). Re-read | minor |
| L3-4 | `review_support.py:474` | The tree is reverted to accepted content X without a commit after B was committed | `validate` matches against the live working tree (the citation root, which does no dirty or head check), so no finding is raised for a file whose committed content is B; transient — a later validate on a clean tree raises it again. Leaf, not re-read | minor |
| L3-5 | `_review_support_attribution.py:216`, `:203` | A plan without a worktree | `_acceptance_root` falls back to `Path.cwd()` while validate uses `main_checkout_root()`; the docstring claims the SAME contract; the effect leans fail-closed (a differing root makes the path a candidate again). Leaf, not re-read | minor |
| L3-6 | `_cmd_loop_back.py:679`, `_review_support_attribution.py:212`, `:671`, `:718` | n/a | broad `except Exception` and a private `integrity._evidence_root` called across modules; the broad catches fail closed and copy a local pattern. The private-call part re-read | minor |

Info, leaf-checked, not re-read: the one matcher `accepted_scope_match` is called by both validate (`_review_support_validate.py:708`)
and the delta carry (`_review_support_attribution.py:287`), so the two cannot drift (the matcher itself re-read at `:602-616`);
a hash that cannot be computed fails closed at every consumer (the function re-read at `:563-583`: an empty or absolute
path, a tree escape including through a symlink, a non-file, `OSError` and a symlink-loop `RuntimeError` all answer
`None`); the union writer is guarded and atomic and identical in shape to the removal writer (the writer's signature and
docstring re-read at `:647-655`, body not).

**Layer 3 not shown by reading:** whether the review dispatcher guarantees a clean tree before validate (which would narrow
L3-4); how `git status --porcelain` quoting behaves on unusual paths at runtime; the landing's claim that
`manage-status/SKILL.md` still lists two protected keys while the constant holds four.

**Layer 3 verdict:** findings — 6 (1 major, 5 minor); not shown by reading — 3

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md | No version history, no timestamps, current state only | conforms | `review-rubric.md:40,42`, `functional-review.md:287,306-313` |
| CLAUDE.md | No duplication, cross-reference instead | conforms | the rule appears in the rubric and the workflow as D3 requires, the same pattern as the existing `weakened_test` rule |
| CLAUDE.md | Scripts invoked through the executor notation in docs | conforms | `functional-review.md:308-311` (re-read) |
| plugin-script-architecture | SPDX header, typed signatures, `allow_abbrev=False` | conforms | `test_lb204_accepted_scope.py:1-2`; the new functions are annotated; `accept-scope` parser sets `allow_abbrev=False` — leaf, not re-read |
| exit-code convention | Operation failure is `status: error` at exit 0 | deviates | `cmd_accept_scope` conforms; `cmd_loop_back_close` can raise `_GitFailure` (L3-2) |
| python-core | Specific exception handling, no cross-module private reach | deviates | L3-6 |
| spec | Reuse the removal store, distinct sets | conforms | the two sets share the store and guard and have separate readers and normalizers (re-read `_criteria_snapshot.py:586-644`) |
| spec | No path-only acceptance; an uncomputable hash is raised | conforms | `_normalized_scope_entry` requires a 64-hex hash (`:586-594`), `accepted_scope_match` returns `None` without a hash (`:610-612`) — both re-read |
| spec | Acceptance applies only to the content hash it was recorded at | deviates | L3-1: the recorded hash is of live bytes that were never graded |
| error taxonomy | New error codes registered | not_shown_by_reading | six new snake_case codes; whether a central registry must list them was not located |
| CLAUDE.md | Tests and quality-gate green | not_shown_by_reading | no run; the landing reports CI `verify` green on `cde6d4310` |

## Minors kept here (no deliverable)

Under the default plan profile no minor or info finding becomes a deliverable on its own; they stay in this record.

| Finding | Severity | File:line |
|---------|----------|-----------|
| L1-3 | minor | `_criteria_snapshot.py:248` |
| L2-1, L2-2, L2-3 | minor | `_criteria_snapshot.py:563`, `test_review_support.py:820`, `functional-review.md:313` |
| L3-2 to L3-6 | minor | `_cmd_loop_back.py:671,718`, `review_support.py:685`, `:474`, `_review_support_attribution.py:216`, `:212` |

## Metrics and Anomalies

- Tokens: `unknown` — the harness measured none; recorded as an unobserved fact. The drain-completeness check reads
  `unknown` as a missing key, so the landing is `complete: false` on `total_tokens` alone, which is no defect (ruling
  2026-10-23 item 4); no Open Defect is recorded for it.
- Duration: not supplied.
- Model: `deepseek-v4.1-flash/high` on harness `opencode`, effort `high`, executor `0.1.2247`.
- Anomalies: the lane reports it did NOT load the deliverable personas or the declared domain skills as standards (its
  own § 7 names the deviation); four `grep` and two `wc -l` shell file operations read test and build logs;
  `.plan/temp/guard.log` carries no line for this run although the guard was `present`; the build server was `ready`, all
  ~31 builds ran `daemon_longpoll`, none `in_process_fallback`, and one quality-gate waited 577 s behind a whole-tree
  module-tests run (designed per-directory serialization). The leaf itself ran one `git grep` through Bash and one
  rejected architecture search, which it reports; nothing was written.

## Routing and Merge Behavior

- Review: coderabbit (required) reviewed `e0b088235` with one major and three minors, all fixed in `cde6d4310` and each
  thread answered and resolved; a second review request was answered "already reviewed the last commit" and a rate-limit
  notice arrived on `cde6d4310`; `review_complete_after_handling` with a qualifying review on record applied the done
  exemption. sourcery (optional) refused on its monthly quota. Review numbers re-read from the provider: 0 / 0 / 0.
- CI/merge: merged through the merge queue; `verify` green on `cde6d4310` (run 47946947797) per the landing.
- Sonar: `n/a` — Sonar is not enabled for this project.
- Collisions: none observed against PLAN-LB-200, 201 or 203. The files outside the declared surface
  (`_criteria_snapshot.py`, `_review_support_attribution.py`, `_review_support_integrity.py`, `phase-6-finalize/SKILL.md`
  and three test files) are in no other staged spec's declared surface. Authoring lesson: where the spec's own constraint
  (reuse the removal store) forces a change to a file the Adjacent clause calls read-only, the Adjacent clause should name
  the file as a declared surface instead.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-204 --status shipped`
- [x] row `pr` stamped — `#2120`
- [x] row `landing` stamped — `landings/PLAN-LB-204.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-204-accepted-unrequested-change-carries-forward`
- [x] epic.md narrative reconciled (landing decision entry; one Open Defect for the layer-3 major)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated

## Follow-Ups

Routing applied: the epic's plan profile is `default` (`standards/plan-profiles/default.md`). A layer-3 defect is reported
to the operator at once and is never staged without the operator's word.

- **L3-1 (major, an acceptance can bind to committed content the review never graded) — reported, not staged.** The
  fix is to bind the hash to the reviewed commit (read the file at the review's validated head, as the `weakened_test`
  arm does) or to refuse a close whose checkout HEAD is not the validated head. It would carry L3-2 (guard
  `_evidence_root`), L3-3 (normalize the path, refuse an all-rejected call) and L2-3 (the missing refusal code in the doc),
  all in `_cmd_loop_back.py`, `review_support.py` and `functional-review.md`, as one small fix plan if the operator wants it.
- L3-4, L3-5, L2-2 and L3-6 ride that plan only if the operator widens it.
