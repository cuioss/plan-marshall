# PLAN-LB-188: Make the relocation detector report what it cannot classify, and correct its documents and tests

epic: live-blockers
workstream: WS-03

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-188-relocation-detector-silent-drop.md` and is queued as one row file,
> `queue/PLAN-LB-188.json`, in the epic ledger (`lane=runbook`).
> The orchestrator EMITS the command below; it never launches the plan inline.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no
> brief, so every per-plan carry is authored here and nowhere else.
> See `persona-plan-orchestrator/standards/orchestration-model.md` for the tier and
> hand-off contract.

## Objective

PLAN-LB-185 (#2081) added the settled-narrative relocation detector to `compact`. The read of its merged
code (`landings/PLAN-LB-185.md`) found one layer-3 major: an entry whose plan id has no row, or whose
carrier spec cannot be read, is dropped without being reported `unclassified`, against the spec's own
rule (ADR-019: an entry the detector could not classify is reported, never silently out). It also found
parser boundary minors, an error message that names the wrong cause, tests that cannot fail, and
documents that omit or misstate what shipped. This plan closes them, and uses the detector's first
cleanup pass over this epic (2026-12-01), which hit two of the boundaries on live text, as its evidence.

## Deliverables

Five deliverables, inside the 12-deliverable bundling authorization of 2026-10-08; no split is needed.
Each deliverable that fixes a defect carries a test that is red against the unmodified source and green
after the change.

1. **An entry the detector cannot classify is reported `unclassified` (PLAN-LB-185 landing, L3-1 and
   L3-2).** `_relocation_candidates` skips an entry whose plan ids are neither all terminal nor carried by
   a live plan, so an id with no live or archived row, a row in neither status set, or an ambiguous or
   unreadable carrier spec leaves the entry counted as examined and never reported. Report each of those
   as `unclassified` with the reason (`no_row`, `status_unknown`, `carrier_ambiguous`,
   `carrier_unreadable`) in a field of the row, and count it in `relocation_unclassified_count`. Companion
   minor on the same function: `keep_reason` is empty unless the disposition is `kept`, as
   `cleanup.md` states; today an entry carrying both a pointer and a marker, or a carried-only entry marked
   `live_plan_not_carrying`, reports it on a `relocated` or `unclassified` row.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: an entry naming a plan id that has neither a live nor an archived row reads `unclassified`
     and raises `relocation_unclassified_count` (fails at `77b2b6d25`); the same for an ambiguous and for an
     unreadable carrier spec (fails at `77b2b6d25`); an entry citing only terminal rows still reads
     `candidate` and a marked one still reads `kept` (holds at `77b2b6d25`); no `relocated` or
     `unclassified` row carries a `keep_reason` (fails at `77b2b6d25`).
2. **The entry boundaries and the two quoted forms are read as written (PLAN-LB-185 landing, L3-3 to
   L3-5).** A keep marker at column 0 after a blank line under its bullet is dropped; `*`, `+` and
   ordered-list items open no entry, so a section written with them reports zero entries examined; a
   pointer or a marker quoted inside prose reads as the real one; and a pointer line placed directly after
   a bullet is absorbed into that bullet, so the open entry before it reads `relocated`. The last was
   observed on this epic at the first cleanup pass: two open entries read `relocated` until a blank line
   was put between them and the pointer. Make a column-0 `>` pointer line open its own origin, anchor the
   pointer and the marker to a line of their own, read the three bullet markers and ordered items as
   entries, and read a marker after a blank line when it is indented under its bullet.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: a section written with `*`, `+` or `1.` items reports each as an entry (fails at
     `77b2b6d25`); a bullet followed directly by a pointer line is read as it is read without that
     line, and the pointer opens its own origin (fails at `77b2b6d25`); a pointer or a marker quoted inside prose does not change the disposition of
     the entry (fails at `77b2b6d25`); an indented marker after a blank line is read (fails at
     `77b2b6d25`); the `-` bullet and the own-line marker readings are unchanged (holds at `77b2b6d25`).
3. **Error paths and the read verb's cost (PLAN-LB-185 landing, L3-6 to L3-8).** An `OSError` on reading
   `epic.md` is reported as "could not be read as UTF-8", which mislabels a permission or I/O failure:
   report the error class and keep the UTF-8 message for a decode failure. `resume-summary` reads the
   size-knob configuration through a subprocess before the phase check, so a closed epic pays for it and a
   hung executor can stall a read verb: read it only for a live epic, and settle at outline whether the
   subprocess carries the timeout the leaf reported (`:5318-5320`). The detector treats mentioning a plan id
   as carrying it; decide at outline whether that is fixed or recorded in `cleanup.md` as the rule, and say
   which. Companion minor on a function this deliverable's file already holds: the restore-side conflict
   rollback of `archive-plan` that the PLAN-LB-184 landing found outside any `try`.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: an `OSError` while reading `epic.md` is reported with its class and no UTF-8 wording
     (fails at `77b2b6d25`); a decode failure still reports the UTF-8 wording (holds at `77b2b6d25`);
     `resume-summary` of a `phase: closed` epic runs no configuration subprocess (fails at `77b2b6d25`).
4. **The tests can fail (PLAN-LB-185 landing, layer 2).** Three of the four D4 tests in
   `test_orchestrator_mixed_entry_split.py` assert on files their own `_split_entry` helper wrote, so no
   production code runs and none can fail against the source: keep the two that run the detector, replace
   the three with assertions that read the result through `compact`, or drop them with a stated reason.
   The knob smoke test reads this checkout's `marshal.json` through the real executor, which `CLAUDE.md`
   forbids a test to do: give it a fixture configuration. The test named "a marker wins over a pointer"
   asserts that the pointer wins: rename it to what it pins.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester
   - Done-when: every test in the mixed-entry module is red when `_disposition` is changed to read every
     entry as `relocated`, checked once by hand and named in the plan's report (fails at `77b2b6d25` for
     the three helper-only tests); the knob smoke test passes in a checkout whose `marshal.json` carries
     no knob (fails at `77b2b6d25`); the renamed test's name states the order it pins (holds at `77b2b6d25`).
5. **The documents state what shipped (PLAN-LB-185 landing, L2-3 to L2-5 and conformance).** The knob
   `orchestrator.epic_md_warn_bytes` is missing from the Orchestrator paths table of
   `extension-api/standards/marshal-json-reference.md` and from the settings table of
   `doc/user/configuration.adoc`. `analyze.md`'s Output omits `relocation_archive_state` and
   `relocation_archive_unreadable_count`, so a zero over an unlistable archive reads clean there while
   `cleanup.md` qualifies it. `cleanup.md` records history ("the report that motivated this stage") against
   the documentation standard, and the size-flag code comment narrates the same. The population rows count
   every qualifying entry under `candidates` while `relocation_candidate_count` counts the `candidate`
   disposition only: name the difference where both are defined. Companion minor on `orchestration-model.md`,
   which a deliverable already edits: the two statements the PLAN-LB-184 landing found contradicting each
   other about whether a relocation needs operator confirmation, and the append-only statement without the
   torn-generation exception `condense.md` carries.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
   - Done-when: both tables carry the knob row (fails at `77b2b6d25`); `analyze.md`'s Output fence names
     both archive fields and an extension of `test_cleanup_relocation_report.py` pins it (fails at
     `77b2b6d25`); no changed document records history (holds at `77b2b6d25` for the untouched ones).

## Standing Constraints

- **Not in scope: the 78 relocation candidates of this epic.** The first cleanup pass marked them
  (`kept`, with the keep reasons `open_item` and `owed_outside`); marking is the orchestrator's act, never
  this plan's, and this plan writes nothing under `.plan/orchestrator/`.
- **Not in scope: the epic size.** `epic.md` stays above the `orchestrator.epic_md_warn_bytes` default
  because the entries are open, not because the detector is wrong; the plan changes no default.
- Not in scope, so that a reader does not re-derive it: the PLAN-LB-184 minors on other files
  (`ci_complete_precondition.py`, `ci_verify.py`, `runbook_lane.py`, `build_server.py`) and the build-verdict
  tie (PLAN-LB-187).
- Companion minors ride only in files a deliverable already edits (operator ruling 2026-11-12).
- Every fix is test-first: the new test is shown red against the unmodified source before the change.
- The detector is advisory and writes nothing to `epic.md`; no deliverable changes that.
- Documentation follows the repository standards: AsciiDoc where the file is AsciiDoc, no version history,
  no timestamps, cross-references over duplication.
- Review-bot handling follows the standing runbook-lane rules: CodeRabbit is the required reviewer and is
  never moved to optional to clear the gate.

## Claim Labels

- OBSERVED: an entry whose plan ids are neither all terminal nor carried is skipped without a report —
  re-read 2026-12-01 at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py:8455-8461`, `:8496-8501`.
- OBSERVED: `keep_reason` is set on a `relocated` or `unclassified` row where `cleanup.md` says it is
  empty unless `kept` — re-read 2026-12-01 at `orchestrator.py:8510` and `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md:329`.
- OBSERVED: a keep marker at column 0 after a blank line is dropped (`orchestrator.py:8365-8375`), `*`, `+` and ordered
  items open no entry (`:8286`), and the pointer and marker patterns match anywhere in an entry's text
  (`:8425`, `:8274`) — re-read 2026-12-01.
- OBSERVED: a `> ↪` pointer line directly after a bullet was read as part of that bullet, so the open
  entry before it reported `relocated` with the pointer's plan ids merged into its own — observed
  2026-12-01 on `compact --slug live-blockers`, and fixed on the epic by a blank line, not in the code.
- OBSERVED: an `OSError` is reported as "could not be read as UTF-8" — re-read 2026-12-01 at `orchestrator.py:8612-8615`.
- OBSERVED: `resume-summary` reads the knob configuration before its phase check — re-read 2026-12-01 at `orchestrator.py:2444-2448`.
- OBSERVED: three of the four D4 tests assert on files their own helper wrote — re-read 2026-12-01 at
  `test/plan-marshall/plan-orchestrator/test_orchestrator_mixed_entry_split.py:153-166`, `:202-234`; the knob smoke test reads the checkout's configuration at
  `test/plan-marshall/plan-orchestrator/test_orchestrator_epic_md_size_flag.py:195-205`.
- OBSERVED: the knob is absent from the two tables — re-read 2026-12-01 at
  `marketplace/bundles/plan-marshall/skills/extension-api/standards/marshal-json-reference.md:155-162` and `doc/user/configuration.adoc:71-79`; `analyze.md`'s Output
  omits the two archive fields — re-read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md:376-383`.
- HYPOTHESIS: the subprocess `resume-summary` starts carries `timeout=120` (`orchestrator.py:5318-5320`) —
  confirm/refute at that range (verify-at-outline; the leaf's reading, not re-read).
- HYPOTHESIS: the test named "a marker wins over a pointer" asserts that the pointer wins — confirm/refute at
  `test/plan-marshall/plan-orchestrator/test_orchestrator_relocation_detector.py` § the test of that name, against `orchestrator.py:8425-8432` (verify-at-outline; the leaf's cite `:342`).
- HYPOTHESIS: the restore-side conflict rollback of `archive-plan` is outside any `try` — confirm/refute at
  `orchestrator.py` § the `--restore` branch of `archive-plan` (verify-at-outline; the PLAN-LB-184 landing cited `:3082`, which no longer points there).
- HYPOTHESIS: `orchestration-model.md` still states both that a relocation needs operator confirmation and
  that it needs none, and states append-only without the torn-generation exception — confirm/refute at
  `marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md` § Ledger-Compaction Stage and § the append-only bullet (verify-at-outline; the PLAN-LB-184 landing cited `:565` and `:154-155`, which no longer point there).
- Verify-first clause: the HYPOTHESIS claims are settled by the outline against the implementing source
  before it scopes; a refuted claim re-scopes the deliverable it governs, and the restore-rollback and
  `orchestration-model.md` claims may end as no change with the evidence recorded.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`:8455 — the detector, its parser, the read verbs
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md`:187 — history sentence, keep-reason field
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md`:376 — Output block
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md` — compaction stage and append-only statements (verify-at-outline)
- OBSERVED: `marketplace/bundles/plan-marshall/skills/extension-api/standards/marshal-json-reference.md`:155 — Orchestrator paths table
- OBSERVED: `doc/user/configuration.adoc`:71 — settings table
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_relocation_detector.py` — the detector tests
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_mixed_entry_split.py` — the D4 tests
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_epic_md_size_flag.py` — the knob tests
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_cleanup_relocation_report.py` — the report-document tests

## Dependencies and Sequencing

- Depends on: PLAN-LB-185 landed (#2081) — met.
- Overlaps with: the staged, not running specs `PLAN-LR-08` and `PLAN-LR-09` of the `lessons-routing`
  epic share six paths with this one (`orchestrator.py`, `analyze.md` and four tests); `corpus cross-check`
  reports them as overlap candidates and as not in flight. Emit this plan only while neither is running,
  and sequence them after it when they are launched. PLAN-LB-187 edits `manage-status`, `phase-6-finalize` and
  `test/plan-marshall/manage-status/`; no path is shared, so the two run together.
- Adjacent to: `marketplace/bundles/plan-marshall/skills/manage-config/` (the knob's scalar seam, read and
  not edited) and `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/condense.md` (the
  torn-generation exception, read and cross-referenced, not edited).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-188-relocation-detector-silent-drop.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
