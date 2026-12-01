# API Reference

Complete noun-verb API for manage-config.

## Execution Pattern

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  {noun} {verb} [--param value]
```

## Noun: skill-domains

Manage implementation skill defaults and optionals per domain.

| Verb | Parameters | Description |
|------|-----------|-------------|
| `list` | -- | List all configured domains |
| `get` | `--domain` | Get full domain configuration (defaults + optionals) |
| `get-defaults` | `--domain` | Get default skills for a domain |
| `get-optionals` | `--domain` | Get optional skills for a domain |
| `set` | `--domain`, `--defaults`, `--optionals`, optional `--profile` | Update domain configuration |
| `add` | `--domain`, `--defaults` | Add a new domain |
| `validate` | `--domain`, `--skill` | Check if a skill is valid for a domain |
| `detect` | -- | Auto-detect domains from project files |
| `get-extensions` | `--domain` | Get workflow skill extensions for a domain |
| `set-extensions` | `--domain`, `--type`, `--skill` | Set a workflow skill extension |
| `get-available` | -- | Get available domains based on detected build systems |
| `configure` | `--domains` | Configure selected domains with templates |

### Example: set (profile-based)

```bash
manage-config skill-domains set \
  --domain java \
  --profile implementation \
  --defaults "pm-dev-java:java-core" \
  --optionals "pm-dev-java:java-cdi,pm-dev-java:java-maintenance"
```

### Example: validate

```bash
manage-config skill-domains validate \
  --domain java \
  --skill pm-dev-java:java-lombok
```

Output includes `valid`, `in_defaults`, and `in_optionals` booleans.

### Extension Types

Used by `get-extensions` and `set-extensions`:

- `outline` - Domain-specific patterns for solution-outline phase
- `triage` - Domain-specific finding decision logic for plan-finalize phase

### configure Notes

- Applies domain templates for each selected domain
- Seeds `plan.phase-5-execute.verification_steps` with the built-in verify steps

---

## Standalone Command: domain-narrow

Narrow a plan's `references.domains` to the domains its declared footprint justifies. Every leg upstream of this verb only widens the set, so a domain admitted by early over-provisioning can otherwise never leave it.

| Command | Parameters | Description |
|---------|-----------|-------------|
| `domain-narrow` | `--plan-id`, `--affected-files` (comma-separated declared footprint; **optional** out-of-band override — the footprint is read from `references.affected_files` by default), `--apply` (persist the retained set; without it the verb only reports) | Drop a domain only when all four legs of the safety bound agree it is droppable. The synthetic `system` domain is exempt from the bound rather than judged by it, and is retained unconditionally. When the pass would drop every user domain it returns `would_empty` and writes nothing; a set with nothing droppable (already empty, or `system`-only) is a success no-op. No LLM dispatch. |

```bash
manage-config domain-narrow \
  --plan-id my-plan
```

Returns `retained[]`, `dropped[]`, `provenance[]` (exactly one `{domain, claimed_by}` entry per domain in the pre-narrowing set), `report` (the one-line summary, emitted on both outcomes), and `narrowed`. A retained domain always carries a non-empty `claimed_by`: the exempt `system` domain records the `system_exempt` marker, so an empty `claimed_by` unambiguously means the domain was dropped for want of a claim.

The safety bound, the `always_on` structural exemption, the `system` exemption from leg evaluation, the strict-subset guarantee, and the four mutually distinguishable outcomes (dropped / nothing droppable / would-empty refusal / could not evaluate) are specified once in [`../SKILL.md`](../SKILL.md) § Canonical invocations → `domain-narrow`; the inclusion legs themselves are owned by [`skill-domains.md`](skill-domains.md) § Domain Inclusion.

The could-not-evaluate arm carries exactly `status: error`, an `error` reason code, and a `message` explaining it — none of the success fields above are present on it, so branch on `status` before reading `dropped[]`. That contract, and the complete set of reason codes the verb can return, are specified in the same `../SKILL.md` section.

The footprint is read from `references.affected_files`, which keeps the paths a list end to end: a path containing a comma survives, and nothing is interpolated into a shell command line. `--affected-files` is the out-of-band override and carries both hazards, so pass it only when the footprint is not the plan's own. Narrowing refuses to run when neither source yields one — `footprint_unreadable` when the list is missing or malformed and no override was given, `footprint_empty` when it resolves to zero paths. Without `--apply` the verb writes nothing — persisting the narrowed set is the caller's job.

---

## Standalone Commands (Skill Resolution)

| Command | Parameters | Description |
|---------|-----------|-------------|
| `resolve-workflow-skill-extension` | `--domain`, `--type` (`outline`, `triage`, `marker-detect`) | Resolve domain-specific workflow skill extension (returns `null` if not found) |
| `resolve-domain-skills` | `--domain`, `--profile` | Resolve all skills for domain + profile (core + profile skills) |
| `get-skills-by-profile` | `--domain` | Get skills organized by profile for a domain |

### Profiles

Used by `resolve-domain-skills`: `implementation`, `module_testing`, `integration_testing`, `quality`

### Example: resolve-domain-skills

```bash
manage-config resolve-domain-skills \
  --domain java --profile implementation
```

Returns `defaults` and `optionals` arrays with skill references and descriptions. Also returns `package_source` when the resolved profile declares one (see [`skill-domains-operations.md`](skill-domains-operations.md) § resolve-domain-skills for the output shape).

### resolve-workflow-skill-extension Notes

Returns `extension: null` (not error) when no extension exists for the domain/type combination.

`--type` accepts `outline`, `triage`, and `marker-detect`. The handler is type-agnostic — it reads `skill_domains.{domain}.workflow_skill_extensions.{type}` — so `marker-detect` resolves a domain-owned executable verb through the same null-on-absent path the knowledge extensions use (see [`extension-api/standards/ext-point-domain-verb.md`](../../extension-api/standards/ext-point-domain-verb.md)).

---

## Noun: system

Manage system-level settings.

| Verb | Parameters | Description |
|------|-----------|-------------|
| `retention get` | -- | Get all retention settings |
| `retention set` | `--field`, `--value` | Set a retention field |

### Example: retention set

```bash
manage-config system retention set \
  --field logs_days \
  --value 7
```

Retention fields: `logs_days`, `archived_plans_days`, `lessons_superseded_days`, `no_plan_body_days`, `build_results_days`, `temp_on_maintenance`, `plugin_cache_keep_versions`, `plugin_cache_keep_days`. See [`data-model.md`](data-model.md) § Retention Fields for each field's type, default, and — for the two `plugin_cache_*` knobs, for `no_plan_body_days`, and for `build_results_days` — the keep-set, sentinel-retention, and build-results retention semantics.

---

## Noun: project

Manage project-level, cross-phase, cross-plan settings stored under the
`project.*` block in marshal.json. `marshal.json` is the source of truth;
`constants.py` holds only the fail-closed fallback consulted when a key is
absent or unreadable.

| Verb | Parameters | Description |
|------|-----------|-------------|
| `get` | `--field` | Get a project field. Rejects any `--field` outside the known project field set with `error_type: unknown_field` **before** the live `project` block is consulted — the same guard, through the same seam, that `set` applies below, so the two verbs cannot disagree about what a project field is. The order matters: `marshal.json` is operator-editable and `sync-defaults` preserves an already-present key without inspecting it, so a retired or typo'd key sitting in the live block would otherwise read back as `status: success` while `set` refuses the same name. Falls back to the canonical default (from `DEFAULT_PROJECT`) when an admitted key is absent from the live `project` block. A `user_language` read from the live block is re-validated at this read boundary and refused with `error_type: invalid_value` when it is not a non-empty string — `marshal.json` is operator-editable and `sync-defaults` preserves an already-present key without inspecting its value, so the guard is what keeps a hand-edited or migrated non-string from reaching the language rule, which resolves anything other than `auto` as a pin. The `DEFAULT_PROJECT` fallback carries no such guard: the seed is self-validated by `get_default_config`. |
| `set` | `--field`, `--value` | Set a project field. Rejects any `--field` outside the known project field set (`default_base_branch`, `working_prefixes`, `pr_strategy`, `pr_compact_max_changed_files`, `merge_queue_managed_externally`, `user_language`) with `error_type: unknown_field` before any write — an unknown field name never persists a dead key. Scalar fields are coerced (bool/int/str); the list-valued JSON field `working_prefixes` takes a JSON array value that round-trips through `get`. |

### Fields

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `default_base_branch` | string | `main` | Project's canonical base branch; seeds `references.base_branch` at plan init. |
| `merge_queue_managed_externally` | bool | `false` | Declares that the org — not plan-marshall — owns the platform merge queue. When `true`, the probe-backed set-time validation of `use_merge_queue` defers entirely (see below). |
| `working_prefixes` | list[string] | `["feature/", "fix/", "chore/"]` | The closed set of allowed working-branch prefixes for plan feature branches (e.g. `feature/`), enforced by the branch-prefix validation in `marshall-steward`. A structural test (`test_branch_prefix_allowlist.py`) asserts every prefix is covered by a `.github/workflows/python-verify.yml` push trigger, so a dropped prefix that would make a PR unmergeable fails CI. The `docs/` prefix is explicitly retired and absent. |
| `user_language` | string | `auto` | The language plan-marshall answers the user in. `auto` follows the language the user is writing in; any other value pins it (e.g. `--value de`). Rejected with `error_type: invalid_value` when not a non-empty string — on `set` before the write, and again on `get` when read from the live block, so both halves of the boundary are guarded. See [`data-model.md`](data-model.md) § Section: project for the canonical per-key reference, and [`persona-plan-marshall-agent/standards/user-communication.md`](../../persona-plan-marshall-agent/standards/user-communication.md) for the rule that consumes it. |

### Example: get working_prefixes

```bash
manage-config project get --field working_prefixes
```

Returns the live list, or the default list (implicit-default fallback) when
the key is absent from marshal.json.

### Example: set working_prefixes

```bash
manage-config project set --field working_prefixes \
  --value '["feature/", "fix/", "chore/", "spike/"]'
```

The JSON array round-trips through `get`.

---

## Noun: orchestrator

Manage the top-level `orchestrator` block in marshal.json — a **sibling of `plan`**, not a child of it. The block pins the effort of the orchestrator's read-only analysis dispatch surfaces (`analyze` / `decompose` / `reader`) behind a config-resolved uplift ceiling, holds the project-level `parallelization_scope` default that pre-fills the per-epic `AskUserQuestion` in `plan-orchestrator` init, carries the epic-orchestration autonomy knob `auto_emit` (the orchestrator-tier analog of the plan-tier `finalize_without_asking` / `loop_back_without_asking` / `auto_merge_after_ci` family), holds the `handle-open` verb's `decision_confidence_threshold`, and holds the repository-wide `use_worktree` switch that routes the ledger store through the shared ledger worktree. `marshall-steward` seeds the block with every knob at its effective default — `orchestrator.auto_emit` to its safe default (`false`), the `effort` sub-block as an empty object (`{}`), `parallelization_scope` to its effective default (`1`), `decision_confidence_threshold` to the orchestrator's standing figure, `epic_md_warn_bytes` to the advisory compaction threshold, and `use_worktree` off (`false`) — so each is discoverable in marshal.json. Each seeded default resolves exactly as it did before it was seeded: surfacing changes discoverability, not behaviour. The empty `effort` object still falls through to `plan.effort` for baseline orchestrator effort (an unset-ceiling no-op for the uplift bound), `parallelization_scope` `1` is the ask's hard-coded default, and `use_worktree: false` keeps the store on the cwd-relative tier an absent key selects.

This noun (`orchestrator get`/`set --field`) owns the block's **scalar** knobs (`parallelization_scope`, `auto_emit`, `use_worktree`, `decision_confidence_threshold` and `epic_md_warn_bytes`). The `orchestrator.effort` sub-block is NOT handled here — it lives in the `effort` noun's `read`/`resolve-target --role orchestrator[.{surface}]` and `set --scope orchestrator[.{surface}|.default|.max]` forms (see [Noun: effort](#noun-effort) below).

| Verb | Parameters | Description |
|------|-----------|-------------|
| `get` | `--field` | Get one scalar field off the top-level `orchestrator` block. Returns `{field, value, set}` — `set` is `false` when the field is unset in the live block; `value` then falls back to the canonical default from `DEFAULT_ORCHESTRATOR` (so `auto_emit` reads `false`, `parallelization_scope` reads `1`, `decision_confidence_threshold` reads its seeded figure, and `epic_md_warn_bytes` reads its seeded byte count when unset; a field with no seeded default would read `null`). `--field` is checked against the known-field whitelist (`parallelization_scope`, `auto_emit`, `use_worktree`, `decision_confidence_threshold`, `epic_md_warn_bytes`) before the read. `use_worktree` is read main-anchored: it returns `{field, value, set, knob_path}` where `value` is the effective value the store seam uses, read from the main checkout's `marshal.json` (`knob_path`), and `set` says whether that file carries the key — so a `get` from a plan worktree reports main's value. A failed read is refused with `status: error` naming the file, `reason` one of `unreadable`, `invalid_json`, `not_object` or `block_not_object`; an absent file, block or key is the unset answer (`value: false`, `set: false`). See [`use_worktree` reads](#use_worktree-reads). |
| `set` | `--field`, `--value` | Set one scalar field on the top-level `orchestrator` block. Rejects any `--field` outside the known scalar field set via the shared fail-closed provisioning-write seam (ADR-009) with `error_type: unknown_field` before any write — a typo'd or retired key never persists a dead key — then coerces/validates per field (`parallelization_scope` → int `>= 1`; `auto_emit` and `use_worktree` → bool; `decision_confidence_threshold` → int `0..100`, with `bool`, a non-integer string, a float, a negative number and a number over `100` all refused and nothing written; `epic_md_warn_bytes` → int `>= 1`, with `bool`, a non-integer string, a float and a non-positive number all refused and nothing written). `use_worktree` then passes two pre-persist refusals, each of which leaves `marshal.json` byte-unchanged — see [`use_worktree` refusals](#use_worktree-refusals) below. |

### Fields

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `parallelization_scope` | int (`>= 1`) | `1` (seeded; a genuinely-unset legacy block keeps the ask's hard-coded `1`) | Project-level default that pre-fills the per-epic `parallelization_scope` ask in `plan-orchestrator` init. The stored per-epic answer and the ask's own positive-integer validation are unaffected — this knob only supplies the initial suggestion for a NEW epic's first ask. `bool` is rejected even though it is an `int` subclass. |
| `auto_emit` | bool | `false` | When `true`, the epic orchestrator auto-fills the emit queue toward `parallelization_scope` on each landing, marking each emitted plan `launched`. It NEVER records the operator-confirmed `launched → running` transition — the emit≠running invariant is absolute — never emits a candidate the launch gate did not admit — a multi-file overlap the operator declined, an indeterminate comparison, a blocked or unprepared plan — and never answers the overlap prompt itself: a multi-file overlap is the operator's decision under both values (a shortfall is logged, not filled). When `false` (default), the post-landing emit is manual stage-and-wait. See [`data-model.md`](data-model.md) § orchestrator for the schema and [`persona-plan-orchestrator/standards/orchestration-model.md`](../../persona-plan-orchestrator/standards/orchestration-model.md) for the invariant the knob operates within. |
| `use_worktree` | bool | `false` | Repository-wide switch: when `true`, the orchestrator ledger store resolves inside the shared ledger worktree instead of the caller's own checkout. Read AND written against the main checkout's `marshal.json` only. See [`data-model.md`](data-model.md) § `orchestrator.use_worktree`. |
| `decision_confidence_threshold` | int (`0..100`) | the orchestrator's standing figure (seeded; see [`data-model.md`](data-model.md) § `orchestrator.decision_confidence_threshold`) | The `plan-orchestrator` `handle-open` verb's decide-vs-present boundary. Its semantics — the strictly-greater comparison, the `100` setting and the fail-closed reading — are stated once in [`data-model.md`](data-model.md) § `orchestrator.decision_confidence_threshold` and are not restated here. `bool` is rejected even though it is an `int` subclass. |
| `epic_md_warn_bytes` | int (`>= 1`) | `80000` (seeded; see [`data-model.md`](data-model.md) § `orchestrator.epic_md_warn_bytes`) | The `epic.md` byte size above which the `plan-orchestrator` read verbs (`status`, `next`, `resume-summary`) raise the ADVISORY compaction flag naming `cleanup`. Its semantics — the advisory posture, the closed-epic exemption and the `unknown` reading — are stated once in [`data-model.md`](data-model.md) § `orchestrator.epic_md_warn_bytes` and are not restated here. `bool` is rejected even though it is an `int` subclass. |

### `use_worktree` reads

`get --field use_worktree` reads the main-anchored `marshal.json` once and answers `{field, value, set, knob_path}`. A failed read is refused with `status: error` whose `error` sentence names the file and whose `reason` is one of:

| `reason` | Meaning |
|----------|---------|
| `unreadable` | the file could not be read at all (permissions, or a directory in its place) |
| `invalid_json` | the file is not valid JSON |
| `not_object` | the file's top-level JSON value is not an object |
| `block_not_object` | its `orchestrator` value is not an object, an explicit `null` included |

The same four refusals apply to the caller's own `marshal.json`, because a malformed file is malformed whichever field is read. An absent file, block or key is the unset answer (`value: false`, `set: false`) — for the MAIN-ANCHORED file; a missing CALLER file is reported as `marshal.json not initialized` before that read is reached. An unresolved main anchor (no git checkout and no base-dir override) is also the unset answer, with `knob_path: null`: there is no file to read, so there is nothing to refuse. The store seam's own read keeps its fail-soft `false` for the failed cases; `get` refuses them instead, so a failed read is never reported as a configured `false`.

### `use_worktree` refusals

`set --field use_worktree` returns `status: error` and writes nothing on any of:

| `error` | Additional fields | Meaning |
|---------|-------------------|---------|
| `use_worktree_requires_main_checkout` | `detail`, `write_path`, `knob_path` | The `marshal.json` this call would write (`write_path`) is not the main checkout's file the knob is read from (`knob_path`, `null` when no main anchor resolves). Re-run the set from the main checkout. |
| `ledger_cutover_refused` | `detail`, `checkout`, `base_ref`, `dirty_paths` | The value would CHANGE and ledger state would be stranded on the side being left: switching on while the main checkout holds uncommitted or unlanded ledger paths, or switching off while the shared ledger worktree does. `dirty_paths` names every path; land or discard them first. |
| `ledger_drift_unevaluable` | `detail`, `base_ref`, plus `checkout` and git's `stderr` when the git call itself failed | The cutover drift check could not run (git failure, no `origin/{default_base_branch}` ref, unresolvable checkout) — never read as clean. |

A same-value re-set skips the cutover check.

### Example: get parallelization_scope

```bash
manage-config orchestrator get --field parallelization_scope
```

### Example: set parallelization_scope

```bash
manage-config orchestrator set --field parallelization_scope --value 3
```

### Example: get auto_emit

```bash
manage-config orchestrator get --field auto_emit
```

Returns the live value, or the default `false` (implicit-default fallback) when
the key is absent from marshal.json.

### Example: set auto_emit

```bash
manage-config orchestrator set --field auto_emit --value true
```

### Example: set decision_confidence_threshold

```bash
manage-config orchestrator set --field decision_confidence_threshold --value 95
```

An `--value` outside `0`–`100`, a bool, a float or a non-integer string is
refused with nothing written. What each accepted value means for a `handle-open`
run is [`data-model.md`](data-model.md) § `orchestrator.decision_confidence_threshold`.

### Example: set use_worktree (from the main checkout)

```bash
manage-config orchestrator set --field use_worktree --value true
```

### Extension seam

The block is additively shaped: the `get`/`set --field` verb and its known-field whitelist (`ORCHESTRATOR_SCALAR_FIELDS` in `_cmd_orchestrator.py`) are the seam through which a future scalar knob folds into the SAME block without a schema rework — no new verb, no new noun.


---

## Noun: interaction-mode

Manage the top-level `interaction_mode` scalar preference in marshal.json — a **sibling of `plan`**, not a child of it. The preference names how plan-marshall interacts with the operator (`basic` | `advanced` | `expert`, default `advanced`): how much the operator is told and asked while work runs, never what gets built or which checks run. `marshall-steward` asks the choice at first run (wizard-flow Step 6b) and re-surfaces it in the Configuration submenu ("Configuration: Interaction Mode"); `sync-defaults` back-fills the key into existing projects. The per-mode behaviour contract is [`interaction-mode.md`](interaction-mode.md).

| Verb | Parameters | Description |
|------|-----------|-------------|
| `get` | `--field` | Get the preference. Returns `{field, value, set}` — `set` is `false` when the key is unset in the live block; `value` then falls back to the canonical default (`advanced`) from `DEFAULT_INTERACTION_MODE`. `--field` is checked against the known-field whitelist (`interaction_mode`) before the read, and a persisted-but-invalid value fails closed with `error_type: invalid_value`. |
| `set` | `--field`, `--value` | Set the preference. The value is validated against the allowed mode set (`basic`\|`advanced`\|`expert`) and any `--field` outside the known field set is rejected via the shared fail-closed provisioning-write seam (ADR-009) with `error_type: unknown_field` before any write — a typo'd field or an out-of-schema value never persists. |

### Example: get interaction_mode

```bash
manage-config interaction-mode get --field interaction_mode
```

Returns the live value, or the default `advanced` (implicit-default fallback) when
the key is absent from marshal.json.

### Example: set interaction_mode

```bash
manage-config interaction-mode set --field interaction_mode --value expert
```


---

## Noun: plan

Manage phase-specific plan configuration. Each phase has its own sub-noun.

### Phase sub-nouns

| Sub-noun | Verbs | Description |
|----------|-------|-------------|
| `phase-1-init` | `get`, `set` | Init phase (e.g., `branch_strategy`) |
| `phase-2-refine` | `get`, `set` | Refine phase (e.g., `compatibility`) |
| `phase-5-execute` | `get`, `set`, `set-max-iterations`, `set-steps`, `add-step`, `remove-step`, `step get`, `step set`, `set-step`, `set-domain-step`, `set-domain-step-agent` | Execute phase |
| `phase-6-finalize` | `get`, `set`, `set-max-iterations`, `set-steps`, `add-step`, `remove-step`, `step get`, `step set` | Finalize phase (step-owned params nest under their step in the `steps` map) |

### Basic get/set pattern

```bash
manage-config plan phase-1-init set \
  --field branch_strategy --value feature
```

### phase-5-execute additional verbs

```bash
# Set maximum verification iterations
manage-config plan phase-5-execute set-max-iterations --value 10

# Enable/disable a generic boolean verification step
manage-config plan phase-5-execute set-step \
  --step verification_1_quality_check --enabled false

# Enable/disable a domain verification step
manage-config plan phase-5-execute set-domain-step \
  --domain java --step 1_technical_impl --enabled false

# Set a domain verification step's agent reference
manage-config plan phase-5-execute set-domain-step-agent \
  --domain java --step 1_lint --agent my-bundle:my-verify-step
```

### phase-6-finalize additional verbs

```bash
# Set the loop-back ceiling: the number of rounds each requesting step may spend
manage-config plan phase-6-finalize set-max-iterations --value 5
```

### One-stop step verb (`step get` / `step set`) — keyed-map step params

Step-owned params nest under their owning step in the id-keyed `steps` map (`pr_merge_strategy` / `final_merge_without_asking` / `auto_rebase_threshold` under `default:branch-cleanup`; `review_bot_buffer_seconds` under `plan-marshall:automatic-review`; the prefix-stripped sonar params under `default:sonar-roundtrip`). They are read/written via the one-stop `step` verb against the marshal.json keyed map (the compose-time default + wizard global-config write target), NOT via flat `get --field` / `set --field`.

Their **default values** are not held in any centralized constant: each param-owning step declares its params self-describingly in the `configurable:` block of its body-doc frontmatter, and the finalize-step defaults seed (`get_default_config()`) materializes them by delegating each built-in step id through `plan-marshall:extension-api:configurable_contract` (`resolve_step_defaults_optional`). The parser is the single fail-loud source of truth for what a valid step-param declaration looks like — see [`extension-api` SKILL.md § Configurable step-param contract](../../extension-api/SKILL.md#configurable-step-param-contract).

```bash
# Get a step's complete nested param object in a single call
manage-config plan phase-6-finalize step get --step-id default:branch-cleanup
# → { "phase": "phase-6-finalize", "step_id": "default:branch-cleanup",
#     "params": { "pr_merge_strategy": "squash", "final_merge_without_asking": true,
#                 "auto_rebase_threshold": "no_overlap_only" } }

# Set one step-owned param into the step's nested object (value-coerced)
manage-config plan phase-6-finalize step set \
  --step-id default:branch-cleanup --param pr_merge_strategy --value rebase
```

`step get` returns `{phase, step_id, params}` (the complete param object); `step set` writes one param and returns the updated `params`. An absent `--step-id` (not a key in the map) is an explicit `step_not_found` error. The same verb shape applies to `phase-5-execute` (its verify steps own no params, so `step get` returns `{}`). For the plan-local runtime read (per-plan overridable, from the manifest snapshot rather than marshal.json) use `manage-execution-manifest step-params get`/`step-params set`.

#### Probe-backed set-time validation (`use_merge_queue`)

`step set` applies one probe-backed validation before persisting: setting `use_merge_queue: true` on `default:branch-cleanup` runs a live `ci repo merge-queue probe` (see `tools-integration-ci` SKILL.md § Canonical invocations → `pr merge-queue` and the `repo merge-queue probe/enable` verbs). The set is **permitted** when the probe reports `eligible_configured` / `eligible_unconfigured`, and **rejected** — `step set` returns `status: error` with an actionable message naming both remedies (configure the platform queue via marshall-steward, or leave `use_merge_queue` off) — when the probe reports `ineligible` / `unsupported` OR fails outright (e.g. insufficient token scope; the failure surfaces the actionable message, never a stack trace). Disabling (`use_merge_queue: false`) is always permitted and skips the probe. This is the config-set-time half of the merge-queue guard pair; the finalize-time enqueue-failure half (an actionable abort naming the same two remedies) lives in [`phase-6-finalize/standards/branch-cleanup.md`](../../phase-6-finalize/standards/branch-cleanup.md).

**Defer branch (`project.merge_queue_managed_externally`)**: when the project field `merge_queue_managed_externally` is `true`, the validation defers — the live probe is **not run at all** and the set is permitted unconditionally. The org owns the queue's provisioning, so a local probe verdict is not the authority over it, and an `ineligible` reading must not block the operator from declaring that the queue is in use. When the field is `false` or absent, the probe-backed behaviour above is unchanged.

#### Class-immunity set-time validation (`lane: off`)

`step set --param lane --value off` is **refused** when the target step's resolved `lane.class` is a mandatory-floor class (`core` / `derived-state`, the closed immune set owned by [`ext-point-lane-element.md`](../../extension-api/standards/ext-point-lane-element.md)). The composer ignores such an `off` and keeps running the element at its class-default tier, so storing it would accept a setting that can never take effect. The refusal names the resolved class and the alternative:

```text
Cannot set lane 'off' on '<step>' — its lane.class is '<class>', a mandatory-floor
class immune to a weakening off, so the composer would ignore the setting and keep
running the step at its class-default tier. Set a tier ('minimal' / 'standard' /
'full') instead, or reclassify the element in its own frontmatter if it does not
belong on the floor.
```

The check **fails toward permitting**: a step whose `lane.class` cannot be resolved — an external `bundle:skill` step with no project-local source, a missing source doc, or a doc declaring no `lane:` block — is **permitted, not refused**, matching the composer, which keeps an element whose class it could not read rather than pruning it. Only a class that RESOLVED and is in the immune set triggers the refusal, and only for the value `off`; every other lane value is unaffected. The same predicate backs `finalize-steps set-lane`, so the two writers refuse identically — but the remedy's `minimal` option is reachable only through the generic `step set` writer: `set-lane`'s own `--lane` enum (§ "`set-lane` — the two declaration channels" below) accepts only `off`/`standard`/`full`, so an operator on `set-lane` who tries `minimal` there hits that writer's own value-space rejection, not this one.

### Order-driven step verbs (phase-5-execute, phase-6-finalize)

`set-steps`, `add-step`, and `remove-step` on these two phases operate on the id-keyed `steps` / `verification_steps` map's keys — preserving insertion order (= execution order) and any existing per-step params. `set-steps` and `add-step` derive each step's effective order exclusively from the step's authoritative `order` field (frontmatter for built-in standards / project-local `SKILL.md`, return-dict key for extension-contributed steps); the resulting map is persisted with keys ordered ascending by that order.

Error responses surfaced by `set-steps` and `add-step`:

| `error` | Additional fields | Meaning |
|---------|--------------------|---------|
| `missing_order` | `step`, `phase`, `detail` | One selected step has no discoverable `order` — declare an `order` field in its authoritative source. |
| `order_collision` | `steps` (2-element list), `order`, `phase`, `detail` | Two selected steps resolve to the same `order` — reassign one of them in its authoritative source. |

`list-finalize-steps` and `list-verify-steps` output now includes the resolved `order` for each step (value is `null` when the source has no declared order).

Optional `--field` parameter on `get` to retrieve a specific field:

```bash
manage-config plan phase-5-execute get --field max_iterations
```

---

## Noun: finalize-steps

Write the `phase-6-finalize` step list from a named preset, and read/write the per-element `lane` overrides that govern individual finalize steps. `apply-preset` surgically writes the preset's steps into the `plan.phase-6-finalize.steps` keyed map — carrying over any existing per-step params for steps the preset keeps and seeding `{}` for newly-introduced steps — while preserving every flat phase-6 knob (`max_iterations`, the ceremony gates, …). Step enumeration stays on the `plan phase-6-finalize list-finalize-steps` surface. The persisted map keys are sorted ascending by each step's resolved `order` (see [Order-driven step verbs](#order-driven-step-verbs-phase-5-execute-phase-6-finalize)).

| Verb | Parameters | Description |
|------|-----------|-------------|
| `apply-preset` | `--preset` | Surgically overwrite `plan.phase-6-finalize.steps` from a named preset (case-insensitive lookup). Preset names: `local`, `standard`, `full` (least ➜ most coverage; see `finalize_step_presets.py` for the per-preset step lists). Other phase-6 knobs are preserved. |
| `list-ask-lane` | -- | Enumerate the finalize steps whose effective `lane` override is still `ask` (unresolved) — the marshall-steward always-prompt read surface. |
| `set-lane` | `--step-id`, `--lane`, `[--plan-id]` | Persist a resolved `lane` override for one finalize step. `--plan-id` is the CHANNEL SELECTOR (see below). |

### `set-lane` — the two declaration channels

`--plan-id` selects which of the two per-step declaration channels the write targets. It is the only argument that differs between them; there is no second writer verb:

| `--plan-id` | Writes | Leaves untouched |
|-------------|--------|------------------|
| absent | `marshal.json::plan.phase-6-finalize.steps[<step>].lane` — project-wide, every plan | the plan's `status.json` |
| present | `status.metadata.finalize_step_overrides[<step>].lane` for that plan only | `marshal.json`, byte-unchanged |

The plan-scoped channel exists so an answer given about one plan does not silently become policy for every later plan. Both channels carry the same shape and the same enum, and the composer merges them (plan-local ▸ marshal, per step key, per knob) into the ONE map every per-element reader consults — see [`extension-api/standards/ext-point-lane-element.md`](../../extension-api/standards/ext-point-lane-element.md) § "Per-element override knob".

`--lane` accepts `off` / `standard` / `full`. This writer enum is a deliberate SUBSET of the reader's `off|minimal|standard|full|ask`: those three are the resolved answers an operator dialogue produces, while `minimal` and `ask` are seed values only shipped frontmatter and marshal seeding emit. A writer emitting a subset of a valid enum is not reader-writer drift — both readers accept the full enum.

**A class-inert `off` is refused on BOTH channels.** The value-space check above is one rejection axis; the target element's CLASS is a second, independent one. An `off` aimed at a step whose resolved `lane.class` is a mandatory-floor class (`core` / `derived-state`) is refused before either channel is written, through the SAME predicate the generic `step set --param lane` writer applies — see [Class-immunity set-time validation](#class-immunity-set-time-validation-lane-off) for the message and the fail-toward-permitting rule. That shared predicate is what keeps the two verbs interchangeable: neither will store an `off` the other would reject. A step whose class does not resolve is permitted here exactly as it is there.

An existing declaration map that cannot be parsed as the documented shape is an explicit error, never a silent overwrite.

### Examples

```bash
manage-config finalize-steps apply-preset --preset standard
```

Success payload fields: `preset` (the applied preset name) and `steps_count` (number of steps written).

```bash
manage-config finalize-steps set-lane --step-id default:sonar-roundtrip --lane off
manage-config finalize-steps set-lane --plan-id my-plan --step-id plan-marshall:plan-retrospective --lane full
```

Success payload fields: `step_id`, `lane`, `channel` (`project` or `plan_local`), and — on the plan-scoped channel only — `plan_id`.

---

## Noun: ext-defaults

Manage extension defaults (generic key-value storage for extension-set configuration).

| Verb | Parameters | Description |
|------|-----------|-------------|
| `get` | `--key` | Get extension default value by key |
| `set` | `--key`, `--value` | Set value (always overwrites) |
| `set-default` | `--key`, `--value` | Set value only if key does not exist (write-once) |
| `list` | -- | List all extension defaults |
| `remove` | `--key` | Remove extension default by key |

### set-default behavior

When key already exists, returns `status: skipped` with `reason: key_exists` and `existing_value`.

### Example

```bash
manage-config ext-defaults set --key my_setting --value my_value
manage-config ext-defaults set-default --key my_setting --value fallback
```

---

## Noun: effort

Manage per-phase effort levels stored under each `plan.<phase>.effort`
attribute (with `plan.effort` as the plan-wide fallback) in
`.plan/marshal.json`, plus the sibling `orchestrator.effort` block (NOT a
`plan.<phase>` entry — see [Noun: orchestrator](#noun-orchestrator)). `read` is a
pure resolver and `resolve-target` never mutates config, but `resolve-target`
ALSO emits the dispatch-audit records (the `[DISPATCH]` work-log line and the
paired decision-log resolution record) from the resolution seam when passed the
dispatch context (`--workflow`) — see the `resolve-target` row below and
[`ref-workflow-architecture` dispatch-logging.md](../../ref-workflow-architecture/standards/dispatch-logging.md).
`apply-preset` completely overwrites the per-phase effort configuration from a
named preset; `set` is the surgical per-scope writer covering
`plan.<phase>.<role>`, the plan-wide scalar, and the `orchestrator[...]` scopes.

| Verb | Parameters | Description |
|------|-----------|-------------|
| `read` | `--phase` and/or `--role` (or `--default`) | Resolve the level keyword. For a `plan.<phase>` role: walks `plan.<phase>.effort.<subkey>` -> `plan.<phase>.effort.default` -> `plan.effort` -> `inherit`. For `--role orchestrator` or `--role orchestrator.{analyze\|decompose\|reader}`: walks the sibling `orchestrator.effort.{surface}` -> `orchestrator.effort.default` (or the bare-string shorthand) -> `plan.effort` -> `inherit`, then CLAMPS the result to `orchestrator.effort.max` (unset `max` = no-op) |
| `resolve-target` | `read`'s params, plus the dispatch-emission context `[--workflow]` `[--plan-id]` `[--caller]` | Resolve + compute the dispatched-variant target name (`execution-context-{level}` or canonical). When `--workflow` is supplied the resolver emits the `[DISPATCH]` work-log line and the paired decision-log resolution record from the seam, per firing (a resolve with no `--workflow` is a pure query and emits nothing); `--caller` defaults to `plan-marshall:manage-config`; `--plan-id none`/omitted routes the emission to the global log. For `--role orchestrator.reader`, the resolved level is what the *dispatch site* composes into the read-only `execution-context-reader-{level}` variant — `resolve-target` itself still returns the plain `execution-context-{level}` name. |
| `apply-preset` | `--preset` | **Completely overwrite** the per-phase effort configuration with a named preset (see `effort_presets.py` for per-preset values). Does not touch `orchestrator.effort`. |
| `set` | `--scope`, `--level` | Surgical per-scope writer — see [Verb: set](#verb-set) below |
| `identify` | (none) | Classify the on-disk effort config as a named preset: `current` (matches a preset), `previous-ladder` (matches a pre-respread shape — offer a re-apply), `custom`, or `not_configured`. Read-only; the deterministic recognition the wizard's `Current: …` line prints — see [Verb: identify](#verb-identify) below |

### Verb: read

```bash
# Bare group (resolves to phase-2-refine.default then effort)
manage-config effort read --phase phase-2-refine

# Two-flag form
manage-config effort read --phase phase-6-finalize --role verification-feedback

# Dotted form
manage-config effort read --role phase-3-outline

# Zero-role fallback (standalone slash commands, LLM-fallback branches)
manage-config effort read --default
```

Walks the documented resolution order and validates the resolved value against
`ALLOWED_LEVELS` (`level-1|level-2|level-3|level-4|level-5|level-6|level-7|inherit`). Unknown role
groups produce a warning (not an error) so registry renames do not break
saved configs.

### Verb: set

```bash
# Nested {phase}.{role} scope — writes plan.<phase>.effort.<role>
manage-config effort set --scope phase-6-finalize.verification-feedback --level level-4

# Plan-wide scalar — writes plan.effort
manage-config effort set --scope plan --level level-3

# Orchestrator scalar shorthand — writes orchestrator.effort (a bare string)
manage-config effort set --scope orchestrator --level level-4

# Orchestrator per-surface override — writes orchestrator.effort.{analyze|decompose|reader}
manage-config effort set --scope orchestrator.reader --level level-5

# Orchestrator in-block fallback — writes orchestrator.effort.default
manage-config effort set --scope orchestrator.default --level level-3

# Orchestrator uplift ceiling — writes orchestrator.effort.max
manage-config effort set --scope orchestrator.max --level level-6
```

Surgical per-scope writer — writes exactly one effort scope without disturbing siblings:

- `--scope {phase}.{role}` — validates `phase` against `KNOWN_ROLES` and `role` against that group's schema, then writes `plan.<phase>.effort.<role>`, creating the `plan.<phase>` entry and its `effort` object as needed. A pre-existing **scalar** `plan.<phase>.effort` string is normalised into an object first (its prior value seeded into `default`) so the per-scope write does not clobber sibling sub-keys.
- `--scope plan` — writes the plan-wide scalar `plan.effort`.
- `--scope orchestrator` — writes the `orchestrator.effort` scalar shorthand (the level applies to every orchestrator surface).
- `--scope orchestrator.{analyze|decompose|reader}` — writes one per-surface override under `orchestrator.effort`. A pre-existing scalar `orchestrator.effort` string is normalised into an object first (its prior value seeded into `default`), mirroring the `{phase}.{role}` normalisation.
- `--scope orchestrator.default` — writes the `orchestrator.effort` in-block fallback slot (the baseline every surface without its own override falls back to).
- `--scope orchestrator.max` — writes the `orchestrator.effort.max` uplift **ceiling** — a level keyword that CLAMPS the resolved surface level on the ordinal ladder (`min(resolved, max)`), it does not replace resolution. An unset `max` is a no-op.

Every `--level` value is validated via `_validate_level` against `ALLOWED_LEVELS`. Unknown `{phase}.{role}`, an unwritable `orchestrator.<key>` sub-key (outside `{analyze, decompose, reader, default, max}`), and an invalid `--level` are all rejected with `status: error`.

Success payload:

```toon
status: success
scope: orchestrator.reader
level: level-5
target: orchestrator.effort.reader
```

`target` is the dotted path actually written — `plan.effort` for `--scope plan`, `plan.<phase>.effort.<role>` for a nested scope, `orchestrator.effort` for the bare `--scope orchestrator` scalar shorthand, or `orchestrator.effort.<key>` for an `orchestrator.{surface|default|max}` scope.

### Verb: apply-preset

```bash
manage-config effort apply-preset --preset balanced
```

Arguments:

- `--preset` (required) — Preset name. Canonical names are
  `economic`, `balanced`, `high-end` (returned by `EffortPresets.all_names()`).
  The lookup is case-insensitive and also accepts the underscore variant
  (`HIGH_END`, `high_end`, `Balanced`, ...). The argparse layer pre-validates
  `--preset` through a `type=` callable that delegates to
  `EffortPresets.get()`, so unknown names are rejected with a usage error
  (exit code 2) before the handler runs. `argparse choices=` is intentionally
  *not* used because it enforces exact case-sensitive matching of the
  canonical names and would reject the documented aliases.

Semantic — **completely overwrites, fully expanded**: every existing
per-phase `effort` attribute is discarded entirely and replaced by the
preset payload, and every sub-key listed in `KNOWN_ROLES` (in
`_cmd_effort.py`) is written explicitly under `plan.<phase>.effort` so
users editing `marshal.json` by hand can see and tune every dispatch
site without consulting the registry.

The expansion rule: every sub-key in every group of `KNOWN_ROLES` is
written under `plan.<phase>.effort` at the preset's `default` level
unless the preset payload defines a per-sub-key override, in which case
the override level is preserved. The `default` value itself is also
kept on the top-level `plan.effort` key so the resolver's documented
walk (`plan.<phase>.effort.<subkey>` -> `plan.<phase>.effort.default`
-> `plan.effort` -> `inherit`) keeps working unchanged.

Any keys present in the previous block but absent from the role registry
are gone after the write — only known roles survive. Merging across runs
is deliberately not supported. For per-role fine-tuning beyond the three
presets, edit the expanded `.plan/marshal.json` directly.

Per-preset values are defined in
`marketplace/bundles/plan-marshall/skills/plan-marshall/scripts/effort_presets.py`
(see the `EffortPresets` constant-class). The module documents each preset's
rationale and runs an import-time self-check to guarantee every level value is
in `ALLOWED_LEVELS`.

Success payload:

```toon
status: success
preset: balanced
default: level-4
roles_count: 9
overrides_count: 6
```

`roles_count` is the total number of sub-key entries written under
`plan.<phase>.effort` (sum of `len(KNOWN_ROLES[group])` for every group
— 1+1+1+1+2+3 = 9). `overrides_count` is the number of sub-key entries
whose written level differs from `plan.effort` after expansion (i.e.
the user-visible definition of "override" — a sub-key explicitly listed
at the same level as `default` is functionally an inherit and is not
counted).

Common errors:

- `argument --preset: unknown preset '<name>'; valid names: ['economic', 'balanced', 'high-end']` —
  argparse usage error (exit code 2). The supplied `--preset` value did not
  normalise (lowercase + `_`→`-`) to any canonical name. Raised by the
  argparse `type=` callable that delegates to `EffortPresets.get()`.
- `marshal.json not initialized; run /marshall-steward first` — the project
  has not yet run `manage-config init`.
- `level '...' at preset.default ...` / `level '...' at preset.roles.<role> ...` —
  defense-in-depth: a preset value drifted out of `ALLOWED_LEVELS`. Should
  not occur in normal operation; indicates a desync between
  `_cmd_effort.ALLOWED_LEVELS` and the validation in `effort_presets.py`.

### Verb: identify

```bash
manage-config effort identify
```

Reconstructs the `{default, roles}` effort payload from the on-disk config
(`plan.effort` + every `plan.<phase>.effort`) and classifies it against the
preset ladder via `EffortPresets.identify()`. Takes no arguments and writes
nothing — this is the deterministic recognition the `marshall-steward` Effort
submenu calls to render its `Current: …` line, replacing an LLM deep-equality
eyeball with a verified script result.

Because preset recognition is deep-equality against the payloads, a preset
value re-spread would otherwise make a project holding a PRIOR ladder's shape
stop matching every current preset and be silently reclassified as `custom`.
`identify` closes that gap: it matches the current presets first, then the
pre-respread shapes recorded in `EffortPresets._LEGACY_PRESETS`, so a legacy
config is reported as `previous-ladder` (with a re-apply offer) rather than
`custom`.

Success payload:

```toon
status: success
preset: economic
match: current
message: 'Current: economic preset'
```

`match` is one of:

- `current` — the on-disk config equals a current preset; `preset` names it.
- `previous-ladder` — it equals a pre-respread shape no current preset matches;
  `preset` is the preset it used to be. Re-applying that preset adopts the
  current (re-spread) values — an explicit opt-in, since the re-spread raised
  the tier's cost.
- `custom` — matches nothing; `preset` is `null`.
- `not_configured` — no effort attributes present at all; `preset` is `null`.

`message` is the ready-to-print `Current: …` string the wizard displays.

---

## Noun: coverage

Resolve and expand the two-dial coverage cell — `thoroughness` (T1–T5) × `scope` (change-set…overall). `read`/`resolve` are the project-DEFAULT resolvers: each field walks `plan.<phase>.coverage.<field>` → `plan.coverage.<field>` → `inherit` independently from `.plan/marshal.json` only (no per-plan tier), mirroring the `effort` resolver. The scope↔thoroughness coupling constraint (`reject thoroughness ≥ T4 ∧ scope < component`) is enforced at lookup/expand time. Coverage's consumers are the components that implement the [coverage-gathering contract](../../persona-plan-marshall-agent/standards/coverage-gathering-contract.md); they gather a per-invocation cell, `expand` it into the contract's operational instruction block, persist it in `status.json` metadata, and fall back to `resolve` (the project default) when no cell was gathered.

| Verb | Parameters | Description |
|------|-----------|-------------|
| `read` | `--phase` and/or `--role` (or `--default`) | Resolve the `{thoroughness, scope, thoroughness_source, scope_source}` cell (project default) |
| `resolve` | same as `read` | Resolve the cell plus a `coupling: ok` field (project default, consulted by the contract's implementors as fallback) |
| `expand` | `--thoroughness` and `--scope` (both required) | Expand a `(thoroughness, scope)` identifier into the contract's operational instruction block; `inherit/inherit` → the behavior-preserving instruction |

### Verb: read

```bash
# Resolve a phase's cell
manage-config coverage read --phase phase-5-execute

# --role is a synonym for --phase
manage-config coverage read --role phase-5-execute

# Raw plan-wide fallback
manage-config coverage read --default
```

### Verb: resolve

```bash
manage-config coverage resolve --phase phase-5-execute
```

### Verb: expand

The static identifier → instruction expander (backed by `coverage_presets.py`). Maps the `(thoroughness, scope)` identifier to the canonical operational instruction text owned by the coverage-gathering contract's expansion table. Both `--thoroughness` and `--scope` are required. `inherit/inherit` expands to the behavior-preserving instruction; an incoherent cell is rejected with `coverage_coupling_violation`.

```bash
# Expand a concrete cell
manage-config coverage expand --thoroughness T3 --scope component

# Behavior-preserving instruction
manage-config coverage expand --thoroughness inherit --scope inherit
```

### Coupling-violation error

An incoherent stored cell raises `error_type: coverage_coupling_violation`:

| `error_type` | Meaning |
|--------------|---------|
| `coverage_coupling_violation` | The resolved cell has `thoroughness ≥ T4` while `scope < component`. Relation-tracing thoroughness cannot be honoured below `component` scope. Widen `scope` to at least `component` or lower `thoroughness` below `T4`. Constraint defined in [`persona-plan-marshall-agent/standards/thoroughness.md`](../../persona-plan-marshall-agent/standards/thoroughness.md) § Coupling Constraint. |

`ALLOWED_THOROUGHNESS` and `ALLOWED_SCOPE` (in `_cmd_coverage.py`) are kept in lock-step with the T1–T5 and scope ladders in that standard.

---

## Noun: ci

### persist

Persist full CI config (provider, commands, tools) in a single operation.

```bash
manage-config ci persist \
  --provider github \
  --repo-url "https://github.com/org/repo" \
  --commands '{"issue-view": "gh issue view", "pr-create": "gh pr create"}' \
  --tools "gh" \
  --git-present true
```

---

## init

Initialize marshal.json.

```bash
manage-config init [--force]
```

---

## Noun: build-map

Seed and read the file-to-build contract (`build.map` block in marshal.json). The block is a domain-keyed inventory of `{glob, role, build_class}` entries seeded from the registered domain extensions; it lives at the top-level `build.map` block (peer to `build.queue`), is required and always seeded, and is never clobbered on re-seed (write-once). The seeded globs are **explicit `(pattern, role)` routes** — each extension's `classify_globs()` declares them directly (single-`*` fnmatch globs for path-bearing routes, never recursive `**`; a bare config-file basename route like `pom.xml` or `package.json` matches the file at any tree depth, so a subdirectory-only config file is kept in the seed and matched at build-decision time, not only a root-level instance), and the `script-shared` route collector gathers them verbatim — and each entry's `build_class` is **canonical-named** (the value IS the canonical command, with no indirection map). A separate git-tracked completeness validator flags any tracked source file no declared route covers. There is no override layer — corrections are made directly to the seeded entries. See [data-model.md § build.map](data-model.md) for the complete schema and the closed canonical-named `build_class` set.

| Verb | Parameters | Description |
|------|-----------|-------------|
| `seed` | -- | Re-seed `build.map` from extensions with write-once semantics. Returns `action: seeded` when written; `action: preserved` when an existing block is left untouched. |
| `read` | -- | Return the effective build map from `build.map`. **Fails closed**: returns a structured error when `build.map` is absent (rather than an empty map). |

### Example: seed

```bash
manage-config build-map seed
```

Success payload:

```toon
status: success
action: seeded
domain_count: 1
build_map:
  python: [...]
```

`action` is `seeded` when the block was written, or `preserved` when an existing block was left untouched.

### Example: read

```bash
manage-config build-map read
```

Success payload:

```toon
status: success
build_map:
  python: [...]
domain_count: 1
```

`domain_count` is the number of domain keys in the returned `build_map`. When `build.map` is absent the read fails closed with a structured error payload instead.

## Error Responses

All errors follow this pattern:

```toon
status: error
error: {message}
```

Common errors:
- `marshal.json not found. Run command /marshall-steward first`
- `skill_domains not configured. Run command /marshall-steward first`
- `Unknown domain: {name}`
- `unknown_field` — `project get` or `project set` was given a `--field` outside the known project field set, which is exactly the keys of `DEFAULT_PROJECT` in `scripts/_config_defaults.py` (see both verb rows above). Both verbs route the same seam, so neither admits a name the other refuses: `set` refuses before any key is persisted, and `get` refuses before the live block is consulted. An unknown field therefore never masks an operator/doc typo behind a green `status: success`, in either direction.
