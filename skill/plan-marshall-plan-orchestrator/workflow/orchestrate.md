# Orchestrate Workflow (status / next)

Shared workflow doc for the two queue-facing verbs: `status` (report the queue and resume state) and `next` (emit the next ready-to-run `/plan-marshall` command). The doc branches on the invoked verb after the shared read steps. The emit-only hand-off rule and the surface-disjointness rule are owned by [`persona-plan-orchestrator/standards/orchestration-model.md`](../../persona-plan-orchestrator/standards/orchestration-model.md); when this doc and the standard disagree, the standard wins.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Inputs

| Parameter | Required | Description |
|-----------|:--------:|-------------|
| `slug` | Yes | Epic slug of an existing epic. |
| verb | Yes | `status` or `next` — resolved by the SKILL router (no verb defaults to `status`). |

## Workflow

### Step 1: Push the orchestrator terminal title (shared)

Per the [Terminal-Title Repaint Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#terminal-title-repaint-contract), push the `Orchestrator-{SlugName}` title through the platform-runtime seam before the first read. The `slug` is an input to both verbs, so this single shared step covers `status` and `next` alike:

```bash
python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime session push-title-token \
  --store orchestrator --slug {slug}
```

**Resolve the epic tree.** Ask the store seam where this epic lives and which checkout holds the store, and keep `epic_dir` and `store_checkout` from the payload for every later step — shared by both verbs — so every direct file-tool call on a ledger document addresses `{epic_dir}/…` and every ledger `git add` / `git commit` runs as `git -C {store_checkout}` (see the [direct-file-write carve-out](../../persona-plan-orchestrator/standards/orchestration-model.md#direct-file-write-carve-out)):

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator resolve-path \
  --slug {slug}
```

### Step 2: Read the queue (shared)

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator queue \
  --slug {slug}
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read \
  --plan-id {slug} --store orchestrator
```

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator resume-summary \
  --slug {slug}
```

The `queue` read returns the queue rows from `queue/{PLAN-ID}.json` in `(seq, id)` order, plus `unreadable_rows` naming any row file it could not read. The `manage-status read` returns the header and the anchor from `resume_anchor.md`. `resume-summary` renders START HERE and the Ordered Queue from the same ledger and writes nothing; its `view_current` says whether the committed `queue-view.md` still matches. A `legacy_layout` refusal from any of the three means the ledger was never migrated — run `orchestrator migrate-layout --slug {slug}` (see [`plan-orchestrator/SKILL.md`](../SKILL.md) § Canonical invocations → `migrate-layout`) before continuing.

**Carry the advisory compaction flag into BOTH reports.** The `resume-summary` payload carries `epic_md_bytes`, `epic_md_warn_bytes`, `epic_md_compaction_flag` and `epic_md_compaction_reason`; report them in the `status` block and in the `next` block alike. `cleanup` names the remedy and is the whole point of the field — a grown `epic.md` gets no other prompt — while `none` means it is at or below the `orchestrator.epic_md_warn_bytes` knob and `unknown` means a figure could not be read (the reason names which). What a CLOSED epic reports, and why, is stated once at [`plan-orchestrator/SKILL.md`](../SKILL.md) § resume-summary. ⛔ The flag is ADVISORY: it never blocks a verb, never suppresses a candidate and never changes an admission test.

The on-query epic discovery / store scan enumerates BOTH `.plan/orchestrator/` and `.plan/archived-orchestrators/` — each root resolved through the orchestrator store seam, so with `orchestrator.use_worktree` on both are the shared ledger worktree's roots rather than the current checkout's — and the `read` verb resolves an archived epic transparently via the read-fallback — so a slug naming an archived (closed-and-relocated) epic is still discoverable and reportable here without re-anchoring.

`corpus cross-check`'s SIBLING population (Step 4) walks those same two roots and then drops one further entry beyond the queried epic itself: the queried epic's own dated archive snapshot, as defined at [`plan-orchestrator/SKILL.md`](../SKILL.md) § Canonical invocations → `corpus cross-check`. That narrowing belongs to the duplicate-work comparison only — the epic lookup above still resolves such a directory by its own name like any other archived epic.

### Step 3 (verb = `status`): Report

Render the queue report from the Step 2 reads: per-plan status from the queue rows (staged / launched / running / parked, and the terminal rows by their own status), the row's `lane` alongside its status, workstream grouping, open defects and watches from `{epic_dir}/epic.md`, and the resume anchor. An archived epic reports identically — its tree is resolved from `archived-orchestrators/` and its ledger files are the same machine authority. Name every row file `unreadable_rows` reports, rather than omitting it from the report.

Report every row `started_not_transitioned` names as **started, not transitioned**: its `lane` is `runbook` and its lane worktree already exists, yet the row is still `staged`. The runbook lane creates its worktree before it transitions the row, so this is the ordinary face of a lane that has started without the operator recording it. REPORT it and ask the operator to confirm the transition; do not transition the row yourself — `status` writes nothing.

When `resume-summary` reported `view_current: false`, the committed `queue-view.md` is behind the ledger; bring it level:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator regenerate-view \
  --slug {slug}
```

When the report reveals stale prose in `{epic_dir}/epic.md` (a queue annotation disagreeing with the queue rows), correct the narrative there — the reconciliation direction is always ledger files → `queue-view.md` and `epic.md`.

Skip Steps 4–6 and return.

### Step 4 (verb = `next`): Select up to `N − R` launchable plans

Read the epic's `parallelization_scope` knob — `N`, the maximum number of concurrently-launched plans, defaulting to `1` (strictly sequential) when unset:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
  --plan-id {slug} --get --field parallelization_scope --store orchestrator
```

**Count `R` over `launched` AND `running` rows together.** A row in either status occupies a launch slot: a plan the operator has started but not yet marked `running` is still work in flight, and a plan already `running` is work in flight too. Read the slot figure and the outstanding-emit state together:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator emit-state \
  --slug {slug}
```

Its `in_flight_count` is `R` (`launched_count` + `running_count`), and `outstanding_emit` says whether a previous round emitted a plan whose row is still `staged`. **When `outstanding_emit: true` and `auto_emit == false`, ask the operator which staged plans are already running before computing `N − R`**: an emit whose launch was never recorded is invisible in the row statuses, so the free-slot arithmetic would overcount. The question names every plan in `outstanding_emit_plans` and asks which are running; record each plan the operator confirms through the `queue --transition --status running` seam, and re-read `emit-state` afterwards so `R` reflects it. `outstanding_emit: unknown` is asked the same way rather than read as no emit — whether the decision log is absent (a fresh clone or a recreated ledger worktree has none) or unreadable, or an emitted plan's row file could not be read; when `outstanding_emit_plans` is empty (the emit record itself could not be read, or the log is absent) the question must name the STAGED queue explicitly instead of an empty list. `auto_emit == true` needs no question for a `true` verdict — the emit records are its own and it records the `launched` transition itself — but an `unknown` verdict is reconciled even under `auto_emit`, because a record it never wrote cannot be vouched for.

**An unreadable queue row is not free capacity.** When `emit-state` reports `capacity_determinate: false` (`unreadable_row_count` above zero), the in-flight count may be short — a row that could not be decoded cannot be counted — so do NOT compute `N − R` from the row statuses. Ask the operator to resolve the unreadable row files first, or stop the round; a slot is never offered from a capacity figure the ledger could not establish.

Then select up to `N − R` candidates — a block sized by the scope knob rather than a hardcoded single (at the default `N = 1` that block is exactly one). Walk `staged` plans in queue order whose dependencies (sequencing notes in their `{epic_dir}/plans/PLAN-NN-{plan_slug}.md` spec) are satisfied, and admit a candidate ONLY when all four admission tests below pass — **Disjoint**, **Prep-ready**, **Declared** and **Dependencies satisfied**:

- **Disjoint** — decided from the PARSER, not from a reader's judgement over the rendered `Surface (expected)` cell. The test has two halves and they come from **two different reads**, because no single verb produces both. Read the corpus's declared surfaces once:

  ```bash
  python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator corpus surfaces \
    --slug {slug}
  ```

  …and the corpus's collision rows once, in the same round:

  ```bash
  python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator corpus cross-check \
    --slug {slug}
  ```

  A candidate passes the disjointness test **iff** ALL THREE hold:

  1. its `corpus surfaces` row carries `admits_disjointness_check: true`;
  2. its own `spec_comparisons[]` row in the `corpus cross-check` payload carries `overlap_prompt_required: false` — or carries `true` and the operator answered that the overlap is not a problem (see **The overlap prompt** below);
  3. that same `spec_comparisons[]` row carries `comparison_determinate: true`.

  Each read supplies exactly the half the other cannot: `corpus surfaces` publishes only THIS epic's own declarations — per-spec `derivation_status`, `admits_disjointness_check` and `claimed_count`, plus a flat `claimed[]` list — and carries no launched-plan surface and no intersection; `corpus cross-check` is the sole producer of the intersection and of the per-candidate verdict over it. Asking `corpus surfaces` alone for the overlap half asks it for a field it does not emit.

  **What a candidate is judged against.** Overlap and comparability are judged against in-flight work, not against everything the cross-check scanned: a sibling or own spec whose queue row is `launched` or `running`, anything that could not be read, and every live plan. Which specs that leaves in, the reasons a spec is left out, and the cases that fail closed are defined once at [orchestration-model.md § The gate's reading contract](../../persona-plan-orchestrator/standards/orchestration-model.md#the-gates-reading-contract) and are not restated here. The payload publishes that population as `gate_population[]` and counts every spec left out of it in `gate_excluded[]`, one row per (`candidate_kind`, `reason`) pair with stated zeros, so an exclusion is reported and never silent. `gate_overlap_matches[]` is the subset of `file_overlap_matches[]` whose candidate is in that population; the full `file_overlap_matches[]` list keeps covering the whole scan.

  **The overlap prompt.** A candidate's `spec_comparisons[]` row states `max_shared_file_count`, the settled weighted count of the files it shares with the in-flight candidate it overlaps most, and derives `overlap_prompt_required` from it (true at 2 or more). The weight is intent-aware: a file both sides only APPEND to (`[append]` on both entries) weighs 0.5, while every pairing that involves a rewrite weighs 1 — so an unmarked pair weighs exactly its raw shared-file count, as before, and two append/append files weigh 1.0 and do not fire the prompt. A candidate whose weighted count is below 2 with every in-flight candidate carries `overlap_prompt_required: false` and passes the second conjunct. On `overlap_prompt_required: true`, surface the candidate's `gate_overlap_matches[]` rows — the rows whose `spec` is the candidate's spec, each naming the colliding plan or spec in `candidate`, the shared files in `overlapping_files` and each side's intent in `spec_intent` / `candidate_intent` — and ask the operator with `AskUserQuestion` whether the overlap is a problem. Open the question with what the payload established (the candidate, each colliding plan, the files they share, the weighted count) and then what only the operator can settle (whether the two can run at the same time despite those files). Offer two options: emit the candidate despite the overlap, or hold it back. The answer decides: on "emit" the second conjunct passes; on "hold back" the candidate is sequenced with the overlap shortfall reason below. The prompt is asked under both `auto_emit` values, and an overlap that fires it is neither silently passed nor silently refused. Record each answer for the Step 6 log and the `overlap_prompts[]` rows of the return.

  **Candidates already selected this round.** A candidate selected earlier in the same round still sits on a `staged` row, so it is not in the gate population and its `spec_comparisons[]` row says nothing about it. Before a second or later candidate is selected in one round, read its overlap with each candidate already selected this round from the `candidate_kind: corpus_spec` rows of `file_overlap_matches[]` — the row whose `spec` is the candidate's spec and whose `candidate` is the already-selected spec — and apply the same weighted threshold to that row's `overlap_weight`: no row, or a row weighing below 2, does not block; a row weighing 2 or more is put to the operator through the same prompt, and the answer decides.

  **Two entries are in none of the candidate populations.** The plan-less sentinel is not a member of the live plan set, and the queried epic's own dated archive snapshot is not a sibling epic: each is left out before anything is counted. Both exclusions are reported, never silent — the payload keys that name them, and what a zero in each means, are documented once at [`plan-orchestrator/SKILL.md`](../SKILL.md) § Canonical invocations → `corpus cross-check`. A real live plan is always enumerated: one that has captured no footprint is compared through the declared surface of the one spec it was launched from, and stays indeterminate when that does not supply a surface — `live_plan_surfaces[]` names which in `surface_source`.

  **Joining a candidate to its rows.** `corpus surfaces` rows carry both `plan_id` and `spec` (the spec FILE NAME) and its `claimed[]` entries key by `plan_id`; `corpus cross-check` rows — `spec_comparisons[]`, `gate_overlap_matches[]` and `file_overlap_matches[]` alike — key by `spec`. A candidate reaches all of them by the same `PLAN-NN-` prefix rule the prep-ready test uses — one join rule, stated once, for every test.

  ⛔ **An absent or unresolvable declaration is `indeterminate`, never `disjoint`.** `admits_disjointness_check` is `true` only for a `declarative` surface; every other `derivation_status` (`derived`, `prose`, `absent`, `unreadable`) leaves the candidate with no comparable path set, so it contributes NO row to the overlap matcher and its clean reading is SILENCE rather than a checked negative. Such a candidate is sequenced with a surface-side shortfall reason — it is never emitted on the strength of an overlap check that had nothing to compare. Governing authority: **ADR-019** (*An audit separates what it could not evaluate from what it evaluated and found wanting*, `doc/adr/`), the same rule the payload names in its own `governing_authority` field.

  ⛔ **The same rule binds the OTHER side of the comparison.** An in-flight candidate that declared nothing comparable is just as invisible to the overlap matcher as a spec that did, and the silence looks identical from the spec's row. `corpus cross-check` therefore publishes `candidate_derivation_states[]` — a `comparable` / `indeterminate` / `unreadable` tally broken down per `candidate_kind` (`sibling_epic_spec`, `live_plan`, `corpus_spec`) — beside `candidate_population[]`, the candidate count each kind's tally was computed over, for everything it scanned; and the same tally over the gate population as `gate_candidate_derivation_states[]` beside `gate_population[]`, with `gate_candidates_indeterminate` as its non-comparable roll-up. All span their whole vocabularies, so a kind holding no candidate, and a state no candidate is in, report stated zeros rather than vanishing. **Read `gate_overlap_matches[]` together with the candidate's own `spec_comparisons[]` row:** an empty overlap list beside `comparison_determinate: false` is an UNCHECKED negative and never a clean pass. The payload names that rule in `candidate_governing_authority` (ADR-019 again). `indeterminate` and `unreadable` are held apart because they are two different zeros — a candidate that was read and declared nothing comparable, and a candidate nothing could read at all. The scan-side tally and its `candidates_indeterminate` roll-up describe everything the cross-check scanned and decide nothing at this gate.

  ⛔ **The third conjunct is where that rule is ENFORCED, not merely read.** A tally tells a reader the negative is unchecked; it does not stop the admission. The candidate's own `spec_comparisons[]` row is the verdict the gate consults: `comparison_determinate` is `true` when no gate candidate other than the candidate itself is `indeterminate` or `unreadable`, and `blocking_candidates` names each one that is. A spec whose queue row or epic status could not be read is such a candidate whatever its own surface declares: the gate counts it `indeterminate`, and the row's `reason` names what could not be read. It **fails closed**: an indeterminate comparison refuses the candidate rather than admitting it on a comparison that did not happen. Do NOT re-derive the verdict from a tally at this site; the row carries it, and a reason assembled here from a count can be wrong about the very payload it is quoting. Nor is the epic-wide `candidate_comparison_determinate` the gate's input: it is the roll-up over the whole gate population, defined at [`plan-orchestrator/SKILL.md`](../SKILL.md) § Canonical invocations → `corpus cross-check`, and it is the stricter of the two.

  This is the exact defect the gate carried: a spec declaring only directories or globs resolved to zero paths under the retired reader, so the machine reported no collision against it and the gate read that silence as disjoint. A plan the gate cannot see is a plan the gate cannot serialize.
- **Prep-ready** — decided from the PARSER, not from a reader's judgement over the spec prose. Read the corpus's verdicts once:

  ```bash
  python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator corpus verdicts \
    --slug {slug}
  ```

  **Joining a candidate to its rows.** `corpus verdicts` keys each row by `spec` — the spec FILE NAME, e.g. `PLAN-01-alpha.md` — and `claim_index`; it carries no plan id. Candidate selection here works over plan ids (`PLAN-NN`). A candidate's rows are therefore the rows whose `spec` begins with that candidate's `PLAN-NN-` prefix, and that prefix join is the ONE rule relating the two. It applies wherever this payload meets a plan id, including the `stale_verdicts[T]{plan,...}` rows of the report shape below.

  A candidate is prep-ready **iff** no row of its spec carries `admits: false`. `corpus verdicts` is the field's only interpreter, so the admission outcome is a property of one parse rather than of two readers agreeing. The admission table — which of the six states admits and which blocks, and why — is defined once at [orchestration-model.md § Re-Grounding Verdict Field](../../persona-plan-orchestrator/standards/orchestration-model.md#re-grounding-verdict-field) and is not restated here.

  **A section the parser could not read now contributes such a row.** Rows are addressed at two scopes, and a spec whose `## Claim Labels` section the parser could not read — content is present, but authored as a table or as prose rather than as top-level bullets — while carrying no section-scoped verdict contributes exactly one row with `scope: section`, `claim_index: -1` and `admits: false`. Such a candidate is therefore **not** prep-ready, where previously it contributed no row at all and passed the test vacuously. The one-call remedy is `corpus set-verdict --section-scope`, which settles the section without re-authoring any claim prose; a spec is never asked to convert its section into bullets to become emittable. A section reported `absent` or `empty` contributes no row and still admits.

Four rules govern the outcome, every one of them decided by the parser rather than by a reader: an **OPEN (absent) clause does NOT fail the test** — settling it is the LAUNCHED plan's own job per [orchestration-model.md § Verify-First Contract for Inferred Claims](../../persona-plan-orchestrator/standards/orchestration-model.md#verify-first-contract-for-inferred-claims), so blocking on an unchecked clause would make the verifying phase unreachable and the spec permanently unemittable; **only a refutation the spec has not absorbed blocks**; an **`unverifiable` verdict never blocks**, because an unreachable population is not a refutation; and a **malformed field blocks**, reported as `indeterminate` with the offending line quoted, so a typo can never hide a refutation.

**Staleness is reported, never promoted.** A row's `stale` flag says the spec's own declared surface moved between the sha the verdict was checked at and HEAD — or that the comparison could not be made, which its `staleness_basis` names. Either way the row rides into the report alongside the admission outcome and does not change it — neither silently promoted to blocking when a declared surface moves, nor silently dropped. The derivation and the closed basis vocabulary are defined once at [orchestration-model.md § Re-Grounding Verdict Field](../../persona-plan-orchestrator/standards/orchestration-model.md#re-grounding-verdict-field).

- **Declared** — decided from the `corpus spec-skills` payload, and the only admission test about the
  spec's own contents rather than about overlap or readiness. Read it once per candidate:

  ```bash
  python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator corpus spec-skills \
    --slug {slug} --plan {plan_id}
  ```

  A candidate is declared-ready **iff** the payload carries `emit_allowed: true` — an EMPTY
  `missing_skills[]`. Refuse it otherwise, naming each entry (`missing skill: {notation}`, with the
  probes that failed in `missing_probed[]`): a spec whose deliverable names a skill or persona the
  installed bundles do not ship would launch a run told to apply a standard that is not there, and
  the lane stops on it anyway. A spec that declares nothing is legal (`declaration: none named`) and
  passes — the template asks for the lines, it does not make them load-bearing. An unreadable spec is
  refused as `unreadable` by the verb itself, never passed as a declaration-less one.

- **Dependencies satisfied** — decided from the PARSER, not from a reader's judgement over the
  spec's sequencing prose. Read every spec's declared dependencies once:

  ```bash
  python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator corpus dependencies \
    --slug {slug}
  ```

  A candidate is dependency-ready **iff** its `specs[]` row carries `admission: admitted`. A row
  carrying `admission: blocked` is sequenced, and its `reason` — which names the dependency and its
  current status — is the shortfall reason, transcribed verbatim. A row carrying
  `admission: indeterminate` is **also sequenced**, never admitted: an unreadable `- Depends on:`
  declaration, or a declared dependency with no row, is a fact this test could not establish and
  never a satisfied one (ADR-019). For an unreadable declaration the `reason` names the spec and the
  line the reader refused, which is the line to correct. The verb resolves the declaration through the same shared reader
  `corpus surfaces` uses, and resolves each dependency's state against the live queue rows, the
  queue archive, and the absence of both; a `no_such_row`, an unreadable archive, or a declared
  dependency whose **row file could not be read** is indeterminate.
  `None` declared (`- Depends on: none`) and an absent bullet both admit — neither names a dependency
  that could block. The row and `spec` join by the same `PLAN-NN-` prefix rule every other Step 4
  read uses.

A candidate failing any admission test or the declaration gate is sequenced, not emitted. **Never emit, merely to fill a slot, a candidate the gate did not admit** — one whose multi-file overlap the operator declined, one whose surface or comparison is indeterminate, one that is unprepared, one whose declared dependency is not shipped, or one whose declaration names a skill the installed bundles do not ship. When fewer than `N − R` candidates qualify, report the shortfall with the blocking reason per candidate instead. Every reason is **derived from the blocking row**, never hand-typed:

- A declaration reason names each missing skill from the `corpus spec-skills` payload (`missing skill: {notation}`), one per `missing_skills[]` entry, with the probes that failed available in `missing_probed[]`.

- A dependency reason is the `reason` of the blocking `corpus dependencies` row, transcribed verbatim: a `blocked` row names the dependency plan id and its current status (`depends on PLAN-KK at staged`); an `indeterminate` row names the unreadable declaration, the dependency with no row, or the dependency whose row file could not be read (`dependency state unreadable: PLAN-KK`). Neither is re-composed here.

- A prep-ready reason names the claim and its verdict (`claim {claim_index}: contradicted, not re-scoped`, `claim {claim_index}: indeterminate — {quoted line}`), read from the blocking `corpus verdicts` row. A `scope: section` row carries no addressable ordinal, so its reason names the section instead — its `synthesised` field distinguishes an unreadable section never settled from one whose stamped verdict blocks on its own terms, and the two do not share a reason.
- A disjointness reason is read from the blocking row of whichever read established it. A DECLINED OVERLAP names the shared files, the plan they are shared with, and that the operator declined (`shares {paths} with PLAN-KK — declined by the operator`), read from the overlap row the prompt surfaced — a `gate_overlap_matches[]` row for in-flight work, a `corpus_spec` row of `file_overlap_matches[]` for a candidate selected this round: `overlapping_files` supplies the paths and `candidate` the colliding plan or spec. An overlap the operator accepted is not a shortfall and carries no reason. An INDETERMINATE SURFACE — the candidate's OWN declaration — names the derivation status that made the check impossible (`surface indeterminate: {derivation_status} — no comparable path declared`), read from the `corpus surfaces` row. An INDETERMINATE COMPARISON — the other side of the same test — is the `reason` column of the candidate's own `spec_comparisons[]` row, transcribed verbatim rather than re-composed: it names each blocking candidate by kind, name and state. The three are separate reasons because they are separate facts: the first is a checked overlap the operator ruled on, the second is a candidate that declared nothing to check, the third is a comparison that never happened — and reporting any of them alike would hide exactly the case this gate was rebuilt to surface.

### Step 5 (verb = `next`): Emit the commands

EMIT one ready-to-run command per selected candidate — the whole `N − R` block in one copy-paste surface — each a **one-line pointer** to its staged spec. The spec is the single source of the brief, so no request text is transcribed into the command.

**The emitted form follows the row's `lane`.** A row whose `lane` is `plan-marshall` (the default, and the reading for a row carrying no `lane`) is emitted through the plan lifecycle:

```text
/plan-marshall task="implement .plan/orchestrator/{slug}/plans/PLAN-NN-{plan_slug}.md"
```

A row whose `lane` is `runbook` is emitted through the runbook lane instead, which resolves its own project-specific values through the `runbook_lane resolve` verb rather than through the plan lifecycle:

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/{slug}/plans/PLAN-NN-{plan_slug}.md
```

Both are one-line pointers to the same staged spec path; the lane named by the row decides which runner reads it. A `runbook` row is emitted in the runbook form even when the row is `launched` rather than `staged`, so the block never mixes the two runners' forms for one plan.

The one-line pointer is the whole hand-off. The plan lifecycle ingests the referenced spec file's *contents* at `phase-1-init` — the file-pointer branch of Step 4 "From Description" reads the path through the deterministic `request create --body-file` seam, so the referenced spec becomes the request body and the pointer alone is a self-sufficient brief. The runbook lane reads the same spec path as its `plan={spec}` argument and does the same: the spec body is the brief. The emit therefore surfaces NO inlined spec body and NO operator-facing spec preview: there is deliberately no surface at this step that reproduces the spec text. Should a future author ever need to show a spec body at an orchestrator surface, it MUST be obtained by the script-mediated `corpus read --slug {slug} --plan PLAN-NN` — a deterministic read that resolves the spec through the store seam — NEVER by LLM retyping, paraphrase, or reconstruction from context; a re-introduced "verbatim spec text" inline is exactly the retyping-drift this retirement removed.

The verb NEVER launches the plan inline — the operator runs the emitted command; implementation happens exclusively inside the plan lifecycle. This holds for every command in the block: the orchestrator emits `N − R` ready commands and launches none of them.

**`auto_emit` gate — record the `launched` transition.** Read the orchestrator-tier autonomy knob (default `false`), the orchestrator-tier analog of the plan-tier autonomy family (`finalize_without_asking` / `loop_back_without_asking`):

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config orchestrator get \
  --field auto_emit
```

Branch on the resolved value. The Step 4 candidate selection (both admission tests + the `N − R` slot count) is unchanged under either branch — only whether the emitted block's `launched` transition is auto-recorded or operator-gated changes:

- **`auto_emit == true`** — auto-fill toward `parallelization_scope`: immediately record the `launched` transition for every selected candidate in the emitted `N − R` block (once per plan), then continue. Do NOT wait for a per-plan operator confirmation.

  ```bash
  python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator queue \
    --slug {slug} --transition PLAN-NN --status launched
  ```

- **`auto_emit == false` (default)** — today's stage-and-wait cadence, verbatim: emit the block, and record the `launched` transition only when the operator confirms a launch (once per launched plan).

  ```bash
  python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator queue \
    --slug {slug} --transition PLAN-NN --status launched
  ```

**The emit≠running invariant is absolute — neither branch ever records the operator-confirmed started/`running` state.** `auto_emit` automates the *emit* (marking each emitted plan `launched`), never the *start*: the `launched → running` transition stays operator-owned under both knob values. A shortfall (no qualifying candidate for a slot — Step 4's disjointness / prep-readiness guards refused it) emits nothing and logs the blocking reason per candidate under **both** knob values; `auto_emit=true` never emits, merely to fill a slot, a candidate the gate did not admit — one whose multi-file overlap the operator declined, one whose surface or comparison is indeterminate, or one that is blocked or unprepared — and `auto_emit` never answers the overlap prompt on the operator's behalf.

### Step 6 (verb = `next`): Log and set the resume anchor

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging decision \
  --plan-id {slug} --level INFO --message "{emit decision: PLAN-NN emitted, disjointness verdict, each operator overlap answer}" --store orchestrator
```

Write a second, machine-readable line carrying exactly the emitted plan ids, so `emit-state` can derive `outstanding_emit` deterministically:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging decision \
  --plan-id {slug} --level INFO --message "emit-record: PLAN-NN PLAN-MM" --store orchestrator
```

The `emit-record:` prefix is the ONLY machine-recognised emit record; the free-prose line above it is for a human reader. List the plan ids of the emitted block on that line — and no other plan id, because the verb reads every `PLAN-`-prefixed token after the prefix. When the block is empty (every slot refused), write no `emit-record:` line: an empty emit is not an outstanding emit.

The first message records each operator answer to a Step 4 overlap prompt — the candidate, the plan or spec it shares files with, the shared-file count, and whether the operator chose to emit or to hold back — so an emit that went ahead over a multi-file overlap is traceable to the decision that allowed it. A round that asked no overlap prompt says so. The `emit-record:` line is what `emit-state` reads against the queue rows on the next round.

The anchor is written to the anchor file, `resume_anchor.md`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status update-field \
  --plan-id {slug} --field resume_anchor --value "{next action}" --store orchestrator
```

Word the `resume_anchor` to reflect the Step 5 `auto_emit` branch: under `auto_emit == true` the `launched` transitions are already recorded, so the anchor names the auto-emitted `launched` block awaiting the operator-confirmed start (`launched → running`); under `auto_emit == false` (default) it names the emitted block awaiting operator-confirmed launch. Neither wording ever asserts a `running`/started state the orchestrator did not observe the operator confirm — the emit≠running invariant holds here too.

START HERE renders the anchor and the Ordered Queue renders each `launched` transition Step 5 recorded, so regenerate the view after the anchor write, and commit it with the anchor file and any row file changed by Step 4 (an operator-confirmed running transition) or Step 5 (a recorded `launched` transition) as `git -C {store_checkout}`:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator regenerate-view \
  --slug {slug}
```

⛔ Never paste either block into `epic.md`, and never hand-edit `queue-view.md`.

## Output

`status` verb:

```toon
status: success | error
display_detail: "epic {slug}: {S} staged, {L} launched, {D} shipped"
slug: {slug}
verb: status
epic_md_bytes: {N} | unknown
epic_md_warn_bytes: {N} | unknown
epic_md_compaction_flag: cleanup | none | unknown
epic_md_compaction_reason: "epic.md is {N} bytes, above the {K}-byte orchestrator.epic_md_warn_bytes knob — run `cleanup` to relocate settled narrative to history.md"
resume_anchor: "{anchor}"
```

`next` verb:

```toon
status: success | error
display_detail: "epic {slug}: emitted {E} of {N-R} slots"
slug: {slug}
verb: next
epic_md_bytes: {N} | unknown
epic_md_warn_bytes: {N} | unknown
epic_md_compaction_flag: cleanup | none | unknown
epic_md_compaction_reason: "epic.md is {N} bytes, above the {K}-byte orchestrator.epic_md_warn_bytes knob — run `cleanup` to relocate settled narrative to history.md"
parallelization_scope: {N}
launched_count: {L}
running_count: {RUN}
outstanding_emit: {true|false|unknown}
specs_scanned: {P}
claim_section_states[4]{state,count}:
  absent,{A}
  empty,{Y}
  unreadable,{U}
  parsed,{Q}
unreadable_claim_section_count: {U}
surface_states[5]{derivation_status,count}:
  declarative,{D}
  derived,{V}
  prose,{O}
  absent,{B}
  unreadable,{W}
surface_admitting_count: {D}
surface_indeterminate_count: {I}
candidate_population[3]{candidate_kind,population}:
  sibling_epic_spec,{SP}
  live_plan,{LP}
  corpus_spec,{CP}
candidate_derivation_states[9]{candidate_kind,derivation_status,count}:
  sibling_epic_spec,comparable,{SC}
  sibling_epic_spec,indeterminate,{SI}
  sibling_epic_spec,unreadable,{SX}
  live_plan,comparable,{LC}
  live_plan,indeterminate,{LI}
  live_plan,unreadable,{LX}
  corpus_spec,comparable,{CC}
  corpus_spec,indeterminate,{CI}
  corpus_spec,unreadable,{CX}
candidates_comparable: {CM}
candidates_indeterminate: {CU}
gate_population[3]{candidate_kind,population}:
  sibling_epic_spec,{GS}
  live_plan,{GL}
  corpus_spec,{GC}
gate_excluded[12]{candidate_kind,reason,count}:
  sibling_epic_spec,epic_archived,{XSA}
  sibling_epic_spec,epic_closed,{XSC}
  sibling_epic_spec,row_terminal,{XST}
  sibling_epic_spec,row_not_in_flight,{XSN}
  live_plan,epic_archived,0
  live_plan,epic_closed,0
  live_plan,row_terminal,0
  live_plan,row_not_in_flight,0
  corpus_spec,epic_archived,0
  corpus_spec,epic_closed,0
  corpus_spec,row_terminal,{XCT}
  corpus_spec,row_not_in_flight,{XCN}
gate_excluded_total: {XT}
overlap_prompts[P]{plan,candidate,shared_file_count,answer}:
  PLAN-NN,PLAN-KK,2,emit
  PLAN-MM,PLAN-KK,3,hold_back
emitted[E]{plan,command}:
  PLAN-NN,/plan-marshall task="implement .plan/orchestrator/{slug}/plans/PLAN-NN-{plan_slug}.md"
shortfall[S]{plan,reason}:
  PLAN-MM,"shares {paths} with PLAN-KK — declined by the operator"
  PLAN-LL,"surface indeterminate: prose — no comparable path declared"
  PLAN-PP,"claim 2: contradicted, not re-scoped"
  PLAN-QQ,"claim 0: indeterminate — {offending line}"
  PLAN-RR,"claim section: unreadable, not settled — {quoted first line}"
  PLAN-SS,"depends on PLAN-KK at staged"
  PLAN-TT,"dependency has no row: PLAN-KK"
stale_verdicts[T]{plan,claim_index,sha,staleness_basis}:
  PLAN-NN,1,9f3a1c2,declared_surface_touched
```

`display_detail` is ≤80 chars, ASCII, no trailing period. `emitted[]` is empty when no candidate qualifies; `shortfall[]` is empty when the block fills every slot, and otherwise names one blocking reason per unemittable candidate — every reason is derived from its blocking row (a `corpus verdicts` row for prep-readiness; a `corpus surfaces` row, a `spec_comparisons[]` row or the overlap row the operator declined for disjointness), never hand-typed. `overlap_prompts[]` carries one row per overlap prompt asked this round — the candidate plan, the plan or spec it shares files with, the weighted shared-file figure (`overlap_weight`) and the operator's answer — and is empty when no candidate's `overlap_weight` reached 2 with in-flight work or with a candidate selected earlier in the round. An `emit` answer leaves the candidate in `emitted[]`; a `hold_back` answer puts it in `shortfall[]`. `stale_verdicts[]` reports every row the parser flagged stale and carries no admission consequence: a candidate with stale verdicts and no blocking row is emitted normally. Each row carries the `staleness_basis` the flag was computed on, forwarded verbatim from its `corpus verdicts` row, so a row flagged because the spec's declared surface actually moved (`declared_surface_touched`) is distinguishable from one flagged because the comparison could not be made at all (`surface_not_declarative`, `tree_diff_unavailable`) — the fail-closed bases, which say the grounding was never checked rather than that it moved.

`launched_count` and `running_count` are the two in-flight populations `R` is summed over (`emit-state`'s own `launched_count` and `running_count`); the slot block is `N − (launched_count + running_count)`. `outstanding_emit` is `emit-state`'s verdict — `true` when an emitted plan's row is still `staged`, `false` when no such emit exists and neither an absent log nor an unreadable row leaves one possible, and `unknown` when no emit is provable but the decision log is absent while a `staged` (or unreadable) row exists, or the decision log or an emitted plan's row file could not be read. A provable `staged` emit outranks an unreadable row, so the verdict is then `true`; `unknown` is never reported as no emit.

`specs_scanned`, `claim_section_states[]` and `unreadable_claim_section_count` are forwarded from the same `corpus verdicts` read, so the reader sees how much of each section the parser could read and over what population that was computed. The tally spans the whole four-member vocabulary, so a state no spec is in reports a stated zero rather than being absent — `unreadable_claim_section_count: 0` beside a non-zero `specs_scanned` is a measured "nothing unreadable", never an unasked question.

`epic_md_bytes`, `epic_md_warn_bytes`, `epic_md_compaction_flag` and `epic_md_compaction_reason` are forwarded from the Step 2 `resume-summary` read and appear in BOTH verbs' blocks: they are the advisory compaction prompt, and a reader looking at the queue is the one who can act on it. `cleanup` names the remedy; `none` means `epic.md` is at or below the `orchestrator.epic_md_warn_bytes` knob (or the epic is closed, where `cleanup` refuses); `unknown` means a figure could not be read, and then the reason names which one. What a CLOSED epic reports, and why, is stated once at [`plan-orchestrator/SKILL.md`](../SKILL.md) § resume-summary. ⛔ The flag is ADVISORY: it never blocks a verb, never suppresses a candidate and never changes an admission test.

`surface_states[]`, `surface_admitting_count` and `surface_indeterminate_count` are the disjointness half of the same disclosure, forwarded from the `corpus surfaces` read. The tally likewise spans its whole five-member vocabulary, so a class no spec is in reports a stated zero. Together they are what makes a `shortfall[]` of zero legible: a round that emitted every slot with `surface_indeterminate_count: 0` checked every candidate's surface, whereas the same empty shortfall beside a non-zero indeterminate count means some candidate's disjointness was never checkable — and only the published population tells those two apart.

`candidate_population[]`, `candidate_derivation_states[]`, `candidates_comparable` and `candidates_indeterminate` complete that disclosure on the CANDIDATE side, forwarded from the `corpus cross-check` read. The surface tally measures what THIS epic's specs declared; these measure what the specs were compared AGAINST, per `candidate_kind`, and each tally rides with the candidate population it was computed over. Both spans are whole-vocabulary, so a kind with no candidate — and a state no candidate is in — reports a stated zero. The two halves answer different questions and neither substitutes for the other: `surface_indeterminate_count: 0` says every candidate's own declaration was resolvable, while `candidates_indeterminate: 0` says everything it was compared against declared a comparable surface. These four describe everything the cross-check scanned, archived siblings and finished rows included; they decide nothing at the gate.

`gate_population[]`, `gate_excluded[]` and `gate_excluded_total` state what the gate judged each candidate against, forwarded from the same `corpus cross-check` read. `gate_population[]` is the in-flight population per `candidate_kind`; `gate_excluded[]` counts every scanned spec left out of it under the reason it was left out, over the whole kind × reason cross-product, so a reason nothing fell under is a stated zero and no exclusion is silent. Per kind, the gate population plus that kind's exclusions equals its `candidate_population[]` figure. An emitted block with an empty `shortfall[]` is a checked negative only when every emitted candidate's surface was resolvable (`surface_indeterminate_count: 0` over the candidates) and every emitted candidate's own `spec_comparisons[]` row was determinate — a comparison made against the published `gate_population[]`, with every other scanned spec accounted for by reason in `gate_excluded[]`. A candidate whose row was not determinate is never in the emitted block: it rides `shortfall[]` with that row's reason.
