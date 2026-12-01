# Landing Analysis: PLAN-LB-185 — Detect and trigger the epic.md settled-narrative relocation

epic: live-blockers
workstream: WS-03
pr: #2081 (https://github.com/cuioss/plan-marshall/pull/2081), merge commit `04d820afb`

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-185.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact. See
> `persona-plan-orchestrator/standards/orchestration-model.md` for the analysis and
> reconciliation contract.

## Deliverable Fidelity vs Spec

Source: inbox message `rb-lb-185-epic-md-compaction-detector-001.md` (runbook lane, OpenCode,
`deepseek-v4.1-flash/high`), corroborated against the merged PR, the merge commit's diff, the lane's own
progress file (`.plan/temp/rb-lb-185-epic-md-compaction-detector/progress.md`) and the code at `04d820afb`.
`landing-check` reports `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23
item 4). The merge is one squash commit on `fbc511d13`; the diff is 21 files, +2162/-37.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 relocation-candidate detector in `compact` | shipped-as-specified | `orchestrator.py` `_narrative_entries` (8304), `_relocation_candidates` (8466), `_disposition` (8425); `test_orchestrator_relocation_detector.py`. The keep marker is `[keep: {reason} — {why}]` (8274), the outline's decision. Run on this ledger: `epic_md_bytes` 87,390, population Open Defects 56 / Watches 42, 78 candidates, 0 unclassified, no keep marker written yet. |
| D2 `cleanup` report names every kept and unrelocated candidate | shipped-as-specified | `cleanup.md` Step 8 and Output (`:326-330`), fields `compaction_*`, `relocation_scan` / `relocation_scan_reason`; `test_cleanup_relocation_report.py`. |
| D3 triggers (`status`, `next`, `resume-summary`, `analyze`) | shipped-modified | The knob `orchestrator.epic_md_warn_bytes` defaults to 80000, not a figure from `corpus epics` (that verb emits no sizes: the spec premise is refuted by the lane, and the default is pinned as a lower-half property over the report's two published measurements). `resume-summary` is code (`orchestrator.py:2444-2448`); `status` and `next` carry the flag through document structure only. |
| D4 mixed entries are split | shipped-as-specified, with a test-strength gap | The rule is in `cleanup.md` Step 8 (`:187`) and `orchestration-model.md`; `owner-register.md` is registered in the standard's Directory Layout. The split is the orchestrator's inline act (no code), so the tests can pin only the detector's reading of the result. See L2-1. |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, resolved through
`orchestrator.analyze`), and the orchestrator re-read the points recorded as `checked` below before writing
them here. The reading is by reading: no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: the landing is a 2,162-line change to a parser and its
  documents, which is the depth the dispatch rule exists for, and no other landing was in the drain.
- **Verdict:** layer 1 findings (1 minor, 2 not shown by reading); layer 2 findings (1 major test-strength, 3 minor, 2 info); layer 3 findings (1 major, 6 minor, 1 info).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | D3's Done-when asks `status` and `next` to report the flag "each red then green", but both are workflow verbs that forward `resume-summary` fields; only document-presence tests can pin them. The lane says so in its landing. | checked | refutes (the Done-when is not testable as written) | `workflow/orchestrate.md:173`; `test_orchestrator_epic_md_size_flag.py:247-261` (leaf; not re-read) |
| L1-2 | The knob default was to come from the epic sizes `corpus epics` enumerates; the lane found it enumerates none and used the report's two measurements. | not_shown_by_reading | none | `_config_defaults.py:298-313` (the stated basis is two measurements of one epic; whether a corpus-wide figure informed it cannot be shown by reading) |
| L1-3 | "Each red against the unmodified source, green after" (D1 to D4) needs a run. | not_shown_by_reading | none | the lane's `d1..d4-red.txt` are in the lane's `.plan/temp/` and were not read |

**Layer 1 verdict:** findings — 1 minor (L1-1), 2 not shown by reading

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `orchestrator.py:8304-8523` | `test_orchestrator_relocation_detector.py` (carrier negative and prefix controls at `:466-496`, leaf; not re-read) | none | checked |
| D2 | `cleanup.md:326-330` | `test_cleanup_relocation_report.py` | none | checked |
| D3 | `orchestrator.py:2444-2448`, `_config_defaults.py:313`, `_cmd_orchestrator.py` | `test_orchestrator_epic_md_size_flag.py` | the knob is missing from two tables (L2-3) | checked |
| D4 | rule in `cleanup.md:187`; no code | `test_orchestrator_mixed_entry_split.py:236` (real); `:202-234` (see L2-1) | none | checked |

- **L2-1 (major, test strength).** `test_each_half_lands_in_exactly_one_destination`, `test_the_owed_fact_is_exactly_one_register_row` and `test_the_origin_keeps_a_pointer_and_none_of_the_original_text` assert on files the test's own `_split_entry` helper wrote (`test_orchestrator_mixed_entry_split.py:153-166`, `:202-234`); no production code runs, so none can fail against the source. Only `:236` and the negative control at `:250` exercise the detector. The split is an orchestrator act with no code behind it, so the honest pin is the document plus the detector's reading; the lane's statement that the four D4 assertions were red against the unmodified source is not borne out for these three (the red file was not read). Checked, re-read.
- **L2-2 (minor).** `TestKnob`'s smoke test runs the real executor against the checkout's own `.plan/marshal.json` (`test_orchestrator_epic_md_size_flag.py:195-205`), so its verdict depends on repository configuration and a resolvable executor; `CLAUDE.md` states that no test's verdict depends on this repository's own config (the reason a config-only change takes the footprint skip). Checked, re-read.
- **L2-3 (minor).** The knob is missing from the Orchestrator paths table of `extension-api/standards/marshal-json-reference.md` (rows `:155-162` list every other scalar) and from the settings table of `doc/user/configuration.adoc:71-79`. Checked, re-read both.
- **L2-4 (minor).** `analyze.md`'s Output block (`:376-383`) carries `relocation_scan`, `relocation_scan_reason`, the two counts and the population, but not `relocation_archive_state` or `relocation_archive_unreadable_count`, so a zero over an unlistable archive reads clean in `analyze` while `cleanup.md` qualifies it. Checked, re-read.
- **L2-5 (info).** In the population rows `candidates` counts every QUALIFYING entry (relocated, kept, candidate, unclassified, `orchestrator.py:8502`, `:8514-8522`) while `relocation_candidate_count` counts the `candidate` disposition only: one word, two numbers. Checked, re-read.
- **L2-6 (info).** A test named "a marker wins over a pointer" asserts that the pointer wins (`test_orchestrator_relocation_detector.py:342`). Lead, not re-read; the code order is re-read (`orchestrator.py:8425-8432`: the pointer is tested first).
- **Footprint.** The diff touched 21 paths against 8 declared. The additions (manage-config `SKILL.md`, `standards/api-reference.md`, `standards/data-model.md`, `scripts/_cmd_orchestrator.py`, `extension-api` `marshal-json-reference.md`, `plan-marshall` `effort-roles.md`, four manage-config test edits) all serve the D3 knob, and `orchestration-model.md` serves D1 and D4: no unexplained file. The lane recorded them as `skills added`. No collision with the running PLAN-LB-186 (disjoint paths), so no declared surface is corrected.
- **Lane claims borne out** (leaf; the first four re-read): the marker grammar, the default 80000, a terminator-guarded carrier (`orchestrator.py:8442`), a level-one heading ending the section (`:8350-8352`), `epic_unreadable` (`:8612-8615`), `relocation_unclassified_count`, and one `resume-summary` config read.

**Layer 2 verdict:** findings — 1 major (L2-1), 3 minor (L2-2, L2-3, L2-4), 2 info

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `orchestrator.py:8496-8501` | An entry naming a plan id that has no live or archived row (another epic's id, a typo), a row in neither status set, or a carrier spec that is ambiguous or unreadable (`:8455-8461`) | `all_terminal` and `carried_only` are both false, so the entry hits `continue`, counts only toward `entries_examined`, and is never reported `unclassified`. A settled entry that also cites a foreign id never shows as a candidate. This breaks the spec's own standing constraint (ADR-019: an entry the detector could not classify is reported unclassified, never silently out). The detector fails toward under-reporting, so it is advisory-safe, but its zero is not the zero it claims. | major |
| L3-2 | `orchestrator.py:8510` | An entry with both a pointer and a marker, or a carried-only entry marked `live_plan_not_carrying` | `keep_reason` is non-empty on a `relocated` or `unclassified` row, where `cleanup.md:329` says it is empty unless the disposition is `kept` | minor |
| L3-3 | `orchestrator.py:8365-8375` | A keep marker at column 0 after a blank line under its bullet (`cleanup.md:185` says only "on its own line inside the entry") | The line is neither a bullet nor a quote, so it is dropped and the entry reads as a candidate; the written marker is lost without an `unclassified` report. Fails safe. | minor |
| L3-4 | `orchestrator.py:8286` | A section written with `*` or `+` bullets or an ordered list | No item opens an entry, so `entries_examined` is 0 with `section_present` true, an undercount nothing flags | minor |
| L3-5 | `orchestrator.py:8425`, `:8274` | An entry whose prose quotes a pointer ("Relocated to history.md § ...") or a `[keep:...]` example | `_RELOCATION_POINTER_RE` (leaf, `:1058-1062`) and the marker regex match anywhere in the text, so the entry reads `relocated` or `kept` and hides a candidate | minor |
| L3-6 | `orchestrator.py:8612-8615` | An `OSError` on read or stat (permissions) | Refused as `epic_unreadable` with the message "could not be read as UTF-8", which mislabels a non-decoding failure | minor |
| L3-7 | `orchestrator.py:2444-2448` | Any `resume-summary` call (and `status` / `next` through it) | The config read is evaluated before the phase check, so a closed epic pays for it too; the leaf reports a subprocess with `timeout=120` at `:5318-5320`, so a hung executor can stall a read verb. The call site is re-read, the timeout is not (lead). The argv holds constants, so the slug cannot inject. | minor |
| L3-8 | `orchestrator.py:8445-8463` | The entry's first id is itself the live carrier, or a live plan another live spec merely cites | The first case misses a real carrier; the second qualifies an open entry as a candidate. Mentioning an id is treated as carrying it. Re-read. | info |

Re-read this run: `orchestrator.py:2436-2452`, `:8268-8379`, `:8425-8523`, `:8600-8624`; `test_orchestrator_mixed_entry_split.py:150-259`; `test_orchestrator_epic_md_size_flag.py:185-214`; `marshal-json-reference.md:148-165`; `configuration.adoc:66-79`; `cleanup.md:183-188`, `:326-330`; `analyze.md:376-383`.

**Layer 3 not shown by reading:** the leaf's other confirmations (`epic_spec_parser.py:116` whole-id matching; `_cmd_orchestrator.py:141-155` and `_config_defaults.py:1531-1534` coercion; `compact` writing nothing to `epic.md` and re-runs being idempotent beyond the `:8620-8624` read) were not re-read and stand as leaf readings; the `timeout=120` of L3-7 likewise. Whether a hand-relocated entry on a real epic reads `relocated` on every pointer shape the orchestrator writes needs a run.

**Layer 3 verdict:** findings — 1 major (L3-1), 6 minor, 1 info

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Documentation Standards | Current state only, no version history | deviates | `cleanup.md:187` ("The report that motivated this stage found seven entries left behind") records history; the size-flag comment "sat there until an operator asked why" likewise. Re-read `cleanup.md:187`. |
| CLAUDE.md § Documentation Standards | No timestamps or version numbers | conforms | none in the added documents (leaf) |
| CLAUDE.md § Documentation Standards | Cross-reference instead of duplicating | conforms | `api-reference.md` and `SKILL.md` point at `data-model.md` (leaf) |
| CLAUDE.md § Branch Naming (python-verify note) | No test's verdict depends on `.plan/marshal.json` | deviates | `test_orchestrator_epic_md_size_flag.py:195-205` (re-read) |
| `plugin-script-architecture` | Refusals returned, not raised | conforms | `orchestrator.py:8609-8615`, `:8573-8577` (leaf) |
| Spec standing constraint (ADR-019) | No disposition inferred from silence | deviates | `orchestrator.py:8496-8501` (re-read) |
| `pm-dev-python:python-core` | Precise error handling and messages | deviates | `orchestrator.py:8612-8615` (re-read) |
| `pm-dev-python:pytest-testing` | A test must be able to fail against production | deviates | `test_orchestrator_mixed_entry_split.py:202-234` (re-read) |
| `pm-dev-python:pytest-testing` | Matched negative controls | conforms | `test_orchestrator_relocation_detector.py:466-496`, `test_orchestrator_mixed_entry_split.py:250` (leaf; the second re-read) |

## Metrics and Anomalies

- Tokens: `unknown` (the harness measured none; no defect, ruling 2026-10-23 item 4).
- Duration: PR created about 10:35Z, landing filed 15:11Z. CI `verify / verify` took 1,214 s on the final head; the lane's whole-tree `module-tests` took 858 to 882 s three times.
- Anomalies: the routed `verify` exceeded the daemon's 1,260 s bound once and the lane continued with the split form; an earlier `verify` failed on the target-tree generation flake (`Errno 39`, `target/claude`), already a recorded Watch; CI failed once on a test the lane's local filter never matched (`test_step_8_carries_the_detector_output`), fixed at `4f3cb9421`; one guard R7 refusal on the lane's first edit, which targeted the main checkout instead of its worktree (the guard stopped it). The lane's own harness/model (`opencode`, `deepseek-v4.1-flash/high`) is as stated.

## Routing and Merge Behavior

- Review: CodeRabbit (required) left 10 actionable findings across three rounds, all fixed, every thread replied. The provider lists six `coderabbitai` review records (11:00:12Z to 14:18:41Z). Sourcery refused on diff size (optional, not gating). Read back at the merged PR, re-read at 2026-12-01 after the landing (15:11:10Z): `review-gate --pr-number 2081` gives `unresolved_review_threads: 0`, `review_body_findings_total: 0`, as the landing says; `review_body_findings_handled` is 0 of 0 and is not re-verified (the progress file's `finding:` lines list four inline findings, a different count). The comment listing's own `unresolved: 7` counter was not broken down record by record. The landing and its progress file disagree on whether CodeRabbit reviewed the last two heads (progress: NEUTRAL from `5bf7b85c0` on; landing: reviewed `4f3cb9421` and `851534511`); push times of those heads were not read, so that claim is not re-verified, and it does not bear on the merge (a qualifying review with every finding handled is on record).
- CI/merge: all nine checks green or skipping (`verify / verify`, `verify / conclusion`, `verify / gate`, `generate-check`, `dependency-review`; Sonar and Sourcery not relevant), merge-group run succeeded, squash merge `04d820afb` on `fbc511d13`. The lane merged `origin/main` once (base moved two commits) and re-ran the gate. No rebase conflict, and no collision with PLAN-LB-186.
- Sonar: `n/a` (Sonar is not enabled, 2026-10-28). The SonarCloud check shows pass on the head; nothing is collected.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-185 --status shipped`
- [x] row `pr` stamped — `--set-row PLAN-LB-185 --field pr --value 2081`
- [x] row `landing` stamped — `--value landings/PLAN-LB-185.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-185-epic-md-compaction-detector` (from the sender `rb-lb-185-epic-md-compaction-detector`)
- [x] epic.md narrative reconciled: the 185 annotation retired, the new Open Defect for the layer-3 and layer-2 findings opened, the Decisions entry added
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated and committed with the row change; the inbox message archived; `archive-plan --plan-id PLAN-LB-185` after a dry run

## Follow-Ups

- **L3-1 (major) and the minors on `orchestrator.py`** (L3-2 to L3-8): reported to the operator at once, NOT staged; a fix plan only on the operator's word. They share one file and one function family (`_narrative_entries`, `_relocation_candidates`, `_disposition`), so one plan covers them with the document and test minors (L2-1 to L2-5, plus the `cleanup.md:187` history sentence).
- **The 78 unmarked candidates on this ledger**: the detector's first live read of this epic (87,390 bytes, above the 80000 knob). No keep marker exists yet, so every qualifying entry reads `candidate`. A `cleanup` pass is the remedy and is the operator's call: most of the entries are BACKLOG items with open fixes, which would take `open_item` markers, not relocation.
- **The source report remains incomplete** (gap 3 cut off, gap 4 absent). A resend becomes a follow-up.
