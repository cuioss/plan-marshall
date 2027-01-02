# Execution Manifest Schema

The execution manifest is the single source of truth for which Phase 5
verification steps and which Phase 6 finalize steps a plan runs. It is
composed by `phase-4-plan` (Step 8b) and persisted to
`.plan/local/plans/{plan_id}/execution.toon`.

## Schema (TOON)

```toon
plan_id: {plan_id}
manifest_version: 1
phase_5:
  early_terminate: true | false
  verification_steps[N]:
    - <step-id>
    ...
  routed_verification_steps[N]:
    - <step-id>
    ...
  step_execution_tier[N]{step_id,tier}:
    <step-id>,per_task | orchestrator
    ...
  owed_rung_deferral[N]{deliverable,rung,chain_tail_task,deferred_task_count,cause}:
    <int>,<rung-command>,<task-number>,<int>,measured_module_tests_above_ceiling
    ...
  step_params:
    <step-id>: { <param>: <value>, ... }
    ...
phase_6:
  steps[N]:
    - <step-id>
    ...
  candidate_steps[M]:
    - <step-id>
    ...
  step_params:
    <step-id>: { <param>: <value>, ... }
    ...
execution_log[N]{step_id,phase,outcome,total_tokens,tool_uses,duration_ms,timestamp}:
  <step-id>,5-execute | 6-finalize,executed | skipped | loop_back | failed | error,<int> | unmeasured,<int> | unmeasured,<int> | unmeasured,<iso-8601>
  ...
```

The in-manifest `verification_steps` / `steps` arrays carry the ordered step-id list (a `list[str]`); the sibling `step_params` map carries each selected step's resolved per-step params alongside it, keyed by the same (bare) step id.

`phase_5.routed_verification_steps` names the subset of `phase_5.verification_steps` appended by the composer's `execution_tier` routing pass from a task-declared verification command. Those steps are task-declared, not footprint-inferred; the phase-5 whole-tree footprint gate (`phase-5-execute/standards/canonical_verify.md` § Footprint gate) runs them even when the live footprint verdict is `not_necessary`, so a declared build is never silently skipped after leaving its task. The list is empty for a plan with no routed commands.

`phase_6.candidate_steps` is the candidate set `compose` selected **from**, snapshotted before any pre-filter or decision-matrix row subtracted from it. It exists solely for [`reconcile`](../SKILL.md#reconcile), which diffs it against live `marshal.json` to distinguish a candidate that is NEW since compose (owed a backfill) from one the matrix considered and deliberately dropped (must stay dropped) — a distinction the post-subtraction `steps` array cannot express. A manifest composed before the field existed omits it, and `reconcile` then reports `backfill_determinable: false` rather than guessing.

`steps` is therefore normally a subset of `candidate_steps` — but **not invariantly**: the ceremony-finalize selection can *force in* a gate's canonical step (`lane: minimal` → `always`) that was never in the candidate list at all, so a forced-in step legitimately appears in `steps` and not in `candidate_steps`. `reconcile` is unaffected by that asymmetry, because a forced-in step is present in the frozen list and is therefore excluded from backfill by the frozen-membership test, while the stale/broken partition never consults `candidate_steps` at all.

`phase_5.step_execution_tier` is an **advisory** compose-time snapshot of the per-step execution tier: a `{step_id, tier}` record list stamped by `compose()` for every `phase_5.verification_steps` entry, where `tier` is `per_task` (the step fit inside the foreground window when the plan was composed) or `orchestrator` (it exceeded the window, was unmeasured, or the window was unestablished, so the orchestrator's `await-long-running` seam owns it, never the leaf). An absent or unresolved tier defaults to `per_task`.

The stamp is **not the routing authority**. Its input — `bash_timeout_seconds` — is computed from the adaptive learned build duration, which every intervening build updates, so a window-adjacent step's tier legitimately changes between compose and execute. The leaf re-resolves the tier live when it runs the step and routes on that verdict; the stamp serves planning and observability. See [decision-rules.md](decision-rules.md) § "execution_tier Stamping" and [`../../phase-5-execute/standards/canonical_verify.md`](../../phase-5-execute/standards/canonical_verify.md) § Workflow.

`<step-id>` notation:

- **Built-in (`default:` prefix)** — phase-6 default steps documented
  in [`../../phase-6-finalize/standards/required-steps.md`](../../phase-6-finalize/standards/required-steps.md).
  The `default:` prefix is optional in the manifest — both `push`
  and `default:push` resolve to the same step.
- **Project (`project:` prefix)** — project-local SKILL.md under
  `.claude/skills/{name}/`.
- **Skill (`bundle:skill` notation)** — extension-contributed
  finalize steps registered via the
  `plan-marshall:extension-api/standards/ext-point-execution-context-workflow`
  contract.

## `phase_6.steps` is the lane-resolved set

The persisted `phase_6.steps` array is the **execution-profile-resolved** finalize-step set, not the raw configured candidate list. `compose` reads the chosen posture from `status.metadata.execution_profile` (absent → `full` → no pruning) and applies the lane cutoff over each element's `lane:` frontmatter block (`class` / `tier` / `cost_size`) — the contract is owned by [`../../extension-api/standards/ext-point-lane-element.md`](../../extension-api/standards/ext-point-lane-element.md). The resolution rules, the required-step immunity, the twice-compose timing, and the q-gate / derived-state invariants are documented in [decision-rules.md](decision-rules.md) § "Execution-profile lane resolution". Because the same `lanes preview` projection feeds both the `phase-1-init` posture dialogue and this composed manifest, the previewed step set and the executed step set cannot diverge for the config-only part — with one named exception: the required-step immunity and its fail-closed criteria read (`criteria_state`). A plan-scoped preview reports that state beside its lanes; when it is not `readable`, compose keeps steps the preview showed as dropped, so a previewed drop is an upper bound.

## `execution_log[]` — the per-step execution log

`execution_log[]` is an ordered APPEND log, not a keyed map: `record-step` appends exactly one row per invocation, so a step that fired seven times carries seven rows and `refire-report` derives the re-fire count from them. The section is created on the first `record-step` call; a composed-but-unrun plan carries no `execution_log` key at all.

`step_id` is canonicalized on write by the same rule the id-keyed accessor family applies (see § "`step_params`" below), so `default:push` and `push` record under the bare key `push`. `phase` is one of `VALID_RECORD_PHASES` and `outcome` one of `VALID_RECORD_OUTCOMES` (both in `scripts/_manifest_core.py`); a value outside either set is refused rather than recorded.

### Which situation each `outcome` value means

| Value | The situation it records |
|-------|--------------------------|
| `executed` | The step ran and completed. |
| `skipped` | The step did not run — a re-entry skip, a preserved verdict, a signal-gate zero. |
| `loop_back` | A **productive non-completion**: the step examined its surface, filed real findings, and handed control back. Its dispatcher recorded `mark-step-done --outcome loop_back --loop-back-target 6-finalize`, and the dispatch ledger stamps `returned_with_findings` for the same event. |
| `failed` | The step **ran cleanly and self-assessed not-clean** — a red gate. The dispatch did not raise; the verdict is negative. |
| `error` | The **dispatch itself** raised, timed out, or was cut short. Reserved for that, and for nothing else. |

⚠ **`loop_back` and `failed` were both recorded as `error` before this partition, and the consequence was not cosmetic.** Any archive-wide analysis that counts `error` — a plan-doctor health rule, a reliability report, a preference emitter keyed on recurrence — then mis-graded every multi-round review as a defect, so *the more thoroughly a gate worked, the worse its plan looked*. The corruption was silent, cumulative, and lived in the archive. A reader partitions the three by value; nothing has to be inferred from the step id or from surrounding prose.

`refire-report` publishes the partition as three separate columns (`loop_backs`, `failures`, `errors`) per step and in its totals, so the distinction survives into the derived report rather than stopping at the row.

### The three token-attribution columns are three-state

`total_tokens`, `tool_uses` and `duration_ms` are OPTIONAL, and each carries one of exactly three states:

| Cell | Means | Written when |
|------|-------|--------------|
| a non-negative integer | a MEASURED value, including a measured `0` | the caller passed the flag — `--total-tokens 0` is a real measurement that the step consumed nothing |
| `unmeasured` (`UNMEASURED_COLUMN_TOKEN`) | nobody measured this column | the caller OMITTED the flag — an inline step with no `<usage>` envelope to forward |
| anything else | UNRECOGNISED | never by this writer; a hand-edited row, or a row from a legacy shape a reader cannot parse |

The discriminator on the write side is the flag's ABSENCE (`args.X is None`), never falsiness, and the three flags therefore declare `default=None` rather than `default=0`. A `default=0` makes an omitted flag reach the handler byte-identical to an explicit `0`, so no care in the handler can recover the distinction — the default is where this contract is enforced.

**The absence-vs-zero contract is a property of the ledger FAMILY, not of this verb.** `manage-metrics` states the same three-state rule for the dispatch-boundary row's context-load columns and defines the same literal (`UNMEASURED_COLUMN_TOKEN`); see [`../../manage-metrics/standards/data-format.md`](../../manage-metrics/standards/data-format.md) § "Per-Dispatch Context-Load Attribution". The two definitions are deliberate mirrors — the skills run in different processes and neither may import the other's private module — and are held in lock-step by a contract-drift test on each side.

### Reader obligation

Every reader of these columns MUST:

- keep an **int-parsing floor**, so a historical all-numeric row parses and sums exactly as it did before the token existed;
- report a non-numeric cell as **unmeasured** (or unrecognised) rather than coercing it to `0`. A `_to_int`-style helper that returns `0` for the token re-enters the sum looking measured, which reconstructs the fabricated total this contract removes — and does so **silently**, which is why a reader left un-updated is the failure mode to guard against rather than a partial improvement;
- publish the **coverage of any sum** it derives — how many rows it could read against how many it walked — so a floor is never presented as a total.

The readers at HEAD are `refire-report` in `scripts/manage-execution-manifest.py`, `manage-metrics/scripts/_ledger_reconciliation.py`, `plan-retrospective/scripts/check-routing-decisions.py`, and `plan-retrospective/scripts/check-dispatch-audit.py`. That list is a lead for a future change, not a closed set: re-derive it by sweeping for `execution_log` before editing this contract.

## `step_params` — per-step param snapshot + per-plan override

`phase_5.step_params` and `phase_6.step_params` are id-keyed maps (one entry per SELECTED step, keyed by the bare in-manifest step id) carrying each step's resolved per-step param object. They implement the **plan-local tier** of the two-tier source model:

- **Compose-time snapshot** — `compose` reads each selected step's param object from the marshal.json keyed map (`plan.phase-{5,6}-{execute,finalize}.{verification_steps,steps}['{step}']`) and snapshots it into the manifest body. The snapshot is taken at the same write time as the step list (the write-time-snapshot model). marshal.json is the compose-time default; the manifest is the plan-local runtime source.
- **Per-plan override** — `manage-execution-manifest step-params set --step-id {id} --param {k} --value {v}` writes an override into the manifest's `step_params` for that step. A subsequent `step-params get` returns the overridden value — the manifest value wins over the marshal.json default for the remainder of the plan.
- **Runtime read** — phase-5/6 consumers read params via `manage-execution-manifest step-params get --phase {5-execute|6-finalize} --step-id {id}`, returning `{phase, step_id, params}`. This replaces per-field `manage-config get --field {sonar_*|review_bot_buffer_seconds|pr_merge_strategy|…}` reads of step-owned params.

A step with no marshal-side params (e.g. a verify step) snapshots as the empty object `{}`. Only steps that survive selection into the manifest step list are snapshotted.

**Key-normalization invariant for the id-keyed accessor family.** The `step_params` map is keyed by the **bare** step id — the `default:` prefix is stripped before lookup, so `push` and `default:push` resolve to the same entry (the same normalization the step-id notation applies above). Every member of the id-keyed accessor family (`step-params get`, `step-params set`, `record-step`, and any future verb that keys into this map) MUST apply this SAME key-normalization before reading or writing. A newly-added accessor that keys the map by the raw, un-normalized step id silently misses the entry written under the bare key (or writes a duplicate entry under the prefixed key), so a `default:`-prefixed caller and a bare caller diverge. When adding a member to this id-keyed family, normalize the incoming step id the same way the existing members do — the normalization is a property of the family, not of any single verb.

### `lane` is the outcome; `lane_requested` is the request

A stored `lane` value is a **request**, and the lane machinery does not always grant it. A weakening `off` on a `core` / `derived-state` floor element is neutralized — the element is kept and resolves at its class-default tier — so a snapshot that copied the request verbatim produced a manifest that listed a step in `phase_6.steps` while recording its lane as `off`. The two halves of that manifest then disagreed about the same step, and a reader had no way to tell which half was true.

`phase_6.step_params` therefore records the **resolved** value:

| Key | Carries | Written |
|-----|---------|---------|
| `lane` | the EFFECTIVE lane — what the element actually runs at | always, for a step that stores a lane |
| `lane_requested` | the originally stored value | ONLY when it differs from the effective lane |

A step whose request was granted carries `lane` alone and gains no `lane_requested` key, so an unremarkable step gains no noise.

**Invariant — a step present in `phase_6.steps` never carries a bare `lane: off` in `phase_6.step_params`.** Where the `off` was neutralized, `lane` names the tier the element resolves at and `lane_requested: off` preserves what was asked for. The resolution is evaluated **per step**, from the element's declared `lane:` block plus its stored override, and deliberately NOT read off the lane-pruning pass: that pass short-circuits under the `full` posture (it keeps everything without resolving anything), so sourcing the value from it would leave exactly the full-posture plans carrying the bare `lane: off` this contract removes.

`phase_5.step_params` is unaffected — phase-5 steps are not lane elements, so that snapshot resolves no lane and carries neither key.

**Finalize ceremony-gate `lane` overrides and step-owned escape hatches.** The five finalize ceremony gates — `qgate`, `functional_review`, `code_review`, `simplify`, `security_audit` — are each governed by their owning step's per-element `lane` override (`steps.<step>.lane` ∈ `off`/`minimal`/`standard`/`full`/`ask` — the full `LANE_OVERRIDES` enum): `default:pre-push-quality-gate` (qgate), `default:functional-review` (functional_review), `default:code-review` (code_review), `default:finalize-step-simplify` (simplify), `default:finalize-step-security-audit` (security_audit). The override is resolved from the MERGED plan-local-over-marshal step map, not from marshal alone: the plan-local `status.metadata.finalize_step_overrides` map overlays the project-wide marshal.json `phase-6-finalize.steps` map, plan-local winning per step key and merged per knob. That is the same merged source the scope gate's declared-lane immunity predicate reads — the two are a symmetric pair over one field, so a plan-scoped declaration can never govern one and be invisible to the other. Both channels and the full precedence ordering are owned by [`extension-api/standards/ext-point-lane-element.md`](../../extension-api/standards/ext-point-lane-element.md). The EFFECTIVE lane — the value the element actually runs at, not the value that was requested — snapshots into `phase_6.step_params[{owning-step}]` alongside the step's other params whenever that step survives selection, with the request preserved beside it as `lane_requested` when the two differ (see § "`lane` is the outcome; `lane_requested` is the request" above); the composer's finalize-selection ceremony transform reads the override at compose time directly from the owning step's param object (mapping `off→never`, `minimal→always`, and every other value — `standard`/`full`/`ask`/absent — `→auto`), NOT from a flat phase-level sibling — there is no flat `plan.phase-6-finalize.qgate` sibling. Other step-owned params (e.g. `final_merge_without_asking` under `default:branch-cleanup`) are likewise folded into their owning step's nested object.

## Step ownership — `orchestrator-owned` vs `leaf-dispatchable`

Every finalize step carries a declared **owner** classifying which execution
context may run it. The two values are the closed vocabulary
`VALID_STEP_OWNERS` in `scripts/_manifest_core.py`:

- **`orchestrator-owned`** — the step sub-dispatches (it issues its own `Task:`
  dispatches — an LLM cognitive-review pass, a simplify sweep, etc.). A
  dispatched `execution-context` leaf has NO Task tool and therefore CANNOT run
  it; the main-context orchestrator MUST own it.
- **`leaf-dispatchable`** — a self-contained script or inline workflow the
  orchestrator MAY hand to a dispatched leaf.

The owner is a deterministic property of the step, resolved by `owner_of(step_id)`
in `_manifest_core.py` against the `ORCHESTRATOR_OWNED_STEPS` registry (the
sub-dispatching finalize steps: `finalize-step-plugin-doctor`,
`functional-review`, `code-review`, `automatic-review`,
`finalize-step-simplify`). The classifier strips the leading `default:` prefix
and, for project-local steps, the `project:` prefix before the membership test —
`project:finalize-step-plugin-doctor` and a bare `finalize-step-plugin-doctor`
classify identically. Any step not in the registry defaults to
`DEFAULT_STEP_OWNER` (`leaf-dispatchable`), matching the de-facto
pre-declaration behaviour.

Declaring the owner makes routing **deterministic instead of
discovered-by-failure**, and — because the `mark-step-done` obligation travels
to the ACTUAL owner — closes the recurring omitted-bookkeeping wart where the
wrong context ran a step and lost its step-done marker.

**Canonicalized mark-step-done key contract.** The `mark-step-done` boundary
(`manage-status/scripts/_cmd_mark_step.py`) canonicalizes the incoming `--step`
key by stripping a leading `default:` prefix BEFORE recording it, so the
recorded key always equals the bare manifest key the dispatcher reads back.
This is the write-side complement of the key-normalization invariant the id-keyed
accessor family already applies on the read side (see § "`step_params` — per-step
param snapshot" above): a `default:`-prefixed and a bare caller record under the
SAME bare key, eliminating the `step_record_mismatched_key` orphans (both
`default:push` and `push` reconcile to `push`).

## Default phase-6 step set

Composed from `DEFAULT_PHASE_6_STEPS` in
`scripts/manage-execution-manifest.py`. The canonical default order:

```text
push
create-pr
ci-verify
automated-review
sonar-roundtrip
lessons-capture
branch-cleanup
archive-plan
```

`ci-verify` sits between `create-pr` and `automated-review` so CI
verdicts are triaged before the consumer steps that depend on them.

## Composed `phase_5.verification_steps` entries (request/project gates)

Request gates (checks the request mandates) and project gates (checks the
project mandates) compose into the same `phase_5.verification_steps` list the
six-row matrix and the execution-tier routing produce — never a parallel
surface. Each composed entry carries the D4 gate stamp shape:

- the **bare** step id (boundary-normalized, no `default:` prefix), either
  `verify:{canonical}` for a built-in canonical or the verbatim
  `project:` / `bundle:skill` notation for an external step;
- one `phase_5.step_execution_tier` record (`{step_id, tier}`) stamped after
  composition, advisory at compose time and re-resolved live at execute time;
- an optional `phase_5.step_params` entry snapshotted from the marshal
  phase-5 map (absent for a verify step with no params, which snapshots as
  the empty object).

Composition is additive-only and de-duped: an entry already present under its
bare key is kept once, and composition never drops a matrix- or routing-seeded
entry. Phase 5 enforces the stamped list verbatim.

## Single-producer red-CI dispatch

`ci-verify` is a deterministic finalize-step SCRIPT (`scripts/ci_verify.py`),
NOT a dispatched workflow: on GREEN CI it marks the step done with ZERO
dispatch, and only on RED CI does it file one taxonomy finding per failing
check and return a needs-triage signal carrying the single producer value
`ci-verify`. The per-row distinction rides each finding's `[subtype]` title tag
(`ci_build_failure`, `ci_policy_failure`, `ci_sonar_gate`, `ci_timeout`,
`ci_cancelled`, `ci_action_required`, `ci_stale`, `ci_no_checks`), never a
producer string. The dispatcher therefore runs exactly ONE
`verification-feedback` invocation with `producer=ci-verify`, and the manifest
contains exactly ONE `ci-verify` row — the diagnosis is a runtime detail of the
deterministic classifier, not a manifest entry, so the validator counts the
step once.

## Validation

Two surfaces run at finalize entry, in this order.

`manage-execution-manifest reconcile` runs FIRST and diffs the frozen
`phase_6.steps` against live `marshal.json`: a step whose standards doc is gone
**and** which live config no longer lists is dropped (the snapshot is behind a
change the plan already made), while one live config **still** lists fails loud
as `unreconcilable_step`. The order is load-bearing — checking loadability first
would abort on exactly the staleness the reconcile exists to heal. See
[`../SKILL.md`](../SKILL.md#reconcile) for the authoritative fail-direction
table and [`../../phase-6-finalize/standards/required-steps.md`](../../phase-6-finalize/standards/required-steps.md)
§ "Reconciliation Contract" for the dispatcher obligation.

`manage-execution-manifest validate-loadable` then checks that every step
named in `phase_6.steps` resolves to a readable standards file under
`phase-6-finalize/standards/{step}.md`. For `ci-verify`, the
standards file is [`../../phase-6-finalize/standards/ci-verify.md`](../../phase-6-finalize/standards/ci-verify.md).

### An activation predicate read from a persisted artifact freezes the capability set

An activation predicate that reads a **persisted list** freezes the capability
set at the moment that list was written. Absence from the frozen list is
therefore **indistinguishable from a deliberate opt-out**: a step the decision
matrix never saw and a step the operator explicitly declined both render as "not
in `phase_6.steps`", and no amount of re-reading that list separates them. A
reader that must tell the two apart consults the **resolved lane decision** —
`_manifest_lanes._lane_keep_decision`, which returns the keep verdict together
with the warning that records a neutralized override — never the frozen list
alone, and never the raw `lane` value or `default_on`, which are inputs to that
decision rather than the decision itself. The frozen list that prohibition names
is the KEPT set, `phase_6.steps`: it records the survivors and nothing about
what was weighed to produce them.

`reconcile` recovers the same distinction from the other side, and
`phase_6.candidate_steps` IS its mechanism. That field is a persisted list too,
yet it escapes the objection because of WHAT it records — stated once under
[§ Schema (TOON)](#schema-toon) and deliberately not repeated here. What follows
from it for THIS section is that `reconcile` re-resolves no lane and calls
`_lane_keep_decision` nowhere: that helper is compose-side, where the decision is
MADE, and the snapshot is how reconcile reads a decision it was not present for.

**Corollary — a step relocation is not complete when the new step is added to
the dispatch table.** Moving an obligation from step A to a NEW step B leaves
every ALREADY-COMPOSED manifest still naming A and not B. Those manifests are
frozen artifacts: registering B in the dispatch table changes what a FUTURE
compose produces and nothing about the ones already on disk, which continue to
schedule A and will never schedule B. A relocation is complete only when the
already-composed population is reconciled too — which is the same frozen-list
blindness above, seen from the write side.
