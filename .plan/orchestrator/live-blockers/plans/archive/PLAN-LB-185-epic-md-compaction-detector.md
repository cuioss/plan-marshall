# PLAN-LB-185: Detect and trigger the epic.md settled-narrative relocation

epic: live-blockers
workstream: WS-03

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-185-epic-md-compaction-detector.md` and is queued as one row file,
> `queue/PLAN-LB-185.json`, in the epic ledger (`lane=runbook`).
> The orchestrator EMITS the command below; it never launches the plan inline.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no
> brief, so every per-plan carry is authored here and nowhere else.
> See `persona-plan-orchestrator/standards/orchestration-model.md` for the tier and
> hand-off contract.

## Objective

`cleanup` Phase B relocates every `epic.md` section whose subject is closed to the end of
`history.md`, but nothing measures whether a pass delivered it, and nothing prompts the next pass.
A report from the compaction of another epic (`pm-mcp-core-m2-m4-v2`, 2026-11-30) found that one
`cleanup` run relocated 13 entries while 36 more landing records of shipped, archived plans stayed in
`epic.md` until the operator asked why (108,721 to 69,499 bytes after a hand move; of 43 qualifying
entries 36 moved, 7 stayed because each carries an owed-outside fact that appears nowhere else). This
plan adds the read-only detector, the report fields that make an under-delivering pass visible, the
triggers that prompt a pass, and the rule for an entry that mixes settled narrative with an
owed-outside fact. It changes neither the "closed subject, never merely old" rule nor the append-only
property of `history.md`.

## Deliverables

Four deliverables. The report this plan answers listed four gaps and its text carried three (the
third truncated); the fourth is not in the spec, see the first Standing Constraint.

1. **Relocation-candidate detector (report gap 1, script half).** Add read-only output to the
   `compact` stage reporting `epic_md_bytes` and `relocation_candidates[]`: the entries of
   `## Watches` and `## Open Defects` whose referenced plan ids are all terminal, or whose live
   plans' specs already name the entry's plan id. Each candidate carries a disposition: `relocated`
   (it carries a relocation pointer), `kept` with a reason from a closed vocabulary (`open_item`,
   `owed_outside`, `live_plan_not_carrying`), or `candidate` (neither: the under-delivery signal).
   The reference check used by the reporter: take the entry's first PLAN id, look up each live plan
   id in the entry, and test whether that plan's spec text contains the first id. The output carries
   the population it was computed over (entries examined, per section) so a zero states which zero
   it is. The `kept` marker is something the orchestrator writes at the entry; how it is encoded is
   decided at outline, under the rule that no disposition is inferred from silence.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: on a ledger holding one settled landing record the detector lists it as `candidate`;
     after the record is relocated with its pointer it reports it `relocated` and `compact` stays
     green; an entry carrying a keep marker reports `kept` with its reason; each is red against the
     unmodified source and green after.
2. **`cleanup` report names every kept and every unrelocated candidate (report gap 1, report half).**
   `cleanup` Phase B carries the detector's output into its report the way it already names
   `archive_drain: refused` with its reason: `epic_md_bytes`, the entries examined, every `kept`
   candidate with its reason and every `candidate` still unrelocated. A pass that relocates nothing
   and finds no candidates must read differently from a pass that did not look: the report states
   `examined` with its population, or `not_examined` with the reason.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: the `cleanup` Output block and Step 8 name the new fields; a test pins that a run
     with zero relocated and zero candidates reports `examined` with a non-zero population, and that
     a run that could not read `epic.md` reports `not_examined`.
3. **Triggers that prompt a pass (report gap 2).** Decided here: `status`, `next` and `resume-summary`
   flag `epic.md` above a configurable size and name `cleanup` as the remedy, and `analyze` runs the
   deliverable 1 read at the end of its Step 4 and reports the candidate count, naming `cleanup`.
   `analyze` relocates nothing: relocation stays `cleanup`'s act. The size is a knob with a default
   chosen at outline from the epic sizes `corpus epics` enumerates in this repository, so that an
   uncompacted epic trips it and a freshly compacted one does not. The flag is advisory and never
   blocks a verb.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: with `epic.md` above the knob, `status`, `next` and `resume-summary` each report the
     flag and name `cleanup`; below it they report none; `analyze.md` Step 4 names the read; the
     knob is documented where the other `orchestrator` knobs are; each is red against the unmodified
     source and green after.
4. **Entries that mix settled narrative with an owed-outside fact (report gap 3).** Add the rule to
   the standard's Ledger-Compaction Stage and to `cleanup.md` Step 8: such an entry is split. The
   settled narrative relocates verbatim to the end of `history.md`, the owed-outside fact becomes one
   row in a register, and a pointer stays at the origin; no text is lost. The register's home is
   decided at outline: the report named an `owner-register.md`, which no skill document mentions, so
   the outline either reuses an artifact the epic tree already has or names the new one, and
   registers it in the layout section of the standard.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: a fixture entry holding both a settled landing narrative and an owed-outside fact
     ends as one register row plus a pointer with the full original text present in `history.md` and
     the register; the detector reports it `relocated`; `compact` stays green.

## Standing Constraints

- **The source report is incomplete, and the plan says so.** It announces four gaps and carries three
  (the third is cut off mid-sentence: "owner-register.md is relocation candidates once their plan is
  archived"). The fourth is unknown. The plan does not guess it. The operator is asked to resend the
  missing text; if it arrives before this plan is emitted it is added to this spec, otherwise it
  becomes a follow-up. The byte figures in the Objective are the reporter's, measured on another
  epic, and are not re-measured here.
- No change to the rule that a section is relocated only when its subject is closed, never merely
  because it is old, and none to the append-only property of `history.md`: a cited
  `history.md:START-END` range stays valid.
- `compact` keeps writing nothing to `epic.md`. The detector is read-only; the relocation, the split
  of a mixed entry and the keep marker are the orchestrator's inline acts under the direct-file-write
  carve-out.
- No disposition is inferred from silence (ADR-019): an entry the detector could not classify is
  reported as unclassified, never as relocated or kept.
- Every fix is test-first: the new test is shown red against the unmodified source before the change.
- Documentation follows the repository standards: no version history, no timestamps, cross-references
  over duplication.

## Claim Labels

- OBSERVED: `compact` verifies that each relocation pointer resolves and writes nothing to `epic.md`;
  it reports no candidate, no keep reason and no size — read in this staging run at
  `plan-orchestrator/SKILL.md` § Canonical invocations → `compact` and
  `persona-plan-orchestrator/standards/orchestration-model.md` § Ledger-Compaction Stage, in the
  installed plugin cache (re-verify against `marketplace/bundles/` at outline).
- OBSERVED: the `cleanup` report carries `ledger_compaction`, `compaction_view_written`,
  `compaction_invariants[]` and `compaction_abstained[]` and no relocation-candidate or size field —
  read in this staging run at `plan-orchestrator/workflow/cleanup.md` § Output (installed cache).
- OBSERVED: the relocation rule is stated, and no confirmation gate applies — read in this staging run
  at `orchestration-model.md` § Ledger-Compaction Stage, bullet "`cleanup` relocates on EVERY run".
- OBSERVED: `analyze` Step 4 item 4 says to move resolved Open Defects out and retire satisfied
  Watches and names no relocation trigger or detector — read in this staging run at
  `plan-orchestrator/workflow/analyze.md` item 4 of Step 4 (installed cache).
- OBSERVED: `restart-check` scores six signals (phase, running plans, corpus reconciliation, inbox,
  worktree, registry parity) and none concerns `epic.md` — read in this staging run at
  `plan-orchestrator/SKILL.md` § `cleanup restart-check`.
- OBSERVED: no installed skill document mentions `owner-register.md` — a search of the installed skills
  directory returned nothing in this staging run.
- HYPOTHESIS: the one-pass figures of the report (13 relocated, 36 left, 7 kept for an owed-outside fact)
  describe a real under-delivery of `cleanup` Step 8 on the other epic — confirm/refute by running the
  detector of deliverable 1 on a ledger with settled landing records (verify-at-outline; those ledgers
  are not readable here).
- HYPOTHESIS: the entry shape the detector must parse (an entry begins with a bold lead, names plan ids
  and carries optional pointer lines) is uniform enough across `## Watches` and `## Open Defects` to
  parse by script — confirm/refute at the `## Open Defects` and `## Watches` sections of this epic's
  `epic.md` and of one other epic returned by `orchestrator corpus epics` (verify-at-outline).
- HYPOTHESIS: the `orchestrator` configuration block is the right home for the size knob — confirm/refute
  at `marketplace/bundles/plan-marshall/skills/manage-config/scripts/_config_defaults.py` and the
  `manage-config orchestrator` verbs (verify-at-outline).
- Verify-first clause: the HYPOTHESIS claims are settled by the outline against the implementing source
  before it scopes; a refuted claim re-scopes the deliverable it governs.

## Expected Surface

- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py` — `compact` (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md` — `compact` and `resume-summary` documentation (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md` — Step 8 and Output (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md` — Step 4 (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md` — status and next report (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md` — Ledger-Compaction Stage and layout (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-config/scripts/_config_defaults.py` — size knob default (verify-at-outline)
- HYPOTHESIS: `test/plan-marshall/plan-orchestrator/` — detector, report and trigger tests (verify-at-outline)

## Dependencies and Sequencing

- Depends on: PLAN-LB-184 landed. It edits `orchestrator.py`, the plan-orchestrator skill document,
  `orchestration-model.md` and `_config_defaults.py`, which this plan also edits; more than one shared
  file, so the two do not run at the same time.
- Overlaps with: PLAN-LB-184 (the files above).
- Adjacent to: `condense.md` and `archive-plan` (PLAN-LB-184 deliverables 4 and 5): `condense` moves a
  whole narrative and `archive-plan` moves a terminal row; this plan only detects and prompts, and
  neither verb's behaviour changes.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-185-epic-md-compaction-detector.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
