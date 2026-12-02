# Landing Analysis: PLAN-LB-188 — the relocation detector reports what it cannot classify

epic: live-blockers
workstream: WS-03
pr: #2087 (https://github.com/cuioss/plan-marshall/pull/2087), merge commit `3a78f5c217d672389c0bc00240c8060121883902`

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-188.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

Source: inbox message `rb-lb-188-relocation-detector-silent-drop-001.md` (revision 1, amended; runbook lane, harness `opencode`, model `deepseek-v4.1-flash/high`, effort `high`, executor 0.1.2216). Evidence read: the message body (its own deliverable summary, findings, reviewer record and rule check), the PR through the CI abstraction, the merge commit and its stat through git, and the merged code. The lane's progress file and `.plan/temp/guard.log` were not opened: the lane removed its worktree and the message carries the guard record it cites (three refusals, R1 at 21:37:43Z, R7 at 21:38:44Z, R2 at 22:02:26Z, each corrected on the next call).

## Deliverable Fidelity vs Spec

Merge `3a78f5c21` touches 14 files. Ten sit on the spec's Expected Surface (the conditional `orchestration-model.md` included). Four do not: `plan-orchestrator/SKILL.md`, `workflow/orchestrate.md`, `manage-config/standards/data-model.md` and `test_orchestrator_archive_plan.py`. The lane records them as drift (the documents that publish the same contracts, the review required them) and the leaf found each explained by a deliverable (D1 vocabulary, D3 closed-epic wording and rollback, D5 population-versus-count). None is unexplained; the declaration under-listed them.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 an entry the detector cannot classify is reported | shipped-modified | `_unresolvable_id` plus `_carrier_verdict` give `unclassified` rows with `unclassified_reason`; `keep_reason` is passed only on `kept` (`orchestrator.py:8589-8619`, `:8700-8739`, re-read). The reason vocabulary grew from the spec's four to seven (`status_unknown`, `archive_unlisted`, `keep_marker_unreadable`, `keep_marker_contradictory` beside the spec's `no_row`, `carrier_ambiguous`, `carrier_unreadable`), documented in `cleanup.md:206` and `SKILL.md`. An unresolvable id cannot be cleared by a pointer or a marker (L3-2). |
| D2 entry boundaries and the quoted forms | shipped-modified | Every list marker opens an entry (`:8439-8446`); the pointer and the keep marker match only on a line of their own (`:8351`, `:8365`). The spec asked that a column-0 `>` POINTER line open its own origin; the code makes every column-0 `>` line open one (`:8447-8456`), which is L3-1. |
| D3 error paths and read-verb cost | shipped-as-specified | `OSError` is named by class; a closed epic starts no configuration read (`warn_bytes = None if phase == CLOSED_PHASE`); the restore rollback is inside a `try` (`:3194-3208`, re-read); `timeout=120` kept; the carrier-mention rule is recorded in `cleanup.md` (`:206`, re-read). The refused-rollback path returns `[]` where the raising one keeps `moved` (L3-8, lead). |
| D4 the tests can fail | shipped-modified | The mixed-entry module reads every case through `compact`; the knob tests use a fixture checkout through a new `project_dir`/`cwd` seam; the renamed test states its order. Two of the four mixed tests duplicate each other and none still checks the history and register contents (leaf, not re-read). The mutation run (`_disposition` forced to `relocated`, 4 of 4 red) is a run claim, not shown by reading. |
| D5 documents state what shipped | shipped-modified | Both configuration tables carry the knob row; `analyze.md` Output names both archive fields; the history sentence is removed; `orchestration-model.md` states one answer on operator confirmation and carries the torn-generation exception. One new D5 test is green against the unmodified document (L2-2). The unclassified vocabulary is restated in four documents (conformance). |

## Three-Layer Analysis

Read on three layers by one read-only leaf (`execution-context-level-5`, resolved on `orchestrator.analyze`), one leaf per landing. The orchestrator re-read the points it records as `checked` in `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`: `:3185-3214`, `:8336-8365`, `:8425-8499`, `:8560-8619`, `:8690-8749`, and `workflow/cleanup.md:198-206`. Points not re-read are tagged below as unverified leads. By reading: no build, no test run, no write; the lane's test counts, the test-first runs against `77b2b6d25`, the mutation run and the three review rounds are run or third-party claims and are **not shown by reading**.

- **Dispatch:** one read-only leaf per landing — reason: reading merged code is the depth the dispatch rule exists for, and this landing's read must not share context with PLAN-LB-187's.
- **Verdict:** layer 1 findings (2 minors, premises hold); layer 2 findings (3 minors, every undeclared file explained); layer 3 findings (2 major, 7 minor, 1 info).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | Premise D1: before the landing an entry with no row or an unreadable carrier was dropped (`if not all_terminal and not carried_only: continue`) | checked | confirms | diff `9f4bd919d..3a78f5c21`, old lines 8498-8500 (leaf, not re-read; the spec's own cite) |
| L1-2 | Premise D2: before the landing a column-0 `>` line directly after a bullet was absorbed into the bullet | checked | confirms | diff, old line 8338 (leaf, not re-read) |
| L1-3 | D1 requires an id with no live or archived row to read `no_row` and names no way to clear an id another repository owns; such a citation stays `unclassified` for good | checked | refutes | `cleanup.md:206` (re-read), `orchestrator.py:8705-8708` |
| L1-4 | D2 says only that a column-0 `>` POINTER line opens its own origin; it is silent on a `>` line that is not a pointer and on a multi-line quote, and the code generalised the rule to every `>` line | checked | refutes | `orchestrator.py:8447-8456` (re-read) |

**Layer 1 verdict:** findings — 2 minors; the spec's silence is what produced both layer-3 majors.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `:8589-8619`, `:8700-8739` (re-read) | `TestUnclassifiableEntries` (7 cases; red against the dropping source by reading) | the lane's "7 cases cover the 7 reasons" is loose: the two `keep_marker_*` reasons are pinned in `TestDispositions`, and the `len(carriers) > 1` branch (`:8578`, re-read) has no test (L2-1) | checked, partly refuted |
| D2 | `:8439-8456` (re-read) | `TestEntryBoundaries` (5 cases) | no test covers a multi-line quote (L3-1) | checked |
| D3 | `:3194-3208` (re-read) | the `OSError`, closed-epic and raising-rollback tests (red before the landing, by reading) | none | checked |
| D4 | the mixed-entry module | the four mixed tests; two share a fixture and an assertion, and the check on the owed half reads only the 160-character first line (L2-3) | none | checked, refutes |
| D5 | the six documents | `TestAnalyzeOutput`, `test_both_configuration_tables_carry_the_knob_row` | `test_step_8_distinguishes_the_population_from_the_candidate_count` checks for strings the pre-landing Step 8 already carried, so it cannot be red against the unmodified source (L2-2) | checked, refutes |

"Round 3 reported nothing open" is a third-party claim and is not shown by reading; it did not catch L3-1 or L3-2.

**Layer 2 verdict:** findings — 3 minors (L2-1 to L2-3), leaf readings of the test modules, not re-read.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `orchestrator.py:8447-8456` (re-read) | `> ↪ Archived to history.md § "PLAN-01 residue"` followed by `> owed fact now in owner-register.md (PLAN-01)`, PLAN-01 shipped | the quote branch runs before the continuation check and resets `current` for every column-0 `>` line, so each line of a multi-line blockquote, a bare `>` spacer included, opens its own entry; the second line carries no pointer and reads `candidate` (a false under-delivery row) and `entries_examined` grows by one per quote line. Before the landing the later lines were continuation. No test covers a multi-line quote. This epic's pointers are single-line and preceded by a blank line, so it does not show it today | major |
| L3-2 | `:8705-8708`, `:8611-8618` (re-read), `cleanup.md:206` (re-read) | an entry naming a terminal plan id and a plan id another repository owns (this epic's Sonar entry names `PLAN-V2-224`, `epic.md:217`, re-read), settled by a pointer or marked | `_unresolvable_id` runs before `_disposition`, so neither a relocation pointer nor a keep marker clears `no_row`: the entry reads `unclassified/no_row` for good, `relocation_unclassified_count` never returns to zero, and an otherwise settled entry is never graded `candidate`, `relocated` or `kept`. `cleanup.md:206` says to "leave it in place" and offers no marker, so every pass needs a manual discount. The lane reported this as residue and it is real | major |
| L3-3 | `:8351` (re-read), `:1060` (not re-read) | a keep marker whose why holds `]` (`[keep: open_item — see [PR](u)]`), trailing text after the `]`, a nested-bullet `  - [keep: …]`, a quoted `> [keep: …]`; a pointer written as a list item `- ↪ Archived to history.md § "X"` | the anchored patterns read these as no marker and no pointer, so the entry reads `candidate`; this contradicts `cleanup.md:185` ("the prose after the em dash is free text"), and an unmatched list-item pointer is no longer checked by `relocated_pointer_reachable`, so a dangling one reports `ok`. Direction: over-report, safe for an advisory flag, but the orchestrator's written decision becomes invisible with no signal. Whether the live `epic.md` or `settled.md` carries those shapes was not read | minor |
| L3-4 | `:8578-8586` (re-read) | one live plan that carries the entry plus a second live plan whose spec is unreadable or ambiguous | more than one carrier is `ambiguous`, but one read carrier beside an unread second spec returns `carried`; the unread spec could be the second carrier. `_carrier_verdict`'s own docstring ("an unobserved spec leaves its contribution unknown") does not hold on that path, and `cleanup.md:206` lists `carrier_ambiguous` without the two-carrier trigger the code carries | minor |
| L3-5 | `:8365` (re-read), leaf cite | an item written `-<tab>PLAN-01 …` or `1.<tab>…`, a one-to-three-space indented item, or a column-0 prose paragraph opening a section | the entry pattern needs a space after the marker, so a tab-led item merges into the entry above it, or is dropped after a blank line, with no row and no count; the ADR-019 exposure that remains is at the parser, not at the grader | minor |
| L3-6 | `:3209` (re-read), return path | `--restore` where the row move conflicts and the spec rollback is refused without raising | the refused path returns `[]` although the spec is live, while the raising path (`:3201`) keeps `moved`, so the same half state is reported two ways and `files_moved` undercounts on the refused one; the updated docstring claims both are reported. Whether `_move_ledger_file` can refuse without raising was not re-read | minor |
| L3-7 | `_script_payload`, `:5325` (not re-read) | the executor path falls back to the relative `.plan/execute-script.py` and the child runs with `cwd=` a fixture | the relative path resolves inside the fixture and the call fails: the knob tests' positive cases cannot pass, and the negative control (no `marshal.json`) passes for the wrong reason. Production passes no `cwd` and is unaffected | minor |
| L3-8 | `_unclassified_reason`, `:8622` (not re-read) | text | the predicate `carried_only and reason == live_plan_not_carrying` is derived in two places (`_disposition` and `_unclassified_reason`); they agree today, and the lane named it as a nit | info |
| L3-9 | `:8839-8852` (not re-read) | boundaries | checked clean: CRLF, a bullet inside a fenced block, nested and tab-indented children, an empty section, mixed terminal, live and unknown ids; an unreadable `epic.md`, ledger or archive never yields a clean zero (`not_examined`, `archive_unlisted`); a pointer to a missing heading still reads `relocated` and the invariant reports `violated` | info |

**Layer 3 not shown by reading:** whether the knob tests pass against a fixture checkout (the child executor resolution); whether `_move_ledger_file` can refuse without raising; whether the live `epic.md` or `settled.md` carries list-item pointers or multi-line quotes.

**Layer 3 verdict:** findings — 9 (2 major, 6 minor, 1 info beside one clean-boundary note).

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Documentation Standards | No version history | conforms | the history sentence is gone from `cleanup.md` and the size-flag comment (leaf) |
| CLAUDE.md § Documentation Standards | No timestamps | conforms | no dates or versions in the nine changed documents (leaf) |
| CLAUDE.md § Documentation Standards | No duplication, cross-reference instead | deviates | the seven-token `unclassified_reason` vocabulary is restated in `cleanup.md:206` (re-read), its Output notes, `SKILL.md` and `orchestration-model.md`; the closed-epic `epic_md_warn_bytes: unknown` sentence sits in `data-model.md`, `SKILL.md` and twice in `orchestrate.md` (leaf, not re-read) |
| CLAUDE.md § Documentation Standards | Current state only | conforms | the torn-generation sentence in `orchestration-model.md:156` copies `condense.md:124`'s wording ("nothing preceded by a cited line range is removed"), accurate in intent, inverted as written (leaf) |
| CLAUDE.md § Documentation Standards | AsciiDoc formatting | conforms | the new `configuration.adoc` row follows its neighbours (leaf) |
| spec standing constraints | the detector is advisory and writes nothing to `epic.md`; the plan writes nothing under `.plan/orchestrator/` | conforms | `_compact_stage` writes only the view; the 14 files are none under `.plan/` (leaf, and the merge stat re-read) |
| spec | every defect fix carries a test red against the unmodified source | deviates | L2-2 and the untested multi-carrier branch |
| `python-core` | specific exception handling naming the cause | conforms | `OSError` split from `UnicodeDecodeError`, `exc.__class__.__name__` named (leaf, not re-read); `:3194-3208` re-read |
| `pytest-testing` | non-duplicated, non-vacuous tests with controls | deviates | L2-2, L2-3, L3-7 |
| `ref-code-quality` | one source per decision, no contradictory comments | deviates | L3-4, L3-8, the `_script_payload` docstring |
| `plugin-architecture` | script output contract documented where defined | conforms | `unclassified_reason` and `relocation_archive_*` are documented in `SKILL.md`, `cleanup.md` and `analyze.md`, with a doc-sync test derived from the module constants (leaf) |

The leaf made no `git grep` or other forbidden shell call; it records that the workflow document was read from the checkout rather than through `resolve-workflow`, and that the `skills[]` list was not loaded, so the conformance rows cite those skills by their general rules.

## Metrics and Anomalies

- Tokens: `unknown` — the harness measured none (no defect, ruling 2026-10-23 item 4).
- Duration: not read; the message's own records span a CodeRabbit quota wait (first trigger refused at 2026-12-02T00:22Z, re-triggered at 02:27Z after the 90-minute policy wait, review delivered 02:37Z) and the message is dated 16:31Z.
- Anomalies: the lane ran on `deepseek-v4.1-flash/high` with no switch; one build waited about 14 minutes in the machine-global queue behind a sibling plan; three guard refusals, each corrected at once. The lane had three self-review rounds and applied five nits after the limit without a fourth.

## Routing and Merge Behavior

- Review: CodeRabbit (required, quota-limited) reviewed `a98475f0c` with 7 threads and 9 findings; five fixed at `e31ff251a`, two declined with a stated reason and resolved; no re-trigger for the later heads (the done exemption). Sourcery (optional) refused on a seven-day quota. The numbers were re-read at the merged PR through `runbook_lane review-gate --pr-number 2087 --required-reviewer coderabbit` (0 unresolved review threads, 0 review-body findings, `merge_allowed: true`, `all_handled`), matching the landing's 0, 0 and 0; no difference to classify. `review_body_findings_handled` is **not re-verified** (the progress file was not opened). The unreviewed later heads are a note, not a finding (ruling 2026-10-25).
- CI/merge: merged at `3a78f5c21`, first parent `9f4bd919d` (the PLAN-LB-187 merge), so the two plans merged in sequence with no collision; `cleanup_owed=false`.
- Sonar: `n/a` (Sonar is not enabled for this project, ruling 2026-10-28).

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-188 --status shipped`
- [x] row `pr` stamped — `--field pr --value 2087`
- [x] row `landing` stamped — `--field landing --value landings/PLAN-LB-188.md`
- [x] row `plan_marshall_plan_id` stamped — `--value rb-lb-188-relocation-detector-silent-drop` (the sender's `{plan}`, never re-derived)
- [x] epic.md narrative reconciled: the closed PLAN-LB-185 Open Defect and the two PLAN-LB-184 minors it carried moved to `history.md`, a new Open Defect for this landing, the queue annotation retired
- [x] message archived, then the pair moved with `archive-plan`
- [x] resume anchor and `queue-view.md` updated

The landing's `complete: false` on `total_tokens=unknown` alone is no defect (ruling 2026-10-23 item 4). No corpus verdict persisted: no layer-1 finding names a claim of a staged spec in this epic's corpus.

## Follow-Ups

- The two layer-3 majors (L3-1, L3-2) and the minors are one new Open Defect; reported to the operator in the same turn and NOT staged: a fix plan only on the operator's word, one plan on `plan-orchestrator` and its tests. Companion to the open PLAN-LB-187 defect only by timing: the two sit on different modules and can run together.
- The two PLAN-LB-184 minors that rode this plan (the restore rollback outside any `try`, the `orchestration-model.md` contradiction) are settled by this landing: the hypotheses were confirmed and fixed.
- The `relocation_unclassified_count` of this epic reads 1 until the `PLAN-V2-224` citation has a way to be marked (L3-2); the lane reported it rather than hiding it.
- The staged `lessons-routing` specs PLAN-LR-08 and PLAN-LR-09 no longer have a running overlap partner; they stay the `lessons-routing` epic's to launch.
