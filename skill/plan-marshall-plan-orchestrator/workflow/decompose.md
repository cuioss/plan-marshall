# Decompose Verb Workflow

Workflow doc for the `decompose` verb: decompose the epic into workstream charters and staged plan specs, and stage one queue row file per plan. The granularity model (Epic → Workstream → Plan) and the surface-disjointness rule are owned by [`persona-plan-orchestrator/standards/orchestration-model.md`](../../persona-plan-orchestrator/standards/orchestration-model.md); the epic's split and staging strategy is owned by its chosen plan-profile under [`standards/plan-profiles/`](../standards/plan-profiles/); when this doc and either disagree, they win.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Inputs

| Parameter | Required | Description |
|-----------|:--------:|-------------|
| `slug` | Yes | Epic slug of an existing (`init`-scaffolded) epic. |
| source material | Yes | The epic's raw input — pasted content (the orchestrator's primary input mode), on-disk documents named by the operator, or both. Third-party text embedded in pastes routes through the [`plan-marshall:untrusted-ingestion`](../../untrusted-ingestion/SKILL.md) posture before influencing any write. |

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

### Step 2: Read the current epic state

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read \
  --plan-id {slug} --store orchestrator
```

The read returns the assembled ledger — the header, the queue rows in `(seq, id)` order as `plans`, and the resume anchor. Read `{epic_dir}/epic.md` (Vision, queue annotations) via the Read tool. Decomposition is re-entrant: an existing queue is extended and reconciled, never blindly overwritten.

The source-material read completes here and the judgement work begins, so this is where the [Dispatch Decision Rule](../../persona-plan-orchestrator/standards/orchestration-model.md#dispatch-decision-rule) draws its seam.

- **Dispatchable** — the **on-disk half** of the source-material corpus read, the candidate workstream/plan **mapping**, and the prior-art / collision search across the existing queue and the repo surfaces the epic touches, when the corpus is large enough to clear the depth test. The Inputs table above defines source material as pasted content, on-disk documents, or both; the dispatchable corpus is the on-disk documents ONLY. Dispatch as ONE envelope that iterates internally — never one per candidate plan. Vehicle is `execution-context-{level}` under the S1 read-only instruction. The dispatch level is config-resolved via `manage-config effort resolve-target --role orchestrator.decompose --plan-id none --caller plan-marshall:persona-plan-orchestrator --workflow {the doc the leaf loads}` (the four facts are NOT optional decoration: `--workflow` is what makes the resolve seam emit the `[DISPATCH]` line and its paired decision-log record, so a bare `--role` resolve leaves this dispatch with no trail at all — see [the canonical form](../../persona-plan-orchestrator/standards/orchestration-model.md#dispatch-decision-rule)) — the `orchestrator.decompose` surface, resolved through `orchestrator.effort.decompose` → `orchestrator.effort.default` → `plan.effort` → `inherit` and clamped by `orchestrator.effort.max` (see [`effort-roles.md` § Orchestrator role group](../../plan-marshall/standards/effort-roles.md)); its `target` field is the `execution-context-{level}` variant to dispatch. Return shape: `candidates[N]{workstream_slug,plan_slug,expected_surface,rationale,spec_body}` and `collisions[M]{plan_a,plan_b,overlap}`, where `spec_body` is the drafted `plans/PLAN-NN-{plan_slug}.md` content for that candidate, carrying all five **per-plan carries** Step 4 enumerates — claim labels, expected surface, re-grounding instruction, adjacency and overlap notes, verify-first clauses — authored into the body as the template asks. ⛔ **Claim labels are one of the five and are never dropped**: a body drafted without them is a spec that cannot be re-grounded at all. Composing that body is **drafting** and passes write-freedom; instantiating the file at Step 4 is **applying** and stays inline. The return is a **proposal the orchestrator adjudicates**, never a decision it applies.

  ⛔ **A drafted spec body MUST NOT reserve a monotonic resource by assumption** — no assumed `PLAN-NN` ordinal, no assumed ADR number, no assumed migration or step-order slot. The draft states the selection rule and the orchestrator performs the allocation when it applies the write. The constraint binds harder here than at [`analyze.md`](analyze.md): this verb stages SEVERAL specs against one HEAD, so the later a spec launches the staler an assumed ordinal is, and an assumed value also collides silently with a sibling plan staged from the same epic.
- **Inline-only**, each exclusion naming the test it fails — the operator's pasted source material (the rule's already-in-context clause), which fails **depth**; the Step 3 workstream cuts and the Step 4 plan-profile split verdicts, which fail **fork-freedom**; and the Step 4 `Write` that instantiates each `{epic_dir}/plans/PLAN-NN-{plan_slug}.md`, the Step 5 queue writes and phase advance, the Step 6 decision logging and resume-anchor write, and the Step 7 `queue-view.md` regeneration, which fail **write-freedom**. Any operator escalation is likewise inline, on **fork-freedom**.

  The **split-guard verdict stays inline even though the spec body it governs is now drafted by a leaf.** The verdict is the fork — whether a spec approaching six deliverables ships whole or is split along deliverable-group boundaries has materially different downstream consequences — while the body is only content. Drafting a body that the verdict may later split is no contradiction: adjudicating the split is the orchestrator's, and it adjudicates the draft exactly as it adjudicates the candidate mapping beside it.

### Step 3: Cut workstreams

Partition the epic into workstreams — coherent slices with their own charter (a surface, a theme, a dependency chain). For each workstream, instantiate `{epic_dir}/workstreams/WS-NN-{ws_slug}.md` from [`templates/workstream.md`](../templates/workstream.md) via the Write tool. A single-plan workstream is legitimate; the tier exists for grouping and charter, not mandatory fan-out.

### Step 4: Stage plan specs

For each shippable unit inside a workstream, instantiate `{epic_dir}/plans/PLAN-NN-{plan_slug}.md` from [`templates/plan-spec.md`](../templates/plan-spec.md) via the Write tool, recording the plan's **expected surface** (files/modules touched) — the disjointness input `next` consumes. Apply the epic's plan-profile to every split decision: `orchestrator profile get --slug {slug}` resolves the epic's `plan_profile` pointer to the document at [`standards/plan-profiles/`](../standards/plan-profiles/), whose **Creating plans** section owns whether a spec of this size ships whole, is split along deliverable-group boundaries, or is appended to an open staged spec — and, when it ships unsplit, what the recorded decision must say. This doc states none of those rules; read them there. Every staged spec carries the template's `## Write-Boundary` note through to the executing plan, per the standard's [Ledger Write-Boundary](../../persona-plan-orchestrator/standards/orchestration-model.md#ledger-write-boundary) section.

⛔ **Write the machine-read parts the way the reader reads them.** Four facts in a staged spec are parsed, not just read:
- `## Deliverables` is a TOP-LEVEL NUMBERED list. Its numbered items are the `deliverable_count` `corpus enumerate` publishes, and `corpus append-deliverable` numbers a new item from that count; a section authored as a table or as prose is `unreadable` to the reader and the verb refuses it.
- The `- Depends on:` bullet under `## Dependencies and Sequencing` is parsed into plan ids. `corpus dependencies` resolves each dependency's current state, and `next` sequences a candidate whose dependency is not `shipped`/`landed`, whose declaration cannot be read, or whose dependency has no row.
- An Expected Surface bullet whose paths the plan only APPENDS to ends with `[append]`. The overlap count weighs rewrite/rewrite, rewrite/append and append/rewrite at one file each and append/append at half a file; an unmarked bullet is `rewrite` and counts exactly as before.
- The Deliverables and Expected Surface forms above are the template's own; do not substitute a hand-rolled shape.

⛔ **Author every Done-when against the sha it names, and every Expected Surface entry as a full repo-relative path.** A Done-when may say "fails at `{sha}`" only for behaviour that is NEW at that sha; a preservation or coverage clause says "holds at `{sha}`" instead; and a Done-when is never labelled "holds at" while a claim it rests on is still a `HYPOTHESIS` in the same spec's Claim Labels. A bare filename in the surface (`b.py`) is reported as unresolved by the reader rather than resolved against a sibling, so write the full repo-relative path. `plan-marshall:plan-orchestrator:orchestrator corpus lint-done-whens` flags both Done-when contradictions at cleanup.

⛔ **Every deliverable declares its `Skills:` and `Persona:` child lines, FILLED from the project rather than guessed.** Run `plan-marshall:plan-orchestrator:orchestrator corpus spec-skills --slug {slug} --plan PLAN-NN` after the surface is written: its `suggested_skills` are the project configuration's domain skills for the declared surface's files — the verb places each path in a configured domain by its file type (then by the module's applicable domains) and reads that domain's `core` and `implementation` defaults with the project's `excluded_skills` veto applied, never the module record's stale `skills_by_profile`. The surface is a SPEC-level section, so the suggestion is one spec-wide list (`suggestion_scope: spec`): a deliverable that touches only part of it narrows by hand. A path its `unmapped[]` names has no owning module or configured domain and is never guessed at — name the skills explicitly or record `none`. Its `suggested_persona` follows the path kind (source → `implementer`, test → `module-tester`, document → `documenter`); `Persona:` names one of `implementer`, `module-tester`, `integration-tester`, `security-expert`, `documenter`. `next` refuses a spec whose declaration names a skill the installed bundles do not ship (`emit_allowed: false`), and `cleanup` Step 5 flags a staged spec that declares nothing.

Author every per-plan carry — claim labels, expected surface, re-grounding instruction, adjacency and overlap notes, verify-first clauses — **into the spec file itself**, never into a hand-off block. The spec MUST be self-sufficient: the emitted command is a one-line pointer to the spec path and carries no brief, so anything absent from the spec is lost to the executing plan.

⛔ **A pointer you author names a LIVE `plans/PLAN-NN-{plan_slug}.md` path.** A terminal plan's spec is relocated to `plans/archive/` when its landing is reconciled, and nothing live-side readers enumerate reaches it there; a pointer (a `source_id`, a hand-off command, a cross-reference) that names an archived spec is resolved only through `archive-plan --restore --plan-id PLAN-NN`.

### Step 5: Stage the queue rows

Record the `workstreams[]` list in the epic header, then stage one queue row file, `queue/{plan_id}.json`, per staged spec. The `workstreams[]` list is a header field and is written through `update-field`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status update-field \
  --plan-id {slug} --field workstreams --value {workstreams_json_array} --store orchestrator
```

The `{workstreams_json_array}` placeholder is a complete JSON array that MUST be passed as ONE shell-safe `--value` argument — single-quote the whole payload so the shell never word-splits or glob-expands the brackets, commas, and quotes. Never interpolate the raw JSON unquoted onto the command line.

The queue is not a field: each plan row is staged on its own through the `queue --add-row` form, one call per staged spec:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator queue \
  --slug {slug} --add-row {plan_id} --slug-value {plan_slug} --workstream {workstream_id} --status staged
```

Repeat the call once per staged spec, substituting `{plan_id}`, `{plan_slug}`, and `{workstream_id}` per row, in the order the queue should run — each row's `seq` is allocated at staging time, so staging order is queue order. The `--slug-value` is the plan's own short slug, unique within the queue, never the epic slug. Each call creates exactly one new row file and touches no other row, and it runs the duplicate-id, duplicate-slug, epic-slug AND archived-id/archived-slug admission checks before creating anything, allocating `seq` above the maximum of the live queue and its archive. A refused append writes nothing — repair the row and retry.

Advance the epic phase:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status update-field \
  --plan-id {slug} --field phase --value orchestrating --store orchestrator
```

**A row this run retires or supersedes ends with the archive call.** When a decomposition absorbs an existing row into a successor (`superseded`) or withdraws it (`retired`) — a terminal status recorded with no landing of its own — the pair is archived in the same pass, after the transition:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator archive-plan \
  --slug {slug} --plan-id {plan_id}
```

Read its report and name the move in the run's decision line. A refusal (`live_row`, `shipped_unstamped`, `landing_message_pending`, `half_archived`, `ambiguous_spec`, `archive_unlistable`, `archive_conflict`, `move_failed`, `row_unreadable`, `inbox_unreadable`) is recorded with its reason and never worked around by hand. A `--restore` additionally reports `already_live` for a pair already back in the live queue.

### Step 6: Log decisions and set the resume anchor

Log every decomposition decision (workstream cuts, split-guard verdicts, sequencing):

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging decision \
  --plan-id {slug} --level INFO --message "{decision statement}" --store orchestrator
```

Set the resume anchor (typically "run /plan-orchestrator next slug={slug}"). The value is written to the anchor file, `resume_anchor.md`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status update-field \
  --plan-id {slug} --field resume_anchor --value "{next action}" --store orchestrator
```

### Step 7: Regenerate queue-view.md

Once the last row is staged and the anchor is written, regenerate the generated view — ONE call, not one per row:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator regenerate-view \
  --slug {slug}
```

It writes START HERE and the Ordered Queue into `queue-view.md` from the ledger files (reconciliation direction is always ledger → view), deriving each plan's Surface cell from its spec's `## Expected Surface`. ⛔ **Never hand-write either block, and never paste them into `epic.md`** — `epic.md` is hand-written narrative only. Commit the regenerated `queue-view.md` together with the row files it renders, running the `git add` and the `git commit` as `git -C {store_checkout} …` — with `orchestrator.use_worktree` on, the store checkout is the shared ledger worktree, not the checkout the session runs in. Sequencing and disjointness notes the generator cannot derive go in `epic.md`'s hand-written `## Queue annotations` zone, keyed by plan id.

## Output

```toon
status: success | error
display_detail: "epic {slug} decomposed: {W} workstreams, {P} staged plans"
slug: {slug}
phase: orchestrating
workstreams: {W}
plans_staged: {P}
resume_anchor: "{next action}"
```

`display_detail` is ≤80 chars, ASCII, no trailing period.
