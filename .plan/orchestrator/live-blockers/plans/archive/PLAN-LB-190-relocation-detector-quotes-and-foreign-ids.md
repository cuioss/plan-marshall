# PLAN-LB-190: Let a settled entry be cleared and read a quoted entry as one, in the relocation detector

epic: live-blockers
workstream: WS-03

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-190-relocation-detector-quotes-and-foreign-ids.md` and is queued as one row file,
> `queue/PLAN-LB-190.json`, in the epic ledger (`lane=runbook`).
> The orchestrator EMITS the command below; it never launches the plan inline.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no
> brief, so every per-plan carry is authored here and nowhere else.
> See `persona-plan-orchestrator/standards/orchestration-model.md` for the tier and
> hand-off contract.

## Objective

PLAN-LB-188 (#2087) made the relocation detector report an entry it cannot classify. The read of its
merged code (`landings/PLAN-LB-188.md`) found two layer-3 majors: every column-0 `>` line opens its own
entry, so a multi-line blockquote produces false `candidate` rows, and an entry naming a plan id another
repository owns reads `unclassified/no_row` for good because the id check runs before the disposition, so
neither a relocation pointer nor a keep marker can clear it. This epic's own Sonar entry is that second
case: `relocation_unclassified_count` reads 1 and every pass needs a manual discount. The landing also
found six minors, test gaps and documents that restate one vocabulary in four places. This plan closes
them.

## Deliverables

Five deliverables, inside the 12-deliverable bundling authorization of 2026-10-08; no split is needed.
Every deliverable that fixes a defect carries a test that is red against the unmodified source and green
after the change.

1. **Only a pointer line opens its own origin; every other quoted line continues the entry (PLAN-LB-188
   landing, L3-1).** The quote branch of the entry parser runs before the continuation check and resets the
   current entry for every column-0 `>` line, a bare `>` spacer included. A multi-line blockquote whose
   second line names a shipped plan id then reads `candidate`, and `entries_examined` grows by one per quote
   line. Make only a column-0 `>` POINTER line (`> ↪ Archived to history.md § "…"`) open an origin; any
   other `>` line, spacer included, continues the entry above it, which is how it read before PLAN-LB-188.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: a pointer line followed by a quoted line naming a shipped plan id reads as one entry, not two,
     and `entries_examined` counts one (fails at `3a78f5c21`); a bare `>` spacer inside a quote opens no
     entry (fails at `3a78f5c21`); a single-line pointer after a blank line still opens its own origin
     (holds at `3a78f5c21`).
2. **A pointer or a keep marker clears an entry whose plan id has no row (PLAN-LB-188 landing, L3-2 and
   L1-3).** `_unresolvable_id` runs before `_disposition`, so an entry that also names an id another
   repository owns reads `unclassified/no_row` however it is settled, and `cleanup.md` says to "leave it in
   place" with no marker. Run the disposition first: an entry a pointer relocates or a marker keeps reads
   `relocated` or `kept`; an entry neither settles and that names an id with no live or archived row reads
   `unclassified/no_row`. State the clearing path in `cleanup.md`.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: an entry naming a terminal plan id and a foreign plan id, carrying a keep marker, reads `kept`
     and does not raise `relocation_unclassified_count` (fails at `3a78f5c21`); the same entry carrying a
     reachable relocation pointer reads `relocated` (fails at `3a78f5c21`); the same entry carrying neither
     still reads `unclassified/no_row` (holds at `3a78f5c21`); an entry citing only terminal rows still reads
     `candidate` (holds at `3a78f5c21`).
3. **The remaining boundary and error-path minors in the detector (PLAN-LB-188 landing, L3-3 to L3-6 and
   L3-8).** A keep marker whose why holds `]`, carries trailing text after the `]`, sits in a nested bullet
   or is quoted reads as no marker, contradicting `cleanup.md`'s "the prose after the em dash is free text",
   and a pointer written as a list item is no longer checked by the reachability invariant, so a dangling
   one reports `ok`. One live plan that carries an entry beside a second live plan whose spec is unreadable
   or ambiguous returns `carried`, against `_carrier_verdict`'s own docstring. An item written with a tab
   after its marker merges into the entry above it, or is dropped after a blank line, with no row and no
   count. The `--restore` path where the row move conflicts and the spec rollback is refused without
   raising returns `[]` while the raising path keeps `moved`, so `files_moved` undercounts. The predicate
   `carried_only and reason == live_plan_not_carrying` is derived in `_disposition` and again in
   `_unclassified_reason`. Settle each hypothesis at outline and fix it or record the evidence.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: a marker whose why holds `]` is read as the marker (fails at `3a78f5c21`); a tab-led item
     opens an entry or is reported, never merged silently (fails at `3a78f5c21`); a read carrier beside an
     unreadable second spec reads `carrier_unreadable` and not `carried` (fails at `3a78f5c21`); the
     refused rollback reports the same moved set as the raising one (fails at `3a78f5c21`); one function
     derives the carried-only predicate (holds at `3a78f5c21` in behaviour, red only by a source pin).
4. **The tests can fail (PLAN-LB-188 landing, layer 2 and L3-7).** `TestUnclassifiableEntries` pins five of
   the seven reasons; the two `keep_marker_*` reasons sit in another class and the `len(carriers) > 1`
   branch has no test. `test_step_8_distinguishes_the_population_from_the_candidate_count` checks for
   strings the pre-landing document already carried, so it cannot be red. Two of the four mixed-entry tests
   duplicate each other and the check on the owed half reads only the 160-character first line. A multi-line
   quote has no test. The knob tests build the executor path through `_script_payload` with a relative
   `.plan/execute-script.py` and a fixture `cwd`, so their positive cases may pass for the wrong reason and
   their negative control for none. Fix each, and add the cases of deliverables 1 to 3.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester
   - Done-when: every reason of the seven and the multi-carrier branch has a test red against the unmodified
     source or a stated reason it cannot be (fails at `3a78f5c21`); the population-versus-count test is red
     against the pre-landing document (fails at `3a78f5c21`); the knob tests pass in a fixture checkout
     whose `marshal.json` carries no knob and fail when the knob is set wrongly (fails at `3a78f5c21`); the
     pre-existing passing tests keep their outcome (holds at `3a78f5c21`).
5. **The documents state each decision once (PLAN-LB-188 landing, L1-3 conformance).** The seven-token
   `unclassified_reason` vocabulary is restated in `cleanup.md`, its Output notes, `plan-orchestrator/SKILL.md`
   and `orchestration-model.md`; the closed-epic `epic_md_warn_bytes: unknown` sentence sits in
   `data-model.md`, `SKILL.md` and twice in `orchestrate.md`; and the torn-generation sentence in
   `orchestration-model.md` copies `condense.md`'s wording inverted ("nothing preceded by a cited line range
   is removed"). `cleanup.md` lists `carrier_ambiguous` without the two-carrier trigger the code carries and
   must now state the clearing path of deliverable 2. State each vocabulary and rule in one owner and
   cross-reference it from the rest.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
   - Done-when: the reason vocabulary is stated in one document and the three others link to it (fails at
     `3a78f5c21`); the closed-epic sentence is stated once and linked (fails at `3a78f5c21`); the
     torn-generation sentence matches `condense.md` (fails at `3a78f5c21`); the existing doc-sync test
     derived from the module constants still passes (holds at `3a78f5c21`).

## Standing Constraints

- **Not in scope: marking this epic's entries.** The Sonar entry's keep marker is the orchestrator's act
  after this plan lands; this plan writes nothing under `.plan/orchestrator/` and changes no default.
- **The detector is advisory and writes nothing to `epic.md`.** No deliverable changes that.
- Not in scope, so that a reader does not re-derive it: the PLAN-LB-184 minors on other files
  (`ci_complete_precondition.py`, `ci_verify.py`, `runbook_lane.py`, `build_server.py`) and the build-verdict
  tie (PLAN-LB-189).
- Companion minors ride only in files a deliverable already edits (operator ruling 2026-11-12).
- Every fix is test-first: the new test is shown red against the unmodified source before the change.
- An entry the detector cannot read is reported, never counted clean (ADR-019); no deliverable may turn an
  `unclassified` row into a silent one.
- Documentation follows the repository standards: AsciiDoc where the file is AsciiDoc, no version history,
  no timestamps, cross-references over duplication.
- Review-bot handling follows the standing runbook-lane rules: CodeRabbit is the required reviewer and is
  never moved to optional to clear the gate.

## Claim Labels

- OBSERVED: the quote branch resets the current entry for every column-0 `>` line before the continuation
  check — re-read 2026-12-02 at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py:8447-8456`.
- OBSERVED: `_unresolvable_id` runs before `_disposition`, so no pointer or marker clears `no_row` — re-read
  2026-12-02 at `orchestrator.py:8705-8708`, `:8611-8618`, and `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md:206`.
- OBSERVED: the keep-marker pattern is anchored to a line of its own and the entry pattern needs a space
  after the marker — re-read 2026-12-02 at `orchestrator.py:8351`, `:8365`.
- OBSERVED: more than one carrier reads `ambiguous`, one read carrier beside an unread second spec reads
  `carried` — re-read 2026-12-02 at `orchestrator.py:8578-8586`.
- OBSERVED: the refused rollback returns `[]` while the raising path keeps `moved` — re-read 2026-12-02 at
  `orchestrator.py:3201`, `:3209`.
- HYPOTHESIS: `_move_ledger_file` can refuse without raising, so the `[]` return is reachable — confirm/refute
  at `orchestrator.py` § `_move_ledger_file` (verify-at-outline; not re-read).
  - verdict: corroborated | checked_at: 52c4dfb8ea726e7a06d0bf996b9b4dd8751bf67e | by: live-blockers/analyze | rescoped: n/a | evidence: _move_ledger_file returns archive_conflict without raising when the destination exists, so the refused-rollback [] return was reachable; the merge returns the completed move (orchestrator.py:3235)
- HYPOTHESIS: a list-item pointer is not matched by the reachability check — confirm/refute at
  `orchestrator.py:1060` § the pointer reader of `relocated_pointer_reachable` (verify-at-outline; not re-read).
  - verdict: corroborated | checked_at: 52c4dfb8ea726e7a06d0bf996b9b4dd8751bf67e | by: live-blockers/analyze | rescoped: n/a | evidence: At base the pointer regex carried no list marker, so a list-item pointer was not matched by the reachability check; the merge adds the shared _LIST_MARKER grammar (orchestrator.py:1074)
- HYPOTHESIS: the knob tests' positive cases pass in a fixture `cwd` through a relative executor path —
  confirm/refute at `orchestrator.py:5325` § `_script_payload` and
  `test/plan-marshall/plan-orchestrator/test_orchestrator_epic_md_size_flag.py` (verify-at-outline; the leaf's
  reading).
  - verdict: corroborated | checked_at: 52c4dfb8ea726e7a06d0bf996b9b4dd8751bf67e | by: live-blockers/analyze | rescoped: n/a | evidence: At base _script_payload passed a relative .plan/execute-script.py with the fixture as cwd, so the knob tests' fallback resolved inside the fixture; the merge anchors it at cwd_checkout_root() (orchestrator.py:5410)
- HYPOTHESIS: the live `epic.md` and `settled.md` carry no list-item pointers or multi-line quotes, so no
  entry changes disposition on the epic when the parser changes — confirm/refute with `compact --slug
  live-blockers` before and after the change (verify-at-outline).
- HYPOTHESIS: `condense.md:124` states the torn-generation exception in the wording `orchestration-model.md:156`
  inverts — confirm/refute at those two lines (verify-at-outline; the leaf's cite).
  - verdict: corroborated | checked_at: 52c4dfb8ea726e7a06d0bf996b9b4dd8751bf67e | by: live-blockers/analyze | rescoped: n/a | evidence: orchestration-model.md carried condense.md's torn-generation clause with an added 'ever'; the merge removes exactly that word (orchestration-model.md:159), pinned by TestTornGenerationWording
- Verify-first clause: the HYPOTHESIS claims are settled by the outline against the implementing source before
  it scopes; a refuted claim re-scopes the deliverable it governs, and the rollback and reachability claims
  may end as no change with the evidence recorded.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`:8447 — the entry parser, the disposition, the carrier verdict, the restore rollback
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md`:206 — the reason vocabulary and the clearing path
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md` — the closed-epic sentence
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md` — the vocabulary and the closed-epic sentence
- OBSERVED: `marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md`:156 — the vocabulary and the torn-generation sentence
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-config/standards/data-model.md` — the closed-epic sentence
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_relocation_detector.py` — the detector tests
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_mixed_entry_split.py` — the mixed-entry tests
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_epic_md_size_flag.py` — the knob tests
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_cleanup_relocation_report.py` — the report-document tests
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_archive_plan.py` — the restore-rollback tests

## Dependencies and Sequencing

- Depends on: PLAN-LB-188 landed (#2087) — met.
- Overlaps with: the staged, not running specs `PLAN-LR-08` and `PLAN-LR-09` of the `lessons-routing`
  epic share paths with this one (`orchestrator.py`, `analyze.md` and tests); `corpus cross-check` reports
  them as overlap candidates and as not in flight. Emit this plan only while neither is running, and
  sequence them after it when they are launched. PLAN-LB-189 edits `manage-status`, `phase-6-finalize` and
  `test/plan-marshall/manage-status/`; no path is shared, so the two run together.
- Adjacent to: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/condense.md` (the
  torn-generation wording, read and cross-referenced, not edited).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-190-relocation-detector-quotes-and-foreign-ids.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
