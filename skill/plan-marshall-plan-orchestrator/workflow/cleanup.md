# Cleanup Verb Workflow

Workflow doc for the `cleanup` verb: review and reconcile the epic's **spec corpus**, then sequence the ledger-compaction stage, the archive step, and a restart-readiness verdict, emitting one report. The binding contract — the verb-name settlement, the subject boundary, the apply-policy per finding class, the phase-order invariant, the running-row exclusion, and the verdict-persistence rule — is owned by [`persona-plan-orchestrator/standards/orchestration-model.md` § Cleanup Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#cleanup-contract); this doc implements it and xrefs those statements rather than restating them. When this doc and the standard disagree, the standard wins.

**Phase order is an invariant, not a preference**: corpus → ledger → archive → restart-readiness. The rationale — compacting the ledger first relocates settled narrative the corpus pass is about to contradict — is stated once at [§ Cleanup Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#cleanup-contract) and is not repeated here.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Inputs

| Parameter | Required | Description |
|-----------|:--------:|-------------|
| `slug` | Yes | Epic slug of an existing epic. |

## Dispatch

Per the [Dispatch Decision Rule](../../persona-plan-orchestrator/standards/orchestration-model.md#dispatch-decision-rule), this verb names which sub-steps are dispatchable and which are not; it does not restate the three tests, the safety constraints, or the fall-back clause.

- **Dispatchable** — the **verdict half of A1 only**: corroborating each spec's verify-first clauses against the implementing source at HEAD. It reuses [`analyze.md` Step 2](analyze.md)'s corroboration dispatch verbatim — the same `execution-context-{level}` vehicle, the same `orchestrator.analyze` effort surface, and the same `corroborations[N]{claim,verdict,evidence}` return shape — so no second corroboration mechanism is introduced. The leaf returns verdicts and writes nothing, which is what lets it pass the write-freedom test.
- **Inline-only** — every apply (A2 through A5), every ledger write including each `corpus set-verdict` call, **A5 in full**, and Phases B, C and D.

## Workflow

### Step 1: Push the orchestrator terminal title

Per the [Terminal-Title Repaint Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#terminal-title-repaint-contract), push the `Orchestrator-{SlugName}` title through the platform-runtime seam before the verb's first read:

```bash
python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime session push-title-token \
  --store orchestrator --slug {slug}
```

**Resolve the epic tree.** Ask the store seam where this epic lives and which checkout holds the store, and keep `epic_dir` and `store_checkout` from the payload for every later step — every direct file-tool call on a ledger document addresses `{epic_dir}/…` and every ledger `git add` / `git commit` runs as `git -C {store_checkout}` (see the [direct-file-write carve-out](../../persona-plan-orchestrator/standards/orchestration-model.md#direct-file-write-carve-out)):

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator resolve-path \
  --slug {slug}
```

### Step 2: Enumerate the corpus (Phase A entry)

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator corpus enumerate \
  --slug {slug}
```

The returned payload is the population every later count in the report is computed over: `rows_total` / `specs_total` are the denominators, `rows_without_spec` and `specs_without_row` are the two reconciliation directions, and `unreadable` names every spec the pass could not read. A row carrying `excluded_reason: running` is enumerated and reported as excluded — never silently omitted, per the running-row exclusion in [§ Cleanup Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#cleanup-contract). A row file that could not be read is named in `unreadable_rows[]` — neither reconciled nor orphaned.

⛔ **A `legacy_layout` refusal stops the pass here — the pass's one disposition for a monolithic ledger.** It means the epic's ledger is still in the monolithic layout: its `status.json` still carries the queue or the anchor. No later step can read that ledger, Phase B included, so none of them runs. Run `orchestrator migrate-layout --slug {slug}` (see [`plan-orchestrator/SKILL.md`](../SKILL.md) § Canonical invocations → `migrate-layout`), which converts the ledger, writes a fresh `queue-view.md` and strips the generated blocks out of `epic.md`; commit the result as `git -C {store_checkout}` and re-run `cleanup`.

### Step 3 (A1): Re-ground each staged spec against HEAD

For every enumerated spec whose row is NOT `running`, corroborate its verify-first clauses against the implementing source at the current HEAD. The corroboration is [`analyze.md` Step 2](analyze.md)'s, reused verbatim: the same vehicle, the same effort surface, and the same `corroborations[N]{claim,verdict,evidence}` return with the closed `corroborated` / `contradicted` / `unverifiable` vocabulary. No second verdict vocabulary is introduced anywhere in this verb.

**Persist every returned verdict**, one `corpus set-verdict` call per claim, with the producer recorded as `{slug}/cleanup` — see [`plan-orchestrator/SKILL.md`](../SKILL.md) § Canonical invocations → `corpus set-verdict` for the argument surface.

**Zero-claim branch.** A claim section the parser cannot read yields no parsed claims, so a `corpus set-verdict --claim-index N` call above is refused with `error: claim_index_out_of_range`. That refusal is this branch's trigger — it is what this step observes, and it carries what to do next: `claims_total: 0`, the observed `claim_section_state`, and a `recovery` field naming the alternative address. When `claim_section_state` is `unreadable`, re-issue the call once with `--section-scope` instead, settling the section as a whole with the same producer. This is an addressing change only: the claim prose is not re-authored, and no spec is asked to convert its section into bullets in order to be settled. A section whose state is `absent` or `empty` needs no call at all — it admits already.

When the corroboration returned no verdict for such a spec at all, no call is issued and no refusal is seen, so the section stays unsettled. That is not a silent pass: the unreadable section contributes a blocking row to `corpus verdicts`, which [`orchestrate.md`](orchestrate.md) Step 4's prep-ready test refuses to emit on.

The field's grammar is defined once at [§ Re-Grounding Verdict Field](../../persona-plan-orchestrator/standards/orchestration-model.md#re-grounding-verdict-field) and is restated nowhere here — not its keys, not its value sets, not the parse rule both sides use. **This doc never hand-writes the field**: `corpus set-verdict` is the only sanctioned emitter, so the single-emitter property holds at the producer as well as inside the script.

This split is the Dispatch Decision Rule made operational: the dispatched leaf returns verdicts (write-free, so it passes the write-freedom test) and the inline orchestrator performs the write through the seam.

**Persist every verdict, not only refutations.** A recorded `corroborated` is what lets the next reader distinguish *checked and held* from *never checked*, and that distinction is the whole point of the field.

#### The declared-surface half of the same pass

Re-grounding has two halves, and until now only the claim half ran. A spec's `## Expected Surface` is written once at staging and never revisited, so scope the plan or a later fold added cannot reach it — and the disjointness gate reads exactly that declaration. This step therefore CONSUMES the single reader alongside the claim parse; it never re-derives a surface of its own:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator corpus surfaces \
  --slug {slug}
```

Two findings come out of that read, and both route to the **Wrong surface / understated surface — apply — correct the Expected Surface** row of the apply-policy table (see [§ Cleanup Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#cleanup-contract)); neither is a new class:

- **Unresolvable** — the row's `derivation_status` is in the indeterminate set (`derived`, `prose`, `absent`, `unreadable`), so the spec declares nothing the gate can compare and its clean gate reading is SILENCE rather than a checked negative. Correct the section in place, in the spec at `{epic_dir}/plans/…`, so it resolves, or — when the surface genuinely is a function of other plans' — leave the `derived` declaration and record that the spec is deliberately unpickable until those land.
- **Understated** — the spec's own narrative names files its `## Expected Surface` does not. The declaration is corrected to match the narrative, in place at `{epic_dir}/plans/…`.

**The running-row exclusion applies unchanged.** A spec whose ledger row is `running` is enumerated and reported as excluded, never re-scoped — a plan in flight owns its own scope, and re-scoping it underneath would be the ledger overwriting a live plan's declaration.

**Verify by re-reading, not by inspecting the edit.** The apply-policy table's own rationale for this row is *verifiable by re-running the sweep*, so re-run `corpus surfaces` after the corrections and report the before/after over the same `specs_total`. A correction that did not move its own metric did not land, whatever the diff shows.

⛔ **The two finding classes above need DIFFERENT metrics, and reading both against `indeterminate_count` would reject a correct fix.** `indeterminate_count` moves only when a spec crosses between an indeterminate status and `declarative`, so it is the instrument for the **Unresolvable** class alone. An **Understated** spec is already `declarative` — that is what makes its declaration comparable and its omission invisible — so adding the missing paths leaves `indeterminate_count` unchanged, and a rule keyed on that count alone would report a landed correction as unlanded. Verify an understated correction against the **claimed surface** instead, and verify it by MEMBERSHIP, not by cardinality: every path the correction added must appear as its own row in the payload's `claimed[]` list, matched on that row's `plan_id` and `path`. The before/after `claimed_count` is a **secondary cardinality cross-check only** — it rises by one whichever path was added, so a correction that added a *different* path than the fold requires moves the count exactly as a correct one does while the required path stays absent from `claimed[]`, and the gate goes on comparing the wrong surface. That is this step's own defect re-entering through its verification instrument, which is why the count may corroborate a membership check and may never stand in for one. Both readings come out of the same single `corpus surfaces` read; no second sweep is needed.

⛔ **A spec deliberately left `derived` is EXEMPT from the metric-movement rule, and the exemption is named rather than inferred from an unmoved count.** The Unresolvable branch above permits a genuinely derived declaration to stand, and such a spec stays indeterminate by construction — `derived` is in the indeterminate set, so `corpus surfaces` reports `admits_disjointness_check: false` for it and counts it in `indeterminate_count` on every run, before and after. An unmoved `indeterminate_count` therefore has two causes that read identically: a correction that failed to land, and a spec that was deliberately not corrected. Decompose the residual rather than reading it as a failure — name each deliberately-derived spec in the before/after, so the count that did not move is accounted for by name. ⚠ The record that licenses the exemption is the decision line [`analyze.md`](analyze.md) asks for, and it is an **authoring rule with no machine backstop**: `manage-logging decision` stores free-form text and no verb reads or validates it, so at the gate a recorded deliberate fold is indistinguishable from an unrecorded one. Saying so is what this doc owes; a validated decision record is an epic-level mechanism, not this step's.

⛔ **This reconciles the DECLARED side only, and the boundary is a disjointness rather than an overlap to resolve later.** Two surfaces describe one plan and they are reconciled by different owners on different triggers:

| | Declared side — *this step* | Realized side — the plan lifecycle's |
|---|---|---|
| Artifact | the spec's `## Expected Surface` | the plan's `references.affected_files` and the footprint resolver |
| Store | the orchestrator store | the plan store |
| Producer | the orchestrator's own fold and re-grounding acts | the plan, derived from worktree git state |
| Trigger | a drain, or this cleanup pass | plan execution |

They meet at exactly ONE point: the COMPARISON between the two, which is a read of both and is owned by neither. This step therefore never rewrites `references.affected_files`, and the plan lifecycle never rewrites a spec's `## Expected Surface`. Building one mechanism to reconcile both would put a single writer across two stores on two unrelated triggers, which is why the split is stated here rather than left to converge.

### Step 4 (A2): Applicability — an already-fixed spec needs a positive account

A spec may be marked already-fixed only on a **positive account of what closed the defect** — the commit, the PR, or the named symbol that now carries the behaviour. An absent symbol is equally explained by a fix, a rename, and a file move, so absence alone never settles applicability. A spec that cannot be given a positive account is left staged and reported, not retired.

### Step 5 (A3): Ambiguity

Over the population `corpus enumerate` published — never over an ad-hoc re-scan — flag each spec missing an Objective, an Expected Surface, or a claim label, and apply the action the apply-policy table assigns to the ambiguity class (see [§ Cleanup Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#cleanup-contract)).

The two Done-when authoring contradictions are a SCRIPT check, not a judgement:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator corpus lint-done-whens \
  --slug {slug}
```

Flag every `findings[]` row and read `rule_counts[]` beside `specs_total`/`specs_scanned`/`specs_with_done_when`, so a zero states which zero it is:

- `fails_at_beside_preservation` — a Done-when asks, IN THE SAME CLAUSE, for a "fails at" observation of behaviour it also calls still, keeps, or unchanged. The behaviour is not new, so the criterion cannot be met as written: reword it to "holds at", or drop the failing clause. A Done-when that states a "fails at" arm and a separate "holds at … must keep holding" arm is the CORRECT shape and is not flagged.
- `holds_at_over_hypothesis` — a "holds at" Done-when rests on a symbol a `HYPOTHESIS` claim of the SAME spec also names. Settle the claim first; a Done-when may not assume an unsettled one.

Correct the spec, or record why the wording stands. A spec carrying no Done-when at all contributes no row and is not a finding of this verb; an unreadable spec is named in `unreadable[]` rather than silently skipped.

**The per-deliverable declaration is the third check, and it is a script read too.** Run

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator corpus spec-skills \
  --slug {slug} --plan PLAN-NN
```

per staged spec (or read the same `declaration` field the emission gate saw). Flag `declaration: none named` — a staged spec whose deliverables carry NO `Skills:` / `Persona:` line at all — and flag `emit_allowed: false`, whose `missing_skills[]` names each declared skill or persona the installed bundles do not ship. A `Skills: none` line is NOT this finding: it is the author's answered absence and reports `declaration: declared`. The declaration is filled at staging from this verb's `suggested_skills` / `suggested_persona` (see [`decompose.md`](decompose.md) Step 4), so a spec with no line is an authoring omission rather than a project that configured no domain skills — a project with no skills for the module still records the line as `Skills: none`.

### Step 6 (A4): Duplication

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator corpus cross-check \
  --slug {slug}
```

The verb reports candidates over three named populations — sibling epics (active and archived, EXCEPT this epic's own dated archive snapshot), the live plan set (EXCEPT the plan-less sentinel), and this epic's own corpus — and applies nothing. Neither exception is applied silently: the payload names each one with a stated count, and the keys that carry them — with what a zero in each means — are documented once at [`plan-orchestrator/SKILL.md`](../SKILL.md) § Canonical invocations → `corpus cross-check`, not restated here. A real live plan that has captured no footprint is still enumerated, and is indeterminate unless its one source spec supplies a declared surface. The duplicate-work read uses `source_origin_matches[]` and `file_overlap_matches[]` over the full scan population, archived siblings and finished rows included, and this epic's own `plans/archive/` too — so a new spec is still compared against what the epic already shipped — while it is unaffected by the gate population the same payload publishes for `next`. Superseding is this doc's inline, ledger-writing act on the specs at `{epic_dir}/plans/…`, per the duplication row of the apply-policy table. ⛔ **No spec file is ever deleted**: the retired spec is the audit record of why it was retired.

**A row this step closes ends with the archive call.** A spec superseded or retired here records a terminal status on its queue row without a landing, so the pair is archived in the same pass — after the transition and after any inbox message for that plan has been consumed, because a mutation of an archived row is refused:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator archive-plan \
  --slug {slug} --plan-id {plan_id}
```

Read its report and name the move in `applied[]` with source and destination. A refusal (`live_row`, `shipped_unstamped`, `landing_message_pending`, `half_archived`, `ambiguous_spec`, `archive_unlistable`, `archive_conflict`, `move_failed`, `row_unreadable`, `inbox_unreadable`) is reported in `declined[]` with its reason, never worked around by hand. A `--restore` additionally reports `already_live` for a pair already back in the live queue.

### Step 7 (A5): Distribution — component-first, task-second

Regroup the corpus — the specs at `{epic_dir}/plans/…` — by **component first and task second**, and record each move in `applied[]` with its source and its destination. **Whether two staged plans are folded at all, and what the fold must keep, is the epic's plan-profile's decision**: `orchestrator profile get --slug {slug}` resolves the epic's `plan_profile` pointer to the document at [`standards/plan-profiles/`](../standards/plan-profiles/), whose **Distributing deliverables** section owns when this step proposes a fold, what the merged spec keeps, and how the originals are retired. Apply that section and record the moves it calls for; this doc states none of its rules. A fold is proposed, never applied silently: the operator's word is what applies it.

Two guards apply to every merge:

- **A weak merge is labelled weak in its own header** and is licensed to split back at outline. A merge the orchestrator is not confident in is recorded as such rather than presented as settled.
- **A merged spec re-counts its deliverables.** Overlapping deliverables collapse rather than concatenate, so the merged spec's count is re-derived rather than summed — and the size rule the epic's plan-profile states is evaluated against the re-derived count, through the profile's **Creating plans** section rather than through any number restated here.

A5 is inline-only in full: it is the judgement-heaviest class and the only one that is hard to reverse.

### Step 8 (Phase B): Compact the ledger

The ledger-compaction stage. Its binding contract — the derivable-versus-narrative discriminator, the separate generated `queue-view.md`, the annotation-zone rule, the `## Decisions` authority, the `history.md` relocation target, idempotence, and the closed-epic refusal — is owned by [§ Ledger-Compaction Stage](../../persona-plan-orchestrator/standards/orchestration-model.md#ledger-compaction-stage); the deterministic surface (arguments, error codes, report shape) is [`plan-orchestrator/SKILL.md`](../SKILL.md) § Canonical invocations → `compact`.

⛔ **Read the epic's phase FIRST, before the judgement block.** The judgement block writes `{epic_dir}/epic.md` directly and runs BEFORE the script, so the script's own `refused_closed` does not protect it — by the time it fires, the frozen ledger has already been hand-edited. No other `cleanup` step carries a phase gate either, so a closed-but-not-yet-archived epic reaches this step with an active store tree:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read \
  --plan-id {slug} --store orchestrator
```

When `phase == closed`, **skip Phase B in its entirety** — the judgement block and the script call — and report `ledger_compaction: refused_closed`. Compaction is a live-epic operation, and `close` sealed that tree as the audit record.

⛔ **Fail closed on an unreadable phase.** A `manage-status read` that errors, or a payload carrying no `phase`, is *unobserved*, NOT *not-closed* — and the whole point of this gate is that the writes it guards happen before anything else can refuse them. Skip Phase B and report `ledger_compaction: indeterminate` with the read's own error, rather than proceeding on the assumption that a phase you could not read is a live one.

The stage has two halves along the derivable-versus-narrative split, and the split IS the dispatch boundary. **Settled-narrative relocation** is the judgement half — inline, orchestrator-performed, never dispatched and never through the script; **invariant verification and view regeneration** is the deterministic half.

**Settled-narrative relocation (judgement — inline).** Identify each `{epic_dir}/epic.md` section whose subject is **closed** — a shipped plan's residue, a resolved defect — and relocate it to the END of `history.md`. The discriminator (a closed subject, never merely an old one), the no-gate rule and the reason the append-only destination removes the gate are stated once at [§ Ledger-Compaction Stage](../../persona-plan-orchestrator/standards/orchestration-model.md#ledger-compaction-stage); this step performs them. ⛔ **The annotation zone is NEVER a relocation candidate** — `## Queue annotations`, whatever its contents' subjects. It is the live working surface every reconciling verb writes its per-row notes into, not narrative about a closed subject; relocating it would leave a pointer where a working zone belongs. For each settled section, APPEND its body **verbatim** to `{epic_dir}/history.md` (creating the file when `condense` has not) under a `## {Heading}`, never inserting before existing text, and leave a pointer at the origin naming that heading in double quotes so the reachability check resolves it:

```text
> ↪ Archived to history.md § "{Heading}" — {one-line reason the subject is settled}
```

A pointer written earlier against `settled.md` stays valid as written — its content stays where it is — so `compact`'s `relocated_pointer_reachable` resolves each pointer against the file it NAMES. A pointer is a LINE of its own, matching the documented shape from its first non-space character (`> ↪ …` at column 0, or the `Archived to` / `Relocated to` phrasing); the pointer shape quoted mid-sentence is prose, and no check follows it. A section too large to retype verbatim is not hand-relocated here: hand it to [`condense.md`](condense.md), which moves the whole narrative and leaves a digest citing the `history.md` range. A terminal plan's row that a landing left in the queue is handed to the [`archive-plan` sweep](../SKILL.md#archive-plan) instead of being moved by hand.

**A qualifying entry the orchestrator decides NOT to relocate carries a keep marker, in the entry itself.** An entry whose referenced plan ids are all terminal, or whose live plan already carries its subject, is a relocation candidate — and a candidate retained on purpose says so where a reader meets it, because a disposition nobody wrote is one no reader may infer. The marker is `[keep: {reason} — {why}]`, on a line of its own inside the entry — indented, under a nested bullet or inside a quote, all read the same — and its reason is drawn from the closed vocabulary: `open_item` (the subject is still open even though its plan ids are terminal), `owed_outside` (the entry carries a fact that appears nowhere else and is still owed outside the ledger) and `live_plan_not_carrying` (its plan ids are terminal, but a live successor it names IN PROSE has not absorbed it yet — naming that successor as a plan id would instead make the entry non-terminal, so the reason is written for the prose case). The prose after the em dash is free text for the next reader — brackets and links included — and the detector parses only the reason. A marker naming anything else is reported `unclassified` — never `kept` — so a typo surfaces as the open question it is rather than as a silent retention. The same holds for a marker that CONTRADICTS the entry's own qualification: an entry that qualified only because a live plan already carries it cannot be kept for `live_plan_not_carrying`, so that pair is `unclassified` rather than a `kept` that would hide a relocation the carrier has already absorbed.

**An entry that MIXES settled narrative with an owed-outside fact is split, never moved whole.** Each such entry carries a fact — an operator action, a tree still on disk, a promise to another repository — that appears nowhere else, so relocating the entry wholesale would bury the only record of it in the verbatim history while leaving settled narrative in the forward-facing file. Split it instead, in three moves that lose no text:

1. **The settled narrative relocates verbatim** to the END of `{epic_dir}/history.md` under a `## {Heading}`, exactly as any other relocation — same append-only rule, same pointer target.
2. **The owed-outside fact becomes ONE row of `{epic_dir}/owner-register.md`** — the epic tree's register of what is still owed outside its ledger (its columns and its layout are stated at [§ Directory Layout](../../persona-plan-orchestrator/standards/orchestration-model.md#directory-layout)). One fact per row, the fact quoted as it was written, and a `source` column naming where it came from: `epic.md § {Section}, relocated to history.md § {Heading}`.
3. **A pointer stays at the origin**, naming the destination heading in double quotes so `relocated_pointer_reachable` resolves it, and saying in one line that the owed fact now lives in the register. The heading normally carries the entry's plan id, which keeps the origin inside the detector's population and makes the split visible as `relocated`; nothing requires an id in the heading, and an origin whose pointer names none falls outside that population (see [§ Ledger-Compaction Stage](../../persona-plan-orchestrator/standards/orchestration-model.md#ledger-compaction-stage)).

⛔ **No text is lost and nothing is paraphrased.** The settled half is byte-identical in `history.md`; the owed half is byte-identical in the register; the origin keeps a pointer, not a summary. An entry this step cannot split cleanly is left in place and reported — `cleanup` relocates only what it can move losslessly.

This is inline-only: it is the judgement-heaviest and least-reversible act here and it writes the ledger, so it fails the [Dispatch Decision Rule](../../persona-plan-orchestrator/standards/orchestration-model.md#dispatch-decision-rule)'s write-freedom test. No sub-step of this phase is dispatchable. Every relocation it applies is named in `applied[]` with its source (`epic.md § {Heading}`) and its destination (`history.md § {Heading}`), per the apply-policy — a silent application is indistinguishable from a lossy one.

**Invariant verification and view regeneration (deterministic — the script).** Call the compaction script; do **not** re-implement it (two implementations of ledger compaction is a worse outcome than no verb at all). It verifies the invariants — the queue rows and the staged specs reconcile in both directions, and every relocation pointer resolves — then regenerates `queue-view.md` through the same writer `regenerate-view` uses, and it writes **nothing** to `epic.md`. It reports:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator compact \
  --slug {slug}
```

Report `ledger_compaction: compacted`, carry the stage's `view_written` through as `compaction_view_written`, and fold its `invariants[]` and `abstained[]` into this report as `compaction_invariants[]` and `compaction_abstained[]` — both **required, never omitted**, emitted empty when the stage produced no rows. `compaction_view_written: false` on a second run over an unchanged ledger is the idempotence signal, not a failure. Every relocation the judgement half applied is named in `applied[]` with its source and destination, per the apply-policy. A `violated` invariant is acted on here, not swallowed (a `relocated_pointer_reachable: violated` means a pointer names a heading the file it names does not carry — fix the pointer or the heading and re-run); an `indeterminate` one is an unobservable check, never a failure. The stage independently refuses a closed epic (`refused_closed`) at the script boundary — but that refusal protects only the script's own write, which is why the phase gate at the top of this step runs before the judgement block rather than relying on it.

**The relocation-candidate read rides the same call, and this report carries it.** The stage also measures the ledger record and enumerates the entries of `## Open Defects` and `## Watches` that QUALIFY for relocation — every plan id they name is terminal, or a live plan they name already carries their subject — each with its disposition: `relocated` (a relocation pointer is there), `kept` (the entry carries a keep marker; name its reason), `candidate` (neither, which is the under-delivery signal this report exists to surface) or `unclassified` (an entry THE QUALIFYING-ENTRY GRADER cannot read through). An entry QUALIFIES when every plan id it names is terminal, or a live plan it names already carries its subject. The population's `candidates` column and the report's `compaction_relocation_candidate_count` are two different numbers over the same rows: the definitions are stated once, beside the row shape, at [`plan-orchestrator/SKILL.md`](../SKILL.md) § compact — as is the closed `unclassified_reason` vocabulary. An entry the detector cannot PLACE — an id it cannot resolve, a row whose readable status is in neither set, or a carrier dependency it cannot read — is reported in the same array but is neither in that population nor a `candidate`. ⛔ **An entry the detector cannot classify is REPORTED, never dropped** (ADR-019): it is a row with disposition `unclassified` and the matching token in its `unclassified_reason` field, and is counted in `compaction_relocation_unclassified_count`. A **carrier** is ANOTHER live plan the entry names whose spec mentions the entry's FIRST plan id: a mention is the test, because a spec naming the id is that plan's own statement of the work it absorbs, and no section or citation shape is required. The first-named plan is excluded because a spec names its own plan id by construction, so counting it would qualify every entry that mentions any live plan at all. A live plan that names the entry nowhere has not absorbed it yet, so its entry is neither qualified nor unclassified — that plan is still working. ⛔ **A plan id another repository owns has no row here either.** A cross-project citation (`PLAN-V2-224` in a pm-mcp-core entry, say) therefore reads `no_row` — or `archive_unlisted` while the archive is not fully readable — because the reference check cannot tell a foreign id from a lost row. Such an entry is cleared by a DISPOSITION, never by a row: a relocation pointer on the entry reads `relocated`, and a keep marker written on a line of its own inside the entry reads `kept` with its reason, which is the orchestrator's record that the citation is out of this ledger's scope. An entry carrying neither is reported `unclassified/no_row` — not a gap to repair in this repository, and not a reason to run `cleanup`. Fold the stage's output into this report as `compaction_epic_md_bytes`, `compaction_relocation_archive_state`, `compaction_relocation_archive_unreadable_count`, `compaction_relocation_candidate_count`, `compaction_relocation_unclassified_count`, `compaction_relocation_population[]` and `compaction_relocation_candidates[]`, and name in the narrative every `kept` candidate with its reason, every `candidate` still unrelocated, and every `unclassified` row with the reason that needs repairing — the way `archive_drain: refused` is named with its reason. ⛔ **An archive that could not be listed qualifies the zero.** `compaction_relocation_archive_state` of `unlistable` — or a non-zero `compaction_relocation_archive_unreadable_count` — means an archived plan id may exist that the read could not resolve, so the candidate count is not a complete result; name that state in the narrative instead of reporting a clean zero. An `absent` archive is the opposite: it holds no row at all, so it leaves the count complete. ⛔ **A pass that relocated nothing and found no candidate must read differently from a pass that did not look.** The stage's `relocation_scan` is that difference: `examined` means it read `epic.md` and `compaction_relocation_population[]` is the denominator it read, so a zero candidate count is a MEASURED zero over a stated population; `not_examined` means Phase B never read the file — the phase gate skipped it, or the stage refused — and then `relocation_scan_reason` carries the refusal code and this report claims nothing about the candidate count. A `not_examined` pass never emits `compaction_epic_md_bytes` or a candidate count it did not measure.

A `row_unreadable` or `ledger_unreadable` refusal writes nothing, not even the view: a row file or the header could not be read, most often because it still holds git conflict markers from a genuine duplicate plan id staged on two machines. That is a real source conflict — resolve the named file first, then re-run the stage. Report `ledger_compaction: indeterminate` with the refusal code as the reason until it is resolved.

**The regenerate-on-conflict rule.** `queue-view.md` is derived from the ledger files, so a git merge conflict in it carries no information. ⛔ **Never merge `queue-view.md` by hand.** Merge the source files — the header, the row files, the anchor — then run `regenerate-view` on the merged tree and `git -C {store_checkout} add` the result:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator regenerate-view \
  --slug {slug}
```

The verb never reads `queue-view.md` itself, so the conflict markers a merge left there are simply overwritten. If it refuses with `row_unreadable` or `ledger_unreadable`, a SOURCE file is still conflicted: resolve that file first, then regenerate. Regeneration can never paper over a genuine source conflict, because it writes nothing while one remains.

### Step 9 (Phase C): Archive — retire consumed messages

⛔ **Do not drain the inbox. This phase reports the refusal; it retires no message.** The step's only executable act today is emitting `archive_drain: refused` with its reason into the report. (Settled-narrative relocation is **not** here — it is the compaction stage's, run in Phase B above.)

⛔ **This phase is NOT the `archive` verb.** [`archive.md`](archive.md) relocates a *closed epic tree*; this phase would retire consumed inbox messages inside a live epic. This phase MUST NOT call the `archive` verb.

**The refusal branch is the permanent documented default.** Three facts, stated plainly rather than as a hypothetical:

1. The emission-quiescence precondition was to be supplied by `PLAN-TRUTH-032`, whose ledger row is **`superseded`** — a superseded spec never lands.
2. **No EPIC-WIDE emission-quiescence signal exists today.** One PER-SENDER closure signal does exist and must not be mistaken for it: `inbox list` reports `closed_senders` — the senders that have filed a valid `lifecycle: stream-end` marker — alongside `live_count`. That establishes *these named senders will send no more*; it does not establish *no sender will send again*. The gap is not a matter of degree. The epic's sender population is open: a plan the orchestrator has not yet emitted, or one emitted and not yet started, is a sender that has filed nothing at all, so it appears in neither `closed_senders` nor `live_count` and is indistinguishable from a sender that does not exist. `closed_senders` covering every sender seen so far is therefore consistent with a sender about to appear, which is exactly what quiescence has to rule out. Deriving epic-wide quiescence from it would be reading a statement about the observed population as a statement about the whole.
3. The archive phase therefore **refuses to drain the inbox and says so in the report**, every run, until a successor spec supplies an epic-wide signal.

⛔ Quiescence is **never** derived from a timer, and **never** from a merge landing. Both are recorded hazards and both are prohibited derivations — a later author must not reinvent either as a convenience.

The refusal is a **first-class reported outcome, not a silent skip**: it occupies the named `archive_drain` / `archive_drain_reason` report fields, so an operator reading a clean report can tell "nothing needed draining" from "draining was refused". Draining a stale or unreachable narrative is strictly worse than deferring it, which is why refusing is the correct default rather than a degraded one.

**Deferred mechanism — not an instruction.** When a successor spec supplies the epic-wide quiescence signal, the drain needs no new machinery: the existing `inbox list` / `inbox archive` calls already enumerate and retire consumed messages, so that successor gates these two calls on its signal rather than introducing a third inbox surface. `closed_senders` is the material that successor builds ON — the per-sender half is already reported, and what it still needs is the sender-population bound fact 2 names. Both calls are recorded here as the surface that successor will reuse, and neither is run by this step:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator inbox list \
  --slug {slug}
```

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator inbox archive \
  --slug {slug} --message {name}
```

### Step 10 (Phase D): Restart-readiness verdict

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator cleanup restart-check \
  --slug {slug}
```

Each returned signal carries its own verdict, its own evidence, and the population it was derived from; the overall verdict is the floor over the signals. Carry that overall verdict into the report's `restart_verdict` field verbatim — an unobservable signal resolves to `indeterminate` and is never re-read as `not_ready`.

### Step 11: Log and set the resume anchor

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging decision \
  --plan-id {slug} --level INFO --message "{cleanup decision: applied/declined per spec, restart verdict}" --store orchestrator
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status update-field \
  --plan-id {slug} --field resume_anchor --value "{next action}" --store orchestrator
```

The anchor is written to `resume_anchor.md`, and START HERE renders it, so regenerate the view after writing it:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator regenerate-view \
  --slug {slug}
```

## Idempotence

**Each applied change is keyed by `(spec id, finding class)`.** A spec already carrying the applied correction for a given finding class produces no second application, so a second run immediately after the first is a no-op: its `applied[]` is empty while its per-spec verdicts are unchanged. The key is the mechanism, not an aspiration — an apply that cannot be keyed this way is not idempotent and belongs in `declined[]` with its reason.

## Output

```toon
status: success | error
display_detail: "cleanup {slug}: {A} applied, {D} declined, restart {verdict}"
slug: {slug}
rows_total: {N}
specs_total: {N}
specs_scanned: {N}
specs_excluded_running: {N}
regrounded[S]{spec,claims_scanned,corroborated,contradicted,unverifiable}:
  PLAN-01-alpha.md,4,3,1,0
applied[A]{spec,finding_class,source,destination}:
  PLAN-07-beta.md,duplication,PLAN-07-beta.md,PLAN-03-alpha.md
declined[D]{spec,finding_class,reason}:
  PLAN-09-gamma.md,redistribution,"row is running — never re-scoped mid-execution"
ledger_compaction: compacted | refused_closed | indeterminate
ledger_compaction_reason: "manage-status read returned file_not_found"
compaction_view_written: true | false
compaction_invariants[I]{invariant,verdict,evidence,population}:
  queue_spec_bidirectional,ok,"queue and specs reconcile both ways","4 queue row(s) and 4 spec file(s)"
compaction_abstained[B]{section,treatment}:
  Decisions,preserved_verbatim
compaction_epic_md_bytes: {N}
compaction_relocation_archive_state: present | absent | unlistable
compaction_relocation_archive_unreadable_count: {N}
compaction_relocation_candidate_count: {N}
compaction_relocation_unclassified_count: {N}
compaction_relocation_population[P]{section,section_present,entries_examined,candidates}:
  Open Defects,true,14,3
  Watches,true,9,1
compaction_relocation_candidates[C]{section,line,plan_ids,disposition,keep_reason,unclassified_reason,entry}:
  Open Defects,114,PLAN-LB-184,candidate,,,"PLAN-LB-184 landing residue"
  Watches,177,PLAN-LB-179,kept,owed_outside,,"PLAN-LB-179 cleanup owed"
  Watches,201,PLAN-LB-180,unclassified,,no_row,"PLAN-LB-180 residue"
relocation_scan: examined | not_examined
relocation_scan_reason: "file_not_found"
archive_drain: refused
archive_drain_reason: "no epic-wide quiescence signal — closed_senders is per-sender only"
restart_verdict: ready | not_ready | indeterminate
resume_anchor: "{next action}"
```

`display_detail` is ≤80 chars, ASCII, no trailing period.

Every per-spec row in `regrounded[]` carries its own `claims_scanned` population, so a row of zeros states which zero it is. `applied[]` names a source and a destination for every move — a silent application is indistinguishable from a lossy one. `declined[]` is a **required field, never omitted**: a clean report that hides a skip is exactly the failure this epic files against everyone else, so a run that declined nothing emits an empty `declined[]` rather than dropping the key.

`compaction_view_written` carries the compact stage's own `view_written` through: whether `queue-view.md` changed on this pass. `compaction_invariants[]` and `compaction_abstained[]` carry the stage's own `invariants[]` and `abstained[]` through into this report unchanged, and each is **required and never omitted** for the same reason `declined[]` is — a run that hit no invariant or abstained from nothing emits the empty array rather than dropping the key, because an absent key is indistinguishable from a check that never ran. `compaction_abstained[]` names every `##` section of `epic.md` with `treatment: preserved_verbatim`: the stage writes nothing to `epic.md`, and saying so section by section is what keeps a silent compaction from reading like a lossy one.

`ledger_compaction_reason` pairs with `ledger_compaction` exactly as `archive_drain_reason` pairs with `archive_drain`, and for the same stated reason: it is what lets an operator reading a clean report tell a compaction that was not needed from one that was REFUSED or could not be attempted. It carries the refusal's own words — the phase for `refused_closed`, the failing read's error code or the `row_unreadable` / `ledger_unreadable` refusal for `indeterminate` — and is empty for `compacted`.

`compaction_epic_md_bytes` and the two relocation arrays carry the compact stage's measurement of the ledger record through unchanged: the size of `epic.md`, the entries examined per section (with `section_present` telling an absent section apart from one that holds no entry), and one row per entry that QUALIFIED for relocation — plus one per entry the detector could not place — with its `disposition`, its `keep_reason` (empty unless the disposition is `kept`), its `unclassified_reason` (empty unless the disposition is `unclassified`, and otherwise one of the tokens stated at [`plan-orchestrator/SKILL.md`](../SKILL.md) § compact) and the `line` it sits at. `compaction_relocation_candidate_count` counts the `candidate` rows alone, so the under-delivery signal is one number rather than a reader's tally over the array; how it differs from the population's `candidates` column is stated at that same section. `compaction_relocation_unclassified_count` counts the `unclassified` rows: the entries the detector could not grade — an unreadable or contradictory marker, and equally a plan id it cannot place, a row whose readable status is in neither set, or a carrier spec that is ambiguous or unreadable. They are reported SEPARATELY rather than folded into the candidate count, because they are a different defect — a record to repair, not a relocation to perform — and a scan whose only rows are unclassified would otherwise report zero and hide both. `relocation_scan` says whether the read happened at all: `examined` on a completed pass, `not_examined` when Phase B never read `epic.md`, with `relocation_scan_reason` carrying the refusal code in that case and empty otherwise.
