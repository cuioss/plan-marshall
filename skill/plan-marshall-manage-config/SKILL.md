---
name: plan-marshall-manage-config
description: Project-level infrastructure configuration for marshal.json
mode: script-executor
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: plan-marshall
  skill: manage-config
---

# Manage Config Skill

Manages project-level infrastructure configuration in `.plan/marshal.json`.

**Scope: hybrid** means this skill manages project-level settings (marshal.json persists across plans) while also providing plan-phase-specific configuration (branching, commit strategy, verification steps).

## Enforcement

> **Base contract**: See [manage-contract.md](../ref-workflow-architecture/standards/manage-contract.md) for shared enforcement rules, TOON output format, and error response patterns.

**Skill-specific constraints:**
- Do not bypass initialization (marshal.json must exist before queries)
- Domain configuration follows the noun-verb pattern documented in the API Reference
- Phase configuration uses the `plan {phase} {verb}` pattern
- Every addition, removal, relocation, or rename of a config field MUST satisfy the governance rules in [standards/config-design-principles.md](standards/config-design-principles.md) — ownership boundaries (Rule 1 foreign-system, Rule 2 meta-project convention), placement (Rule 5), anti-speculation (Rule 6), and the lossless field-migration mechanics (Rule 3).
- A new **provisioning write** (any handler that persists a caller-supplied field into `marshal.json`) MUST route its field through `_config_core.reject_unknown_provisioning_field` before `save_config`, and a new **status-producing read** MUST model its evidence-absent case as an explicit third state. Both invariants are enumerated site-by-site, with a disposition per site, in [standards/provisioning-fail-closed-audit.md](standards/provisioning-fail-closed-audit.md) — consult it when adding either kind of surface so the new site is classified rather than left unexamined.
- Domain-specific content resident in this core bundle (a domain-conditional gating site, or a domain literal in a domain-agnostic script/standard) is enumerated with a fix-or-justify disposition in [standards/domain-residency-audit.md](standards/domain-residency-audit.md). Consult it before introducing a domain name or a domain-owned tool into a `manage-config` script, so the new item lands as a justified illustration rather than an ungated per-domain branch.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Workflow: Initialize Configuration

**Pattern**: Script Automation

Initialize marshal.json with defaults.

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config init
```

---

## Workflow: Sync Defaults

**Pattern**: Script Automation

Non-destructively merge any keys present in `get_default_config()` but missing
from the live `.plan/marshal.json` into the file, without overwriting existing
user values. This is the canonical migration path after a default-shape change
(new schema rows added to a `DEFAULT_*` block): existing projects never re-run
`init`, so `sync-defaults` is how a live `marshal.json` picks up new defaults
while preserving every operator override.

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config sync-defaults
```

**Contract** (non-destructive deep merge):

- A key already present in the live config is preserved unchanged. "Present"
  means "key exists" — value comparison is NOT performed, so a user-set
  `final_merge_without_asking: false` (nested under `steps['default:branch-cleanup']`)
  survives even when the default is `true`.
- **Exception — provisioning stamps**: `system.provisioned_version` and
  `system.config_seed_fingerprint` are the two runtime-stamped provisioning fields
  (written by `stamp_provisioning_fields()` at both `init` and `sync-defaults` time,
  NOT part of `get_default_config()`). Unlike every other already-present key,
  neither follows the key-exists preservation rule above — but their override
  conditions differ: `config_seed_fingerprint` is re-stamped **unconditionally**
  on every `sync-defaults` run, while `provisioned_version` advances only when
  `read_provisioned_version()` returns a real (non-empty) version; on an empty
  read (an unstamped/absent executor) any pre-existing `provisioned_version` is
  left intact rather than blanked, so a transient read failure never erases a
  known-good stamp. A live `marshal.json` therefore always reflects the
  currently provisioned config-seed fingerprint, and the most recently confirmed
  executor version, after a steward reconcile. See `marshall-steward/SKILL.md`
  config-reconcile step.
- Nested dicts are merged recursively, so a deeply-nested missing sub-key
  (e.g. the `auto_rebase_threshold` param under
  `plan.phase-6-finalize.steps['default:branch-cleanup']` when that step's param
  object exists but the param does not) is added without disturbing siblings.
- Lists are atomic: a present list is kept verbatim; only an absent list key is
  seeded from defaults.
- The merge is idempotent — re-running immediately produces an empty `added[]`.

**Retired-step-key migration** (runs BEFORE the deep-merge):

`sync-defaults` first migrates any *retired* step key in the two keyed-map step
containers — `plan.phase-5-execute.verification_steps` and
`plan.phase-6-finalize.steps` — to its canonical id via the explicit
`RETIRED_STEP_KEY_RENAMES` table. Each row maps a retired id one-to-one; the
current rows map both the built-in-prefixed and the bare legacy review-step forms
— `default:automated-review` and `automated-review` — to the promoted
`bundle:skill` canonical `plan-marshall:automatic-review`.

A retired id that split into several canonicals is expressed in the companion
`RETIRED_STEP_KEY_EXPANSIONS` table. Its rows map both forms of
`pre-submission-self-review` onto BOTH `default:functional-review` and
`default:code-review`. Future renames add rows to the matching table.

Migration semantics (idempotent, knob-preserving):

- **Rename in place** when the canonical is absent: the canonical takes the retired
  key's position and its nested knob block byte-identically, so both the params and
  the surrounding insertion order are preserved.
- **Expand in place** for an expansion row: each canonical takes the retired key's
  position (in the table's order) with the retired entry's `lane` knob carried
  verbatim (other retired params are not carried).
- **Drop the retired duplicate** when a canonical is already present: the
  canonical's own knob block wins and it is never inserted twice.
- **Honor an operator removal**: a canonical named in the phase's `removed_steps`
  list is not restored from the retired alias; the skip is reported in `renamed`.
  Removal and duplicate decisions compare canonical step identities, so a bare
  canonical key or a bare removal record matches its default-prefixed form.
- A retired id in the phase's `removed_steps` list is rewritten onto every
  canonical it expands to (even when the phase carries no `steps` map), so an
  operator removal stays removed under the new ids; a successor already present in
  the step map is not turned into a new removal record, and the rewrite is reported
  in `renamed`, so a removal-only change still triggers the save.
- A second run reports no renames (idempotent).

Running the migration *before* the deep-merge is load-bearing: with the canonical
already present, the deep-merge does not re-add the default canonical alongside a
surviving retired key, so a stale-key config never yields a double review step.

**Opt-in reviewer-roster back-fill** (`--backfill-bot-roster`; runs AFTER the
deep-merge):

By default `sync-defaults` never writes the reviewer roster
(`plan.phase-6-finalize.steps['plan-marshall:automatic-review'].required_bots` /
`optional_bots`). A `required_bots` / `optional_bots` that is absent or empty is
left exactly as it is, so a plain `sync-defaults` — the wizard's silent materialize
step, the re-run remediation pass — never seeds a roster the operator has not
answered:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config sync-defaults
```

Pass `--backfill-bot-roster` to opt in. Only the `marshall-steward` upgrade's
Stage-2 `reconcile-marshal-json` sub-step passes it, because seeding a roster the
operator never answered is an upgrade-time migration act, not a routine reconcile:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config sync-defaults --backfill-bot-roster
```

When opted in, the `plan-marshall:automatic-review` param block is filled with the
standard roster only where it carries no operator answer (no non-empty
`required_bots` / `optional_bots`, and no `bot_lists_provenance: answered`), and
`bot_lists_provenance` is recorded as `migrated` so the seeded value stays
distinguishable from both a never-asked placeholder and an operator answer. A
present non-empty value, or any value with `bot_lists_provenance: answered`, is an
operator answer and is never clobbered; a present retired `enabled_bots` key defers
to the `migrate-bot-lists` sub-step. See [standards/data-model.md](standards/data-model.md)
§ "Why both defaults are EMPTY" for the provenance contract.

**Output** (TOON):

```toon
status: success
added[3]:
  - plan.phase-5-execute.per_envelope_budget_tokens
  - plan.phase-6-finalize.steps.default:branch-cleanup.auto_rebase_threshold
  - project.default_base_branch
added_count: 3
renamed[1]:
  - plan.phase-6-finalize.steps.default:automated-review -> plan-marshall:automatic-review
renamed_count: 1
migrated[1]:
  - plan.phase-6-finalize.steps[default:finalize-step-simplify].simplify=never -> .lane=off
migrated_count: 1
materialized[2]:
  - plan.phase-6-finalize.steps.default:push -> lane=minimal
  - plan.phase-6-finalize.steps.plan-marshall:automatic-review -> lane=off
materialized_count: 2
held_for_ask[0]:
held_for_ask_count: 0
re_added[0]:
re_added_count: 0
```

`added[]` lists the dotted paths of every newly-added key; `added_count` is its
length. An empty `added[]` (with `added_count: 0`) means this run added no
keys — not that the live config already carries every default: a present
step map can withhold ids that appear in `held_for_ask[]` or `re_added[]`
while `added[]` stays empty, so readers checking for withheld defaults must
consult the held-step buckets, never `added[]` alone. `renamed[]` lists each migrated retired key as a
human-readable dotted-path string (`... -> {canonical}` for a rename in place, or
`... (dropped duplicate of {canonical})` for a dropped duplicate); `renamed_count`
is its length, and an empty `renamed[]` means no retired key was present.
`migrated[]` lists each legacy `run_at_all` finalize-step key rewritten to the
unified `lane` knob; `migrated_count` is its length. `materialized[]` lists each
`plan.phase-6-finalize.steps` entry whose lane was made explicit by the
materialization pass, annotated with the value filled — `...=off` for a row that
took the opt-in fill, `...=minimal` / `...=standard` for one that took its
frontmatter-class effective lane. Which of the two a given row takes is decided by
its provenance AND its element class together; the full five-case fill matrix is
owned by [standards/data-model.md](standards/data-model.md) § `phase-6-finalize`
and is not restated here. `materialized_count` is its length, and an empty
`materialized[]` means every finalize step the pass could fill already carried an
explicit `lane` (idempotent re-run). `held_for_ask[]` lists the dotted paths of
present-map step ids that were NOT auto-added but held for the ask-before-add
gate; `held_for_ask_count` is its length. `re_added[]` lists the held ids that
cross an explicit `remove-step` decision; `re_added_count` is its length, so a
back-fill that crosses an operator decision never reads as a routine addition.
One case fills nothing and reports nothing: a
**pre-existing** lane-less step whose frontmatter lane cannot be resolved to a
concrete lattice tier — an external `bundle:skill` step, or one whose source doc is
missing or declares no `lane:` block — is deliberately left untouched and is absent
from `materialized[]`. That exemption is scoped to pre-existing rows: a
freshly-merged row whose class is equally unresolvable still takes the `off` opt-in
and IS reported, because an unknown class is not a shielded one. The
config is persisted whenever `added[]`, `renamed[]`, `migrated[]`,
`materialized[]`, or the provisioning stamps changed.

---

## Workflow: Sort Finalize Steps

**Pattern**: Script Automation

Physically re-sort the on-disk `plan.phase-6-finalize.steps` keyed-map into
ascending frontmatter `order` sequence. `sync-defaults` deep-merges newly-added
steps by appending them, so the operator-visible `marshal.json` drifts out of
frontmatter order over time; the manifest composer already corrects this inside
the plan-local manifest (`_sort_steps_by_frontmatter_order`) but never on disk.
`steps-sort` closes that gap by REUSING that same composer choke-point — no order
table is duplicated.

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config steps-sort
```

**Contract:**

- **Reuse, no duplication** — order comes exclusively from the composer's
  `_sort_steps_by_frontmatter_order` / `_resolve_step_order` helpers
  (`manage-execution-manifest`), imported via the executor's shared PYTHONPATH.
- **Scope fixed to `phase-6-finalize.steps`** — `phase-5-execute.verification_steps`
  is NOT sorted (it is already composer-ordered and carries no per-step
  frontmatter-order doc).
- **Values byte-identical** — only key order changes; each step's nested param
  object is carried over unchanged.
- **Idempotent** — persists ONLY when the key order actually changed. A re-run on
  an already-sorted map is a no-op that produces zero diff (`reordered: false`).
- **Unresolvable-order pin** — a step whose `_resolve_step_order` returns `None`
  (external `bundle:skill` entries, non-string keys) is pinned at its original
  index — the deterministic fallback the reused helper already implements.

**Output** (TOON):

```toon
status: success
phase: phase-6-finalize
reordered: true
before[3]:
  - default:create-pr
  - default:push
  - default:archive-plan
after[3]:
  - default:push
  - default:create-pr
  - default:archive-plan
```

`reordered` is `true` when the on-disk key order changed (and was persisted),
`false` when the map was already in ascending frontmatter order (no write).
`before` / `after` are the ordered step-id lists.

---

## Workflow: Query Skill Domains

**Pattern**: Read-Process-Write

Get implementation skills for a specific domain.

### Get Domain Defaults

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  skill-domains get-defaults --domain java-core
```

**Output**:
```toon
status: success
domain: java-core
defaults[1]:
- pm-dev-java:java-core
```

### Get Domain Optionals

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  skill-domains get-optionals --domain java-implementation
```

### Validate Skill in Domain

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  skill-domains validate --domain java-core --skill pm-dev-java:java-lombok
```

---

## Workflow: System Settings

**Pattern**: Read-Process-Write

Manage system-level infrastructure settings.

### Get Retention Settings

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  system retention get
```

### Set Retention Field

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  system retention set --field logs_days --value 7
```

---

## Workflow: Plan Phase Configuration

**Pattern**: Read-Process-Write

Manage phase-specific plan configuration. Each phase has its own sub-noun.

### Get Phase Configuration

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-2-refine get
```

### Get Specific Phase Field

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-2-refine get --field compatibility
```

### Set Phase Field

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-5-execute set --field commit_and_push --value false

# Select the per-deliverable build — comma-separated list of default:verify:{canonical} step IDs (empty disables it)
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-5-execute set --field per_deliverable_build --value default:verify:compile,default:verify:module-tests

# Tune the per-envelope packing budget consumed at plan time by the bin-packer
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-5-execute set --field per_envelope_budget_tokens --value 400K
```

**phase-5-execute build + cost-sizing fields:**

| Field | Type | Default | Semantics |
|-------|------|---------|-----------|
| `per_deliverable_build` | list[`default:verify:{canonical}`] | `[default:verify:compile, default:verify:module-tests]` | Canonical-verify rungs phase-5-execute runs at each per-deliverable chain-tail point (Step 10), module-scoped to the changed module. The default runs compile + scoped `module-tests`; `[]` disables the per-deliverable build (the end-of-phase sweep is the only build). The retired enum strings (`off` / `compile-only` / `compile+scoped-test` / `full`) are rejected with a migration error. Read by phase-5-execute per-deliverable. |
| `cost_size_token_table` | dict[`XS`/`S`/`M`/`L`/`XL`/`XXL` → magnitude] | `{XS: 5K, S: 25K, M: 60K, L: 130K, XL: 260K, XXL: 520K}` | Size→token table mapping each T-shirt `cost_size` to a predicted-token magnitude. The phase-4-plan bin-packer (`manage-tasks pack-envelopes`) reads it to map a task's derived `cost_size` to its `predicted_cost_tokens`. Keys must be exactly `XS`/`S`/`M`/`L`/`XL`/`XXL`; each value parses via `sensible_number.parse_sensible_int`. Tune the magnitudes to recalibrate the cost model from observed post-return `<usage>`. Read via `manage-config plan phase-5-execute get --field cost_size_token_table`. |
| `per_envelope_budget_tokens` | string (sensible int) | `"400K"` | Per-envelope packing budget — the token ceiling the phase-4-plan bin-packer accumulates `predicted_cost_tokens` against before opening a new envelope group. Consumed at PLAN time by the bin-packer, NOT a runtime comparand. The `_tokens` suffix names the unit; the value parses via `sensible_number.parse_sensible_int`. Read via `manage-config plan phase-5-execute get --field per_envelope_budget_tokens`. |

**Symmetric auto-continuation knobs:** the forward (`finalize_without_asking`) and reverse (`loop_back_without_asking`) auto-continuation knobs are flat knobs under `plan.phase-6-finalize` — read/written via the standard `manage-config plan phase-6-finalize get/set --field <knob>` access shape. (`final_merge_without_asking` is a step-owned param of `default:branch-cleanup`, read/written via the one-stop `step get`/`step set` verb — not a flat field.)

### Manage Verification Steps

> **Step-map fields reject `set --field`.** The phase's keyed step-map field — `verification_steps` for `phase-5-execute` and `steps` for `phase-6-finalize` — serializes on disk as the keyed-map serial form (a JSON object keyed by step id), NOT a scalar. The scalar `set --field` verb rejects these two fields with a structured error (`Field '{field}' is a keyed step-map and cannot be set via 'set --field'. Use: set-steps, add-step, remove-step, or step set.`) and mutates nothing. Use the step verbs below (`set-steps` / `add-step` / `remove-step`) to manage the step map, and `step get`/`step set` to read or write a step's nested params. The reader consumes the keyed map directly — it is the sole on-disk shape both read and written. Only genuine scalar fields (e.g. `commit_and_push`, `max_iterations`, `finalize_without_asking`) are settable via `set --field`.

`set-steps` and `add-step` resolve each step's `order` from its authoritative source (frontmatter on built-in standards docs, or frontmatter on project-local `SKILL.md` for `project:` steps) and persist the steps list sorted ascending by that value. They return `error: missing_order` or `error: order_collision` when a step has no declared order or two steps share the same value — fix the offending step's authoritative source.

```bash
# Add a step — the list is re-sorted by resolved order; --position is ignored by the new flow
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-5-execute add-step --step sonar_check

# Replace all verification steps (input order is irrelevant — output is sorted by resolved order)
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-5-execute set-steps --steps "quality_check,build_verify,sonar_check"

# Remove a step
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-5-execute remove-step --step sonar_check
```

### Coverage two-knob configuration

Coverage is a two-dial contract — `thoroughness` (T1–T5) × `scope` (change-set…overall) — orthogonal to the `effort` model-tier dial. A per-phase override lives under the phase entry's `coverage` key; the plan-wide fallback is `plan.coverage` (seeded `inherit/inherit`). The `read`/`resolve` verbs mirror the `effort` resolver's lookup shape, resolving each field independently from `marshal.json` only (the project-DEFAULT tier — no per-plan tier), and enforcing the scope↔thoroughness coupling constraint (`reject thoroughness ≥ T4 ∧ scope < component`) at lookup time. See [`persona-plan-marshall-agent/standards/thoroughness.md`](../persona-plan-marshall-agent/standards/thoroughness.md) § Coupling Constraint.

`coverage`'s consumers are the broad-pass components that implement the [coverage-gathering contract](../persona-plan-marshall-agent/standards/coverage-gathering-contract.md) — wide audits, compliance sweeps, simplification/refactor campaigns. Each gathers a `(thoroughness, scope)` cell from the user at invocation, expands it via `coverage expand`, persists the identifier + expanded instruction in `status.json` metadata, and consumes the expanded instruction to govern its breadth/depth. `coverage resolve` is the project-default tier consulted when no per-invocation cell was gathered.

```bash
# Resolve the coverage cell for a phase (project default)
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  coverage read --phase phase-5-execute

# Resolve cell + coupling result (project default)
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  coverage resolve --phase phase-5-execute

# Raw plan-wide fallback
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  coverage read --default

# Expand the identifier into the contract's operational instruction block
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  coverage expand --thoroughness T3 --scope component
```

`coverage expand` is the static identifier→instruction expander (backed by `coverage_presets.py`): it maps the `(thoroughness, scope)` identifier to the canonical operational instruction text defined by the coverage-gathering contract's expansion table. `inherit/inherit` expands to the behavior-preserving instruction. An incoherent cell (e.g. `thoroughness: T4`, `scope: change-set`) is rejected at lookup/expand time with `error_type: coverage_coupling_violation`; unconfigured fields resolve to `inherit`.

### Resolve Skills for a Domain and Profile

```bash
# Get aggregated skills for java implementation profile
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  resolve-domain-skills --domain java --profile implementation
```

### Extension Defaults

```bash
# Set a write-once default (only if key doesn't exist)
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  ext-defaults set-default --key preferred_build_profile --value fast

# Get an extension default
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  ext-defaults get --key preferred_build_profile
```

---

## Workflow: Phase-Local gate_mode Gates and Automation Knobs

**Pattern**: Read-Process

The three surviving lifecycle gates ride the `gate_mode` enum (`auto|always|never`, validated at set-time by `validate_gate_mode`) as flat knobs under their owning phase — read/written through the standard `plan <phase> get/set --field <knob>` verb. The automation knobs are boolean. The five finalize ceremony gates (`qgate` / `functional_review` / `code_review` / `simplify` / `security_audit`) no longer ride a run-at-all knob — each is governed by its owning finalize step's per-element `steps.<step>.lane` override (`off`/`minimal`/`standard`), set via `step set --step-id <owning-step> --param lane --value <value>`. Distribution:

| Knob | Location | Read via |
|------|----------|----------|
| `deep_lane` | `plan.phase-1-init` (gate_mode) | `plan phase-1-init get --field deep_lane` |
| `escalation` | `plan.phase-1-init` (gate_mode) | `plan phase-1-init get --field escalation` |
| `auto_route_recipe` | `plan.phase-1-init` | `plan phase-1-init get --field auto_route_recipe` |
| `auto_route_recipe_threshold` | `plan.phase-1-init` | `plan phase-1-init get --field auto_route_recipe_threshold` |
| `revalidation` | `plan.phase-2-refine` (gate_mode) | `plan phase-2-refine get --field revalidation` |
| `finalize_without_asking` | `plan.phase-6-finalize` | `plan phase-6-finalize get --field finalize_without_asking` |
| `loop_back_without_asking` | `plan.phase-6-finalize` | `plan phase-6-finalize get --field loop_back_without_asking` |
| `final_merge_without_asking` | `plan.phase-6-finalize.steps['default:branch-cleanup']` (step-owned param) | `plan phase-6-finalize step get --step-id default:branch-cleanup` (read `final_merge_without_asking` off `params`) |
| `qgate` (ceremony, lane) | `plan.phase-6-finalize.steps['default:pre-push-quality-gate'].lane` | `plan phase-6-finalize step get --step-id default:pre-push-quality-gate` (read `lane` off `params`) |
| `functional_review` (ceremony, lane) | `plan.phase-6-finalize.steps['default:functional-review'].lane` | `plan phase-6-finalize step get --step-id default:functional-review` (read `lane` off `params`) |
| `code_review` (ceremony, lane) | `plan.phase-6-finalize.steps['default:code-review'].lane` | `plan phase-6-finalize step get --step-id default:code-review` (read `lane` off `params`) |
| `simplify` (ceremony, lane) | `plan.phase-6-finalize.steps['default:finalize-step-simplify'].lane` | `plan phase-6-finalize step get --step-id default:finalize-step-simplify` (read `lane` off `params`) |
| `security_audit` (ceremony, lane) | `plan.phase-6-finalize.steps['default:finalize-step-security-audit'].lane` | `plan phase-6-finalize step get --step-id default:finalize-step-security-audit` (read `lane` off `params`) |

### Read an automation knob

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-6-finalize get --field finalize_without_asking
```

**Output** (TOON):

```toon
status: success
phase: phase-6-finalize
field: finalize_without_asking
value: true
```

### Read a gate_mode planning gate

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-1-init get --field deep_lane
```

The `get` verb is read-only — it never mutates `marshal.json`. An unresolvable field returns `error_type: field_not_found`. To read a finalize ceremony gate (`qgate` / `functional_review` / `code_review` / `simplify` / `security_audit`), read the `lane` param off its owning step via `plan phase-6-finalize step get --step-id <owning-step>`.

---

## Workflow: Build Map

**Pattern**: Script Automation

The `build.map` block in `marshal.json` is the file-to-build contract: a domain-keyed inventory of `{glob, role, build_class}` entries that maps every changed path to the build action it requires. It lives at the top-level `build.map` block (its owning block, peer to `build.queue`) and is populated from the registered domain extensions with write-once semantics — an existing seed survives a re-seed so user corrections are preserved. The seeded globs are **explicit `(pattern, role)` routes**: each extension declares its routes directly via `classify_globs()` (single-`*` fnmatch globs for path-bearing routes, never recursive `**`; a bare config-file basename route like `pom.xml` or `package.json` matches the file at any tree depth, not only a root-level instance), and the `script-shared` route collector gathers them verbatim. A separate git-tracked completeness validator scans `git ls-files` and flags any tracked source file no declared route covers, so a forgotten production module surfaces rather than silently classifying to no build. There is no separate override layer; corrections are made directly to the seeded entries.

**Applicability scoping.** The seed includes a domain's routes only when that domain applies to the project. `aggregate_build_map()` consults each domain's owning extension's `applies_to_module()` against the discovered project modules and keeps the domain's routes only when `applies_to_module()` reports `applicable: True` for at least one discovered module — the same applicability predicate architecture enrichment uses. A Python-only project therefore never receives `java` / `oci` / `javascript` routes merely because those bundles are installed. Because applicability is resolved against discovered modules, the seed is **post-architecture-only**: when module discovery yields no modules (architecture not yet discovered) the aggregation is empty.

**Seed point.** The build map is **not** populated at `init` or by `sync-defaults` — `get_default_config()` does not include a `build_map` block, so neither the `init` write nor the `sync-defaults` deep-merge seeds it. The wizard's Step 8b (`build-map seed`, run after architecture discovery) is the **sole authoritative seed point**; the write-once guard makes that first explicit seed authoritative. Re-run `build-map seed` whenever a domain extension is added or updated.

**Drift detection.** Because the seed is write-once, a persisted `build.map` can grow stale relative to the live-tree derivation as extensions add or change `classify_globs()` routes. The read-only `build-map drift` verb surfaces that staleness: it diffs the persisted block against the current derivation and returns `in_sync` plus per-domain `added_globs` / `removed_globs`, never mutating `marshal.json`. The steward consumes this verb at menu-mode entry to gate an interactive re-seed (Y/N → `build-map seed --force` on yes / leave untouched on no), so the `--force` path is no longer the only way a stale map gets surfaced — see [`marshall-steward/SKILL.md`](../marshall-steward/SKILL.md) § "Re-Run Remediation Pass".

### Seed the Build Map

Re-seeds `build.map` from every *applicable* registered extension's `classify_globs()` + `classify_build_class()` predicates. The aggregator collects each applicable extension's explicit `(pattern, role)` routes verbatim; `classify_build_class()` then stamps each route with its canonical-named `build_class` (the `build_class` value IS the canonical command — there is no indirection map). Write-once: an existing `build_map` block is never clobbered — only a missing block is populated. Run `build-map seed` at wizard Step 8b (after architecture discovery) and again whenever a domain extension is added or updated.

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config build-map seed
```

**Output** (TOON):

```toon
status: success
action: seeded
domain_count: 1
build_map:
  python: [...]
```

`action` is `seeded` when a missing block was written, or `preserved` when an existing block was left untouched (write-once). `domain_count` is the number of applicable domains in the resulting block.

#### Force a clean re-derivation

`build-map seed --force` bypasses the write-once guard: it clears any existing `build_map` and re-derives a clean one from the current project state (current extensions, current applicability against the discovered modules). Use it to discard stale or hand-edited entries — for example after an extension's `classify_globs()` routes change, since a plain re-seed preserves the existing block and would not pick up the new routes.

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config build-map seed --force
```

When `--force` clears and rewrites an existing block, `action` is `re-derived` (versus `seeded` for a first-time write into a missing block).

#### Detect drift against the live derivation

`build-map drift` is a **read-only** diff: it derives the current map from the applicable extensions (the same derivation `seed` uses) and compares it against the persisted `build.map`, returning `in_sync` plus the per-domain added/removed-glob diff. It never mutates `marshal.json`. The steward's menu-mode entry consumes this verb to gate an interactive re-seed without clobbering deliberate hand-edits.

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config build-map drift
```

**Output** (TOON):

```toon
status: success
in_sync: false
drift:
  python:
    added_globs: [...]
    removed_globs: [...]
```

`in_sync` is `true` when the persisted map matches the derivation (the `drift` block is empty); `false` when any domain has `added_globs` (present in the derivation, absent from the persisted block) or `removed_globs` (the reverse).

### Read the Effective Build Map

Returns the effective build map read from `build.map`. This is the map the `architecture derive-verification` command reads to emit a task's verification command set. The read **fails closed**: when `build.map` is absent it returns a structured error rather than an empty map.

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config build-map read
```

**Output** (TOON):

```toon
status: success
build_map:
  python: [...]
domain_count: 1
```

`domain_count` is the number of domain keys in the returned `build_map`.

> **Schema and semantics**: See [standards/data-model.md § build_map](standards/data-model.md) for the `{glob, role, build_class}` entry schema, the tree-derived seed contract, and the closed canonical-named `build_class` set.

### Decide Whether a Build Must Run

`build-decision` is the CLI surface of the **sole build/no-build authority**. It returns a structured **three-value** verdict for a plan's live footprint, and every consumer site consults it instead of deciding build necessity from any other signal. The verdict is a pure function of the `build.map` globs and the live plan footprint — no LLM judgement:

- `decision: build` when the footprint touches at least one registered build_map glob.
- `decision: not_necessary` (always carrying a non-empty, log-friendly `reason`) when the build_map registers no globs, the footprint is resolvable-and-empty, or the footprint intersects no build glob.
- `decision: unknown` (always carrying a non-empty `reason`) when the footprint is **unresolvable** — the worktree is not yet materialised, so there is no evidence either way about what changed.

**Consumers MUST branch on all three and MUST NOT collapse `unknown` into `not_necessary`.** The two answer different questions: `not_necessary` is the positive "nothing here needs building", while `unknown` is "the authority could not substantiate an answer". Dropping a build gate requires the positive answer — reading an unsubstantiated verdict as a positive one is the failure [`doc/adr/009`](../../../../../doc/adr/009-Status_reporting_fails_closed_with_an_explicit_unknown_state.adoc) closes. A gate consuming this verdict therefore fails toward inclusion on `unknown`.

`--command` is **optional** and is an echo-only label: it takes no part in the predicate above, so for a fixed footprint every command yields the identical `decision` / `reason` pair. Omit it to ask the command-free plan-wide question; supply it when the caller wants the label echoed back alongside the verdict. Synthesizing a plan-wide answer by picking an arbitrary representative command is a retired anti-pattern — see [`doc/adr/004`](../../../../../doc/adr/004-The_file-to-build_contract_is_owned_by_build-system_extensions_not_languagecontent_domains.adoc) § "Amendment: `build-decision` is the sole build/no-build authority", which also records the empty-footprint constraint that makes a compose-time consultation unsafe.

```bash
# Command-free (plan-wide) verdict
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config build-decision \
  --plan-id my-plan

# Same verdict, with the caller's command echoed back as a label
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config build-decision \
  --command quality-gate --plan-id my-plan
```

**Output — `build` verdict, command-free** (TOON):

```toon
status: success
decision: build
```

**Output — `not_necessary` verdict, with the `--command` label echoed** (TOON):

```toon
status: success
decision: not_necessary
reason: plan footprint touches no build_map glob — only non-buildable files changed
canonical_command: quality-gate
```

**Output — `unknown` verdict, command-free** (TOON):

```toon
status: success
decision: unknown
reason: plan footprint unresolvable — no materialized worktree carries evidence of what this plan changed
```

The decision logic itself lives in the build-system-owned `should_execute_build` helper in `script-shared`; `build-decision` is a thin wrapper exposing it through the `manage-config` command surface (the home that already owns the `build_map` seed and footprint-matching logic the decision reuses).

---

## Workflow: CI Operations

CI operations use the provider-agnostic `ci` router. The router resolves the active provider by scanning `providers[]` in marshal.json for the entry with `category == "ci"` and deriving the key from its `skill_name` (e.g., `plan-marshall:workflow-integration-github` -> `github`), then delegates to the matching provider script.

**Note**: CI commands use a different notation — they route through `tools-integration-ci`, not `manage-config`. `providers[]` is the single source of truth for CI provider identity; `manage-config` does not store a separate CI provider block. Actual CI operations live in the `workflow-integration-github` (or `workflow-integration-gitlab`) and `workflow-integration-git` skills.

### Example: View Issue

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci issue view --issue 123
```

### Available CI Operations

- `pr create` / `pr view` / `pr list` / `pr merge` / `pr close` / `pr ready` / `pr edit`
- `pr reviews` / `pr comments` / `pr reply` / `pr resolve-thread` / `pr thread-reply`
- `pr auto-merge`
- `ci status` / `ci wait` / `ci rerun` / `ci logs`
- `issue create` / `issue view` / `issue close`

---

## API Reference

> Full API specification: See [standards/api-reference.md](standards/api-reference.md).

| Noun | Key Verbs |
|------|-----------|
| `skill-domains` | list, get, get-defaults, get-optionals, set, set-inclusion, add, validate, detect, configure, get-extensions, set-extensions, get-available |
| `resolve-domain-skills` | `--domain --profile` (aggregates core + profile skills) |
| `resolve-workflow-skill` | `--phase` (resolve system workflow skill) |
| `resolve-workflow-skill-extension` | `--domain --type` (outline, triage, marker-detect) |
| `get-workflow-skills` | Get all workflow skills from system domain |
| `get-skills-by-profile` | `--domain` (skills organized by profile) |
| `ext-defaults` | get, set, set-default, list, remove |
| `system` | retention get, retention set |
| `project` | `get/set` (the admitted field set is exactly the `DEFAULT_PROJECT` keys in `scripts/_config_defaults.py` — that mapping doubles as the fail-closed whitelist BOTH verbs validate against, so it is the set, not a copy of it), `pr-decision --changed-files N` (resolve the two PR-batching knobs into a `ride`\|`split` verdict) |
| `orchestrator` | `get`/`set --field {parallelization_scope\|auto_emit\|use_worktree\|decision_confidence_threshold\|epic_md_warn_bytes}` (whitelist-guarded scalar knobs on the top-level `orchestrator` block, a sibling of `plan`: `parallelization_scope` int >= 1, `auto_emit` bool, `use_worktree` bool, `decision_confidence_threshold` int 0 to 100 — the `handle-open` decide-vs-present boundary, whose semantics live in [standards/data-model.md](standards/data-model.md#orchestratordecision_confidence_threshold), and `epic_md_warn_bytes` int >= 1 — the advisory `epic.md` compaction threshold, whose semantics live in [standards/data-model.md](standards/data-model.md#orchestratorepic_md_warn_bytes). `use_worktree` is main-anchored — `get` reports the main checkout's effective value, and `set` must run from the main checkout and refuses a flip while ledger state would be stranded. `orchestrator.effort.*` is NOT handled here — see the `effort` row's `orchestrator[...]` scope forms.) |
| `interaction-mode` | `get`/`set --field interaction_mode --value {basic\|advanced\|expert}` (whitelist-guarded read/write of the top-level `interaction_mode` scalar preference, a sibling of `plan`: absent key falls back to the `advanced` default; an out-of-schema value fails closed. See `standards/interaction-mode.md` for the mode-to-behaviour mapping.) |
| `plan` | `{phase} get/set` (incl. gate_mode planning gates + flat finalize automation knobs), `{phase} step get/set` (one-stop keyed-map step-param read/write; ceremony gates ride the step `lane` param), set-steps, add-step, remove-step, set-max-iterations |
| `effort` | `read` (role/phase/`--default` resolver; `--role orchestrator`\|`orchestrator.{analyze\|decompose\|reader}` resolves the sibling `orchestrator.effort` block, clamped to `orchestrator.effort.max`), `resolve-target` (same lookup plus `execution-context-{level}` target-name computation), `apply-preset --preset` (whole-tree writer), `set --scope {phase}.{role}\|plan\|orchestrator[.{analyze\|decompose\|reader}\|default\|max] --level` (surgical per-scope writer), `identify` (read-only recogniser: reconstructs the on-disk `{default, roles}` payload and classifies it against the preset ladder as `current`\|`previous-ladder`\|`custom`\|`not_configured`, returning the wizard's ready-to-print `message`) |
| `ci` | get, get-provider, get-tools, get-command, set-provider, set-tools, persist |
| `build-map` | `seed` (re-seed `build.map` from applicable extensions, write-once; `--force` clears + re-derives), `read` (effective map from `build.map`, fail-closed when absent), `drift` (read-only diff of persisted vs derived map: `in_sync` + per-domain added/removed globs) |
| `build-decision` | `[--command] --plan-id` (the sole build/no-build authority's three-value verdict: `build` / `not_necessary` / `unknown`; the latter two each carry a log-friendly `reason`, and `unknown` — an unresolvable footprint — must never be collapsed into `not_necessary`. `--command` is an optional echo-only label that never enters the predicate — omit it for the command-free plan-wide verdict) |
| `finalize-steps` | `apply-preset --preset` (write `plan.phase-6-finalize.steps` from a named preset), `list-ask-lane` (enumerate steps whose effective `lane` is still the unresolved `ask`), `set-lane --step-id --lane [--plan-id]` (persist a resolved `off`/`standard`/`full` lane override; a reader-valid value this verb does not write — `minimal`/`ask` — is rejected with a message naming the generic `step set --param lane` route; an `off` on a step whose resolved `lane.class` is immune to it is rejected on BOTH channels by the same predicate the generic writer uses, while an unresolvable class is permitted; `--plan-id` is the channel selector — absent writes project-wide marshal.json, present writes only that plan's `status.metadata.finalize_step_overrides`) |
| `init` | Initialize marshal.json (with optional `--force`) |
| `normalize-keys` | Re-write `marshal.json` with the canonical top-level key order (reuses the `save_config` key-order writer). Idempotent and byte-stable on a canonical file; returns `unrecognized_keys` and a `warning` status naming any top-level key it could not order — a key absent from `CANONICAL_TOP_LEVEL_KEY_ORDER`, appended out of canonical position rather than dropped |
| `steps-sort` | Re-sort `plan.phase-6-finalize.steps` into ascending frontmatter `order` (silent, idempotent, values byte-identical; reuses the manifest composer's `_sort_steps_by_frontmatter_order` choke-point; `phase-5-execute.verification_steps` is out of scope; unresolvable-order steps pinned at their original index) |
| `domain-detect` | `--plan-id [--domain-override] [--affected-files CSV]` (deterministic detector for phase-1-init Step 7 and phase-2-refine; walks `request.md` clarified narrative for explicit mentions of configured `skill_domains` and their bundle aliases; returns the multi-valued `domains` SET plus `candidates` (narrative matches, offered first in the multiSelect prompt), `additional_candidates` (the remaining configured non-system domains — neither a narrative match nor already supplied by the `always_on` / `file_globs` legs — offered as the prompt's second group so a configured-but-unmatched domain stays selectable), `always_on`, `glob_matched`, `ambiguous`, `source`, `reason`. `ambiguous` is `true` on a detector multi-match; a zero-match is silent whether it resolves on a `file_globs` hit (`reason=inclusion_only_resolve`) or over-provisions the offerable set — under `reason=over_provisioned_always_on_only` when only the project-wide `always_on` leg contributed, and under `reason=over_provisioned_resolve` when all three legs were empty. The optional `--affected-files` CSV is the file signal for the `file_globs` leg (refine passes the real affected files; init falls back to narrative path tokens). No LLM dispatch fallback applies.) |
| `domain-narrow` | `--plan-id [--affected-files CSV] [--apply]` (the narrowing counterpart to `domain-detect`, invoked once at end-of-outline; drops a domain from `references.domains` only when all four legs of the safety bound agree it is droppable — no already-resolved task depends on it, the `always_on` leg does not claim it, the `file_globs` leg does not claim it against the declared footprint, and the `deliverable` leg does not claim it via a deliverable-declared `domain:` field. The synthetic `system` domain is EXEMPT from that bound rather than judged by it — it is filtered out of the mapping the inclusion legs evaluate, so it is retained unconditionally and its provenance records the `system_exempt` marker instead of an empty `claimed_by`. Returns `retained[]`, `dropped[]`, `provenance[]` (one entry per domain in the pre-narrowing set), `report` (the one-line summary), and `narrowed`. A strict subset operation: it never adds a domain, and an `always_on` domain is structurally exempt. The footprint is read from `references.affected_files`, which keeps the paths a list end to end; `--affected-files` is an OPTIONAL out-of-band override and is the lossy surface (a path containing a comma splits into two, and the joined string has to be interpolated into a shell command line). Narrowing still refuses to run when neither source yields a footprint. When the pass would drop every user domain it returns `would_empty` and writes nothing; a set with nothing droppable (already empty, or `system`-only) is a success no-op. Without `--apply` it is read-only; with `--apply` it persists the retained set (no LLM dispatch).) |
| `recipe-match` | `--request-text [--threshold 0.6]` (Tier 1 recipe-match for phase-1-init; scores free-form request text against the live recipe registry via the shared `recipe_scoring` core; returns ranked `matches[]` + `top_match` + `meets_auto_route_threshold`. Heuristic-first, zero LLM call inside the script — the bounded LLM fallback is orchestrator-driven.) |
| `aspect-classify` | `--request-text [--threshold 0.7]` (request-aspect classifier for phase-1-init; scores free-form request text against fixed analysis/planning/implementation keyword tables via `recipe_scoring.tokenize`; returns `aspect` + `confidence` + per-aspect `breakdown`. A winning analysis/planning aspect is accepted only when its `_overlap_score` confidence clears `>= --threshold` (default `0.7`, NO `0.6` cap) AND beats the implementation overlap; below threshold the conservative `implementation` fallback applies. The verb classifies request INTENT only and has no say in build necessity — that is the `build-decision` verdict's exclusive province. Heuristic-first, zero LLM call inside the script — the bounded LLM fallback is orchestrator-driven.) |

---

## Data Model

### marshal.json Location

`.plan/marshal.json`

### Structure

The defaults template contains only `system` domain. Technical domains (java, javascript, etc.) are added during project initialization based on detection or manual configuration. Technical domains store only `bundle` reference and `workflow_skill_extensions` -- profiles are loaded at runtime from `extension.py`.

**Example** (Java project after init):

```json
{
  "skill_domains": {
    "system": {
      "defaults": ["plan-marshall:persona-plan-marshall-agent"],
      "optionals": ["plan-marshall:persona-plan-marshall-agent"]
    },
    "java": {
      "bundle": "pm-dev-java",
      "workflow_skill_extensions": {
        "triage": "pm-dev-java:ext-triage-java"
      }
    }
  },
  "system": {
    "retention": {
      "logs_days": 1,
      "archived_plans_days": 5,
      "lessons_superseded_days": 0,
      "no_plan_body_days": 7,
      "build_results_days": 5,
      "temp_on_maintenance": true,
      "plugin_cache_keep_versions": 5,
      "plugin_cache_keep_days": 3
    }
  },
  "build": {
    "queue": {
      "max_retries": 10
    }
  },
  "plan": {
    "phase-1-init": {
      "branch_strategy": "feature",
      "deep_lane": "auto",
      "escalation": "auto",
      "auto_route_recipe": true,
      "auto_route_recipe_threshold": 0.6,
      "lane_selection": "ask",
      "lane_prune_thresholds": {
        "confidence_complete": 95,
        "linear_change_max_deliverables": 1
      }
    },
    "phase-2-refine": {
      "confidence_threshold": 95,
      "compatibility": "breaking",
      "revalidation": "auto"
    },
    "phase-3-outline": {
      "plan_without_asking": false,
      "q_gate_validation": "once"
    },
    "phase-5-execute": {
      "commit_and_push": true,
      "max_iterations": 5,
      "per_deliverable_build": ["default:verify:compile", "default:verify:module-tests"],
      "verification_steps": {
        "default:verify:quality-gate": {},
        "default:verify:module-tests": {},
        "default:verify:coverage": {}
      }
    },
    "phase-6-finalize": {
      "max_iterations": 3,
      "finalize_without_asking": true,
      "loop_back_without_asking": true,
      "qgate": "auto",
      "steps": {
        "default:push": {},
        "default:create-pr": {},
        "plan-marshall:automatic-review": { "required_bots": "", "optional_bots": "", "review_bot_buffer_seconds": 180 },
        "default:sonar-roundtrip": {
          "touched_file_cleanup": "new_code_only",
          "do_transition": false,
          "ce_wait_timeout_seconds": 600
        },
        "default:lessons-capture": {},
        "default:branch-cleanup": {
          "pr_merge_strategy": "squash",
          "final_merge_without_asking": true,
          "auto_rebase_threshold": "no_overlap_only"
        },
        "default:archive-plan": {}
      }
    }
  }
}
```

### Phase-Local gate_mode Gates and Automation Knobs

The three surviving lifecycle gates ride the `gate_mode` enum as flat phase-local knobs, each owned by the phase whose decision machinery consumes it. Each takes `auto|always|never` (validated at set-time by `validate_gate_mode`): `auto` defers to the existing machinery (lane router / refine revalidation), `always` forces the gate in, `never` skips it. The finalize automation knobs are boolean.

**gate_mode planning gates:**

| Gate | Owning phase | Controls |
|------|--------------|----------|
| `deep_lane` | `phase-1-init` | Whether the precondition-driven deep planning lane runs (phase-1-init lane router). `never` forces light, but a hard escalation still ratchets unless `escalation: never` is also set. |
| `escalation` | `phase-1-init` | Whether the hard-escalation safety ratchet (explosion / build-break / premise) stays live. `auto` keeps it live; `never` is the explicit full-speed-full-risk opt-in. |
| `revalidation` | `phase-2-refine` | Whether the premise / narrative-vs-code safety check runs (light lane + deep refine). |

**Finalize ceremony gates (per-element `lane` override, not run-at-all):** the five finalize ceremony gates — `qgate`, `functional_review`, `code_review`, `simplify`, `security_audit` — are each governed by their owning step's `steps.<step>.lane` override, resolved by the manifest ceremony transform: `off` → `never`, `minimal` → `always`, and every other accepted lane value (`standard`, `full`, `ask`, or an absent override) → `auto`. Set via `plan phase-6-finalize step set --step-id <owning-step> --param lane --value <value>`. The owning steps are `default:pre-push-quality-gate` (qgate), `default:functional-review` (functional_review), `default:code-review` (code_review), `default:finalize-step-simplify` (simplify), `default:finalize-step-security-audit` (security_audit).

**Flat phase-1-init recipe-match knobs (under `phase-1-init`):**

| Field | Type | Default | Meaning |
|-------|------|---------|---------|
| `auto_route_recipe` | bool | `true` | Whether a high-confidence Tier 1 recipe match (top confidence `>= auto_route_recipe_threshold`) auto-routes to the matched recipe without prompting. `false` proposes the ranked matches via `question` first. |
| `auto_route_recipe_threshold` | float | `0.6` | Auto-route confidence threshold for the Tier 1 recipe match. Default `0.6` because free-form requests carry no plan domain/scope, so keyword-overlap-only confidence caps at `0.6` — the same threshold the `recipe-match` verb's `--threshold` default uses. The `aspect-classify` verb is unrelated: it scores via `_overlap_score` (request-token / keyword-table overlap fraction, 0.0–1.0) with NO `0.6` cap, so it carries its own `0.7` default threshold — do not conflate the two. |

**Execution-profile lane knobs (under `phase-1-init`):**

The lane mechanism's per-element vocabulary (the closed `lane.class` enum, the class→default tier table, the prune-predicate names) is owned by [`extension-api/standards/ext-point-lane-element.md`](../extension-api/standards/ext-point-lane-element.md); these knobs carry only the project-level posture / override / threshold config the manifest composer resolves over that contract.

| Field | Type | Default | Meaning |
|-------|------|---------|---------|
| `lane_selection` | enum(`ask`\|`auto`) | `ask` | Whether init PROMPTS for the execution-profile posture (`ask` surfaces the minimal/standard/full dialogue) or silently takes the computed projection (`auto`). Validated by `validate_lane_selection`. Mirrors the `deep_lane` / `finalize_without_asking` ask/auto family. |
| `lane_prune_thresholds` | dict(`confidence_complete`, `linear_change_max_deliverables`) | `{confidence_complete: 95, linear_change_max_deliverables: 1}` | Tunable numeric thresholds the `standard` posture evaluates its prunable-element predicates against at manifest-compose time. `confidence_complete` (int 0–100) is the post-init confidence floor that prunes `refine`; `linear_change_max_deliverables` (int ≥ 1) is the deliverable-count ceiling that prunes the 4-plan decomposition element. The boolean predicates (`no_code_delta`, `footprint_no_lesson_component`) carry no threshold. Validated by `validate_lane_prune_thresholds` (exact key set; ranges enforced). |

**Per-element lane override** (`plan.<phase>.steps.<step>.lane`, value ∈ `off`\|`minimal`\|`standard`\|`full`\|`ask`, validated by `validate_lane_override`): pins any lane-participating element to a fixed posture cutoff via the same nested step-param channel finalize-step params use — `off` never runs it, `minimal` force-keeps it in every posture, `standard`/`full` pin its tier, `ask` always surfaces it individually in the init dialogue. Absent by default — the shipped per-element default lives in each element's frontmatter `lane:` block, and `marshal.json` carries only the project / meta overrides.

**An `off` the element's class makes inert is REFUSED at the writer, not stored.** An `off` on an element whose `lane.class` is a mandatory-floor class (`core` / `derived-state` — the closed immune set owned by [`extension-api/standards/ext-point-lane-element.md`](../extension-api/standards/ext-point-lane-element.md)) is ignored by the composer, so storing it would accept a setting that can never take effect. BOTH lane writers reject it through one shared predicate, and an unresolvable class is permitted rather than refused — see [api-reference.md § Class-immunity set-time validation](standards/api-reference.md#class-immunity-set-time-validation-lane-off) for the verbatim message and the fail-toward-permitting rule.

**Flat finalize automation knobs (boolean, under `phase-6-finalize`):**

| Field | Default | Meaning |
|-------|---------|---------|
| `finalize_without_asking` | `true` | Auto-continue into finalize after execute. |
| `loop_back_without_asking` | `true` | Auto-re-enter on a finalize loop_back outcome, bounded by `max_iterations` (and `max_wait_iterations` for a wait round). |

`max_wait_iterations` (integer, default `10`) is the finalize WAIT budget: the number of rounds one requesting source may spend waiting on an external quota, admitted under the `{source}#await` key of `loop_back_budgets` and separate from `max_iterations`. A wait round costs no fix round, and a wait exhaustion halts on its own count with its own grant remedy. The default matches the operator's standing review-quota policy of ten waits.

(`final_merge_without_asking` is NOT flat — it is a step-owned param nested under the `default:branch-cleanup` step; see the step-owned param tables below.)

**Step-owned params (nested under their owning step in the `phase-6-finalize.steps` keyed map):**

`default:sonar-roundtrip` (the `sonar_` prefix is dropped within the scoped object):

| Param | Type | Default | Meaning |
|-------|------|---------|---------|
| `touched_file_cleanup` | enum(`new_code_only`\|`touched_files_zero`) | `new_code_only` | Cleanup-scope for the Sonar roundtrip success criterion. `new_code_only` (lean default) anchors success on new-code issues == 0; `touched_files_zero` also sweeps pre-existing issues on touched files. Validated by `validate_sonar_touched_file_cleanup`. |
| `do_transition` | bool | `false` | Gate for the server-side SonarCloud dismissal path. `false` routes FALSE-POSITIVE / WON'T-FIX dispositions through in-code suppression; `true` re-enables `sonar_rest transition` dismissal. Consumed by triage Step 3c as the fall-through gate. |
| `ce_wait_timeout_seconds` | int | `600` | Budget (seconds) for the synchronous in-Python CE-readiness wait in `sonar.py fetch_findings` — sibling of the flat `checks_wait_timeout_seconds`; overridable by `--ce-wait-timeout`. |

`plan-marshall:automatic-review`: `required_bots` and `optional_bots` (comma-separated bot-kinds, both default **EMPTY**) — the review-bot participation classification. A required bot's silence is a failure and gates the completeness quorum; an optional bot's silence never gates; a bot in NEITHER list is warned about but STILL ingested (the two lists classify, they do not admit). Each entry maps one-to-one to a `standards/{bot_kind}.md` registry doc. Both default empty so a never-asked key stays distinguishable from an answered-empty value; the three-valued `bot_lists_provenance` (`never_asked` / `migrated` / `answered`) records which. See [`standards/data-model.md`](standards/data-model.md) for the provenance contract and [`../automatic-review/standards/bot-participation-contract.md`](../automatic-review/standards/bot-participation-contract.md) for the participation semantics and the failure taxonomy. `review_bot_buffer_seconds` (int, default `180`) — max-wait ceiling for `pr wait-for-comments`. `default:branch-cleanup`: `pr_merge_strategy` (default `squash`), `final_merge_without_asking` (bool, default `true`), `auto_rebase_threshold` (default `no_overlap_only`).

**Access shape.** Read/write each FLAT knob through the standard `plan <phase> get/set --field <knob>` verb — e.g. `plan phase-1-init get --field deep_lane`, `plan phase-6-finalize get --field finalize_without_asking`. Read/write each STEP-OWNED param — including a ceremony gate's `lane` override — through the one-stop `plan phase-6-finalize step get/set --step-id {step} [--param {k} --value {v}]` verb against the marshal.json keyed-map serial form (the global-config default + wizard write target), or via the plan-local manifest snapshot `manage-execution-manifest step-params get/set` (the per-plan runtime read/override). See [§ Workflow: Phase-Local gate_mode Gates and Automation Knobs](#workflow-phase-local-gate_mode-gates-and-automation-knobs).

**Default source.** The `Default` column above is not held in any centralized constant. Each param-owning step declares its params self-describingly in the `configurable:` block of its body-doc frontmatter; the finalize-step defaults seed (`get_default_config()`) materializes them by delegating each built-in step id through the `plan-marshall:extension-api:configurable_contract` parser (`resolve_step_defaults_optional`, ownerless steps → `null`). The parser is the single fail-loud source of truth for a valid step-param declaration — see [`extension-api` SKILL.md § Configurable step-param contract](../extension-api/SKILL.md#configurable-step-param-contract).

### Build-Queue Settings

The `build.queue` block lives under the top-level `build` block in marshal.json (peer to `build.map`, not under `plan.*`) because the build queue is a project-wide, cross-plan resource — every session bounds its concurrent builds against the same shared queue. `max_retries` is its one key, seeded into a fresh marshal.json by `init` and back-filled into existing projects by `sync-defaults`.

| Field | Default | Meaning |
|-------|---------|---------|
| `max_retries` | `10` | Number of times the build wrapper re-polls a `blocked` admission before giving up. Legitimately per-repo: it bounds only THIS caller's own wait loop and is never evaluated against another caller's entries. |

Edit it directly in marshal.json — it is an operator-visible JSON integer at the top level.

**The slot cap, the memory reserve and the reap threshold are NOT `marshal.json` keys.** All are machine-global — one value per host, shared by every checkout contending for the one machine-global `build-queue.json` — so none is seeded here, and a copy sitting in `marshal.json` takes no effect:

| Setting | Home | Managed with |
|---------|------|--------------|
| `build.queue.max_slots` (the build-slot cap, default `5`) | `~/.plan-marshall/marshalld/machine-config.json`, beside `registry.json` | `manage_build_server config get` / `config set --max-slots N` / `config migrate` |
| `build.queue.memory_reserve_mb` (the memory that must stay available before one more build starts) | the same `machine-config.json` | `manage_build_server config get` / `config set --memory-reserve-mb N` |
| `upper_limit_seconds` (the adaptive stale-reclaim threshold) | a top-level field of `~/.plan-marshall/build-queue.json` — the queue state whose entries it governs | `build_queue limit get` / `limit set --value N` |

A `build.queue.max_slots` key present in a repository's `marshal.json` **is not in effect**: the admitted cap is resolved cwd-independently from the machine-global file alone. Every `build_queue acquire` instead reports the key as `per_repo_max_slots: {value, in_effect: false}` and carries a `per_repo_max_slots_not_in_effect` warning, so a repository that still configures it learns so on every queued build. `manage_build_server config migrate` moves it in one step — it copies the value machine-wide **only when nothing is set there**, then removes the per-repo key, and when the two values differ it changes **neither** file and reports both. A `build.queue.upper_limit_seconds` key present in the main-anchored `run-configuration.json` is inert in the same way: `build_queue limit get` reports it as `per_repo_value` with `in_effect: false`.

Full contracts live where each script is documented — [`manage-build-server/SKILL.md`](../manage-build-server/SKILL.md) for the cap verbs and the daemon-reported cap, [`manage-locks/SKILL.md`](../manage-locks/SKILL.md) for the queue result fields and `limit get|set`.

---

## Standard Domains

> **Detailed reference**: See [standards/skill-domains.md](standards/skill-domains.md) for domain structure, profiles, and validation rules. See [standards/skill-domains-operations.md](standards/skill-domains-operations.md) for resolution commands and usage patterns.

### System Domain

The `system` domain contains execute-task skills and base skills applied to all tasks.

| Field | Purpose |
|-------|---------|
| `defaults` | Base skills loaded for all tasks (`plan-marshall:persona-plan-marshall-agent`) |
| `optionals` | Optional base skills available for selection |

### Technical Domains (Profile Structure)

Technical domains store `bundle` reference and `workflow_skill_extensions` in marshal.json. Profiles are loaded at runtime from `extension.py`.

| Profile | Phase | Purpose |
|---------|-------|---------|
| `core` | all | Skills loaded for all profiles |
| `implementation` | execute | Production code tasks |
| `module_testing` | execute | Unit/module test tasks |
| `integration_testing` | execute | Integration test tasks |
| `quality` | verify | Documentation, verification |

**Available Domains**:

| Domain | Bundle | Extensions |
|--------|--------|------------|
| `java` | `pm-dev-java` | triage |
| `javascript` | `pm-dev-frontend` | triage |
| `plan-marshall-plugin-dev` | `pm-plugin-development` | outline, triage |
| `documentation` | `pm-documents` | outline, triage |

Use `resolve-domain-skills --domain {domain} --profile {profile}` to get aggregated skills.

---

## Scripts

| Script | Notation |
|--------|----------|
| manage-config | `plan-marshall:manage-config` |

Script characteristics:
- Uses Python stdlib only (json, argparse, pathlib, xml.etree)
- Outputs TOON to stdout
- Outcome is read from the payload `status`, never from the exit code alone — an operation can fail and still exit 0. See [§ Exit-code convention for every script call](#exit-code-convention-for-every-script-call) above.
- Supports `--help` flag

---

## Integration

### Producers

| Client | Operation | Purpose |
|--------|-----------|---------|
| `marshall-steward` | init, skill-domains configure | Initialize and configure domains |
| `manage-architecture` | skill-domains set, ext-defaults | Set domain skills from enrichment |

### Consumers

| Client | Operation | Purpose |
|--------|-----------|---------|
| `phase-1-init` | plan get, resolve-domain-skills | Read plan config, resolve skills |
| `phase-3-outline` | domain-narrow | Narrow the plan's domain set once the declared footprint is known |
| `phase-5-execute` | resolve-domain-skills | Load skills for task execution |
| `manage-run-config` | system retention get | Read retention settings for cleanup |

---

## Canonical invocations

The canonical argparse surface for `manage-config.py`. The plugin-doctor `missing-canonical-block` rule checks that this section is PRESENT,
matching its heading only — the body is never read; `manage-invocation-invalid` derives
its accept-set from a live `--help` walk rather than from this section. Consuming skills xref this section by
name (e.g., "see `manage-config` Canonical invocations → `effort resolve-target`")
instead of restating the command inline.

### init

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config init \
  [--force]
```

### skill-domains list

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains list
```

### skill-domains get

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains get \
  --domain DOMAIN
```

### skill-domains get-defaults

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains get-defaults \
  --domain DOMAIN
```

### skill-domains get-optionals

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains get-optionals \
  --domain DOMAIN
```

### skill-domains set

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains set \
  --domain DOMAIN [--profile PROFILE] [--defaults LIST] [--optionals LIST]
```

### skill-domains set-inclusion

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains set-inclusion \
  --domain DOMAIN [--always-on] [--file-globs CSV] [--excluded-skills CSV]
```

Sets the per-domain inclusion/veto keys `always_on` (bool), `file_globs` (list[str], via the comma-separated `--file-globs` CSV) and `excluded_skills` (list[str], via `--excluded-skills`) after `validate_domain_inclusion`. `--always-on` is a `BooleanOptionalAction` flag: pass `--always-on` to set it `true` or its `--no-always-on` companion to set it `false`; omitting the flag entirely leaves the persisted value untouched (each key is written independently). `excluded_skills` names skills (`bundle:skill` or bare) the repository forbids for the domain; `manage-personas` removes a matching skill when expanding a `profile × domain` cell, even when the module qualifies for it, and the architecture path applies the same veto when it builds `skills_by_profile`, when a re-enrichment merges into the already-persisted map, and when it serves the map. An empty CSV clears the list; omitting the flag leaves it untouched. The two inclusion keys govern the domain set in both directions: `domain-detect` unions the domains carrying them into `references.domains`, and `domain-narrow` treats the same claim as exemption from narrowing. See [standards/skill-domains.md § Domain Inclusion](standards/skill-domains.md) and [§ Skill Exclusions](standards/skill-domains.md).

A `file_globs` value set here is the **operator override, and it wins over the seed** `configure` writes (see `skill-domains configure` below). `configure` keys its snapshot on key PRESENCE rather than truthiness, so a deliberate `--file-globs ""` empty declaration is preserved across re-runs rather than silently re-seeded.

### skill-domains get-extensions

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains get-extensions \
  --domain DOMAIN
```

### skill-domains set-extensions

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains set-extensions \
  --domain DOMAIN --type {outline|triage|marker-detect} --skill SKILL_REF
```

### skill-domains add

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains add \
  --domain DOMAIN [--defaults LIST] [--optionals LIST]
```

### skill-domains validate

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains validate \
  --domain DOMAIN --skill SKILL_REF
```

### skill-domains detect

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains detect
```

### skill-domains get-available

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains get-available
```

### skill-domains configure

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains configure \
  --domains LIST
```

Rebuilds each named domain's config from its owning bundle's extension. Alongside the bundle reference and `workflow_skill_extensions`, the rebuild seeds `skill_domains.{domain}.file_globs` from the extension's `provides_file_globs()` accessor — an accessor returning `[]` writes no key, so a domain that owns no distinct file type stays absent. The seed fires whenever the key is absent and is re-evaluated on **every** `configure`, not only the first, so an already-configured project is backfilled on its next run with no remove-and-re-add cycle. An operator value set through `set-inclusion` is snapshotted and restored over the rebuild, so it always wins. The seeded globs are read only by the `file_globs` inclusion leg — `domain-detect`'s widening pass and `domain-narrow`'s exemption test alike; they contribute no `build.map` route (ADR-004). See [standards/skill-domains.md § Domain Inclusion](standards/skill-domains.md).

### skill-domains discover-project

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains discover-project
```

### skill-domains attach-project

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains attach-project \
  --domain DOMAIN --skills LIST
```

### skill-domains active-profiles set

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains active-profiles set \
  --profiles LIST [--domain DOMAIN]
```

### skill-domains active-profiles remove

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config skill-domains active-profiles remove \
  [--domain DOMAIN]
```

### system retention get

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config system retention get
```

### system retention set

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config system retention set \
  --field FIELD --value VALUE
```

### project get

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config project get \
  --field FIELD
```

A `--field` outside the admitted set is refused with `error_type: unknown_field`
**before** the live `project` block is read — the same seam, and the same
whitelist, the `set` verb applies below, so neither verb can admit a name the
other refuses. The order is what makes it load-bearing: marshal.json is
operator-editable and `sync-defaults` preserves an already-present key without
inspecting it, so a retired or typo'd key sitting in the live block would
otherwise be served back as a success.

`--field working_prefixes` returns the canonical closed set of allowed
working-branch prefixes (a flat JSON array of strings, default
`["feature/", "fix/", "chore/"]`), falling back to the `DEFAULT_PROJECT`
default when the key is absent from marshal.json.

`--field user_language` returns the pinned answer language (default `auto`),
falling back to the same `DEFAULT_PROJECT` default when the key is absent.

A `user_language` read from the live `project` block is re-validated at this read
boundary and refused with `error_type: invalid_value` when it is not a non-empty
string — the read-side mirror of the `set` guard below. The `DEFAULT_PROJECT`
fallback arm is not re-validated, because the seed is self-validated. See
[standards/api-reference.md](standards/api-reference.md) § Noun: project for the
per-verb contract.

### project set

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config project set \
  --field FIELD --value VALUE
```

Scalar fields (e.g. `default_base_branch`) take a plain value; the list-valued
field `working_prefixes` takes a JSON array of strings that round-trips through
`get`. A non-array value (or an array containing a non-string item) is rejected
with `error_type: invalid_type`.

The two PR-batching knobs are scalar fields: `pr_strategy` (enum `compact`\|`distinct`,
default `compact`) is rejected with `error_type: invalid_value` when the value is
outside the enum; `pr_compact_max_changed_files` (int `>= 0`, default `150`) is
rejected with `error_type: invalid_value` when the value is a bool, a non-int, or
negative.

`user_language` (string, default `auto`) pins the language plan-marshall answers
the user in — no tag grammar is enforced, so `de`, `German`, and `pt-BR` are all
accepted; a non-string or empty value is rejected with
`error_type: invalid_value`, which is what stops the `true`/`false`/digit
coercion from persisting a non-string.

### project pr-decision

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config project pr-decision \
  --changed-files N
```

Resolves the two PR-batching knobs — `project.pr_strategy` and
`project.pr_compact_max_changed_files` (falling back to their `DEFAULT_PROJECT`
defaults when absent, exactly like `get`) — into a `ride`\|`split` verdict for a
change with `N` changed files. This is the documented single consult surface every
PR-opening guidance references (D2 create-pr, D3 ad-hoc full-PR-flow, D4
marshall-steward landing-cycle); consult it rather than re-deriving the
strategy/ceiling comparison in prose. Semantics: `distinct` ⇒ always `split`;
`compact` ⇒ `ride` when `changed_files <= max` else `split`. `--changed-files` is a
required int `>= 0`; a negative or non-int value returns `status: error`.

Output TOON shape:

```toon
status: success
decision: ride | split
strategy: compact | distinct
changed_files: N
max: 150
threshold: 151
```

`max` is the resolved compact ceiling (`pr_compact_max_changed_files`); `threshold`
is the first changed-file count that forces a split under the compact strategy
(`max + 1`).

### orchestrator get

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config orchestrator get \
  --field FIELD
```

Returns the stored value plus a `set` boolean distinguishing a configured value from an unset one. When unset, `value` falls back to the canonical default from `DEFAULT_ORCHESTRATOR` (so `auto_emit` reads `false`, `parallelization_scope` reads `1`, `decision_confidence_threshold` reads the seeded default, and `epic_md_warn_bytes` reads its seeded byte count; a field with no seeded default would read `null`). `--field` is checked against the scalar whitelist (`parallelization_scope`, `auto_emit`, `use_worktree`, `decision_confidence_threshold`, `epic_md_warn_bytes`); an unknown field is rejected before the read. `--field use_worktree` is read main-anchored: `value` is the effective value from the main checkout's `marshal.json` (named in the returned `knob_path`), so a `get` from a plan worktree reports what the store seam actually uses. A failed read is refused, never reported as a configured `false`: a file that cannot be read, is not valid JSON, is not a JSON object, or whose `orchestrator` block is not a dictionary answers `status: error` naming the file, with `reason` one of `unreadable`, `invalid_json`, `not_object` or `block_not_object` — for the caller's own `marshal.json` and the main-anchored one alike. An absent file, block or key is the only unset answer (`value: false`, `set: false`) — for the MAIN-ANCHORED file; a missing CALLER file is reported as `marshal.json not initialized` before that read is reached.

### orchestrator set

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config orchestrator set \
  --field FIELD --value VALUE
```

Writes one scalar knob into the top-level `orchestrator` block (a sibling of `plan`), rejecting an unknown `--field` against the same whitelist with `error_type: unknown_field`. Five known scalar fields: `parallelization_scope` (int `>= 1`; `bool` is rejected even though it is an `int` subclass) pre-fills the per-epic `parallelization_scope` ask in `plan-orchestrator` init; `auto_emit` (bool; the orchestrator-tier autonomy knob, default `false`) governs the post-landing queue-fill emit; `use_worktree` (bool, default `false`) routes the orchestrator ledger store through the shared ledger worktree; `decision_confidence_threshold` (int `0` to `100`, a `bool`, a float and every out-of-range value refused) is the `plan-orchestrator` `handle-open` verb's decide-vs-present boundary — its semantics live in [standards/data-model.md](standards/data-model.md#orchestratordecision_confidence_threshold) and are not restated here; and `epic_md_warn_bytes` (int `>= 1`, `bool`, a float and every non-positive value refused) is the advisory `epic.md` compaction threshold — its semantics live in [standards/data-model.md](standards/data-model.md#orchestratorepic_md_warn_bytes) and are not restated here. **`set --field use_worktree` must run from the main checkout**: it refuses with `use_worktree_requires_main_checkout` when the `marshal.json` it would write is not the main checkout's, and refuses a flip with `ledger_cutover_refused` (or `ledger_drift_unevaluable`) while ledger state would be stranded — see [standards/api-reference.md](standards/api-reference.md) § Noun: orchestrator. `orchestrator.effort.*` is NOT written here — see `effort set --scope orchestrator[...]` below.

### plan {phase} get

Applies to every phase sub-noun: `phase-1-init`, `phase-2-refine`, `phase-3-outline`,
`phase-4-plan`, `phase-5-execute`, `phase-6-finalize`.

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config plan {phase} get \
  [--field FIELD]
```

### plan {phase} set

Applies to every phase sub-noun (scalar verb).

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config plan {phase} set \
  --field FIELD --value VALUE
```

The scalar `set` verb rejects the keyed step-map field of `phase-5-execute`
(`--field verification_steps`) and `phase-6-finalize` (`--field steps`) with a
structured error and no mutation — those fields are keyed step-maps, not
scalars. Use `set-steps` / `add-step` / `remove-step` to manage the step map
and `step get` / `step set` for a step's nested params.

### plan phase-5-execute set-max-iterations / plan phase-6-finalize set-max-iterations

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config plan phase-5-execute set-max-iterations \
  --value N
```

### plan phase-5-execute set-steps / plan phase-6-finalize set-steps

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config plan phase-5-execute set-steps \
  --steps LIST
```

### plan phase-5-execute add-step / plan phase-6-finalize add-step

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config plan phase-5-execute add-step \
  --step STEP_REF
```

### plan phase-5-execute remove-step / plan phase-6-finalize remove-step

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config plan phase-5-execute remove-step \
  --step STEP_REF
```

### plan phase-6-finalize step get / plan phase-5-execute step get

Returns the complete nested param object for a step in a single call against the marshal.json keyed map.

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config plan phase-6-finalize step get \
  --step-id STEP_ID
```

### plan phase-6-finalize step set / plan phase-5-execute step set

Writes one step-owned param into the step's nested object (value-coerced).

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config plan phase-6-finalize step set \
  --step-id STEP_ID --param PARAM --value VALUE
```

### ext-defaults get

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config ext-defaults get \
  --key KEY
```

### ext-defaults set

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config ext-defaults set \
  --key KEY --value VALUE
```

### ext-defaults set-default

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config ext-defaults set-default \
  --key KEY --value VALUE
```

### ext-defaults list

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config ext-defaults list
```

### ext-defaults remove

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config ext-defaults remove \
  --key KEY
```

### effort read

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config effort read \
  [--role ROLE] [--phase PHASE] [--default]
```

### effort resolve-target

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config effort resolve-target \
  [--role ROLE] [--phase PHASE] [--default] \
  [--workflow WORKFLOW] [--plan-id PLAN_ID] [--caller CALLER]
```

`--workflow`/`--plan-id`/`--caller` are the dispatch-emission context: supply `--workflow` and the resolver emits the `[DISPATCH]` work-log line and the paired decision-log resolution record from this seam, per firing (see `ref-workflow-architecture` dispatch-logging.md). A resolve with no `--workflow` is a pure query and emits nothing. `--caller` defaults to `plan-marshall:manage-config`; `--plan-id none` (or omitted) routes the emission to the global log.

`--role orchestrator` (bare) or `--role orchestrator.{analyze|decompose|reader}` resolves against the sibling `orchestrator.effort` block instead of a `plan.<phase>` entry: `orchestrator.effort.{surface}` → `orchestrator.effort.default` (or the bare-string shorthand) → `plan.effort` → `inherit`, then CLAMPED to `orchestrator.effort.max` when set. The `reader` surface's resolved level is what the *dispatch site* composes into the read-only `execution-context-reader-{level}` variant (untrusted-text ingestion runs under the reader variant, not the write-capable one) — `resolve-target` itself still returns the plain `execution-context-{level}` target name.

### effort apply-preset

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config effort apply-preset \
  --preset PRESET
```

### effort set

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config effort set \
  --scope {phase}.{role}|plan|orchestrator[.{analyze|decompose|reader}|.default|.max] --level LEVEL
```

Surgical per-scope writer. `--scope {phase}.{role}` (e.g. `phase-6-finalize.verification-feedback`) writes one nested effort scope, preserving sibling sub-keys (a pre-existing scalar `effort` string is normalised into an object first). `--scope plan` writes the `plan.effort` plan-wide scalar. `--scope orchestrator` writes the `orchestrator.effort` scalar shorthand (a bare level string applying to every orchestrator surface); `--scope orchestrator.{analyze|decompose|reader}` writes one per-surface override (normalising a pre-existing scalar `orchestrator.effort` into an object first, seeding its prior value into `default`); `--scope orchestrator.default` writes the in-block fallback slot; `--scope orchestrator.max` writes the uplift **ceiling** that clamps every resolved orchestrator surface level on the ordinal ladder (an unset `max` is a no-op). Unknown phase/role, an unwritable `orchestrator.<key>` sub-key, and invalid `--level` are all rejected.

### effort identify

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config effort identify
```

Read-only recogniser. Reconstructs the `{default, roles}` payload from the on-disk effort config and classifies it against the preset ladder: `match: current` (equals a preset — `preset` names it), `previous-ladder` (equals a pre-respread shape no current preset matches — offer a re-apply of `preset`), `custom`, or `not_configured`. Returns a ready-to-print `message` the wizard's `Current: …` line displays. Recognises pre-respread preset shapes so a value re-spread never silently reclassifies a working config as `custom`.

### coverage read

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config coverage read \
  [--role ROLE] [--phase PHASE] [--default]
```

### coverage resolve

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config coverage resolve \
  [--role ROLE] [--phase PHASE] [--default]
```

### coverage expand

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config coverage expand \
  --thoroughness THOROUGHNESS --scope SCOPE
```

### resolve-domain-skills

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config resolve-domain-skills \
  --domain DOMAIN --profile PROFILE
```

### resolve-workflow-skill-extension

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config resolve-workflow-skill-extension \
  --domain DOMAIN --type {outline|triage|marker-detect}
```

### get-skills-by-profile

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config get-skills-by-profile \
  --domain DOMAIN
```

### list-recipes

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config list-recipes
```

### resolve-recipe

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config resolve-recipe \
  --recipe RECIPE_KEY
```

### recipe-match

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config recipe-match \
  --request-text REQUEST_TEXT [--threshold 0.6]
```

Tier 1 recipe-match: scores free-form `--request-text` against the live recipe registry using the shared `recipe_scoring` core (the same keyword/intent-overlap matcher the lesson auto-suggest path consumes). Returns the ranked `matches[]` (each with `key`, `name`, `skill`, `domain`, `scope`, `source`, `confidence`, `breakdown`), a `top_match`, and a `meets_auto_route_threshold` boolean (`true` only when the top match's confidence is `>= --threshold`, default `0.6` — the keyword-only scoring ceiling for free-form requests, so a perfect keyword match exactly meets the bar). Returns `status: success` with empty `matches` when nothing clears the minimum-confidence floor.

The verb is **heuristic-first**: it performs no LLM call and no plan-scoped read — only the free-form request text drives scoring (no plan domain/scope is available, so keyword overlap is the sole signal). The bounded LLM fallback for ambiguous matches is **orchestrator-driven** (phase-1-init), not part of this script — mirroring how `change-type-heuristic` and `planning-lane route` keep the LLM out of the script body.

Output TOON shape:

```toon
status: success
request_tokens[N]: [token, ...]
recipes_evaluated: N
threshold: 0.6
matches[N]{key,name,skill,domain,scope,source,confidence,breakdown}:
  ...
count: N
top_match:
  key: ...
  confidence: ...
meets_auto_route_threshold: true | false
```

### aspect-classify

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config aspect-classify \
  --request-text REQUEST_TEXT [--threshold 0.7]
```

Request-aspect classifier: tokenizes free-form `--request-text` via the shared `recipe_scoring.tokenize` and scores the token overlap against three fixed keyword tables — `analysis`, `planning`, and `implementation`. The higher of analysis/planning is the candidate aspect; it is accepted only when its `_overlap_score` confidence clears `>= --threshold` (default `0.7`) AND beats the implementation overlap. Otherwise the verb returns the conservative `implementation` fallback. The caller (phase-1-init) persists the resolved `aspect`.

**Scope**: the verb classifies request INTENT and nothing else. It has no say in whether a change needs a build — build necessity is decided exclusively by the `build-decision` verdict over the `build.map` globs and the live footprint (see [`doc/adr/004`](../../../../../doc/adr/004-The_file-to-build_contract_is_owned_by_build-system_extensions_not_languagecontent_domains.adoc) § "Amendment: `build-decision` is the sole build/no-build authority").

The `--threshold` here is **independent of** the `recipe-match` verb's `--threshold` and of the `auto_route_recipe_threshold` config knob. Those caps at `0.6` because plan-domain/scope blending is unavailable; `aspect-classify` uses a pure request-token overlap fraction (`_overlap_score`, range `0.0–1.0`) with NO `0.6` ceiling, so its `0.7` default is reachable and intentional. Do not conflate the two thresholds.

The verb is **heuristic-first**: it performs no LLM call and no plan-scoped read — only the free-form request text drives scoring. The bounded LLM fallback for genuinely ambiguous requests is **orchestrator-driven** (phase-1-init), not part of this script — mirroring `change-type-heuristic`'s heuristic-first / conservative-default contract.

Output TOON shape:

```toon
status: success
request_tokens[N]: [token, ...]
threshold: 0.7
aspect: analysis | planning | implementation
confidence: 0.0-1.0
scores:
  analysis: 0.0-1.0
  planning: 0.0-1.0
  implementation: 0.0-1.0
breakdown:
  analysis:
    score: 0.0-1.0
    matched_keywords[N]: [keyword, ...]
  planning:
    score: 0.0-1.0
    matched_keywords[N]: [keyword, ...]
  implementation:
    score: 0.0-1.0
    matched_keywords[N]: [keyword, ...]
```

### resolve-outline-skill

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config resolve-outline-skill \
  --domain DOMAIN [--domain DOMAIN ...]
```

`--domain` is **repeatable** — the verb is an N-to-1 selector over the plan's whole domain roster, not a single-domain lookup. Each supplied domain is an independent producer of at most one `outline_skill`; a domain key the project does not configure contributes nothing and is not an error. Every response carries the roster: `domains` (the caller-supplied list, order preserved) and `domain_count` (its length). Three branches, discriminated by `source`:

| Branch | `source` | `skill` | Extra fields |
|--------|----------|---------|--------------|
| Exactly one DISTINCT skill resolves | `domain_specific` | the resolved skill | `resolved_from` — the first domain that declared it |
| No domain resolves a skill | `generic` | `none` | `reason: no_domain_skill` |
| More than one distinct skill competes | `generic` | `none` | `reason: multiple_domain_skills`, `competing_skills` — the distinct candidates, in first-declaring-domain order |

`reason` is present on the two `generic` branches only, and is diagnostic: a consumer branches on `source`, then reads `reason` to tell an unconfigured roster from a contended one. The contention branch reports `competing_skills` rather than silently collapsing into the generic fallback, so a suppressed candidate is visible to the caller.

### list-finalize-steps

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config list-finalize-steps
```

### list-verify-steps

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config list-verify-steps
```

### finalize-steps set-lane

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config finalize-steps set-lane \
  --step-id STEP_ID --lane {off,standard,full} [--plan-id PLAN_ID]
```

Persists a resolved per-element `lane` override for one finalize step. `--plan-id` is the **channel selector** and the only argument distinguishing the two declaration channels: omit it to write the project-wide `marshal.json` `plan.phase-6-finalize.steps[<step>].lane`, supply it to write only that plan's `status.metadata.finalize_step_overrides[<step>].lane` and leave `marshal.json` byte-unchanged. The composer merges both (plan-local ▸ marshal) into the one map every per-element reader consults. The `--lane` values above are the resolved answers an operator dialogue produces; the reader enum additionally accepts the `minimal` / `ask` seed values, which only shipped frontmatter and marshal seeding emit. Those two are validated in the **handler**, not by an argparse `choices=`, so the refusal can name the generic `step set --step-id <id> --param lane --value <value>` verb that does write them — a bare argparse rejection would state only that the value is not in a three-element set, which is misleading for a value the composer honours.

### domain-detect

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config domain-detect \
  --plan-id PLAN_ID [--domain-override DOMAIN] [--affected-files CSV]
```

Returns the multi-valued `domains` SET plus `candidates` / `additional_candidates` / `always_on` / `glob_matched` / `ambiguous` / `source` / `reason`. `candidates` is the detector's narrative matches; `additional_candidates` is the remaining configured non-system domains — neither a narrative match nor already supplied by the `always_on` / `file_globs` legs — so the caller's ambiguous-branch prompt offers `candidates` first and `additional_candidates` second, keeping a configured-but-unmatched domain selectable. Callers branch on whether `candidates` / `additional_candidates` are empty, never on the `reason` code. A zero match resolves silently when a `file_globs` hit supplies the set (`reason=inclusion_only_resolve`), or by over-provisioning the whole offerable set — under `reason=over_provisioned_always_on_only` when only the project-wide `always_on` leg contributed, and under `reason=over_provisioned_resolve` when all three legs were empty. `--affected-files` (comma-separated) is the file signal for the `file_globs` inclusion leg — refine supplies the real affected files; init falls back to path-like tokens extracted from the narrative. Read-only: it reads config + `request.md` and writes nothing (no LLM dispatch).

### domain-narrow

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config domain-narrow \
  --plan-id PLAN_ID [--affected-files CSV] [--apply]
```

The narrowing counterpart to `domain-detect`. Every leg upstream of it only ever widens `references.domains`, so a domain admitted by early over-provisioning — before any file footprint existed to rank with — can otherwise never leave the set. This verb removes it once the declared footprint is known.

A domain currently in the set — other than the synthetic `system` domain, which is exempt from the bound entirely (below) — is **droppable** exactly when all four legs of the safety bound agree:

1. no already-resolved task depends on it (vacuously true at the end-of-outline site, where no task exists yet);
2. the `always_on` inclusion leg does not claim it — an `always_on` domain is structurally exempt from narrowing, under any footprint;
3. the `file_globs` inclusion leg does not claim it against the declared footprint;
4. the `deliverable` leg does not claim it — the domain is not declared in any deliverable's `**Metadata:**` `domain:` field in the plan's solution outline.

**The synthetic `system` domain is EXEMPT from the bound, not judged by it.** It is not an implementation domain, so it is filtered out of the mapping the inclusion legs are evaluated over — no leg can contain it and none ever looks at it. Judging it by the bound would drop it on the strength of legs that were structurally incapable of claiming it, which is not the bound agreeing. It is therefore retained unconditionally, and its provenance entry carries the `system_exempt` marker rather than an empty `claimed_by`. The marker is deliberately **not** a fourth `always_on`-style leg name: an exemption from evaluation is not a claim, and naming it as a leg would record an evaluation that never ran.

Everything not droppable is retained, so narrowing is a strict subset operation over the CURRENT set: it never adds a domain, and it retains every current domain that `always_on`, `file_globs`, or the deliverable leg claims. The bound is `always_on ∪ file_globs_matched ∪ deliverable_declared` **intersected with the current set** — not a superset of the inclusion union itself. A domain the inclusion legs would claim but which is absent from `references.domains` stays absent, because this verb only ever removes; adding one back is `domain-detect`'s job, not narrowing's. The inclusion semantics are not re-implemented here — the leg helpers are shared with `domain-detect`, so they keep exactly one home. See [standards/skill-domains.md § Domain Inclusion](standards/skill-domains.md).

The footprint comes from `references.affected_files` by default — a list, so a path containing a comma survives it, and nothing has to be interpolated into a shell command line. `--affected-files` (comma-separated) remains as an out-of-band override and carries both of those hazards; pass it only when the footprint is genuinely not the plan's own. Narrowing refuses to run when neither source yields a footprint (`footprint_unreadable` / `footprint_empty`): without one it has no evidence to act on.

Returns `retained[]`, `dropped[]`, `provenance[]`, `report`, and `narrowed`. `provenance` carries exactly one entry per domain in the PRE-narrowing set — `{domain, claimed_by}` — where `claimed_by` names the legs that claimed it (`task` / `always_on` / `file_globs` / `deliverable`) and an empty `claimed_by` records that no leg did, which is why the domain was dropped. The one value that is not a leg name is `system_exempt`, carried by the synthetic `system` domain: it marks a domain retained by exemption, with no leg evaluated. A retained domain therefore never carries an empty `claimed_by`, which is what keeps the empty-means-dropped reading exact. `report` is the one-line user-facing summary and is emitted on both outcomes.

The four outcomes stay mutually distinguishable, so a verb that could not look never renders as one that looked and found nothing:

| Outcome | Return |
|---------|--------|
| Narrowing ran and dropped domains | `status: success`, `narrowed: true`, non-empty `dropped[]` |
| Narrowing ran and found nothing droppable | `status: success`, `narrowed: false`, empty `dropped[]` |
| Narrowing would drop every user domain it evaluated | `status: error`, `error: would_empty`, nothing written |
| Narrowing could not evaluate | `status: error`, plus the `error` / `message` pair specified below |

**The could-not-evaluate arm carries exactly `status`, `error`, and `message` — and none of the success fields.** `error` is one of the reason codes below; `message` is its human-readable explanation, naming the path or value that could not be read. `plan_id`, `retained[]`, `dropped[]`, `provenance[]`, `report`, and `narrowed` are **absent** on this arm. A caller that reads `dropped[]` without branching on `status` first therefore finds no key at all, rather than an empty list it would read as "looked, and nothing was droppable".

The reason codes below are the complete set the verb can return: every `status: error` return in [`scripts/_cmd_domain_narrow.py`](scripts/_cmd_domain_narrow.py)'s `cmd_domain_narrow` is listed here, and that function is the declaring source to re-read this table against whenever either is touched.

| `error` | Raised when |
|---------|-------------|
| `plan_dir_not_found` | The plan directory does not exist. |
| `domains_unreadable` | `references.json` carries no readable `domains` list, so there is no set to narrow. Under `--apply` this code is also returned when the re-read `domains` set differs from the evaluated one — a concurrent `references.json` change landed mid-call — so the stale retained set is never written over it. |
| `marshal_not_readable` | `marshal.json` could not be loaded, so no inclusion leg could be evaluated. |
| `no_skill_domains_configured` | `marshal.json` configures no `skill_domains`, so no inclusion leg could be evaluated. |
| `footprint_unreadable` | `references.json` carries no readable `affected_files` list and no `--affected-files` override was given, so the `file_globs` leg had no footprint to evaluate against. |
| `footprint_empty` | The declared footprint resolved to zero paths, so narrowing has no evidence to act on and refuses to drop any domain. |
| `task_leg_unreadable` | A `TASK-*.json` could not be read, **or carries no usable domain** — it is not a JSON object, or its required `domain` field is absent, empty, or not a string — so the task leg of the safety bound could not be evaluated. Both shapes are an **error**, never evidence that no task claims the domain: skipping either would silently remove the domain that file claims from the leg, and the run would then report `status: success` with that domain dropped and an empty `claimed_by` — publishing "no leg claimed it" for a leg that never looked. |
| `deliverable_leg_unreadable` | `solution_outline.md` exists but could not be read — any `OSError` other than absence (a permission denial, a path that is a directory) or a `ValueError` (undecodable bytes) — so the deliverable leg of the safety bound could not be evaluated. An **error**, never evidence that no deliverable declares the domain: returning the empty set there would empty the leg while another leg still retains a user domain, so narrowing would succeed having never consulted deliverable declarations. An absent outline still yields the empty set. |
| `would_empty` | The pass would drop every user domain it evaluated — narrowing itself is what empties the set — so no domain set is written, even under `--apply`. A set with nothing droppable (already empty, or `system`-only) drops nothing and is a success no-op. An empty domain set leaves the plan with no skill routing, so the refusal is fail-closed. |

Read-only by default: it reads `marshal.json`, `references.json`, and the plan's task state, and writes nothing unless `--apply` is passed (no LLM dispatch). With `--apply` it persists the retained set to `references.json` and reports `applied: true`; on `would_empty` it writes nothing, and it writes nothing when the re-read `domains` set differs from the evaluated one (a concurrent change landed mid-call). Persisting the narrowed set without `--apply` remains the caller's job — phase-3-outline writes it back through `manage-references`.

### build-map seed

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config build-map seed \
  [--force]
```

`--force` clears any existing `build_map` and re-derives a clean one from the current project state, bypassing the write-once guard.

### build-map read

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config build-map read
```

### build-map drift

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config build-map drift
```

Read-only diff of the persisted `build.map` against the live derivation. Returns `in_sync` plus per-domain `added_globs` / `removed_globs`; never mutates `marshal.json`.

### normalize-keys

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config normalize-keys
```

Re-writes `marshal.json` with the canonical top-level key order (reuses the `save_config` writer). Idempotent — an already-canonical file is left byte-stable. The result reports `action: normalized` plus `unrecognized_keys`: the top-level keys absent from `CANONICAL_TOP_LEVEL_KEY_ORDER`, which `order_config_keys` can only append after the canonical block rather than drop. When that set is non-empty the `status` is `warning` (naming the offenders); otherwise `success`. So a caller can no longer read `action: normalized` and conclude the file is canonical when a stray block remains appended.

### steps-sort

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config steps-sort
```

Re-sorts `plan.phase-6-finalize.steps` into ascending frontmatter `order`, reusing the manifest composer's `_sort_steps_by_frontmatter_order` choke-point (no duplicated order table). Values are preserved byte-identically; only key order changes. Silent and idempotent — persists only when the order changed, so a re-run on an already-sorted map yields `reordered: false` and zero diff. `phase-5-execute.verification_steps` is out of scope; steps whose frontmatter order is unresolvable are pinned at their original index.

### build-decision

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config build-decision \
  [--command COMMAND] --plan-id PLAN_ID
```

Returns a `build` / `not_necessary` / `unknown` verdict for `PLAN_ID`'s live footprint. Thin wrapper over `extension_base.should_execute_build` — a pure function of the `build.map` globs ∩ the live plan footprint; on `not_necessary` and `unknown` it carries a populated `reason`, on `build` no `reason`. `unknown` means the footprint could not be resolved at all — no materialized worktree carries evidence of what the plan changed, whether because the plan's worktree is `pending` (phase-5-execute has not created it yet) or `disabled` (it never will) — and is forwarded verbatim; the wrapper never collapses it into `not_necessary`.

`--command` is **optional** and is an echo-only label: it never enters the predicate, so the verdict is identical with and without it for a given footprint. Omit it for the command-free plan-wide verdict (`{decision, reason}` with no `canonical_command` key); supply it to have the label echoed back. Picking an arbitrary representative command to stand in for a plan-wide answer is a retired anti-pattern.

This is the **sole build/no-build authority**: every consumer site — the `pre_push_quality_gate_inactive` compose pre-filter, the `pre-commit-verify-freshness` gate, the phase-5 whole-tree verify surfaces (Step 11b Final Quality Sweep and the end-of-phase `default:verify:{canonical}` loop) — consults this verdict instead of deciding build necessity from any other signal. The ruling and the empty-footprint constraint that bounds where the verdict may be consulted are recorded in [`doc/adr/004`](../../../../../doc/adr/004-The_file-to-build_contract_is_owned_by_build-system_extensions_not_languagecontent_domains.adoc) § "Amendment: `build-decision` is the sole build/no-build authority".

---

## Error Responses

> See [manage-contract.md](../ref-workflow-architecture/standards/manage-contract.md) for the standard error response format.

| Error | Cause | Resolution |
|-------|-------|------------|
| `not_initialized` | marshal.json missing | Run `/marshall-steward` |
| `invalid_domain` | Domain not in skill_domains | Check domain name or run `/marshall-steward` |
| `skill_domains not configured` | No domains in marshal.json | Run `/marshall-steward` |
| `invalid_field` | Unknown field for phase/noun | Check field reference table above |
| `unknown_field` | `project get --field X` or `project set --field X` where `X` is not a known project field — the admitted set is exactly the `DEFAULT_PROJECT` keys in `scripts/_config_defaults.py`, and both verbs check it through the same seam | Use a field from that set; the write is refused before persisting so no dead key is written, and the read is refused before the live block is consulted so a dead key already sitting there is never served |
| keyed step-map `set --field` rejection | `set --field verification_steps` (phase-5-execute) or `set --field steps` (phase-6-finalize) — those fields are keyed step-maps, not scalars | Use `set-steps` / `add-step` / `remove-step`, or `step set` for a step's nested params |
| `skill_not_found` | Skill not in domain defaults/optionals | Check with `validate --domain --skill` |

---

## Related

- [standards/config-design-principles.md](standards/config-design-principles.md) — Governance rules for what belongs in `marshal.json` and how config fields change (ownership, placement, anti-speculation, lossless migration)
- `manage-architecture` — Consumes configuration for project analysis
- `marshall-steward` — Interactive configuration wizard
- `extension-api` — Build system detection uses config
