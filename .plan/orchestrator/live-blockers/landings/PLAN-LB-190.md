# Landing Analysis: PLAN-LB-190 — Let a settled entry be cleared and read a quoted entry as one, in the relocation detector

epic: live-blockers
workstream: WS-03
pr: #2092 (merge `52c4dfb8ea726e7a06d0bf996b9b4dd8751bf67e`, parent `718231b21`)

> Landing record for one shipped plan. Written by the `analyze` verb after verifying the
> lane's claims against ground truth: the PR state through the `ci` abstraction, the merge
> commit through git, and the merged code through one read-only leaf whose `checked` points
> the orchestrator re-read at `file:line` where this record says so.

## Deliverable Fidelity vs Spec

Eleven files changed, exactly the eleven the spec declared; no file is unexplained
(`git diff --stat 718231b21 52c4dfb8e`).

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 only a pointer line opens its own origin | shipped-modified | quote branch `orchestrator.py:8521-8538`: a non-pointer quoted line continues the entry above it. The continuation ignores a blank line between the quotes (L3-4) |
| D2 a pointer or keep marker clears an entry whose id has no row | shipped-modified | `_disposition` now runs first (`:8863-8884`). It is wider than the foreign-id Done-when: it also clears `status_unknown`, `archive_unlisted`, `carrier_ambiguous` and `carrier_unreadable` (L3-3) |
| D3 the remaining boundary and error-path minors | shipped-as-specified | `_keep_marker_reason`, the list-item pointer, the carrier reorder (`:8715-8722`), the tab bullet (`:8513`), the restore rollback (`:3235`), one shared predicate (`_marker_contradicts_qualification`, called at `:8658` and `:8767`). The carrier reorder interacts with D2 (L3-1, L3-2) |
| D4 the tests can fail | shipped-as-specified | five test modules; two of the seven reason tests are moved, not new (L2-1) |
| D5 the documents state each decision once | shipped-modified | vocabulary and closed-epic sentence in one owner and linked; `cleanup.md:330` still paraphrases the reason members and the contradiction sentence sits in three documents (L2-3) |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (level 5, `orchestrator.analyze`)
over the merge commit; HEAD of this checkout is the merge commit. The orchestrator re-read
the points recorded as re-read below at `file:line` in the merged tree: `orchestrator.py:8505-8545`,
`:8640-8723`, `:8840-8894`. Points not re-read are marked as leads. The reading is by reading:
no build, no test run, no write; what only a run could show is tagged `not shown by reading`.

- **Dispatch:** one read-only leaf per landing — reason: reading merged code is the depth the dispatch rule exists for, and this landing's read shares no context with PLAN-LB-189's.
- **Verdict:** layer 1 findings (two spec gaps); layer 2 findings (three minors); layer 3 findings (four majors, six minors).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | D1's "any other `>` line continues the entry above it" does not separate a blank-line-separated quote from a multi-line quote, and its Done-whens test only the adjacent case, so the spec admits the pointer-absorption defect (L3-4) | checked | refutes | `:8529-8536` (re-read) |
| L1-2 | D2's objective ("a pointer or keep marker clears an entry") is wider than its foreign-id Done-when, and the spec never reconciles D2's reorder with D3's carried-plus-unreadable change; the ADR-019 constraint has no Done-when that guards the pair | checked | refutes | `:8715-8722`, `:8855-8884` (re-read) |
| L1-3 | Hypotheses on `_move_ledger_file`, the list-item pointer, the knob tests' fallback and the torn-generation wording hold | checked | confirms | `:3216`, `:1074`, `:5410`, `orchestration-model.md:159` (not re-read) |
| L1-4 | Hypothesis "the live `epic.md` and `settled.md` carry no list-item pointers or multi-line quotes" | not_shown_by_reading | none | the lane did not probe it |

Hypotheses 5, 6, 7 and 9 are persisted on the spec as `corroborated` (producer
`live-blockers/analyze`); the live-epic hypothesis stays open and the spec is archived with this landing.

**Layer 1 verdict:** findings — 2 (L1-1, L1-2); both feed the layer-3 majors.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `:8521-8538` | pointer, spacer and leading-quote tests | none | checked |
| D2 | `:8863-8884` | `TestSettledForeignId` | none; no test pairs a marker with `carrier_*` or `status_unknown` | checked |
| D3 | `:8513`, `:8715-8722`, `:8658`, `:8767`, `:3235` | each with a test | none | checked |
| D4 | test edits | the lane's 17-red base run is not shown by reading | none | checked |
| D5 | document edits | single-owner tests assert the link, not the absence of a restatement (L2-3) | none | checked |

- L2-1 (minor): the `keep_marker_unreadable` and `keep_marker_contradictory` tests were moved from `TestDispositions` and were green at base; only the multi-carrier test states why it cannot be red. Nothing tests a marker beside `carrier_unreadable`, `carrier_ambiguous`, `status_unknown` or `archive_unlisted`, which is the widened clearing path (`test_orchestrator_relocation_detector.py:648`).
- L2-2 (info, not shown by reading): the knob test's comment says the relative executor is anchored in the caller's directory while the code anchors it at `cwd_checkout_root()`, and the test needs the git-ignored generated executor, so it may pass on a developer checkout only (`test_orchestrator_epic_md_size_flag.py:259`).
- L2-3 (minor): the D5 tests assert a link, so a returning restatement would still pass (`test_cleanup_relocation_report.py:280`); `cleanup.md:330` still paraphrases the reason members.
- Borne out: the narrative's "no module outside the Expected Surface was touched". Not shown by reading: the 17-failed/29843-passed base run, the per-head test counts, the CodeRabbit finding count.

**Layer 2 verdict:** findings — 3 minors; the trace itself holds.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `orchestrator.py:8715-8722`, `:8658`, `:8863-8884` (re-read) | An entry naming PLAN-01, PLAN-02 and PLAN-03 (live); PLAN-02's read spec names PLAN-01, PLAN-03's spec is unreadable; the entry carries `[keep: live_plan_not_carrying]` | `_carrier_verdict` returns `unreadable`, so `carried_only` stays false, `_marker_contradicts_qualification` is skipped and the entry reads `kept`. At base it read `unclassified/keep_marker_contradictory`. `relocation_unclassified_count` drops while a read spec does carry the entry | major |
| L3-2 | `:8715-8718`, `:8857-8863` (re-read) | Two live specs both name the first id (`carrier_ambiguous`), plus `[keep: live_plan_not_carrying]` | Same bypass: `kept` where base read `unclassified/carrier_ambiguous`; a marker saying no live plan carries the entry is accepted beside two plans that do | major |
| L3-3 | `:8864-8884` (re-read) | A pointer or any readable marker on an entry whose reason is `status_unknown`, `archive_unlisted`, `carrier_ambiguous` or `carrier_unreadable` | The disposition runs before every unplaceable-reason check, so all four now read `relocated` or `kept` and leave `relocation_unclassified_count`. The spec's Done-when and `cleanup.md:206` state the clearing path for a foreign id only; the standing constraint says no deliverable may turn an `unclassified` row silent | major |
| L3-4 | `:8529-8536`, `:8653` (re-read) | `> ↪ Archived to history.md § "H"`, a blank line, then `> PLAN-99 regression still open` | The quote branch appends every non-pointer quoted line to the entry regardless of the blank line, and `_disposition` searches the whole text for a pointer, so the unrelated quote reads `relocated`, and D2 then clears any `no_row` or carrier state of PLAN-99. The accepted residue names only the bullet-merge variant | major |
| L3-5 | `:1074` (lead) | A nested note `  - Relocated to history.md § "X"` describing where a sibling went | The list marker added to the pointer regex flips the parent entry to `relocated`; at base no list-marker line matched | minor |
| L3-6 | `:3965` (lead) | An unclosed `> ~~~`, a blank line, then a quoted pointer | The blank line does not close the quoted fence, so the pointer is masked and skipped with no row and no count | minor |
| L3-7 | `:1199` (lead) | A quoted fence under a bullet at 4-space continuation | `_QUOTE_PREFIX_RE` admits 0 to 3 spaces, so the fence is never masked and a quoted `[keep: …]` inside it reads as a decision | minor |
| L3-8 | `:1194`, `:1112-1119` (lead) | — | The `_QUOTE_PREFIX_RE` `#:` block sits between the `_FENCE_DELIMITER_RE` documentation and its binding, and the scanner note says quoted containers are not honoured while `_fenced_mask` honours them | minor |
| L3-9 | `:8597` (lead) | `[keep: owed_outside][ref]` or a nested bullet that merely starts with the marker shape | Accepting trailing text widens marker false positives beyond the accepted doubled-bracket residue | minor |
| L3-10 | `:8653` (re-read) | A dangling pointer on a foreign-id entry | Reads `relocated` whether or not the pointer is reachable; not silent, because the reachability invariant reports `violated` over the same population | info |
| L3-11 | `:3235` (lead), `:8658`, `:8767` | — | The restore rollback accounting is consistent; the carried-only predicate has one derivation inside the diff | info |

**Layer 3 not shown by reading:** `_script_payload` calls `cwd_checkout_root()` without a guard on the relative-fallback path (`:5410`); whether it can raise there only a run shows.

**Layer 3 verdict:** findings — 4 major, 5 minor, 2 info.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| spec standing constraint, ADR-019 | An entry the detector cannot read is reported, never counted clean | deviates | `:8863-8884`, `:8715-8722` (re-read): `carrier_*` and `status_unknown` entries read settled beside a marker or pointer |
| spec standing constraint | The detector is advisory and writes nothing to `epic.md` | conforms | `_compact_stage` reads `epic_text` only |
| CLAUDE.md Documentation Standards | Cross-reference instead of duplication | deviates | `cleanup.md:330` paraphrases the reason members; the carried-only contradiction sentence sits in `cleanup.md:185`, `orchestration-model.md:557` and `SKILL.md` |
| CLAUDE.md Documentation Standards | No version history; current state only | deviates | the documents are clean; test comments carry transitional history (`test_orchestrator_epic_md_size_flag.py:274`, the multi-carrier test) |
| plugin code comment accuracy | Doc comments match behaviour | deviates | `:1194-1201`, `:1112-1119` |
| spec D5 | The torn-generation sentence matches `condense.md` | conforms | `orchestration-model.md:159`, pinned by `TestTornGenerationWording` |
| spec | Every fix test-first | not_shown_by_reading | the lane's base-red run needs a run, and two reason tests were green at base |

## Metrics and Anomalies

- Tokens: `unknown` (the lane measured none, recorded as unobserved, never zero); `complete: false` on that key alone: no defect (ruling 2026-10-23 item 4).
- Anomalies: the lane waited out a CodeRabbit quota refusal (triggered 02:00, re-triggered 04:41, ten bounded waits under the 90-minute policy) and then every head was reviewed; one routed `verify` returned `timeout` at 1311 s and the lane continued with the split `quality-gate` and `module-tests`; one server restart during a CI wait, reconciled against git and the PR; two guard refusals (R7, R2) corrected on the next call; the base-evidence recipe was departed from once (`git checkout <sha> -- <paths>` in a detached base worktree because the `cp` guard refusal left no copy path), recorded by the lane and removed with a clean status.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed on heads `9789748a8`, `dabdb6aea` and `fd9280cb7`, four findings, all fixed and replied; Sourcery (optional) refused on its diff budget. The review numbers re-read at the merged PR with `review-gate --pr-number 2092`: 0 unresolved threads, 0 body findings, `merge_allowed: true`, as stated; the handled count is not re-verified and with 0 findings is trivially 0. `sonar_open_new_issues` is `n/a` (Sonar is not enabled).
- CI/merge: PR #2092 `merged` at `52c4dfb8e` through the merge queue, merge-group run `47065321420` `success`; its parent is the PLAN-LB-189 ledger land (#2093), so the two merges did not collide.
- Collision: none observed beside PLAN-LB-189; PLAN-LR-08 and PLAN-LR-09 share paths with this plan and were never launched.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-190 --status shipped`
- [x] row `pr` stamped — `2092`
- [x] row `landing` stamped — `landings/PLAN-LB-190.md`
- [x] row `plan_marshall_plan_id` stamped — `rb-lb-190-relocation-detector-quotes-and-foreign-ids` (the sender)
- [x] epic.md narrative reconciled (Open Defects: the PLAN-LB-188 entry replaced by the PLAN-LB-190 one; the Sonar entry keep-marked; queue annotations; decision)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated

## Follow-Ups

- The four layer-3 majors and the minors ride one Open Defect in `epic.md`, reported to the operator at once and NOT staged: a fix plan only on the operator's word. L3-1 to L3-3 share one decision (does a disposition clear every unplaceable reason, or only a foreign `no_row`) and one correction point (`:8863-8884` and the `carried_only` derivation); L3-4 is one parser rule (a blank line ends a quote entry).
- The Sonar entry now carries its keep marker; it clears `relocation_unclassified_count` once the installed bundle carries this change (`/apply-changes`).
