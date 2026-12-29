# Execution Manifest — Decision Rules

This standard codifies the decision matrix used by `manage-execution-manifest compose` to derive the per-plan execution manifest. The composer evaluates the rows in order; the **first matching row wins** and a single `decision.log` entry is emitted with the rule key, naming exactly which row fired.

**Scope boundary.** The matrix decides WHICH verification steps a plan composes. It never decides whether the plan's footprint needs a build — that has exactly one home, the `build-decision` verdict over the `build.map` globs and the live footprint. No row, pre-filter, or transform documented below may infer build necessity from `scope_estimate`, `change_type`, the request narrative, or the shape of the candidate step list. See [The classifier / build-decision boundary](#the-classifier--build-decision-boundary) and [ADR-004](../../../../../../doc/adr/004-The_file-to-build_contract_is_owned_by_build-system_extensions_not_languagecontent_domains.adoc) § "Amendment: `build-decision` is the sole build/no-build authority".

## Inputs

| Input | Source | Type |
|-------|--------|------|
| `change_type` (effective) | reconciled from the supplied `--plan-change-type` and the settled `status.metadata.change_type` (see [change_type scope reconciliation](#change_type-scope-reconciliation)) | enum: `analysis|feature|enhancement|bug_fix|tech_debt|verification` |
| `track` | `phase-3-outline` | enum: `simple|complex` |
| `scope_estimate` | `solution_outline.md` solution-level metadata (deliverable 2) | enum: `none|surgical|single_module|multi_module|broad` |
| `recipe_key` | `--recipe-key` argument when supplied, else read by the composer from `status.json::metadata.plan_source` (falling back to `metadata.recipe_key`) | string or absent |
| `affected_files_count` | `references.json::affected_files` length — the count of declared **modifications**, read-intent paths excluded (see [Declared surface vs. live footprint](#declared-surface-vs-live-footprint--the-affected-files-inputs-are-a-declaration-never-a-record)) | int (≥0) |
| `commit_and_push` | `manage-config plan phase-5-execute get --field commit_and_push` | bool (default: `true`) |
| `build_map_globs` | derived from `marshal.json::build.map` — the union of every entry's `glob` across all domains | list[string] (default: empty when build_map absent) |
| `live_footprint` | derived on demand from the worktree (`{base}...HEAD` ∪ porcelain via `compute_plan_branch_diff`); **`None` — unresolvable — before the worktree is materialized, never empty** | list[string] \| None |
| `phase_5_candidates` | `marshal.json::plan.phase-5-execute.verification_steps` (phase-aware list-field — see [Phase-aware step source](#phase-aware-step-source)) | list[string] |
| `phase_6_candidates` | `marshal.json::plan.phase-6-finalize.steps` | list[string] |
| `live_footprint` (canonical-verify gate) | derived on demand from the worktree via `_resolve_footprint` (**`None` — unresolvable — before the worktree is materialized, never empty**; see the three-state contract below) | list[string] \| None |
| `affected_files` | `references.json::affected_files` — the MUTATION half of the declared surface. Its read-intent sibling `references.read_intent_files` is **not** a composer input: no compose-time classification turns on a file the plan only reads | list[string] (read directly by the composer; empty by default in the current pipeline) |
| `modified_files` (legacy back-compat) | `references.json::modified_files` | list[string] (read by Bundle source detection only, as a back-compat fallback for archived plans that still carry the key; see "Bundle source detection" below for the union semantics with `affected_files` and the solution-outline fallback) |
| `outline_affected_files` | `solution_outline.md` deliverable `**Affected files:**` blocks (flattened across deliverables) | list[string] (read directly by the composer as the canonical pre-execute fallback when references-side fields are empty; see "Bundle source detection" below) |

### Declared surface vs. live footprint — the affected-files inputs are a DECLARATION, never a record

`affected_files`, `outline_affected_files`, and `affected_files_count` are a **declaration**. They express a *lower-bound estimate of the surface a plan expects to modify* — a **declaration of intent**, and **never a record of what was actually touched**. Treating a declared-surface figure as if it were the record is the false signal this distinction exists to prevent.

Two properties of the declaration are load-bearing for every rule and pre-filter that reads it:

**It is intent-partitioned — the count is MODIFICATIONS, not the whole declared surface.** `references.affected_files` is derived by `manage-references sync-affected-files` from the outline's structured per-deliverable `intent` markers, and carries the **mutation** half only: every `write-new` / `write-replace` / `delete` path, plus any bullet under a modification heading that declared no intent at all. A path a deliverable declared it would only *read* is excluded and carried in the sibling key `references.read_intent_files`, which is **not** a composer input — no compose-time classification turns on a file the plan merely consults. This is what makes `affected_files_count == 0` mean "this plan expects to change nothing", rather than the weaker "this plan named no files at all"; before the partition, a single read-only reference was enough to make a genuinely change-free plan look code-touching to `simplify_inactive` and `security_class_inactive` alike. The verb publishes `mutation_count`, `read_intent_count`, and `unannotated_count` so a *filtered* declaration stays distinguishable from a *small* one; see [`manage-references/SKILL.md`](../../manage-references/SKILL.md) § sync-affected-files for the partition rules.

**It is re-derived, not frozen.** The declaration is refreshed by re-running `sync-affected-files` at every point a later consumer depends on it being current — before `phase-4-plan` § Step 7b composes the manifest, and again on the `phase-6-finalize` loop-back — so scope that appeared after phase-3 reaches the composer instead of leaving it reading an outline-time snapshot. The refresh is a **set union**, so a re-derivation never removes a path already recorded. It is still not a record: the union tracks what the outline *declares*, and a plan that widens its footprint in the worktree without amending its outline still leaves the declaration behind the truth. Approval of a scope change is not the same event as declaring it, so a declared-surface figure can under-count a fully-approved change.

The authoritative record of the touched footprint is `live_footprint` — derived on demand from the worktree (`{base}...HEAD` ∪ porcelain). Any decision that needs the *real* footprint MUST read `live_footprint`, never a declared-surface count. This is exactly why `security_class_inactive` drops its step only when `affected_files_count == 0` **AND** the live footprint is resolvable-and-empty, and why the retrospective footprint checks (`check-manifest-consistency`, `check-routing-decisions`) evaluate against the realized diff rather than the declaration.

A gate MAY consult a declared-surface input as a **pre-filter hint** — a cheap, pre-worktree signal available before the footprint is resolvable — but it MUST NOT treat the declaration as ground truth for what changed. Re-deriving the footprint independently inside each consumer is **not** the remedy: that multiplies the source of truth, which is the failure mode one level up. There is one record — `live_footprint` — and one declaration — the affected-files inputs; a consumer picks the one its decision actually needs and never mistakes the second for the first.

**One sanctioned exception: `simplify_inactive`.** `_apply_code_step_inactive` drops `finalize-step-simplify` on `affected_files_count == 0` alone, with no live-footprint leg — a declared-surface count deciding a drop, which is precisely what the paragraph above forbids. It is named here as an exception rather than left to be discovered, because an unlisted deviation from a rule that claims universality is the silent-subtraction failure this document exists to prevent. The reason: this gate runs at `phase-4-plan` compose, before `phase-5-execute` Step 2.5 materialises the worktree, so `live_footprint` is `None` — unresolvable — for every plan that reaches it, and a leg that can only ever read "no evidence" adds nothing to the decision. Its sibling `_apply_security_class_inactive` does consult the footprint and requires BOTH legs, which is what the general rule looks like when the footprint is available. The exception is scoped to this one gate and this one step; no other gate may read a declared-surface count as a record.

### change_type scope reconciliation

`change_type` is meaningful at **two different scopes**, and one word carried both:

- **PLAN scope** — the plan's single, settled classification at `status.metadata.change_type`, written at high confidence by `manage-status:change-type-heuristic` during outline and read back by planning-lane routing and the classification-validation gate. This is the scope the composer needs, because every change-type-gated decision below (Rule 1's `early_terminate`, Rule 4's tests-only shape, the `surgical_{bug_fix,tech_debt}` rows, and the `simplify_inactive` pre-filter) is a **plan-wide** decision.
- **DELIVERABLE scope** — a single deliverable's local kind, one per deliverable in `solution_outline.md`. `phase-4-plan` historically forwarded the **first** deliverable's `change_type` into `compose`, so a plan opening with a read-only discovery deliverable forwarded `verification` however much production code its later deliverables mutated — silently narrowing verification for the whole plan.

The composer reconciles the two before any row or pre-filter runs. The supplied `--plan-change-type` value is validated against the enum, then compared to the settled classification:

- **Settled classification present and it disagrees with the supplied value** → compose refuses with `change_type_scope_conflict`, naming BOTH values (`settled_change_type`, `supplied_change_type`) so the caller need not guess which side is wrong. No manifest is written. The settled classification is **authoritative** — a deliverable's local kind must never override the plan's settled classification.
- **Settled classification present and it agrees** → the settled (PLAN) value drives every decision below.
- **No settled classification** (an unclassified plan, or a `status.json` with no `change_type`) → the supplied value stands alone, so the plan still composes. This is the control that keeps the reconciliation from blocking every unclassified plan.

The value actually consumed by the rows and pre-filters is the **effective** change type: the settled classification when present, else the supplied value. The compose result records `change_type_scope` (`settled` | `supplied`), `effective_change_type`, `settled_change_type`, and `supplied_change_type`, and a `decision.log` line names the scope and value used — so the narrowing decision carries its input and can be audited afterward.

The canonical caller (`phase-4-plan` Step 7b) forwards the settled classification when one exists, falling back to the first deliverable's `change_type` only for an unclassified plan; the reconciliation is the guard that catches any caller that forwards the wrong scope.

### Per-task quality gate stamp reconciliation

The per-task quality gate stamp composes deterministically with the change-type scope above: the **effective** change type (settled when present, else supplied) drives both the six-row matrix narrowing and the per-deliverable gate synthesis, so one classification governs the whole `phase_5.verification_steps` list. Request plus project gates compose into the same bare `verify:{canonical}` stamp shape — de-duped, boundary-normalized, frontmatter-ordered — rather than a parallel surface, and the `change_type_scope_conflict` refusal guards the stamp exactly as it guards the matrix: a deliverable-scoped value that contradicts the settled classification composes nothing. Phase 5 enforces the stamped list verbatim; no per-deliverable logic re-derives it at execute time.

## Phase-aware step source

The composer reads each phase's candidate step list from `marshal.json` via `_read_marshal_phase_steps(phase_key)`. The list-field name read under the phase block is **phase-aware** (resolved by `_marshal_steps_field`):

| Phase key | marshal.json list-field |
|-----------|-------------------------|
| `phase-5-execute` | `verification_steps` |
| `phase-6-finalize` (and any other phase) | `steps` |

The phase-5 block stores its verification step list under `verification_steps` (renamed from the generic `steps` so the phase-5 list is self-describing and distinct from phase-6's finalize `steps`). For backward compatibility with project `marshal.json` files that have not yet migrated the phase-5 block, the reader falls back to the generic `steps` key when `verification_steps` is absent.

## Outputs

For each rule the composer emits:

- `phase_5.early_terminate` — bool. When `true`, Phase 5 transitions directly to Phase 6 without running tasks.
- `phase_5.verification_steps` — ordered list[string] subset of `phase_5_candidates`.
- `phase_6.steps` — ordered list[string] subset of `phase_6_candidates`.

The `compose` **result** (the TOON the caller reads back — distinct from the persisted manifest body) additionally reports each narrowing site's outcome so the caller can surface it. A site that can drop more than one step reports a `{step, reason}` **record list**, never a bare boolean — a boolean cannot name *which* step went or *why*, and every silent-subtraction defect in this composer's history began as an unnamed drop. A single-step gate may report a boolean because the step it names is fixed:

- `commit_push_dropped` — list of `{step, reason}`, one record per step the `commit_push_disabled` pre-filter dropped (`push` plus its push-only gates; empty when none).
- `pre_push_quality_gate_omitted` — bool. `true` only on a positive `not_necessary` build verdict, the one answer that licenses dropping the fixed step this gate names.
- `build_verdict_decision` — the build verdict's `decision` verbatim (`build` / `not_necessary` / `unknown`), or absent when the gate did not evaluate because the step was already gone. Reported alongside the boolean so an `unknown` verdict — which KEEPS the gate — is distinguishable from a `build` verdict.
- `simplify_omitted` — bool. Single-step gate over the fixed `finalize-step-simplify`.
- `security_class_omitted` — list of `{step, reason}`, one record per security-class step the `security_class_inactive` pre-filter dropped (empty when none). A record list rather than a boolean because the population is metadata-derived. `phase-4-plan` Step 7b surfaces each entry in its phase return.
- `scope_gated_finalize_dropped` / `scope_gated_finalize_immune` — the scope gate's per-step subtraction and retention lists. Both are **bare step-id lists**; each entry's reason is readable only on the paired `[STATUS]` decision-log line. Registered under *Known conformance gaps* below.
- `unresolved_ask_provider_dropped` — the unresolved-ask infra elements dropped for an absent provider. A **bare step-id list**, same gap.
- `terminal_emission_dropped` — the terminal-emission step the orchestration gate dropped. Emitted as a **bare step-id list**; the gate composes a per-record reason that the compose-result projection discards, so the reason is readable only on the paired `[STATUS]` decision-log line. Same gap.
- `ceremony_finalize_forced_out` / `ceremony_finalize_forced_in` — the ceremony gate's `never`-forced removals and `always`-forced additions. Both are **bare step-id lists** projected from `{gate, step}` records; only the `forced_out` direction is a removal, and it is registered under *Known conformance gaps* below.
- `decision_matrix_dropped` — list of `{step, reason}`, one record per candidate the FIRING matrix row removed, naming the rule that removed it. Empty for the default row, which narrows nothing.
- `lane_dropped` — list of `{step, reason}`, one record per element the execution-profile lane resolution dropped, each naming the element's effective tier and the posture cutoff that removed it.

## The `execution_log` Section (record-step)

The `execution_log[]` section is a runtime append log that is **separate from the decision matrix** — `compose` never reads or writes it. It is populated exclusively by the `record-step` subcommand, one row appended per invocation, capturing per-step execution outcome plus token attribution into the manifest. This makes per-step execution metadata loggable per-plan deterministically rather than relying on the fragile orchestrator `<usage>`-forwarding boundary call.

**Section shape** — the worked example lives in [`../SKILL.md`](../SKILL.md) § Storage Location, whose three-row form contrasts a measured `0` against the `unmeasured` token; [manifest-schema.md](manifest-schema.md) § `execution_log[]` carries the schema. Read it in one of those two rather than from a third copy here: a worked example duplicated across contract sources of one skill drifts cell-by-cell, and this document already had one round of that.

**Row fields:**

| Field | Type | Description |
|-------|------|-------------|
| `step_id` | string | The dispatched step identifier (a phase-5 verification step ID or a phase-6 finalize step ID). |
| `phase` | enum | `5-execute` or `6-finalize` — the phase the step ran in. |
| `outcome` | enum | One of `VALID_RECORD_OUTCOMES`. Which situation each value means is tabulated in [manifest-schema.md](manifest-schema.md) — read it there rather than from a second enumeration here. |
| `total_tokens` | three-state | See [manifest-schema.md](manifest-schema.md) § the three token-attribution columns. |
| `tool_uses` | three-state | As `total_tokens`. |
| `duration_ms` | three-state | As `total_tokens`. |
| `timestamp` | string | ISO-8601 UTC timestamp generated at record time (`datetime.now(UTC).isoformat()`). |

**Record-step contract:**

- The manifest MUST already exist (composed at `phase-4-plan` Step 8b). `record-step` against a missing manifest returns `file_not_found` — it never composes a fresh manifest.
- Each call appends **exactly one** row. `execution_log[]` is an ordered append log, NOT a keyed map — re-invocation with the same `step_id` appends another row, so every dispatch attempt of a step is recorded (a step that runs, errors, then re-runs produces three rows in order).
- The token-attribution triple has **no** `0` default: omitting a flag records the `unmeasured` token, never a fabricated zero. A measured zero and an omitted column are different facts and must stay distinguishable — see [manifest-schema.md](manifest-schema.md) § the three token-attribution columns for the contract and the write-side discriminator.
- Invalid `--phase` (not in `{5-execute, 6-finalize}`) returns `invalid_phase`; an `--outcome` outside `VALID_RECORD_OUTCOMES` returns `invalid_outcome` — both before any manifest read or write.
- One `decision.log` line is emitted per record via the in-process `_emit_decision_log` helper (the same helper the composer uses), so the line lands in the plan's own `logs/decision.log` alongside `execution.toon`:

```text
(plan-marshall:manage-execution-manifest:record-step) Recorded {step_id} phase={phase} outcome={outcome} — total_tokens={N}, tool_uses={N}, duration_ms={N}
```

**Producers:** `phase-5-execute` (per verification step) and `phase-6-finalize` (per finalize step). The composer (`phase-4-plan`) is NOT a producer of `execution_log` — it writes only `phase_5` / `phase_6`.

## Pre-Filters

Before evaluating the six-row matrix below, the composer applies a fixed sequence of pre-filters to the `phase_6_candidates` list. Each pre-filter is independent of the row matrix's change-type / scope / recipe inputs, so modeling them as pre-filters keeps the six-row matrix orthogonal and lets the composer emit dedicated `decision.log` entries per fired pre-filter.

### Every subtraction is reported

**Normative.** Every site in this composer that can remove a step from a candidate list — pre-filter, matrix row, post-matrix transform alike — MUST report each removal individually, in ONE shape:

- a `{step, reason}` record per removed step, surfaced in the `compose` result, and
- one `[STATUS]` `decision.log` line per removed step, naming the site, the step, and the step's own reason.

Three consequences are binding rather than stylistic. **One line per step, never an aggregate**: a single line naming a list is not a per-drop record, and a multi-step gate that emits one line leaves the other steps vanishing unnamed. **The reason is the site's own**, never a hardcoded string composed by the emitter — a fixed string can state a reason the site did not give. **A retention that a gate deliberated over is reported too** (the `scope_gated_finalize` immunity line), because a step surviving a gate that named it is otherwise indistinguishable from a gate that never ran.

The `security_class_inactive` gate below is the reference implementation of this convention; every other site reuses its shape verbatim rather than inventing a second one.

**Known conformance gaps.** The rule above is normative, and the sites below do not yet satisfy its FIRST clause — each emits its `decision.log` line but surfaces no `{step, reason}` record in the `compose` result. They are named here rather than left to be discovered, because an unlisted exception to a rule that claims universality is exactly the silent subtraction this section exists to prevent. The set is derived from `cmd_compose`'s return dict — every field there that names a removed (or deliberately retained) step and is not a record list:

*Phase-5 sites* — neither appears in the Outputs enumeration above at all:

- `canonical_verify_inactive` — drops a `phase_5.verification_steps` entry.
- the domain-seeded verify-step resolvability filter — same.

*Phase-6 sites* — each IS in the Outputs enumeration, as a **bare step-id list**:

- `scope_gated_finalize` — both `scope_gated_finalize_dropped` and the `scope_gated_finalize_immune` retention (the third clause's deliberated-retention case).
- `unresolved_ask_provider_drop` — `unresolved_ask_provider_dropped`.
- `terminal_emission_orchestration_gate` — `terminal_emission_dropped`. The gate composes a per-record reason and the compose-result projection discards it, so the reason survives only on the log line.
- `ceremony_finalize_selection`, `never` direction — `ceremony_finalize_forced_out`, likewise projected from records that carry the deciding gate.

The pre-filters run in this order:

1. **`commit_push_disabled`** — drops `push`, `pre-push-quality-gate`, `functional-review` AND `code-review` when no push will occur, reporting one record per dropped step.
2. **`pre_push_quality_gate_inactive`** — drops `pre-push-quality-gate` ONLY on a positive `not_necessary` build verdict. An `unknown` verdict keeps the step.
3. **`simplify_inactive`** — drops `finalize-step-simplify` when `change_type ∉ {feature, bug_fix, tech_debt, enhancement}` OR `affected_files_count == 0`.
3b. **`security_class_inactive`** — drops a **security-class** step (any candidate whose source doc declares `persona: persona-security-expert`) only when `affected_files_count == 0` **AND** the live footprint is resolvable-and-empty. It shares no helper and no gate with `simplify_inactive`: there is no `change_type` leg, so the gate fails toward inclusion. An UNRESOLVABLE footprint is no evidence and keeps the step.
4. **`scope_gated_finalize`** — drops heavyweight phase-6 review/audit steps by `scope_estimate`: `surgical` drops `plan-retrospective`, `functional-review`, `code-review` and `plugin-doctor`; `single_module` drops only `plan-retrospective`. A step declaring an explicit non-`standard` per-element `lane` override — in EITHER declaration channel — is immune and is never dropped here.
5. **`unresolved_ask_provider_drop`** — drops an UNRESOLVED `lane: ask` infra element (`plan-marshall:automatic-review` / `default:sonar-roundtrip`) when its corresponding provider is genuinely absent (no CI provider for `automatic-review`; no Sonar provider for `sonar-roundtrip`). A resolved ask (`off`/`standard`/`full`) and a provider-configured ask both survive. Documented in its own subsection below.

Each row that emits a Phase 6 list (whether by intersection, subtraction, or pass-through) operates on the already-filtered candidate list, so the resulting `phase_6.steps` will never contain a step removed by any pre-filter that ran before the row matrix.

After the six-row matrix runs, three post-matrix transforms inspect the matrix output before the manifest is persisted, in this order:

1. **`ceremony_finalize_selection`** — applies the `plan.phase-6-finalize` ceremony gates (`functional_review` / `code_review` / `qgate` / `simplify` / `security_audit`), each derived from its owning step's per-element `lane` override (`off→never`, `minimal→always`, `standard/absent→auto`), to the final `phase_6.steps`, forcing each gate's step in (`always`), out (`never`), or deferring (`auto`) — never re-adding a push-only step when `commit_and_push` is false. It NEVER touches `plan-marshall:automatic-review`. Documented in its own subsection below.
2. **Execution-profile lane resolution** — applies the `minimal ⊏ standard ⊏ full` posture cutoff from `status.metadata.execution_profile` to the lane-participating steps, dropping every element whose effective tier exceeds the posture. `plan-marshall:automatic-review` participates in this pass like any other lane element — its keep/drop is governed purely by its configured `lane` and lane tier, with no separate downstream force-add guard. Documented in its own subsection below.
3. **`frontmatter_order_sort`** — reorders the final `phase_6.steps` into ascending frontmatter `order` (stable sort via `_sort_steps_by_frontmatter_order`; order-unresolvable entries stay pinned at their original index), so `archive-plan` (terminus order 1100) is the terminal barrier regardless of seed order. This sort is the sole ordering authority — `plan-marshall:automatic-review` (order 30) is placed deterministically before the plan-mutating tail by its frontmatter order, so no separate placement validator is needed. Documented in its own subsection below.

The sort is asserted by the [`phase_6_order_violation`](#post-compose-assertion-phase_6_order_violation) gate, which fails the compose when the sorted list is not verifiably ascending.

### Pre-Filter: `commit_push_disabled`

**Condition**: `commit_and_push == false`.

**A value that cannot be read applies the same drop.** The documented default (`true`) is the answer for an ABSENT key only. A present `commit_and_push` that is neither a bool nor a `true`/`false` string is a FAILED read, and so is a present `plan` or `phase-5-execute` block that is not an object: `reconcile --apply` applies this pre-filter's floor, refusing to backfill any of the four steps and naming the stored value or block in its refusal. Compose refuses a SUPPLIED value that is not boolean-shaped (`invalid_commit_and_push`), so the step that reads the stored value — `phase-4-plan` Step 7b — always forwards it: the read merges the documented defaults, so an absent key already reads `true`, and omitting the flag would hand the plan that default over a value nobody could read. A `true`/`false` string is forwarded in its trimmed, lower-cased form, the spelling this reader normalizes to, so the two paths agree; anything else is forwarded as read and compose refuses it. Reading a malformed value as the default is the direction the floor exists to block.

**Effect**: `push`, `pre-push-quality-gate`, `functional-review` AND `code-review` are all removed from `phase_6_candidates` before the rows are evaluated. The pre-filter removes the pre-push gating steps because they are meaningless without a downstream push — they exist solely to gate code that will be sent to remote CI. **This drop is final**: the later `ceremony_finalize_selection` transform takes `commit_and_push` and refuses to re-insert any of the four however a gate is forced ("no push" always wins), so no gate value can hand a local-only plan a push-only step.

**Why a pre-filter (not an eighth row)**: `commit_and_push` is configuration known at outline time and is orthogonal to the row matrix's change-type / scope / recipe inputs. A row would have to either short-circuit (and re-implement the six rows' Phase 5 logic) or duplicate the filter into every row. Modeling it as a pre-filter keeps the six-row matrix unchanged and lets the composer emit one extra `decision.log` entry naming the omission.

**Decision log lines** (one per dropped step, in addition to the row's own log line):

```text
(plan-marshall:manage-execution-manifest:compose) [STATUS] commit_push_disabled — dropped {step} from phase_6.steps: commit_and_push is disabled — no downstream push exists
```

One line per step, not one for the gate: the gate drops several steps, and a single line naming only `push` left the gates vanishing unnamed.

**Compose-result field**: `commit_push_dropped` — a list of `{step, reason}` records, one per dropped step (empty when the gate did not fire).

When `commit_and_push == true` (or absent — the default is `true`), the pre-filter is a no-op and emits no log entry.

**The same drop binds `reconcile --apply`'s backfill.** `reconcile` reads the plan-level `commit_and_push` from live config before it adds a candidate the frozen manifest lacks; on a local-only plan a push-only candidate is refused, the refusal is logged (`commit_push_disabled — refused to backfill {step}`), and the result reports it in `backfill_refused` beside the `commit_and_push` value it read. A candidate that entered live config after compose is still a push-only step, so "no push" wins there for the same reason it wins at compose time.

### Pre-Filter: `pre_push_quality_gate_inactive`

**Condition**: the `build-decision` verdict is exactly `not_necessary`. The pre-filter is a **verdict consumer** — it does not compute build necessity. It asks the command-free build-necessity question through the single authority (`extension_base.should_execute_build`, exposed as the `manage-config build-decision` verb) and branches on the returned `decision`. The predicate behind that verdict, its reasons, and the matcher it uses are owned by the authority, not restated here; see [ADR-004](../../../../../../doc/adr/004-The_file-to-build_contract_is_owned_by_build-system_extensions_not_languagecontent_domains.adoc) § "Amendment: `build-decision` is the sole build/no-build authority".

**The verdict has three values, and only one of them drops the step:**

| Verdict | Effect | Why |
|---------|--------|-----|
| `not_necessary` | **drops** `pre-push-quality-gate` | The positive answer: nothing in this footprint needs building, so the gate has nothing to gate. |
| `unknown` | **keeps** the step, and emits a `[STATUS]` line | The footprint is UNRESOLVABLE — no evidence either way. This is the normal state at `phase-4-plan` compose, before `phase-5-execute` Step 2.5 materialises the worktree. |
| `build` | keeps the step | A build is needed; the gate applies. |

Failing toward inclusion on `unknown` is required by two settled decisions, not chosen for caution. [ADR-009](../../../../../../doc/adr/009-Status_reporting_fails_closed_with_an_explicit_unknown_state.adoc) forbids reading an unsubstantiated verdict as a positive one. ADR-004 forbids this pre-filter from re-deriving build necessity from any other signal, so it may not invent an empty-footprint rule of its own to fill the gap — it consumes the verdict verbatim and keeps the gate when the verdict cannot substantiate a drop.

**Effect**: on `not_necessary`, `pre-push-quality-gate` is removed from `phase_6_candidates` before the rows are evaluated. When `pre-push-quality-gate` was already removed by `commit_push_disabled`, this pre-filter is a no-op and emits no log entry.

**Why a pre-filter (not an eighth row)**: The verdict it consumes is orthogonal to the change-type / scope / recipe inputs that the six-row matrix consumes. A row would either have to short-circuit and re-implement Phase 5 logic, or duplicate the filter into every row. Keeping it as a pre-filter preserves the six-row matrix verbatim and adds exactly one independent decision-log line.

**Decision log lines** (in addition to the row's own log line and any other pre-filter log line). The reason is the verdict's OWN `reason` text, threaded through from the `build-decision` consult — the emitter never composes one of its own, because a hardcoded string can state a reason the verdict did not give:

```text
(plan-marshall:manage-execution-manifest:compose) [STATUS] pre_push_quality_gate_inactive — dropped pre-push-quality-gate from phase_6.steps: {verdict reason}
(plan-marshall:manage-execution-manifest:compose) [STATUS] pre_push_quality_gate_inactive — kept pre-push-quality-gate on an unknown build verdict: {verdict reason}
```

The second line is the visibility half of the `unknown` branch: without it, "the verdict said build" and "the verdict could not be substantiated" look identical to an operator reading the log.

**Compose-result fields**: `pre_push_quality_gate_omitted` (bool — `true` only on `not_necessary`) and `build_verdict_decision` (the verdict's `decision` verbatim, so `unknown` is distinguishable from `build`).

When the verdict is `build`, the pre-filter is a no-op and emits no log entry; `pre-push-quality-gate` survives into the six-row matrix.

**Evaluation order vs. the six-row matrix**: This pre-filter runs *after* `commit_push_disabled` and *before* every row of the six-row matrix. The pre-filter is therefore observable independently — Row 7 (default), Row 5 (surgical_bug_fix / surgical_tech_debt), and Row 2 (recipe) all see a Phase 6 candidate list that already has `pre-push-quality-gate` removed if either pre-filter fired.

### Pre-Filter: `simplify_inactive`

**Condition**: `change_type ∉ {feature, bug_fix, tech_debt, enhancement}` OR `affected_files_count == 0`.

**Effect**: `finalize-step-simplify` is removed from `phase_6_candidates` before the rows are evaluated. Equivalently — phrased as the activation gate — `default:finalize-step-simplify` lands in `phase_6.steps` **whenever `change_type ∈ {feature, bug_fix, tech_debt, enhancement}` AND `affected_files_count > 0`** (and the step is present in the candidate set). The pre-filter is the subtraction-only expression of that gate: the step is a candidate by default and dropped when the gate fails, matching the manifest architecture where rows and pre-filters only ever narrow the candidate list.

**Enum reconciliation**: the source plan phrased the gate in branch-prefix terms `{feature, fix, chore}`. The manifest's `change_type` vocabulary (see Inputs table) uses `feature` / `bug_fix` / `tech_debt` / `enhancement`. The mapping is explicit: branch-prefix `fix` → `change_type: bug_fix`, branch-prefix `chore` → `change_type: tech_debt`, `feature` → `feature` unchanged. `enhancement` has no branch prefix of its own but is code-touching by definition — it names a change to existing production behaviour, so there is always a change surface to simplify or audit. The gate is therefore `change_type ∈ {feature, bug_fix, tech_debt, enhancement}` — the four code-touching change types — excluding `analysis` and `verification`, which produce no code.

**Why a pre-filter (not an eighth row)**: Activation depends only on `change_type` and `affected_files_count` and uses no language detection — it is domain-agnostic by construction (the cognitive simplification pass applies to any code or doc change in scope). The gate is orthogonal to the scope / recipe inputs the six-row matrix consumes, and expressing it as a pre-filter keeps the six-row matrix unchanged.

**Decision log line** (in addition to the row's own log line and any other pre-filter log line):

```text
(plan-marshall:manage-execution-manifest:compose) finalize-step-simplify omitted — change_type={value} affected_files_count={N}
```

When the gate passes (`change_type ∈ {feature, bug_fix, tech_debt, enhancement}` AND `affected_files_count > 0`), the pre-filter is a no-op and emits no log entry; `finalize-step-simplify` survives into the six-row matrix.

**Operator-selected drop surfaces as a lane warning**: when this pre-filter fires over a step the operator's selected posture/lane would have included (and the ceremony `always` gate did not force it back in), the composer additionally appends a `{step, warning}` entry to the `lane_warnings[]` compose result naming the ceremony pre-filter — not the lane — as the remover, so the drop is never silent. The `simplify_omitted` boolean in the compose result remains unchanged.

**Evaluation order vs. the six-row matrix**: This pre-filter runs *after* `pre_push_quality_gate_inactive` and *before* every row of the six-row matrix.

### Pre-Filter: `security_class_inactive`

**Population**: every candidate whose source doc declares the top-level frontmatter scalar `persona: persona-security-expert` — resolved per candidate at compose time, never a hardcoded step-id list. `finalize-step-security-audit` is today's sole member; a future security-class finalize step joins the population by declaring the same persona, with no change here. The tag is an existing discriminator, not one invented for this gate: the structural peer `finalize-step-simplify` declares no `persona` key at all.

**Condition**: `affected_files_count == 0` **AND** the live footprint is resolvable and genuinely empty (`_resolve_footprint(plan_id)` returns `[]`). Either signal being non-empty keeps the step.

Both legs now ask the same question — "is there a change surface?" — because the declared leg counts **modifications only** (see [Declared surface vs. live footprint](#declared-surface-vs-live-footprint--the-affected-files-inputs-are-a-declaration-never-a-record)). A deliverable that merely *reads* a security-sensitive file no longer contributes to `affected_files_count`, so it can no longer hold this gate open on a plan that changes nothing. The drop still requires BOTH legs, so the narrowing costs no real coverage: any plan with something to audit keeps the step through its live footprint.

**An unresolvable footprint keeps the step.** `_resolve_footprint` returns `None` — not `[]` — when the footprint cannot be resolved at all (the worktree is not yet materialised). That is no evidence about the change surface rather than evidence of an empty one, so it keeps the step unconditionally, matching the fail-toward-inclusion discipline the absent `change_type` leg already follows. Only `[]` — a resolvable worktree whose diff is genuinely empty — can contribute to a drop.

**Effect**: every security-class step is removed from `phase_6_candidates` before the rows are evaluated, but only in the genuine zero-change-surface case. Equivalently — phrased as the activation gate — a security-class step lands in `phase_6.steps` **whenever the plan has a declared change surface OR a live one** (and the step is present in the candidate set). The subtraction-only shape matches the manifest architecture where rows and pre-filters only ever narrow the candidate list.

**No `change_type` leg — the gate fails toward inclusion.** This is the load-bearing difference from `simplify_inactive`, and it is deliberate. `change_type` — even reconciled to the plan's settled classification (see [change_type scope reconciliation](#change_type-scope-reconciliation)) — is **orthogonal to the security surface**: a `bug_fix` or `feature` plan can equally touch security-sensitive code, and the change type cannot be re-derived from a footprint at compose time. A proactive security sweep must gate on the change SURFACE, not on the plan's change type, so the change-type leg is absent entirely and an unknown or misleading change shape keeps the step.

**Not a peer of `simplify_inactive`.** The two pre-filters share no helper: `simplify_inactive` delegates to `_apply_code_step_inactive` (the change-shape gate over `_SIMPLIFY_CHANGE_TYPES`), while this one is `_apply_security_class_inactive`, a separate function with a separate condition. `finalize-step-simplify`'s gate keeps its declared-count-only condition, which is the sanctioned exception named in [Declared surface vs. live footprint](#declared-surface-vs-live-footprint--the-affected-files-inputs-are-a-declaration-never-a-record) — the shape below, with a live-footprint leg, is what the general rule requires and is not a description of that gate.

**Why a pre-filter (not an eighth row)**: Activation depends only on the declared and live change surface, orthogonal to the change-type / scope / recipe inputs the six-row matrix consumes. Expressing it as a pre-filter keeps the six-row matrix unchanged.

**Decision log line** (one per dropped step, in addition to the row's own log line and any other pre-filter log line):

```text
(plan-marshall:manage-execution-manifest:compose) [STATUS] security_class_inactive — dropped {step} from phase_6.steps: no declared affected files and empty live footprint
```

The `[STATUS]` prefix marks the line as a status-bearing visibility signal rather than routine bookkeeping, matching the `domain_seeded_step_unresolvable` and unclaimed-path lines.

When the plan has any change surface, the pre-filter is a no-op and emits no log entry; every security-class step survives into the six-row matrix.

**Compose-result field**: `security_class_omitted` — a list of `{step, reason}` records, one per drop (empty when nothing was dropped). It replaces the former `security_audit_omitted` boolean: a bare boolean could not name *which* step was dropped once the population became metadata-derived, nor *why*. `phase-4-plan` Step 7b surfaces each entry in its phase return so the omission reaches the operator instead of resting in `decision.log`.

**Operator-selected drop surfaces as a lane warning**: when this pre-filter fires over a step the operator's selected posture/lane would have included (and the ceremony `always` gate did not force it back in), the composer additionally appends a `{step, warning}` entry to the `lane_warnings[]` compose result naming the ceremony pre-filter — not the lane — as the remover, so the drop is never silent.

**Evaluation order vs. the six-row matrix**: This pre-filter runs immediately *after* `simplify_inactive` and *before* `scope_gated_finalize` and every row of the six-row matrix.

### Pre-Filter: `scope_gated_finalize`

**Condition**: `scope_estimate ∈ {surgical, single_module}`. This is the sole entry condition for the pre-filter.

**Effect**: heavyweight phase-6 review/audit steps are removed from `phase_6_candidates` by scope before the rows are evaluated:

- **`scope_estimate == 'surgical'`** — drops `plan-marshall:plan-retrospective`, functional-review, code-review, and `project:finalize-step-plugin-doctor`. Every bare and prefixed form is matched: for the two built-in reviews this covers `default:functional-review` and `default:code-review` (normalized to their bare forms at intake). The candidate list is `default:`-namespace-normalized at intake, but `project:` / `bundle:skill` prefixes are preserved verbatim.
- **`scope_estimate == 'single_module'`** — drops only `plan-marshall:plan-retrospective`.
- **`scope_estimate ∈ {none, multi_module, broad}`** — no implicit subtraction; the full candidate set survives into the matrix.

**Declared-lane immunity**: membership in a drop set is not sufficient to drop. A step carrying an explicitly declared, non-`standard` per-element `lane` override is **immune** — the scope gate keeps it whatever the `scope_estimate` says. The rule follows from what the two signals are: this gate is IMPLICIT, inferring "you probably do not want this" from the scope estimate, while a `lane` override is the operator stating what they do want. An implicit inference must never silently override an explicit declaration.

**The declaration source is the MERGED map, not marshal alone.** Immunity is resolved from `_read_merged_phase_6_step_map(plan_id)`, which overlays the plan-local `status.metadata.finalize_step_overrides` map onto the project-wide `marshal.json::plan.phase-6-finalize.steps` map — plan-local wins per step key, merged per knob (shallow), so a plan-local `lane` does not erase a marshal-side sibling param on the same step. An operator's answer captured for THIS plan therefore grants immunity exactly as a project-wide declaration does, and appears in the same `scope_gated_finalize_immune` list. Both channels, their identical shape and enum, and the full precedence ordering are the contract-of-record in [`ext-point-lane-element.md`](../../extension-api/standards/ext-point-lane-element.md) § "Per-element override knob" — not restated here.

The merge is deliberately consumed by BOTH per-step readers, not just this one: the peer reader behind the ceremony gates (`_read_step_owned_knob` → `_read_finalize_gates`) reads the same `steps[<step>].lane` field through a different path, and widening only one would let a plan-local declaration grant scope-gate immunity while leaving the ceremony gate deaf to it.

The immunity is load-bearing rather than cosmetic because of WHERE this pre-filter sits. It runs at the candidate-narrowing stage — before `ceremony_finalize_selection` and before the execution-profile lane resolution — and the ceremony `always` transform, the only re-add path, covers exactly the owning steps of the `_CEREMONY_FINALIZE_GATES`. For any step outside them (`plan-marshall:plan-retrospective` is the canonical case) a drop here removes the step from the list the lane pass later walks, so its declared `lane` is **structurally unreachable**, not merely outvoted. `standard` is excluded because it is the defer value: declaring `standard` expresses no override intent and leaves the implicit machinery its say. (`ask` — the unresolved seed — is non-`standard` and so counts as declared here, but it is seeded only on the two infra elements, neither of which belongs to a drop set, so the classification is not load-bearing for this pre-filter; the unresolved-ask case is owned by `unresolved_ask_provider_drop` below.)

`plan-marshall:automatic-review` needs no carve-out of its own under this rule: it is governed purely by its configured `lane` (seeded `ask` → resolved by marshall-steward) and its lane tier, exactly as the general immunity rule provides for every element the operator has spoken for.

**Why a pre-filter (not an eighth row)**: the subtraction depends only on `scope_estimate` and the declared per-element lane, both orthogonal to the change-type / recipe inputs the six-row matrix consumes. Modeling it as a pre-filter keeps the six-row matrix unchanged and is consistent with the composer's "rows and pre-filters only ever narrow the candidate list" architecture. It runs after `simplify_inactive` and before the matrix, so every row sees a candidate list already narrowed by the scope gate.

**Decision log lines** (one per subtraction and one per immunity retention, in addition to the row's own log line and any other pre-filter log line):

```text
(plan-marshall:manage-execution-manifest:compose) scope_gated_finalize subtraction — scope_estimate={value}, dropped {step} from phase_6.steps
(plan-marshall:manage-execution-manifest:compose) scope_gated_finalize immunity — kept {step} despite scope_estimate={value}: the step declares an explicit non-standard lane override, which the implicit scope gate must not silently override
```

The immunity line exists so a retention is as visible as a subtraction — a step surviving a gate that names it is otherwise indistinguishable from a gate that never ran. The composer surfaces both lists as `scope_gated_finalize_dropped` and `scope_gated_finalize_immune` in the `compose` result.

When `scope_estimate ∈ {none, multi_module, broad}`, the pre-filter is a no-op and emits no log entry; the full candidate set survives into the six-row matrix.

**Evaluation order vs. the six-row matrix**: This pre-filter runs *after* `simplify_inactive`, followed by the `unresolved_ask_provider_drop` pre-filter, and *before* every row of the six-row matrix.

### Pre-Filter: `unresolved_ask_provider_drop`

**Type**: Composition-time candidate-narrowing pre-filter (deliverable 6). Runs *after* `scope_gated_finalize` and *before* every row of the six-row matrix, so it only ever narrows the candidate list.

**Condition**: For each of the two infra-dependent adversarial elements (`plan-marshall:automatic-review`, `default:sonar-roundtrip`), the element's EFFECTIVE lane tier is still literally `ask` (the UNRESOLVED case — the seed value is `ask`, and a steward-persisted answer overwrites it to `off`/`standard`/`full`, so an effective tier still equal to `ask` at compose means the operator never answered) AND the corresponding provider is genuinely absent (`_read_ci_provider() is None` for `automatic-review`; `_read_sonar_provider() is None` for `sonar-roundtrip`).

**Effect**: the unresolved-ask infra element whose provider is absent is dropped from `phase_6_candidates`. This closes the sync-defaults-without-steward provenance gap where a materialized-but-unanswered infra element would otherwise reach the finalize pipeline on a project that has no bots / no Sonar. The pre-filter:

- MUST NOT drop a RESOLVED ask — an effective tier of `off`/`standard`/`full` keeps the element (`off` is handled by the later lane-resolution pass; `standard`/`full` keep it per posture).
- MUST NOT drop when the provider IS configured — an `ask` whose provider exists is kept (the operator merely has not answered yet, but the infra is present).
- MUST NOT alter the `off`-override-on-floor-step immunity semantic (a weakening `off` on a `core` / `derived-state` floor element is ignored, not dropped) — that path is owned by the lane-resolution pass and is untouched.

**Why a pre-filter (not a row / post-matrix transform)**: the drop depends only on the per-element lane override and the configured providers, both orthogonal to the change-type / scope / recipe inputs the six-row matrix consumes. Modeling it as a candidate-narrowing pre-filter keeps the six-row matrix unchanged and matches the composer's "rows and pre-filters only ever narrow" architecture.

**Decision log line** (one per drop, in addition to the row's own log line):

```text
(plan-marshall:manage-execution-manifest:compose) unresolved_ask_provider_drop — dropped {step} from phase_6.steps (unresolved lane:ask, provider absent)
```

When neither infra element is an unresolved ask with an absent provider, the pre-filter is a no-op and emits no log entry.

The element-classification rationale (why these two elements seed `lane: ask`, and the steward always-prompt resolution flow) is owned by [`extension-api/standards/ext-point-lane-element.md`](../../extension-api/standards/ext-point-lane-element.md) § "Adversarial infra elements"; this section documents only the composer's pre-filter mechanics.

## Owner-less recognition (no build owner)

Some content is **not** a build-system concern and has **no build-extension owner**. Recognizing it is therefore a generic, extension-agnostic fact owned by the aggregator itself, not a build-extension claim — and no build owner is invented to restore one. That absence of a build owner is authoritative for `build.map` and carries no information for file-role classification; see [ADR-004](../../../../../../doc/adr/004-The_file-to-build_contract_is_owned_by_build-system_extensions_not_languagecontent_domains.adoc) § "Amendment: absence from Axis-B does not imply absence from file-role classification" for the settled boundary.

Three owner-less rules exist, and their **stage ordering relative to the build extensions differs**:

| Rule | Recognized by | Stage | Assigned role |
|------|---------------|-------|---------------|
| Documentation | suffix — `_DOC_SUFFIXES` (`.md` / `.adoc` / `.asciidoc`) | 1 — **before** the build extensions | `documentation` |
| Infrastructure config | family — `_is_infrastructure_config_path` | 3 — **fallback after** the build extensions, over the residual unclaimed set only | `config` |
| Template | suffix — `_TEMPLATE_SUFFIX` (`.template`) via `_is_template_path` | 3b — **fallback after** stage 3, over the still-residual unclaimed set only | delegated from the render target; `production` on the fail-closed terminal |

**Documentation (stage 1).** Before any build-extension iteration, the aggregator tags every path ending in a `_DOC_SUFFIXES` suffix with the `documentation` role and removes it from the set handed to the build extensions. A documentation path is therefore never claimed or contested by a build extension (it is split out before they run), never subject to longest-glob-wins overlap resolution, and never tagged `unknown`. Pre-emptive placement is safe here because no build extension declares a route for a doc suffix.

**Infrastructure config (stage 3).** After the build extensions have claimed what they own, every still-unclaimed path is tested against the infrastructure-config family and, on a match, tagged `config`. The family is anchored on **location** (CI/automation definition trees — `.github/workflows/`, YAML descriptors directly under `.github/`, `.circleci/`; container service-config trees — `docker/`, including nested forms such as `src/main/docker/`; the planning system's tracked architecture-data tree — `.plan/project-architecture/`, every file under it at any depth, with both path segments required so no other file under `.plan/` is a member) or on **basename**. The basename rule is the membership test, not any list of names: a file belongs when an external tool resolves it by a fixed, tool-defined basename, so the name is not the author's to choose and the file is that tool's configuration wherever it sits. Tool groups recognized under it include container orchestration, container lint/scan, review bots (the reviewer descriptors a repository carries at the root — `.pr_agent.toml`, `.coderabbit.yaml|.yml`), and the planning system's own project configuration (`marshal.json`, which plan-marshall resolves by that fixed name). The planning system is thereby recognized twice, by two different anchors: `marshal.json` by basename and the architecture data by location. Membership is deliberately **not** "any `.yml`", and the basename family is **open** — it grows as tools are adopted, which is why no enumeration of it is restated here. The table lives beside `_DOC_SUFFIXES` in `_manifest_core.py`.

**Template (stage 3b).** A `.template` file is a **render source**: it has no build owner of its own, and its role is a property of what it renders INTO, not of where it sits. After stage 3 has settled, every path STILL unclaimed whose basename ends in `_TEMPLATE_SUFFIX` has its render target computed by `_strip_template_suffix` (the trailing suffix removed **exactly once**), and that target is tested against the two owner-less predicates already declared in-process — `_is_documentation_path` first, then `_is_infrastructure_config_path`. The first match assigns its role (`documentation` / `config`) to the ORIGINAL template path.

- **Build extensions are NOT re-consulted for the render target.** There is deliberately no second `classify_paths()` pass over the stripped set. Such a pass would bring its own specificity and alphabetical tie-break semantics, a second aggregation on a hot path, and tests to hold them — for a branch that no render target in the tree can currently reach, since a stripped template path is claimed by nothing. Delegation is confined to the two in-process predicates: two function calls, no new mechanism.
- **Fail-closed terminal.** When neither predicate recognizes the render target, the original path is tagged **`production`** — never `documentation_only`. An unrecognized render target keeps the plan on the code path rather than silently excusing it from verification, and it keeps the path out of `unknown`, which is the blocking bucket the rule exists to clear.
- **The stripped path is a classification key only.** It is never reported in `unclaimed_paths` and never enters the change footprint; only the original template path carries the resolved role. A `foo.template.template` source therefore resolves against `foo.template` — still a template — rather than collapsing both suffixes against the wrong target.

**The never-steal-a-claim invariant.** The infrastructure-config rule is a fallback, never a pre-filter. Running it over the residual unclaimed set — rather than ahead of the build extensions — makes stealing structurally impossible: `build-maven` legitimately claims `src/main/resources/application.yml` as `production`, and a stage-1 placement would strip that path from the extensions' view and silently downgrade a Maven production resource to `config`. This is why the documentation and infrastructure-config rules sit on opposite sides of the build-extension stage; the template rule sits on the same side as infrastructure config, and for the same reason.

No rule ever assigns `test`, and only the template rule's fail-closed terminal assigns `production` — deliberately, because an unrecognized render target must not be excused from verification. No route is added anywhere: `build.map` is byte-identical for every project, and an owner-less path triggers no build gate. The build extensions (`build-pyproject` / `build-maven` / `build-gradle` / `build-npm`) remain the sole source of production / test / config **claims**; the generic rules are the sole source of owner-less recognition. The six-bucket vocabulary is unchanged — `config` never influences the plan-wide bucket, so an infra-only footprint collapses to `documentation_only` and an infra-plus-code footprint keeps the code bucket.

## Overlap resolution policy

When the path union contains a **non-documentation** path claimed by more than one build extension (e.g., two build systems serving the same domain both claim a production source path), the aggregator resolves the conflict via **longest-glob-wins specificity**:

1. For each claiming extension, the aggregator calls `classify_path_specificity(path, role)` — a companion method on `BuildExtensionBase` documented in `extension-api/standards/extension-contract.md`. Each extension returns a non-negative integer score equal to the count of non-wildcard path-segment tokens in the glob that matched `path` for `role`.
2. The extension with the **highest** specificity score wins the path under its declared role.
3. Ties break **alphabetically on the extension's domain key** (`d.get('domain', {}).get('key')`) — deterministic and order-independent.

Order-independence is structural: the aggregator collects every build extension's claims first, then resolves overlaps. Extension load order is irrelevant. Documentation paths never enter this resolution — they are recognized generically (see above) before the build extensions run.

## Unclaimed paths

A **non-documentation, non-infrastructure-config, non-template** path no build extension claims is tagged `unknown` by the aggregator AND surfaces as a `[STATUS]` decision-log warning naming each unclaimed path. Documentation, infrastructure-config, and template paths are never unclaimed — the three generic owner-less rules always recognize them (see [Owner-less recognition (no build owner)](#owner-less-recognition-no-build-owner)), and the template rule's fail-closed terminal guarantees a template path resolves to a role even when its render target is recognized by nobody. Those rules **narrow** the `unknown` population; they do not eliminate the state, and a genuinely undeclared file type still reaches it. The aggregator **never** silently falls back to `documentation_only` for unclaimed code paths. The `unknown` tag forces the plan-wide bucket to `unknown`, which downstream guards (e.g., the `phase-3-outline` File-type classifier section) treat as a hard error requiring user resolution.

**Decision log line** (emitted at most once per compose call when at least one path is unclaimed):

```text
(plan-marshall:manage-execution-manifest:classify) [STATUS] Unclaimed paths tagged unknown: [<list of paths>]
```

The never-silently-drop policy is load-bearing: an unclassified path indicates either a missing build-extension route OR a brand-new file type the project has not yet declared, and silently routing it to `documentation_only` would suppress the holistic Python verification that the path may actually need. Surfacing `unknown` forces the user (or the future Q-Gate finding) to declare the path's role explicitly.

## The classifier / build-decision boundary

The six-bucket classifier above (`_classify_paths_via_extensions`) and the `build-decision` verdict answer **two different questions**, and the six-bucket vocabulary must never be used to re-derive the first:

| | Question answered | Consumed by |
|---|---|---|
| Six-bucket classifier | "which profiles does this deliverable need?" | `profiles[]` assignment at outline / plan time |
| `build-decision` verdict | "does this footprint need a build?" | every build-necessity gate, without exception |

`documentation_only` is a **file-role bucket name**, not a build verdict; a `documentation_only` bucket does not authorize any consumer to conclude that no build is required, and no consumer may substitute a bucket value for the verdict. The single build/no-build authority is settled in [ADR-004](../../../../../../doc/adr/004-The_file-to-build_contract_is_owned_by_build-system_extensions_not_languagecontent_domains.adoc) § "Amendment: `build-decision` is the sole build/no-build authority", which also records the empty-footprint constraint that makes a compose-time consultation of the verdict structurally unsafe.

## plan.phase-6-finalize Selection

**Type**: Composition-time post-matrix transform (NOT a pre-filter). Runs *after* the six-row matrix has produced the final `phase_6.steps` list and *after* `execution_tier` routing, *before* the execution-profile lane resolution.

**Inputs**: the `plan.phase-6-finalize` ceremony gates, each derived from its owning finalize step's per-element `lane` override, read from the MERGED plan-local-over-marshal step map (`_read_merged_phase_6_step_map(plan_id)`) — the same one source the scope gate's declared-lane immunity predicate consults, so a plan-local declaration governs a ceremony gate exactly as a project-wide one does:

Each row's *Derived run decision* cell enumerates the CLOSED `lane` set member-for-member — `off`, `minimal`, `standard`, `full`, `ask`, and absent — so the table and the **Gate resolution** prose below it state the same mapping. A cell that names only some members reads as if the rest were unmapped, in a table whose purpose is to index the whole enum.

| Gate | Owning step (its `lane` override) | Derived run decision |
|------|-----------------------------------|----------------------|
| `functional_review` | `default:functional-review` (the functional review's own setting — decided independently of the code review) | `off→never` \| `minimal→always` \| `standard`/`full`/`ask`/absent→`auto` (default) |
| `code_review` | `default:code-review` (the code review's own setting — decided independently of the functional review, so turning either review off leaves the other selected) | `off→never` \| `minimal→always` \| `standard`/`full`/`ask`/absent→`auto` (default) |
| `qgate` | `default:pre-push-quality-gate` (finalize blocking-findings re-capture) | `off→never` \| `minimal→always` \| `standard`/`full`/`ask`/absent→`auto` (default) |
| `simplify` | `default:finalize-step-simplify` (holistic post-implementation simplification sweep) | `off→never` \| `minimal→always` \| `standard`/`full`/`ask`/absent→`auto` (default) |
| `security_audit` | `default:finalize-step-security-audit` (proactive security sweep) | `off→never` \| `minimal→always` \| `standard`/`full`/`ask`/absent→`auto` (default) |

**Gate resolution**: each gate's run decision is derived from its owning step's per-element `lane` override (`steps[<owner>].lane`), read via `_read_finalize_gates(plan_id)` → `_read_step_owned_knob(owner, knob, plan_id)`. That reader and the lane-override reader behind the scope gate's immunity predicate are a symmetric pair over the same field, so both consume the merged map — widening only one would let a plan-local `lane` grant scope-gate immunity while leaving the ceremony gate deaf to it. The `lane` value maps to the ceremony run-at-all decision the transform consumes: `off` → `never` (force out), `minimal` → `always` (force in), and every other value (`standard` / `full` / `ask` / absent) → `auto` (defer to the pre-filter machinery). There is no flat phase-level `qgate` sibling and no step-owned run-at-all param — every ceremony gate rides the same per-element `lane` override channel the other lane elements use.

**Effect** (per gate, against the matrix-produced `phase_6.steps`):

- **`never`** — every match-set form of the gate's step (bare and `project:`-prefixed) is removed from `phase_6.steps`. A no-op when already absent. The composer applies the resolved value directly.
- **`always`** — the gate's canonical step is ensured present, inserted before the plan-mutating tail (`archive-plan` / `record-metrics` / `branch-cleanup` / `plan-marshall:plan-retrospective`) when absent. A no-op when any match-set form is already present. `always` is the only path that RE-ADDS a step a pre-filter already dropped — that is the point: an operator-set `always` overrides the implicit gate. For `functional_review` / `code_review` / `qgate` the overridden pre-filter is `scope_gated_finalize`; for `simplify` it is `simplify_inactive`; for `security_audit` it is `security_class_inactive`.

  **"No push" always wins.** The one drop `always` never undoes is `commit_push_disabled`'s. The transform takes `commit_and_push` and, when it is `false`, refuses to insert any member of `_COMMIT_PUSH_DROP_STEPS` — `pre-push-quality-gate`, `functional-review`, `code-review` and `push` — whatever the gate value says. The guard binds exactly the steps the transform can add: `push` owns no ceremony gate, so the other three are the reachable cases, and no step outside the four is affected. The pre-filter ran earlier in the same compose, so without this guard an operator-set `always` would hand a local-only plan a push-only step it cannot run.

  Note that `always` is a much weaker requirement for `security_audit` than it used to be: `security_class_inactive` drops the step only when the plan has no change surface at all, so on any plan with something to audit there is nothing for `always` to undo.

  It is not, however, the only way an operator declaration survives an implicit gate. `scope_gated_finalize`'s declared-lane immunity keeps a step with an explicit non-`standard` `lane` — declared in EITHER channel — from being dropped at all: a distinct mechanism (prevent the drop) from this one (undo the drop), and the only mechanism available to the steps this transform does not cover. The distinction matters because this gate map holds exactly the ceremony steps: for any other step, such as `plan-marshall:plan-retrospective`, no re-add route exists, so immunity at the scope gate is what makes its declared lane reachable.
- **`auto`** (the default) — defer to the existing decision machinery already applied before this transform. For `functional_review` / `code_review` / `qgate` that is the `scope_gated_finalize` pre-filter and the six-row matrix; for `simplify` it is the `simplify_inactive` pre-filter (dropping the step when `change_type ∉ {feature, bug_fix, tech_debt, enhancement}` OR `affected_files_count == 0`); for `security_audit` it is the `security_class_inactive` pre-filter (dropping the step only when `affected_files_count == 0` AND the live footprint is resolvable-and-empty). No-op in every case.

**The deliberate `plan-marshall:automatic-review` carve-out**: this transform's gate map contains only the ceremony finalize steps (`default:functional-review`, `default:code-review`, `pre-push-quality-gate`, `finalize-step-simplify`, `finalize-step-security-audit`). It NEVER adds or drops `plan-marshall:automatic-review`, whose presence is governed purely by its configured `lane` and lane tier through the execution-profile lane-resolution pass — there is no separate force-add guard. Keeping the ceremony transform's gate map to exactly the ceremony steps structurally guarantees `plan-marshall:automatic-review` is never force-added or force-dropped by this transform.

**Why a post-matrix transform (not a pre-filter)**: `always` must be able to re-add a step that `scope_gated_finalize` removed before the matrix ran. A pre-filter runs before the matrix, so it cannot express force-include against a subtraction the scope gate already applied. Running after the matrix lets the transform see the final list and override both the scope gate and any row-level narrowing.

**Decision log line** (one per forced change, in addition to the row's own log line and any pre-filter log lines):

```text
(plan-marshall:manage-execution-manifest:compose) ceremony_finalize selection — finalize.{gate}={value}, {added|dropped} {step} {to|from} phase_6.steps
```

When every gate resolves to `auto` (the default), the transform is a no-op and emits no log entry.

**Cross-reference**: the per-element `lane` override schema and the finalize ceremony gates' mapping onto it are owned by [`manage-config/standards/data-model.md`](../../manage-config/standards/data-model.md) § phase-6-finalize and [`extension-api/standards/ext-point-lane-element.md`](../../extension-api/standards/ext-point-lane-element.md) — this section documents only how the composer consumes the finalize gates. Do not restate the schema here.

## Execution-profile lane resolution

**Type**: Composition-time post-matrix transform (NOT a pre-filter). Runs *after* the six-row matrix, the change-type / scope pre-filters, and `ceremony_finalize_selection` have produced the final `phase_6.steps`, and *before* the frontmatter-order sort.

**Posture source**: `status.metadata.execution_profile`, one of `minimal` / `standard` / `full`. An absent or invalid value resolves to `full`, which is a no-op — every plan that never chose a posture composes exactly as it did before the lane mechanism existed (the back-compat default).

**Contract ownership**: the closed `lane.class` enum (`derived-state` / `core` / `adversarial` / `prunable`), the class→default-tier table, the resolution lattice `minimal ⊏ standard ⊏ full`, the per-element override vocabulary (`off | minimal | standard | full | ask`), and the `cost_size` binding are owned by [`extension-api/standards/ext-point-lane-element.md`](../../extension-api/standards/ext-point-lane-element.md). This section documents only how the composer consumes them. Do not restate the enums here.

**Declaration source — the MERGED map, and the second warning sink.** The per-element `lane` override is resolved from `_read_merged_phase_6_step_map(plan_id)` — the plan-local `status.metadata.finalize_step_overrides` map overlaid on the project-wide `marshal.json` map, plan-local winning per step key and merged per knob — never from marshal.json alone, so a plan-scoped answer reaches this pass exactly as the project-wide one does.

The neutralization warning this pass produces has a SECOND consumer beside the decision log: `lanes preview` reads the same `(step, warning)` list — the declaration-neutralisation texts fill the `reason` column of its declared-vs-effective `lane_report[]`, and the required-step immunity texts decide which rows its `kept_by_criteria` BOOLEAN marks `true` (the text itself stays out of the payload: that column is a boolean, and a consumer that wants the criterion reads the compose result's `lane_warnings`) — so the text an operator reads at rest is the composer's own, not a paraphrase, and a keep of the CUTOFF is never reported as a neutralisation of a DECLARATION. Note what that implies about the `full` posture: the pass short-circuits there and resolves nothing, so **under `full` no override binds through this pass and no warning is produced**. `lanes preview` therefore resolves each element's effective lane PER STEP rather than reading it off a posture pass — a report sourced from the pass would describe every full-posture element as unexamined.

**Per-element resolution**: for each step in `phase_6.steps` the composer resolves the element's `lane:` frontmatter block (built-in steps via the standards / workflow doc; `project:` steps via the project-local `{bare}/SKILL.md`). It then resolves the effective tier — per-element override ▸ declared `lane.tier` ▸ class default — and keeps the element iff `effective_tier ⊑ posture`:

- `minimal` keeps only the tier-`minimal` floor (`core` / `derived-state`, plus the `minimal`-deviated `lessons-housekeeping` — `lessons-capture` is `prunable` at the class-default `standard` tier and deviates from it in neither direction, so it is not a floor member);
- `standard` additionally keeps tier-`standard` elements and drops tier-`full` ones (`security-audit`, `plan-retrospective`);
- `full` keeps everything.

An element with no `lane:` block is not lane-participating and is always kept. An `off` override on an `adversarial` / `prunable` element drops it cleanly (a real opt-out). An `off` override on a `derived-state` / `core` floor element is **immune** — it is ignored, the element is KEPT at its class-default tier, and an informational note records that the weakening override was neutralized (the lane-selection design §5 — `minimal` must never drop required derived state, so the correctness floor cannot be weakened away). An `ask` effective tier keeps the element at compose time (the `phase-1-init` dialogue owns the per-element prompt).

**Required-step immunity (`criteria_state`)**: the cutoff is a broad-brush projection, so a step the plan's own success criteria or Done-when text requires is immune to it. Before the pass runs, `compose` reads the plan's criteria through `_manifest_criteria.plan_criteria` — the frozen snapshot the outline phase writes at approval (`work/criteria-snapshot.json`: every outline deliverable's success criteria, the request's Done-when clauses, and every spec deliverable's own Done-when clause), read through the solution-outline criteria-snapshot seam and never the live outline. A step is matched by its **registered step identity** — its canonical manifest id, that id's own skill-name segment (`plan-retrospective` for `plan-marshall:plan-retrospective`), and the `name` scalar its source doc declares (a `bundle:skill` step has no project-local source, so that leg drops out) — as a whole case-insensitive token, never a substring or a free-text variant of the element's description. A named step the cutoff would drop is kept, and the neutralisation is reported on the same `lane_warnings` channel and in the same "neutralised, kept at the class-default tier" vocabulary as the floor immunity above: one resolver honouring an additional cause, not a second resolution pass. The message names the class-default tier as the DECISION BASIS; the manifest carries step ids only, so no tier is assigned at execution time. A criterion that names an already-kept step records nothing, because no drop was neutralised. An explicit `off` opt-out is never overturned — the immunity's subject is the posture cutoff, not the operator's stored decision.

**Unreadable criteria fail closed**: `criteria_state` is the reader's answer. `absent` (no snapshot, or a snapshot that froze no criteria) and `unreadable` (the artifact does not parse, or its freeze refuses it as `tampered` / `deleted`) both keep every step the posture would drop, one warning per kept step naming the state — "unreadable" is not "names nothing", and a required gate must not be absent while the plan proceeds. `readable` lets the cutoff prune. `not_applied` means the pass consulted no criteria: the `full` posture (under which the pass drops nothing) and a plan-less `lanes preview`. `lanes preview` applies the same keep when a plan id supplies readable criteria and reports the same `criteria_state`; with `absent` / `unreadable` criteria it shows the configuration projection, and its drops are an upper bound because compose fails closed. Its `lane_report[]` carries the keep as its own `kept_by_criteria` column — true only when the immunity actually kept the step against a cutoff drop, never for a criterion that merely mentions a step no posture drops or one the operator opted out with `off` — and never as `reason`, which describes a neutralised DECLARATION and would otherwise flip `binds` for a setting that is in force.

**Unmet criterion**: when the membership of the list is final, `compose` looks once at every configured step that carries an explicit `off` and is not in the list. If a plan criterion names the step (by the identity rule above), one `lane_warnings` entry names the step, the `off` and the criterion, and the step stays out: the operator's `off` outranks the criterion. The check does not depend on the pass that removed the step, because a ceremony gate turns `off` into `never` before this pass runs, under the `full` posture too. It therefore reads the criteria under every posture, while `criteria_state` keeps describing the lane pass alone.

- A step that is in the list although it is `off` — an immune floor step, or under `full` a step that no ceremony gate owns — gets no entry.
- Several criteria that name one step give one entry, with the first of them.
- `absent` criteria give no entry, because nothing names a step before the freeze. `unreadable` criteria give each such step an entry which says that it could not be checked.
- `lanes preview` does not run the check. The `off` is in force there: `binds` is `true`, `reason` is empty and `kept_by_criteria` is `false`.

**`plan-marshall:automatic-review` is governed purely by its lane**: this pass resolves `plan-marshall:automatic-review` exactly like any other adversarial lane element — kept iff its effective tier ⊑ posture, with its per-element `marshal.json` `lane` override taking precedence over the class default. There is no separate downstream force-add guard that re-asserts it: a `minimal` posture that drops it, or an `off` override, is honored as the operator's decision. **The q-gate is never a phase-6 finalize step, so the lane pass never touches it** — the adversarial q-gate is always kept.

**Twice-compose timing**: `compose` runs at init and again at end-of-phase-4 (idempotent re-compose with firm signals). The posture and the `minimal` / `full` shapes are fixed at init. The **criteria snapshot is frozen at outline approval, after the init compose**, so the init run fails closed on the required-step immunity and applies no posture-cutoff prune at all (an explicit `off` override still drops its step on that pass — it is not a cutoff drop); the end-of-phase-4 run reads the frozen record and applies the cutoff, alongside `standard`'s footprint-gated prunes. The second call can therefore move the step set in **either** direction, and neither is a surprise: it can re-add a step the firm footprint now shows (more validation), and it applies the cutoff for the first time — removing the steps a readable criteria set does not name, which is the pruning the operator chose rather than a weakening. Removals are **logged one line per step with the reason, never re-prompted**; a footprint-driven re-admission writes no addition line (it is the absence of a drop, not a move), and the composer computes no cost delta, so none is claimed.

**Decision log lines** (in addition to the row + pre-filter lines):

```text
(plan-marshall:manage-execution-manifest:compose) [STATUS] lane_resolution — dropped {step} from phase_6.steps (execution_profile={posture}): {reason}
(plan-marshall:manage-execution-manifest:compose) lane_resolution warning — {step}: override 'off' ignored for {class} floor element — immune, cannot be weakened
(plan-marshall:manage-execution-manifest:compose) lane_resolution warning — {step}: required-step immunity — the {posture} posture cutoff would drop this {class} element (effective tier {tier}) — kept because the plan criteria name it: {criterion}; its class-default tier is '{tier}'
(plan-marshall:manage-execution-manifest:compose) lane_resolution warning — {step}: unmet criterion — the step is declared 'off' and is not in the composed list, although the plan criteria name it: {criterion}
```

One line per dropped element, not one aggregate line naming the whole list: an aggregate is not a per-drop record, so no individual drop carried its own reason. The reason is the element's own — either the explicit `off` opt-out or the effective tier that exceeded the posture cutoff.

When the posture is `full` (or no lane-participating element is above the cutoff), the transform is a no-op and emits no log entry; the unmet-criterion line is independent of it. The composer surfaces `execution_profile`, `criteria_state` (`readable` / `absent` / `unreadable` / `not_applied`), `lane_dropped` (a `{step, reason}` record list), and `lane_warnings` in the `compose` result for observability.

## Frontmatter-Order Sort

**Type**: Composition-time post-matrix transform (NOT a pre-filter, NOT an assertion). Runs *after* the execution-profile lane resolution (the last transform to add or drop a step) and *before* manifest persistence, so it sorts the final `phase_6.steps` layout. It is the sole ordering authority — `plan-marshall:automatic-review` (order 30) sorts deterministically before the plan-mutating tail by its frontmatter order, so no separate placement validator is needed.

**Condition**: unconditional — the transform runs on every compose. It is a no-op (identity reorder) when the list is already in ascending frontmatter `order`.

**Effect**: `phase_6.steps` is reordered into ascending frontmatter `order` via `_sort_steps_by_frontmatter_order` (`_manifest_validation.py`):

- Every entry whose `_resolve_step_order` is not `None` is sorted into ascending resolved-order position; the stable sort preserves the relative sequence of entries sharing an equal `order` value.
- Entries whose order resolves to `None` — non-string entries and external `bundle:skill` steps with no resolvable source file — keep their exact original index, acting as fixed pins that the sortable entries flow around (the same "skipped, does not participate" convention as `_check_ascending_order`).
- Because every other finalize step's declared `order` is below `archive-plan`'s terminus order 1100 (nearest tail: `finalize-step-print-phase-breakdown` 999, with the reserved terminal-emission band 1000–1099 between it and the terminus), the sort makes `archive-plan` the terminal barrier by construction — no order-resolvable step follows it unless its own frontmatter documents a post-archive `order >= 1100` (currently none do). See [extension-api/standards/finalize-step-order-bands.md](../../extension-api/standards/finalize-step-order-bands.md) for the banded allocation contract.

**Why**: the composer treats the marshal.json `phase_6.steps` id-keyed map (or the default candidate list) as authoritative for execution order, and `manage-config sync-defaults` back-fills a missing default-on step by dict assignment — appending the new key at the END of the map regardless of its frontmatter `order`. The append-order bug is independent of any single step's order value: a back-filled default-on step lands last in the map even when its declared `order` is small, so a low-order step can end up sequenced after `archive-plan` (the terminus) — a layout that fails at dispatch time because archive moves the plan directory. The incident that first exposed this was `finalize-step-preference-emitter` back-filled into the **post-archive append position** — sequenced after `archive-plan` despite declaring a far lower order; that mis-sequence prompted the settle-band correction (plan `finalize-preference-emitter-order-violation`), which moved the step out of that append position, and it is why this sort exists. The step today sits in the **post-run-review band**, at the `order` its own standards document declares — read the current value from [`finalize-step-preference-emitter.md`](../../phase-6-finalize/standards/finalize-step-preference-emitter.md), never from this narrative, which records what the sort was built for and not where the step now sits. The sort is the single terminal choke-point correcting any upstream seed or insertion misordering (sync-defaults appends, manual marshal.json edits, forced insertions). It is the compose-time companion of the `_check_ascending_order` validator: the composer sorts so the barrier invariant holds; the validator asserts the sort held.

**Interaction with anchor-based insertion helpers**: the ceremony-finalize insertion helper anchors an `always`-forced step before the plan-mutating tail, and `plan-marshall:automatic-review` (order 30) sorts below that tail by its frontmatter order, so the sort preserves — rather than competes with — that placement intent. No separate placement validator is required: the frontmatter-order sort is the single ordering authority for order-resolvable steps, and order-unresolvable entries keep their original index.

**Decision log line**: none — the transform is deterministic, unconditional, and emits no dedicated log entry; the composed `phase_6.steps` in the rule's own decision-log line reflects the sorted order.

## Post-Compose Assertion: `phase_6_order_violation`

An **assertion**, not a transform: it reorders nothing and drops nothing, and it fails the compose loud when the final layout cannot be shown to be correct. Sibling of the `unresolvable_step` / `non_canonical_step` / `build_verdict_contradiction` gates in shape (`_manifest_validation.check_emitted_steps_ascending_order` — pure, returns the first offender or `None`).

**Where it runs**: over the FINAL `phase_6.steps`, AFTER the `unresolvable_step` and `non_canonical_step` gates. The ordering is deliberate — a step whose SOURCE FILE is missing is a resolution defect, and `unresolvable_step` names it far more usefully than an ordering error would, so that gate is given first refusal. What survives to here is the case those gates cannot see: a step whose source resolves but declares no readable integer `order:`. Like its siblings it returns before the step-params snapshot and `write_manifest`, so a failing compose never persists a partial manifest.

**What it rejects**, in list order, first offender wins:

| `reason` | Rejected when |
|----------|---------------|
| `order_inversion` | A step's resolved `order` is strictly less than the maximum resolved `order` at a preceding list position. The message names BOTH steps of the inverted pair. |
| `unresolvable_order` | A built-in or `project:` step's `order` does not resolve — either its source file declares no integer `order:` key, or its source file could not be resolved at all. The two cases are distinguished in the message. |

A `bundle:skill` external step has no project-local source by design, is legitimately orderless, and is skipped without complaint. Non-string entries are left to the schema checks.

**Why `unresolvable_order` is an offence and not a skip**: this is the whole reason the assertion is not simply `_check_ascending_order` re-run on the composed list. That walk SKIPS a step whose order does not resolve — and `_sort_steps_by_frontmatter_order` PINS exactly such a step at its original index instead of ordering it. The two behaviours compose into the failure this gate closes: a step that should carry an order but whose source cannot be read is pinned wherever the seed happened to put it, and the ascending walk then declines to check the position it was pinned at, so an inversion is reported by nobody and the compose is green. A step the gate cannot verify is therefore an offence. The reproduction that established this is recorded in the plan artifact `work/defect-b-gate-reproduction.md`.

The `order`-resolution verdicts backing the gate live in `_manifest_validation._resolve_step_order_verdict`, which distinguishes `resolved` / `not_declared` (source resolved, no readable integer `order:`) / `source_unresolvable` (no source file) / `not_applicable` (`bundle:skill`). `_resolve_step_order` remains the order-only projection consumed by the sort and by the seed-path `_check_ascending_order`.

**Seed vs composed**: this gate asserts the COMPOSED list; `validate-loadable --check-seed` asserts the PRE-composition seed. Neither disturbs the D4 array-authority contract on `validate-loadable --all`, which concerns a manifest already composed and written — there the array is authoritative for execution order.

**On failure** the composer emits one decision-log line and returns `status: error` with `error: phase_6_order_violation`, plus `phase`, `step_id`, and `reason`:

```text
(plan-marshall:manage-execution-manifest:compose) phase_6_order_violation — {message}
```

## Preview/Compose Agreement Contract

`manage-execution-manifest lanes preview` and `compose` are two renderings of one decision, so they must not disagree about a step. The preview renders the SAME membership and the SAME order `compose` reaches for every step whose fate marshal configuration alone decides, and NAMES the steps whose fate it cannot know.

**What the preview applies** (in composer order), because each depends only on marshal configuration:

1. `unresolved_ask_provider_drop` — decided by the per-element lane override plus provider presence.
2. The posture lane cutoff, per posture (`minimal` / `standard` / `full`).
3. The frontmatter-order sort — included because `compose` sorts its final list, so an unsorted preview would report a different ORDER for an identical membership.

**What the preview cannot apply**: the remaining pre-filters, the six-row matrix, and `ceremony_finalize_selection` all read PLAN inputs (`change_type` / `scope_estimate` / `track` / `affected_files_count` / `commit_and_push` / the live footprint) that do not exist at preview time — the preview runs at the init dialogue, before those values are settled.

**How it refuses diagnosably**: rather than silently rendering a membership `compose` may not reach, the preview returns `plan_input_dependent_steps[]` — the emitted steps still subject to a plan-input-dependent decision (the `push` / `pre-push-quality-gate` / `functional-review` / `code-review` / `finalize-step-simplify` / `finalize-step-security-audit` / `plan-retrospective` / `plugin-doctor` family). A security-class step stays in this family under `security_class_inactive`: the gate no longer reads `change_type`, but `affected_files_count` and the live footprint are equally unavailable at preview time. An empty list means preview and compose agree on membership outright. A named step means "the preview shows this, and a plan input may still remove it" — an explicit statement of uncertainty rather than a false claim of agreement.

## execution_tier Routing

**Type**: Composition-time per-task routing pass. Runs *after* the six-row matrix has produced the body's `phase_5.verification_steps` and `phase_6.steps`, *before* the post-matrix transforms (ceremony selection, lane resolution, frontmatter-order sort). Mutates both the manifest body and the plan's `TASK-*.json` files.

**Inputs** (per task):

| Input | Source | Type |
|-------|--------|------|
| `verification.commands` | `{plan_dir}/tasks/TASK-*.json` | list[string] |
| Resolve TOON | `architecture resolve --command {canonical-or-verb} [--module {module}]` (subprocessed via the executor; the canonical identity is the command's `--canonical` flag, falling back to a `-P` profile mapped through `PROFILE_PATTERNS` when the args change the build, otherwise the parsed verb; `--module` is passed for a plain positional module token or each Maven `-pl` / `--projects` selector normalized to its architecture module name, with each selected module resolved individually: a multi-module aggregate is classified orchestrator because no module-level measurement covers the combined run, while a single selected module keeps its own resolved result | dict — see [the augmented resolve contract](../../manage-architecture/standards/resolve-command.md) |

**Routing predicate** (per command):

- **`execution_tier == 'orchestrator'`**: the command is not runnable inside a leaf — either its adaptive Bash timeout has crossed the foreground window the seam states for the active target, or the command key has never been measured and the resolve failed closed, or the window could not be established. A command whose canonical identity or arguments change what it runs (a different canonical, a profile such as `-Pe2e`, a module restriction) behind a canonical or profile identity the verb-only step does not cover composes the matching boundary-normalized `verify:{canonical}` step — derived from the command's `--canonical` flag, or from a `-P` profile only when every active profile maps to one canonical (`PROFILE_PATTERNS`), and only when that canonical resolves for the project through `architecture resolve`; `verify -Pe2e -pl web-e2e -am` composes `verify:e2e` beside a plain `verify:module-tests` step. Otherwise the composer maps the build verb to the matching canonical-verify step ID — the canonical fast path (`_VERB_TO_PHASE_5_STEP` in `scripts/_manifest_rules.py`: e.g. `quality-gate → verify:quality-gate`, `verify` / `module-tests → verify:module-tests`), with every other parseable verb generalizing to the bare `verify:{verb}` step (logged per routed verb). It appends the step (de-duped) to `phase_5.verification_steps` and drops the command from the task's `verification.commands`. A task whose entire `verification.commands` list routes to orchestrator ends up with an empty list — that is the correct "all orchestrator" signal. **Three kinds of orchestrator-tier command stay with the task instead of routing:** a command whose verb is unparseable (raw shell / non-`plan-marshall:build-` notation), a command whose arguments change what it runs but whose canonical cannot be derived (including a multi-profile command whose profiles map to different or unknown canonicals), whose derived step is not resolvable or does not resolve for the project, or whose canonical maps only to the verb-only step the restriction would lose (kept rather than dropped), and **the build-phase-canonical carve-out** — a verb that is a known canonical build command with no phase-5 verify gate, whose `verify:{verb}` generalization does not resolve. The carve-out's membership is the **predicate**, not a list: `verb in ALL_CANONICAL_COMMANDS and not _check_step_resolvable(f'verify:{verb}', 'phase_5')['resolvable']`, evaluated per verb at compose time — the current membership is whatever executing that predicate over `ALL_CANONICAL_COMMANDS` at HEAD returns, and it moves whenever a canonical gains or loses a phase-5 verify gate. `compile` and `test-compile` are resolvable verify canonicals (routed through the fast path to `verify:compile` / `verify:test-compile` like every other build), so they no longer satisfy it. The routing pass keeps any remaining carve-out command with the task (the per_task fallback the leaf re-resolves live), restricting the carve-out to KNOWN canonical commands so a genuinely custom / typo'd verb still routes and fails loud. All three keep the mismatch observable at the next compose.
- **`execution_tier == 'per_task'`**: the command has been measured AND its stamped bound fits inside the foreground window. The composer writes `bash_timeout_seconds` into the task's `verification` dict alongside `commands` so the dispatched sub-agent reads the numeric timeout directly. When a task has multiple `per_task` commands, the maximum `bash_timeout_seconds` wins (the sub-agent honours the most-demanding command).
- **No `execution_tier` field** (non-build executable — raw shell, `grep`, `manage-*` notation): the command stays in the task and no `bash_timeout_seconds` annotation is added. Today's behaviour is preserved.

**Idempotence**: every compose call re-derives the routing from the live `architecture resolve` output. Re-composing after a tier shift converges deterministically — orchestrator commands stay pruned, `bash_timeout_seconds` is overwritten when its value changes, and the stale annotation is stripped when no `per_task` commands survive. **Routed-command provenance**: a command routed to a step is recorded on the task as `verification.routed_commands` when pruned from `verification.commands`, so a later compose re-derives the same step from live resolution even though the task's command list no longer carries it; the record is cleared when no command remains routed, and every live filter (e.g. footprint pre-filter) still applies to the re-derived step, with the routed-e2e exemption that keeps a task-declared e2e step through the footprint pre-filter.

**Decision log line** (emitted on every compose, regardless of mutation count):

```text
(plan-marshall:manage-execution-manifest:compose) execution_tier routing — mutated_tasks={N}, phase_5.verification_steps={list}
```

**Cross-references**: `manage-architecture/standards/resolve-command.md` (the four-field augmented resolve TOON and the ≈600K-token re-dispatch failure mode that motivated it); `persona-plan-marshall-agent` (the sub-agent rule that consumes `bash_timeout_seconds`).

## execution_tier Stamping

**Type**: Composition-time per-step stamping pass. Runs *after* the final `phase_5.verification_steps` list is settled — the six-row matrix, `execution_tier` COMMAND routing, and the `canonical_verify_inactive` footprint pre-filter — so it stamps a tier for every step that will actually be persisted. It is the per-STEP peer of the per-COMMAND `execution_tier` routing above.

**The stamp is ADVISORY, not the routing authority.** The `execution_tier` a resolve returns is derived from two run-config-backed quantities `manage-architecture`'s `_lookup_bash_timeout` reads: the **adaptive learned build duration** (via `timeout_get`, which feeds `bash_timeout_seconds`) and whether that key has been **measured at all** (via `timeout_measured`). Both move as the project runs. The measured-ness flips exactly once per key — an unmeasured step stamps `orchestrator` by the fail-closed rule and re-stamps `per_task` after its first observed run only when that stamp fits the foreground window — and the learned duration keeps moving after that, so a step whose duration sits near the window (the seam's `foreground_window_seconds` beside the ceiling, resolved per active target) crosses it between compose and execute in ordinary operation. Both transitions are live: the same compose, over the same plan, with no code change, stamps `verify:module-tests=orchestrator` while never measured and `per_task` after a single intervening build only when that build's buffered bound fits the active target's window (a 284 s bound fits a window stated at its 600 s ceiling, and exceeds both the Claude target's 180 s window and OpenCode's 120 s ceiling/window). A compose-time snapshot of moving quantities cannot be a durable routing fact, so **the routing authority is the live `architecture resolve` the leaf performs when it runs the step** — see [`phase-5-execute/standards/canonical_verify.md`](../../phase-5-execute/standards/canonical_verify.md) § Workflow steps 1-2. The stamp's job is planning and observability: it tells the orchestrator how many orchestrator-tier steps to expect and records what the tier looked like at compose, and its one durable write is the converging per-task gate append described below.

**Rule**: every selected phase-5 verification step carries a resolved `execution_tier`; the composer NEVER emits an unresolved tier. The composer writes a `phase_5.step_execution_tier` record list — one `{step_id, tier}` object per verification step, in list order — where each `tier` is resolved as follows:

- **built-in canonical-verify step** (`verify:{canonical}`): resolved via a whole-tree `architecture resolve --command {canonical}` (no `--module`), reading the `execution_tier` field of the resolve TOON (`per_task` | `orchestrator`).
- **every other step id** — an external `project:` / `bundle:skill` step, or a `verify:{canonical}` whose canonical is unresolvable, or any resolve failure (non-zero exit, unparseable TOON, absent tier): defaults to **`per_task`**.

`per_task` is the **permissive default, not a safe floor** — it is the value that would put a long build inline, where the host platform auto-backgrounds it past the foreground window and a leaf cannot reap it. It is acceptable only because the stamp is advisory for ROUTING: the leaf re-resolves the tier live and routes on that verdict, so a wrong compose-time default cannot by itself send a long build inline. The record-list form (rather than a TOON object map keyed by step id) is dictated by the storage format: a step id (`verify:quality-gate`) contains a colon, which does not round-trip as a TOON object key, whereas a quoted string value inside a uniform array round-trips exactly.

**One durable consumer — the per-task gate append.** The stamp's only write beyond the record list itself is the quality gate's command, appended to each verification-bearing task's `verification.commands` when the step is stamped `per_task` (see `manage-execution-manifest/SKILL.md` § "Per-task gate stamping"). That write is additive and re-derived on every compose: the composer records the commands it appended on the task (`verification.per_task_gate_commands`) and withdraws any recorded command on a later compose whose stamp no longer covers it — while a gate the stamp still covers but whose executable failed to resolve this time withdraws nothing — so the task converges on the fresh snapshot instead of accumulating a stale gate. Nothing else reads the stamp as a routing fact.

**Leaf-no-background-build guard**: the invariant itself is unchanged — `phase-5-execute` runs only `per_task`-tier steps inline and routes every `orchestrator`-tier step to the main-context orchestrator's `await-long-running` detach-and-notify seam (the only component permitted to background a build). What enforces it is the **live tier the leaf resolves as it runs the step**, not the manifest stamp. See [`ref-workflow-architecture/standards/agents.md`](../../ref-workflow-architecture/standards/agents.md) § "Leaf cannot reap a backgrounded build".

**Decision log line** (emitted on every compose, naming each step's compose-time tier):

```text
(plan-marshall:manage-execution-manifest:compose) step_execution_tier stamping (advisory snapshot — leaf re-resolves live at execute time) — verify:quality-gate=per_task, verify:module-tests=orchestrator, verify:coverage=orchestrator
```

## Role-Field Intersection

Rows 2, 4, and 5 intersect the `phase_5_candidates` list against a set of canonical roles (`{quality-gate}`, `{module-tests}`, `{quality-gate, module-tests}`) rather than against literal step IDs. The mechanism is structural: each phase-5 step standards file under `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/` declares its role in YAML frontmatter (e.g., `role: quality-gate` on `quality_check.md`, `role: module-tests` on `build_verify.md`, `role: coverage` on `coverage_check.md`). At compose time the composer resolves each candidate step ID to its source file and reads the `role:` value; intersection is `candidate_role ∈ {target_role, ...}` rather than `candidate_id ∈ {literal_id, ...}`.

This decouples canonical names from intersection logic. The composer never compares candidate step IDs directly against literal strings like `'quality-gate'` — those names are role values, not step IDs. Step IDs are arbitrary handles (e.g., `default:verify:quality-gate`, `default:verify:module-tests`) whose intersection-meaningful attribute is the role derived from their canonical segment.

**External steps** (`project:` and `bundle:skill` prefixes) have no role file and resolve to `role = None`; they are therefore never selected by any role-based intersection. This is the correct behavior: Rows 2/4/5 select built-in verify steps only.

**Drift enforcement**: A `MISSING_ROLE_FIELD` analyzer in `pm-plugin-development:plugin-doctor` flags any phase-5 step standards file missing the `role:` frontmatter field at edit time, preventing future name-drift defects.

### Role derivation for canonical-verify steps

The single parameterized canonical-verify step (`default:verify:{canonical}`; see [`phase-5-execute/standards/canonical_verify.md`](../../phase-5-execute/standards/canonical_verify.md)) has **no per-canonical role-file**. Its matrix `role:` is derived by `_role_of` from the trailing `{canonical}` segment via the single authoritative mapping, `_CANONICAL_TO_ROLE` in `scripts/_manifest_core.py`; the mapping is not restated here, so the two cannot drift.

A `default:verify:{canonical}` (or its bare `verify:{canonical}`) ID is recognized before the role-file read path; an unrecognized canonical resolves to `role = None` (and is therefore never role-selected), preserving the "missing data → step is never role-selected" convention. This is the generalization that lets the role intersection (Rows 2/4/5) operate on the parameterized canonical-verify vocabulary without a per-canonical role-file for each command.

## Generic footprint pre-filter (`canonical_verify_inactive`)

**Type**: Composition-time phase-5 pre-filter. Runs *after* the six-row matrix and `execution_tier` routing have produced the final `phase_5.verification_steps` list — so it sees every canonical-verify step that will be persisted, including any appended by orchestrator-tier routing.

**Condition**: a `default:verify:{canonical}` step whose derived role is a **footprint-gated whole-tree role** (`integration` / `e2e`) is dropped when the live footprint is **non-empty** AND carries **no path** of that role. The gate is canonical-agnostic — it is driven entirely by the `_CANONICAL_TO_ROLE` derivation plus the `_FOOTPRINT_GATED_CANONICAL_ROLES` membership table, with no per-canonical branch in the code path. The core roles (`quality-gate` / `module-tests` / `coverage`) are NEVER footprint-gated; they always run when present.

A `verify:e2e` step appended by the `execution_tier` routing pass from a task's declared command is kept: the command has left the task, so dropping its step would lose the declared e2e build; a routed non-e2e step is still pre-filtered by the same rule.

**Safety against no-evidence footprints**: an UNRESOLVABLE footprint (during early compose at phase-4-plan, before the worktree is materialized) and a resolvable-but-empty one both make the pre-filter a **no-op**, so every canonical survives. The gate fires only against a non-empty footprint that genuinely lacks the gating role's paths — the one state that is real evidence the role has no paths. A project with no integration/e2e sources therefore never schedules those whole-tree gates, while every code-shaped plan keeps its core verification, and a plan whose footprint cannot be resolved keeps everything rather than losing gates to an absence of evidence.

**Decision log line** (emitted only when at least one step is dropped):

```text
(plan-marshall:manage-execution-manifest:compose) canonical_verify_inactive — dropped {steps} from phase_5.verification_steps (no matching footprint role)
```

## The Six-Row Matrix

The six rows below are evaluated top-down; the first match wins. They operate on the (possibly pre-filtered) `phase_6_candidates` list described above. Rows 2, 4, and 5 use the structural role intersection described above for their `phase_5.verification_steps` outputs; Rows 1, 6, and 7 do not consult roles (Row 1 produces an empty list, Rows 6 and 7 pass the candidate list through unchanged). Row numbering is stable: the rule keys are the contract, and the retired `docs_only` row's number is not reused.

**Per-row subtraction reporting.** Five of the six rows NARROW a candidate list — by intersection (Rows 1, 2, 4, 5, 6) or by subtraction (Rows 2, 5) — and each narrowing is a step removal like any other, so it is reported under the same convention as the pre-filters (§ "Every subtraction is reported"). The firing row returns one `{step, reason}` record per candidate it removed, naming the rule that removed it; the composer surfaces the list as `decision_matrix_dropped` and emits one `[STATUS]` line per record:

```text
(plan-marshall:manage-execution-manifest:compose) [STATUS] decision_matrix — dropped {step}: decide rule '{rule}' {what it narrowed}
```

Only the FIRING row reports — the rows are first-match-wins, so a row that never ran removed nothing. Row 7 (`default`) narrows nothing and returns an empty record list. The rows' DECISIONS are unchanged by this reporting; only their observability is.

### Row 1 — `early_terminate_analysis`

**Condition**: `change_type == analysis` AND `affected_files_count == 0`.

**Outcome**:
- `phase_5.early_terminate = true`
- `phase_5.verification_steps = []`
- `phase_6.steps` = `phase_6_candidates ∩ {lessons-capture, adr-propose, archive-plan}`

**Why**: A pure-analysis plan with no source-file impact has nothing to verify. Phase 6 still runs lessons capture so the analysis findings don't leak silently, and `archive-plan` finalizes the plan record.

### Row 2 — `recipe`

**Condition**: `recipe_key` is present (non-empty). The composer resolves `recipe_key` from the explicit `--recipe-key` argument when supplied, and otherwise reads it directly from `status.json::metadata.plan_source` (the raw lesson id for lesson-derived plans, or the literal `"recipe"` for recipe-routed plans), falling back to `metadata.recipe_key`. Reading the provenance from status metadata — rather than depending solely on the caller forwarding the flag — is what keeps lesson- and recipe-derived plans on this row; the prior flag-only path silently dropped them to Row 7 (`default`) whenever the planner omitted `--recipe-key`. The composer's surrogate matches the re-derivation performed by the archived-plan auditor (which lives in the `plan-marshall-telemetry` repository, outside this one), so a fresh recipe/lesson plan reports `actual_rule = recipe` against its `expected_rule`.

**Outcome**:
- `phase_5.early_terminate = false`
- `phase_5.verification_steps` = the candidates from `phase_5_candidates` whose declared `role:` ∈ `{quality-gate, module-tests}` (see [Role-Field Intersection](#role-field-intersection))
- `phase_6.steps = phase_6_candidates − {ci-wait}`

**Why**: Recipe-driven plans (currently `recipe-refactor-to-profile-standards` and the upcoming `recipe-lesson-cleanup` from deliverable 7) follow deterministic, surgical-style patterns. The only subtraction here is the legacy `ci-wait` step ID — kept as a defensive narrowing against project marshal.json files that still list it as a candidate. Review gates a project opted into (`plan-marshall:automatic-review`, `sonar-roundtrip`) are NEVER silently suppressed by the planner: the recipe label is exactly the case where the bots' job is to catch what humans miss. CI completion is now a dispatcher-resolved precondition (declared via `requires: [ci-complete]` on consumer step frontmatters), not a sibling step.

### Row 4 — `tests_only`

**Condition**: `change_type == verification` AND `affected_files_count > 0`.

**Outcome**:
- `phase_5.early_terminate = false`
- `phase_5.verification_steps` = the candidates from `phase_5_candidates` whose declared `role:` == `module-tests` (see [Role-Field Intersection](#role-field-intersection))
- `phase_6.steps = phase_6_candidates` (full set)

**Why**: The plan only changes tests; we want the test suite to run but `quality-gate` is overkill since no production code moved. Phase 6 stays unconditional because new test signal benefits from the full review cycle.

### Row 5 — `surgical_bug_fix` / `surgical_tech_debt`

**Condition**: `scope_estimate == surgical` AND `change_type ∈ {bug_fix, tech_debt}`. The rule key encodes the change_type for log clarity.

**Outcome**:
- `phase_5.early_terminate = false`
- `phase_5.verification_steps` = the candidates from `phase_5_candidates` whose declared `role:` ∈ `{quality-gate, module-tests}` (see [Role-Field Intersection](#role-field-intersection))
- `phase_6.steps = phase_6_candidates − {ci-wait}`

**Why**: Surgical bug fixes and tech-debt nudges have already passed the Q-Gate bypass at outline time (deliverable 4). The only subtraction here is the legacy `ci-wait` step ID — kept as a defensive narrowing against project marshal.json files that still list it as a candidate. Review gates a project opted into (`plan-marshall:automatic-review`, `sonar-roundtrip`) are NEVER silently suppressed by the planner: surgical bug_fix / tech_debt is exactly the case where the bots' job is to catch what humans miss on a one-line fix. We keep `lessons-capture` so any lesson observed during execution is still captured. CI completion is now a dispatcher-resolved precondition (declared via `requires: [ci-complete]` on consumer step frontmatters), not a sibling step.

### Row 6 — `verification_no_files`

**Condition**: `change_type == verification` AND `affected_files_count == 0`.

**Outcome**:
- `phase_5.early_terminate = false`
- `phase_5.verification_steps = phase_5_candidates` (full)
- `phase_6.steps = phase_6_candidates ∩ {lessons-capture, archive-plan}`

**Why**: A verification plan with no affected files is a "run the existing checks" plan — keep Phase 5 fully wired (since the goal is verification) but trim Phase 6 down to the records-and-archive pair since nothing was committed.

### Row 7 — `default`

**Condition**: Any plan that doesn't match rows 1–6.

**Outcome**:
- `phase_5.early_terminate = false`
- `phase_5.verification_steps = phase_5_candidates` (full)
- `phase_6.steps = phase_6_candidates` (full)

**Why**: This is the safe baseline for code-shaped features and broader changes. The full canonical Phase 5 verification fires; Phase 6 dispatches every step `marshal.json` lists.

## Post-Matrix Assertion: `build_verdict_contradiction`

An **assertion**, not a pre-filter. The distinction is load-bearing: every pre-filter above NARROWS a candidate list (it removes steps and lets compose proceed), whereas this check REJECTS — it selects nothing, drops nothing, and fails the compose loud when the composed manifest contradicts the sole build/no-build authority.

**Where it runs**: on the FINAL emitted step lists, alongside the `unresolvable_step` and `non_canonical_step` structural gates, after the matrix and every pre-filter have settled. Like its siblings it returns before `write_manifest`, so a contradicting compose never persists a partial manifest.

**What it rejects**: the composed manifest carries a step that can only pass by producing build evidence, while `build-decision` has ruled a build `not_necessary` for the plan's live footprint. Concretely:

* a `phase_5.verification_steps` entry whose derived role is in `_BUILD_EVIDENCE_ROLES` (`scripts/_manifest_validation.py`) — except a step appended by the `execution_tier` routing pass from a task's declared command, which is exempt because the task declared it rather than the footprint inferring it; or
* a `phase_6.steps` entry that gates on `kind=build` evidence (`pre-push-quality-gate`).

`quality-gate` is deliberately NOT in the rejected set — structural lint runs no build and stamps no `kind=build` ledger entry, so composing it beside a `not_necessary` verdict is consistent, not contradictory.

**Why it is worth an assertion**: such a step cannot succeed. The verdict says nothing in this footprint can be built, so the build evidence the step needs can never exist and the step is a guaranteed false-red. Its presence means some consumer decided build necessity from a signal other than the authority — the exact regression [ADR-004](../../../../../../doc/adr/004-The_file-to-build_contract_is_owned_by_build-system_extensions_not_languagecontent_domains.adoc) § "Amendment: `build-decision` is the sole build/no-build authority" retires. A pre-filter would silently paper over that drift by removing the step; the assertion surfaces it.

**Non-empty-footprint precondition (the empty-footprint trap)**: the assertion is DISABLED whenever the live footprint carries no paths, and this guard is not an optimization — it is what keeps the gate from inverting into a permanent false alarm. It restricts the assertion to composes that can actually observe a real footprint. At early compose no footprint is observable at all: `phase-4-plan` composes before `phase-5-execute` Step 2.5 materializes the worktree, so nothing has been changed yet and the resolver returns *unresolvable*. The composer passes that state through as an empty list, which the precondition treats as "cannot observe" and the assertion declines to act on.

**Only `not_necessary` can substantiate a contradiction**: the assertion additionally requires the verdict's `decision` to be exactly `not_necessary`. An `unknown` verdict — the one an unresolvable footprint produces — asserts nothing: it says the authority could not substantiate an answer, which is not the positive "nothing here can be built" claim a contradiction needs. The two guards are independent and both fail open. An unobtainable verdict likewise disables the assertion — absence of a verdict is not evidence of a contradiction.

**On failure** the composer emits one decision-log line and returns `status: error` with `error: build_verdict_contradiction`, plus `phase`, `step_id`, and the verdict's own `reason`:

```text
(plan-marshall:manage-execution-manifest:compose) build_verdict_contradiction — {message}
```

Implementation: `_manifest_validation.check_build_verdict_consistent`.

## Decision Log Format

For each rule fired, the composer emits one line via `manage-logging decision`:

```text
(plan-marshall:manage-execution-manifest:compose) Rule {rule_key} fired — early_terminate={bool}, phase_5.verification_steps={list}, phase_6.steps={list}
```

The component prefix `(plan-marshall:manage-execution-manifest:compose)` is mandatory so that `plan-retrospective` (deliverable 9) can correlate manifest content with the reasoning entries.

## Determinism

The decision matrix is deterministic given its inputs — re-running `compose` with the same arguments selects the same `phase_5.verification_steps` / `phase_6.steps` and emits the same rule decision-log entry. The composer truncates / overwrites previous manifests on re-invocation; callers (currently only `phase-4-plan` Step 8b) are responsible for re-entry semantics.

The **advisory `step_execution_tier` stamp is deliberately outside that guarantee**: its input is the adaptive learned build duration, which every intervening build updates, so two composes with identical arguments legitimately record different tiers for a window-adjacent step. That is a property of the measured quantity, not a determinism defect — and it is precisely why the stamp is advisory and the leaf re-resolves the tier live (see [execution_tier Stamping](#execution_tier-stamping)).
