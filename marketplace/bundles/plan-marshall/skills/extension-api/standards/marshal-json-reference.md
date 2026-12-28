# Marshal.json Reference

Central reference for all extension-related configuration paths in `marshal.json` and `run-configuration.json`.

## Extension Configuration (marshal.json)

| Path | Set By | Used By | Extension Point Doc |
|------|--------|---------|---------------------|
| `skill_domains.{key}.bundle` | Auto (skill-domains configure) | Runtime (extension resolution) | Core |
| `skill_domains.{key}.domain.key` | `get_skill_domains()` | Runtime | Core |
| `skill_domains.{key}.domain.name` | `get_skill_domains()` | Display | Core |
| `skill_domains.{key}.profiles` | `get_skill_domains()` | Skill loading | Core |
| `skill_domains.{key}.outline_skill` | `provides_outline_skill()` | phase-3-outline | [ext-point-outline.md](ext-point-outline.md) |
| `skill_domains.{key}.workflow_skill_extensions.triage` | `provides_triage()` | phase-5-execute, phase-6-finalize | [ext-point-triage.md](ext-point-triage.md) |
| `skill_domains.{key}.workflow_skill_extensions.marker-detect` | `provides_domain_verb()` | Marker-gate callers (resolved null-on-absent) | [ext-point-domain-verb.md](ext-point-domain-verb.md) |
| `skill_domains.{key}.always_on` | User (`skill-domains set-inclusion`) | phase-1-init domain-detect, phase-2-refine | Core |
| `skill_domains.{key}.file_globs` | `provides_file_globs()` (seeded when the key is absent); User override via `skill-domains set-inclusion` wins | phase-1-init domain-detect, phase-2-refine | Core |
| `skill_domains.{key}.excluded_skills` | User (`skill-domains set-inclusion --excluded-skills`) | manage-personas `profile × domain` resolution; architecture enrichment and its read seam (`skills_by_profile`) | Core |
| `build.map` | `classify_globs()` + `classify_build_class()` (seeded, write-once, required + always seeded) | architecture derive-verification; phase-6-finalize pre-push-quality-gate activation | Core |
| `extension_defaults.*` | `config_defaults()` | Various (write-once semantics) | Core |

## Plan Phase Configuration (marshal.json)

| Path | Set By | Used By | Extension Point Doc |
|------|--------|---------|---------------------|
| `plan.phase-1-init.init_without_asking` | User config | plan-marshall orchestrator | - |
| `plan.phase-1-init.lane_selection` (`ask`\|`auto`; default `ask`) | User config | phase-1-init lane dialogue, manage-execution-manifest (posture) | [ext-point-lane-element.md](ext-point-lane-element.md) |
| `plan.phase-1-init.lane_prune_thresholds` (`confidence_complete`, `linear_change_max_deliverables`) | User config | manage-execution-manifest (`auto` prune predicates) | [ext-point-lane-element.md](ext-point-lane-element.md) |
| `plan.phase-6-finalize.steps.<step>.lane` (per-element override `off`\|`minimal`\|`standard`\|`full`\|`ask`; **not the sole declaration channel** — the composer resolves this field through a merged plan-local-over-marshal source whose plan-scoped half, `status.metadata.finalize_step_overrides`, is not a marshal.json path and so has no row of its own here) | User config | manage-execution-manifest (lane resolution, scope-gate immunity, finalize ceremony gates) | [ext-point-lane-element.md](ext-point-lane-element.md) |
| `plan.phase-2-refine.confidence_threshold` | User config | phase-2-refine | - |
| `plan.phase-2-refine.compatibility` | User config | phase-2-refine, phase-3-outline | - |
| `plan.phase-3-outline.plan_without_asking` | User config | plan-marshall orchestrator | - |
| `plan.phase-4-plan.execute_without_asking` | User config | plan-marshall orchestrator | - |
| `plan.phase-5-execute.commit_and_push` | User config | phase-5-execute, phase-6-finalize | - |
| `plan.phase-5-execute.verification_steps` (keyed-map serial form) | `extension_discovery.find_implementors` over `ext-point-build-verify-step` (built-in `canonical_verify.md`, expanded per-canonical) + project `verify-step-*` skills | phase-4-plan, phase-5-execute | [ext-point-build-verify-step.md](ext-point-build-verify-step.md) |
| `plan.phase-5-execute.max_iterations` | User config | phase-5-execute, manage-tasks (limit of the verification rounds of a task) | [task-contract.md](../../manage-tasks/standards/task-contract.md#verification-rounds) |
| `plan.phase-5-execute.worktree_setup_commands` (list of argv lists; default `[]`, a no-op) | User config (edit the tracked file) | workflow-integration-git `prepare_execute` (move-in + re-entry; non-fatal, reported as `worktree_setup[]`) | [worktree-handling.md](../../workflow-integration-git/standards/worktree-handling.md#worktree-setup-commands) |
| `plan.phase-5-execute.scope_creep_threshold` (non-negative integer; absent by default, in which case `5` applies; `0` disables the guard) | User config (edit the tracked file; the key carries no registered default) | phase-5-execute `scope_creep_check` (after the explicit `--threshold` flag, before the built-in default) | - |
| `plan.phase-6-finalize.steps` (keyed-map serial form; each value is the step's nested param object) | Built-in + project `finalize-step-*` skills + bundle-optional | phase-6-finalize | - |
| `plan.phase-6-finalize.max_iterations` | User config | phase-6-finalize (loop-back ceiling) | - |
| `plan.phase-6-finalize.checks_wait_timeout_seconds` (flat phase-level) | User config | tools-integration-ci (CI-completion polling timeout) | - |

## Canonical `steps` / `verification_steps` Serial Form (keyed map)

`plan.phase-5-execute.verification_steps` and `plan.phase-6-finalize.steps` serialize on disk as an **id-keyed map** (a JSON object keyed by step id), with key insertion order as the execution order. Each value is the step's nested param object — `{}` for a config-less step, a `{ param: value, … }` object for a param-owning step. This is the canonical serial form every `.plan/marshal.json` MUST follow — it is the shape `init` seeds, `sync-defaults` back-fills, and the wizard writes, and it is the sole shape the reader accepts.

Three structural rules define the serial form:

1. **A keyed map, not a list.** The container is a JSON object keyed by step id. Key insertion order is the execution order. Each key identifies one step (`default:push`, `default:branch-cleanup`, a `project:` step, or a fully-qualified `bundle:skill` step). A list value is not a valid on-disk form — the reader returns no step map for it.
2. **Config-less step → `{}`; param-bearing step → nested param object.** A step that owns no params maps to an empty `{}` object. A step that owns params maps to a `{ param: value, … }` object — its value is the nested param object. A param consumed by exactly one step lives in that step's nested object, never as a flat phase-level sibling. Example: `final_merge_without_asking` is a param of `default:branch-cleanup`, so it nests inside `{ "default:branch-cleanup": { … } }`, NOT under `phase-6-finalize` directly. Read/write step-owned params via the one-stop `manage-config plan {phase} step get/set --step-id {id}` verb (global default + wizard target) or `manage-execution-manifest step-params get/set` (per-plan runtime read/override).
3. **Config-less steps map to `{}`.** A config-less step's value is an empty `{}` object. The reader coerces any non-dict per-step value (`null`, the TOON-round-tripped `''`) back to `{}` internally, so downstream consumers see a uniform `{}` for a config-less step.

### Canonical serial form (illustrative)

```json
{
  "plan": {
    "phase-5-execute": {
      "verification_steps": {
        "default:verify:quality-gate": {},
        "default:verify:module-tests": {}
      }
    },
    "phase-6-finalize": {
      "steps": {
        "default:push": {},
        "plan-marshall:automatic-review": {
          "review_bot_buffer_seconds": 180
        },
        "default:sonar-roundtrip": {
          "touched_file_cleanup": "new_code_only",
          "do_transition": false,
          "ce_wait_timeout_seconds": 600
        },
        "default:branch-cleanup": {
          "pr_merge_strategy": "squash",
          "final_merge_without_asking": true,
          "auto_rebase_threshold": "no_overlap_only"
        }
      }
    }
  }
}
```

Notes on the example:

- `default:push` and the two `verify:*` steps own no params, so each maps to an empty `{}` object.
- `plan-marshall:automatic-review`, `default:sonar-roundtrip`, and `default:branch-cleanup` own params, so each maps to its nested param object. For `default:sonar-roundtrip` the `sonar_` prefix is dropped inside the scoped object.
- Param **defaults** are NOT held in any centralized constant. Each param-owning step declares its own params (`key`, `default`, `description`) in the `configurable:` block of its body-doc frontmatter; the parser (`plan-marshall:extension-api:configurable_contract`) materializes them. See [`manage-config/SKILL.md` § Phase-Local Run-at-all Gates and Automation Knobs](../../manage-config/SKILL.md) and [`extension-api/SKILL.md` § Configurable step-param contract](../SKILL.md#configurable-step-param-contract).

### Reader

The reader accepts the canonical keyed map on disk, normalizing each value to the internal id-keyed dict (`{ step_id: param-object }`, `{}` for config-less steps). The read-side normalizers are `_steps_map` (in `_cmd_quality_phases.py`, the `manage-config` write/read verbs) and `_read_marshal_phase_step_map` (in `manage-execution-manifest.py`, the manifest composer); both consume the keyed map directly and every config write verb persists it directly. The keyed map is the sole on-disk shape both read and written — there is no list / dual-form tolerance.

> **Distinct surface — do not conflate.** The per-plan execution-MANIFEST `step_params` block (`body[phase].step_params[step_id]`, persisted in `execution.toon`, read/written via `manage-execution-manifest step-params get/set`) is an id-keyed **dict** — internal plumbing for per-plan param overrides, documented in [`manage-execution-manifest`'s manifest schema](../../manage-execution-manifest/standards/manifest-schema.md). It is NOT the marshal.json serial form. The keyed serial form governs `steps` / `verification_steps` in **marshal.json**; the manifest `step_params` snapshot is a separate dict surface.

### Consumer-repo target

Consumer `.plan/marshal.json` files (e.g. plan-marshall's own consumer repos) MUST carry the keyed-map serial form: `steps` / `verification_steps` as an id-keyed object — config-less steps as `{}`, param-owning steps as their nested param object. Preserve execution order (key insertion order) and each repo's operator customizations; do not strip them.

## gate_mode Planning Gates, Finalize Ceremony Lane Overrides, and Automation Knobs (marshal.json)

The three surviving lifecycle gates ride the `gate_mode` enum (`auto`\|`always`\|`never`) as flat phase-local knobs under their owning phase — `deep_lane` / `escalation` under `plan.phase-1-init`, `revalidation` under `plan.phase-2-refine`. The two flat finalize automation knobs (`finalize_without_asking` / `loop_back_without_asking`) stay flat under `plan.phase-6-finalize`. Read the flat knobs at runtime via `manage-config plan <phase> get --field <knob>`. (The planning-time q-gate validation on `plan.phase-3-outline` / `plan.phase-4-plan` is NOT a `gate_mode` gate — it is governed by the distinct `q_gate_validation` re-run knob, `off`\|`once`\|`until_clean`; see the `q_gate_validation` rows below.) The five finalize ceremony gates — `qgate` / `functional_review` / `code_review` / `simplify` / `security_audit` — are NOT flat and do NOT ride `gate_mode`: each is governed by its owning step's per-element `steps.<step>.lane` override, resolved by the manifest ceremony transform (`off→never`, `minimal→always`, every other value `→auto`). That override is read from the merged plan-local-over-marshal source, so the plan-scoped `status.metadata.finalize_step_overrides` channel governs a ceremony gate exactly as this marshal path does — see [ext-point-lane-element.md](ext-point-lane-element.md) § "Per-element override knob". `final_merge_without_asking` remains a step-owned param nested inside its owning step's value in the keyed map. The two adversarial infra elements (`plan-marshall:automatic-review`, `default:sonar-roundtrip`) seed a `lane: ask` override. See [`manage-config/SKILL.md`](../../manage-config/SKILL.md) § "Phase-Local gate_mode Gates and Automation Knobs" for the full schema.

| Path | Set By | Used By | Extension Point Doc |
|------|--------|---------|---------------------|
| `plan.phase-1-init.deep_lane` (gate_mode) | User config | phase-1-init lane router | - |
| `plan.phase-1-init.escalation` (gate_mode) | User config | phase-1-init escalation ratchet | - |
| `plan.phase-2-refine.revalidation` (gate_mode) | User config | light lane + deep refine | - |
| `plan.phase-3-outline.q_gate_validation` (`off`\|`once`\|`until_clean` re-run knob, NOT a gate_mode gate) | User config | deep-lane outline dispatch + planning-outline q-gate auto-loop | - |
| `plan.phase-4-plan.q_gate_validation` (`off`\|`once`\|`until_clean` re-run knob, NOT a gate_mode gate) | User config | phase-4-plan q-gate signaling + planning-outline q-gate auto-loop | - |
| `plan.phase-6-finalize.steps['default:pre-push-quality-gate'].lane` (qgate ceremony gate; read via `manage-execution-manifest step-params get`) | User config | manage-execution-manifest (finalize ceremony transform) | - |
| `plan.phase-6-finalize.steps['default:functional-review'].lane` (functional_review ceremony gate; read via `manage-execution-manifest step-params get`) | User config | manage-execution-manifest (finalize ceremony transform) | - |
| `plan.phase-6-finalize.steps['default:code-review'].lane` (code_review ceremony gate; read via `manage-execution-manifest step-params get`) | User config | manage-execution-manifest (finalize ceremony transform) | - |
| `plan.phase-6-finalize.steps['default:finalize-step-simplify'].lane` (simplify ceremony gate; read via `manage-execution-manifest step-params get`) | User config | manage-execution-manifest (finalize ceremony transform) | - |
| `plan.phase-6-finalize.steps['default:finalize-step-security-audit'].lane` (security_audit ceremony gate; read via `manage-execution-manifest step-params get`) | User config | manage-execution-manifest (finalize ceremony transform) | - |
| `plan.phase-6-finalize.finalize_without_asking` | User config | plan-marshall orchestrator | - |
| `plan.phase-6-finalize.loop_back_without_asking` | User config | phase-6-finalize, plan-marshall orchestrator | - |
| `plan.phase-6-finalize.steps['default:branch-cleanup'].final_merge_without_asking` (step-owned param; read via `manage-execution-manifest step-params get`) | User config | phase-6-finalize (branch-cleanup pre-merge gate) | - |
| `plan.phase-6-finalize.steps['plan-marshall:automatic-review'].review_bot_buffer_seconds` (step-owned param; read via `manage-execution-manifest step-params get`) | User config | phase-6-finalize / workflow-pr-doctor (review-bot comment wait) | - |

## Orchestrator Configuration (marshal.json)

The `orchestrator` block is a **top-level sibling of `plan`** that governs the epic-orchestration identity (`plan-orchestrator`). It pins the effort of the orchestrator's dispatch surfaces behind a config-resolved uplift ceiling, holds the project-level `parallelization_scope` default that pre-fills the per-epic interactive ask, carries the `auto_emit` autonomy knob, the `handle-open` verb's `decision_confidence_threshold` and the advisory `epic_md_warn_bytes` compaction threshold, and holds the repository-wide `use_worktree` switch that decides where the ledger store lives.

`init` **seeds every knob the block supports at its effective default**, so an operator reading their own `marshal.json` can discover that each knob exists — the seeded shape is `{"auto_emit": false, "effort": {}, "parallelization_scope": 1, "use_worktree": false}` plus `decision_confidence_threshold` at the figure [`data-model.md`](../../manage-config/standards/data-model.md) § `orchestrator.decision_confidence_threshold` documents and `epic_md_warn_bytes` at the byte count § `orchestrator.epic_md_warn_bytes` documents — the one document outside the `DEFAULT_ORCHESTRATOR` constant that states either figure. Surfacing a knob does not tune it: **each seeded default resolves exactly as the unset key did** — `effort` as an empty `{}` finds no surface, `default` slot or `max` ceiling to resolve, so every orchestrator surface still falls through to `plan.effort` with an unset-ceiling no-op for the uplift bound; `parallelization_scope: 1` equals the ask's own hard-coded `1`; `auto_emit: false` is the off posture an absent key already meant; `use_worktree: false` keeps the ledger store on the cwd-relative tier an absent key selects. A **legacy block carrying `auto_emit` alone stays valid** — the validator accepts any subset of the known keys — and `sync-defaults` back-fills the missing knobs into it non-destructively.

The block is additively shaped: the `orchestrator get/set --field` verb and its known-field whitelist are the extension seam through which a further scalar knob folds into the SAME block without a schema rework — the seam `auto_emit` itself came through.

### `orchestrator.effort` — surfaces, `default` slot, and `max` ceiling

`orchestrator.effort` reuses the polymorphic **string-or-object** shape of `plan.<phase>.effort` verbatim, extended with one clamp key:

- **String shorthand** → the single level applies to every orchestrator surface.
- **Object** → sub-keys are the three orchestrator surfaces `analyze` / `decompose` / `reader`, a `default` slot (baseline for every surface without its own override), and a `max` uplift **ceiling**.

Per-surface resolution precedence (surface ∈ {`analyze`, `decompose`, `reader`}):

```text
orchestrator.effort.{surface}  →  orchestrator.effort.default (or bare string)  →  plan.effort  →  inherit
                          then CLAMP to orchestrator.effort.max  (min(resolved, max) on the level-1..level-7 ordinal ladder; unset max = no-op)
```

`max` is a **ceiling LEVEL keyword that clamps** the resolved surface level on the ordinal ladder — NOT an explicit level that replaces resolution. The per-surface value carries the uplift; `max` deterministically bounds it. An unset `max` is a no-op (no clamp), so the resolved level stays exactly what the precedence walk produced. This replaces the former free-prose "read-only analysis MAY run at a higher tier" discretion with a config-resolved, deterministically-bounded ceiling.

The `reader` surface resolves a LEVEL like the others; the dispatch site composes the read-only `execution-context-reader-{level}` variant from that resolved level (untrusted-text ingestion runs under the reader variant, not the write-capable one).

### `orchestrator.parallelization_scope`

`orchestrator.parallelization_scope` is a project-level integer (>= 1) that pre-fills the per-epic parallelization-scope `AskUserQuestion` in `plan-orchestrator` init. `init` seeds it at **`1`**, the stated default, and that seeded value is what the ask suggests (still fully operator-overridable per epic); raising it raises the suggestion. *Legacy note:* a pre-seed block that omits the key resolves identically — the ask falls back on the same hard-coded `1`. The stored per-epic answer and the positive-integer reduction are unaffected either way — the project default only supplies the initial suggestion for a NEW epic's first ask.

| Path | Set By | Used By | Extension Point Doc |
|------|--------|---------|---------------------|
| `orchestrator` (sibling of `plan`; seeded with every knob at its effective default — a legacy subset stays valid and is back-filled) | `init` seed / `sync-defaults` back-fill | Runtime (orchestrator effort + parallelization resolution) | - |
| `orchestrator.effort` (string OR object; `default` + `analyze`/`decompose`/`reader` surfaces + `max` ceiling) | User config (`manage-config effort set --scope orchestrator[.{surface}\|.max]`) | `manage-config effort read`/`resolve-target --role orchestrator.{surface}`; plan-orchestrator analyze/decompose dispatch sites | - |
| `orchestrator.effort.{analyze\|decompose\|reader}` (per-surface override level. **Leaving a surface unset makes it track `plan.effort` silently** — the precedence walk falls straight through, so moving the plan-wide fallback moves that orchestrator surface's tier with nothing at the surface recording that the tier was inherited rather than chosen. An explicit per-surface value is what makes the resolved tier **auditable**: `effort read` returns `source: orchestrator.effort.{surface}` for a pinned surface and `source: plan.effort` for an unpinned one, so `source` — never the level alone, which a pin set equal to the inherited value leaves unchanged — is the field that tells a chosen tier from an inherited one) | User config | `effort resolve-target --role orchestrator.{surface} --plan-id {plan_id} --caller {caller} --workflow {doc}` — the canonical four-fact form; `--workflow` is what makes the resolve seam emit the `[DISPATCH]` line and its paired decision-log record, so it is required for a resolve that BACKS a real dispatch and omittable for a pure level query — see [`effort-roles.md`](../../plan-marshall/standards/effort-roles.md) (the `reader` surface instead reads its level via `effort read` and composes `execution-context-reader-{level}`) | - |
| `orchestrator.effort.max` (uplift ceiling level; clamps resolved surface level; unset = no-op) | User config | manage-config effort resolver (ordinal clamp) | - |
| `orchestrator.parallelization_scope` (int >= 1; project default) | User config (`manage-config orchestrator set --field parallelization_scope`) | plan-orchestrator init Step 4 (per-epic ask pre-fill) | - |
| `orchestrator.auto_emit` (bool; default `false`) | User config (`manage-config orchestrator set --field auto_emit`) | plan-orchestrator post-landing queue-fill emit (stage-and-wait when `false`) | - |
| `orchestrator.use_worktree` (bool; default `false`; repository-wide; read and written against the MAIN checkout's `marshal.json` only) | User config (`manage-config orchestrator set --field use_worktree`, main checkout only, cutover-guarded) | `tools-file-ops` orchestrator store seam (ledger store in the shared ledger worktree when `true`) | - |
| `orchestrator.decision_confidence_threshold` (int `0..100`; the `handle-open` decide-vs-present boundary) | User config (`manage-config orchestrator set --field decision_confidence_threshold`); a per-run `threshold` argument overrides it for one run | plan-orchestrator `handle-open` verb (semantics at [`data-model.md`](../../manage-config/standards/data-model.md) § `orchestrator.decision_confidence_threshold`) | - |
| `orchestrator.epic_md_warn_bytes` (int `>= 1`; advisory `epic.md` compaction threshold) | User config (`manage-config orchestrator set --field epic_md_warn_bytes`) | plan-orchestrator read verbs (`status`, `next`, `resume-summary`) raise the advisory compaction flag above it (semantics at [`data-model.md`](../../manage-config/standards/data-model.md) § `orchestrator.epic_md_warn_bytes`) | - |

### `orchestrator.auto_emit`

`orchestrator.auto_emit` is a scalar boolean, seeded at its default of `false`, read and written through the same `manage-config orchestrator get/set --field` verb as `parallelization_scope` and governed by its `reject_unknown_provisioning_field` whitelist. When `false` the orchestrator's post-landing queue-fill emit stays **stage-and-wait**: it produces the copy-paste block and records the `launched` transition only on operator confirmation. When `true` the emit fires automatically under the existing disjointness, prep-readiness and "only if sensible" guards. The knob automates the *emit*, never the *start* — the emit≠running invariant is absolute, a candidate the launch gate did not admit emits nothing and logs the shortfall, and a multi-file overlap is the operator's decision under both knob values.

### `orchestrator.decision_confidence_threshold`

`orchestrator.decision_confidence_threshold` is a scalar integer in `0..100`, seeded at the figure [`data-model.md`](../../manage-config/standards/data-model.md) § `orchestrator.decision_confidence_threshold` documents, and read and written through the same `manage-config orchestrator get/set --field` verb as `parallelization_scope` and `auto_emit`. It is the `handle-open` verb's decide-vs-present boundary; a per-run `threshold` argument overrides it for one run. The strictly-greater semantics, the `100` setting, the fail-closed reading and the refused values are stated once in [`data-model.md`](../../manage-config/standards/data-model.md) § `orchestrator.decision_confidence_threshold`, and the behaviour the threshold bounds is the [§ Handle-Open Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#handle-open-contract).

### `orchestrator.use_worktree`

`orchestrator.use_worktree` is a scalar boolean, seeded at `false`, read and written through the same `manage-config orchestrator get/set --field` verb and whitelist as `parallelization_scope` and `auto_emit`. When `true`, the orchestrator ledger store resolves inside one shared, long-lived ledger worktree instead of the caller's own checkout (location and branch owned by `tools-file-ops`). Unlike its siblings it is anchored on the **main checkout's** `marshal.json` for both directions, so every checkout agrees on it: `get` reports that file's effective value, `set` refuses from any other checkout, and a flip is refused while ledger state would be stranded on the side being left. It is a different tier from the plan-scoped `plan.phase-1-init.use_worktree`. The full contract is [`manage-config/standards/data-model.md`](../../manage-config/standards/data-model.md) § `orchestrator.use_worktree`.

### Target-local effort-to-model provisioning (not a marshal.json path)

Per-level effort-to-model provisioning carries **no marshal.json key by
design**: the map is machine-local and target-owned, so it lives in a
target-local file plus a target-specific manage skill under
`marketplace/targets/opencode`, defined as part of the extension
architecture. The schema (per-level entries with a `local`-vs-`provider`
entry-kind discriminator), the post-resolve slot above the inherit fallback,
and the narrow-but-never-escalate rule are settled in
`doc/adr/021-machine-local-effort-to-model-map-and-resolve-chain-slot.adoc`,
which is the single source — this section records only the home, not the
schema.

## Project Configuration (marshal.json)

Project-level settings under the `project.*` block — persist across plans, seeded by `init`, back-filled into existing projects by `sync-defaults`.

| Path | Set By | Used By | Extension Point Doc |
|------|--------|---------|---------------------|
| `project.default_base_branch` | User config (`marshall-steward`) | phase-1-init (references.base_branch seed) | - |
| `project.working_prefixes` | User config | marshall-steward (branch-prefix validation), structural branch-prefix coverage test | - |

## Build Configuration (run-configuration.json)

| Path | Set By | Used By | Extension Point Doc |
|------|--------|---------|---------------------|
| `commands.{tool}:{cmd}.timeout_seconds` | Timeout learning | Build execution | [ext-point-build.md](ext-point-build.md) |
| `{tool}.acceptable_warnings` | User config | check-warnings | [ext-point-build.md](ext-point-build.md) |

## Machine-global build configuration (not `marshal.json`)

The build-queue settings below are **machine-global** — one value per host, shared by every checkout that contends for the one machine-global `build-queue.json` — so none is a `marshal.json` key and none is seeded into one. `build.queue.max_retries` is the single per-repo build-queue key: it bounds only THIS caller's own re-poll loop and is never evaluated against another caller's entries.

| Setting | Home | Read / written by |
|---------|------|-------------------|
| `build.queue.max_slots` (the build-slot cap) | `~/.plan-marshall/marshalld/machine-config.json`, beside `registry.json` (the home root is overridable via `PLAN_MARSHALL_HOME`) | `manage_build_server config get` / `config set --max-slots N` / `config migrate` |
| `build.queue.memory_reserve_mb` (the memory that must stay available before one more build starts) | the same `machine-config.json` | `manage_build_server config get` / `config set --memory-reserve-mb N` |
| `upper_limit_seconds` (the adaptive stale-reclaim threshold) | a top-level field of `~/.plan-marshall/build-queue.json` — the queue state whose entries it governs | `build_queue limit get` / `limit set --value N` |

A `build.queue.max_slots` key present in a repository's `marshal.json` **is not in effect**: it never reaches the admitted cap, which is resolved cwd-independently from the machine-global file alone. Every `build_queue acquire` instead reports the key as `per_repo_max_slots: {value, in_effect: false}` and carries a `per_repo_max_slots_not_in_effect` warning. `manage_build_server config migrate` moves it in one step — it copies the value machine-wide **only when nothing is set there**, then removes the per-repo key, and when the two values differ it changes **neither** file and reports both.

A `build.queue.upper_limit_seconds` key present in a repository's main-anchored `run-configuration.json` is inert in the same way: `build_queue limit get` reports it as `per_repo_value` with `in_effect: false`, and it never reaches the applied threshold.

Each surface is documented where its script is — [`manage-build-server/SKILL.md`](../../manage-build-server/SKILL.md) for the cap verbs, the daemon's reported cap and the memory rule, [`manage-locks/SKILL.md`](../../manage-locks/SKILL.md) for the queue result fields and `limit get|set`.

## Project Architecture (per-module layout under `.plan/architecture/`)

The architecture cache is split: a top-level `_project.json` declares the canonical
module set and project-wide facts, and each entry in `_project.json["modules"]`
has its own subdirectory `<module>/` containing `derived.json` (raw discovery
output) and, after LLM enrichment, `enriched.json`. `_project.json["modules"]`
is the single source of truth — orphan subdirectories are ignored.

| Path | Set By | Used By | Extension Point Doc |
|------|--------|---------|---------------------|
| `_project.json["modules"]` | `discover_modules()` (canonicalised) | phase-4-plan, phase-5-execute | [ext-point-build.md](ext-point-build.md) |
| `<module>/derived.json` (raw module facts) | `discover_modules()` | phase-4-plan, phase-5-execute | [ext-point-build.md](ext-point-build.md) |
| `<module>/derived.json` `commands` | `discover_modules()` | Architecture resolve | [ext-point-build.md](ext-point-build.md) |
| `<module>/enriched.json` (LLM-enriched view) | manage-architecture enrichment | phase-3-outline, phase-4-plan | [ext-point-build.md](ext-point-build.md) |

## Runtime-Only (Not Persisted)

| Data | Discovery | Used By | Extension Point Doc |
|------|-----------|---------|---------------------|
| Recipe list | `provides_recipes()` + project skills | `/plan-marshall action=recipe` | [ext-point-recipe.md](ext-point-recipe.md) |
| Provider declarations | `*_provider.py` scan | `manage-providers` | [ext-point-provider.md](ext-point-provider.md) |

## Credential Storage

Credentials are stored separately in `.plan/credentials/` (not in marshal.json). See [ext-point-provider.md](ext-point-provider.md) for the discovery and storage convention.

## Config-contract sweep coverage

The `configurable` step-param contract (each param-owning step declares its own `key` / `default` / `description`, materialized by `plan-marshall:extension-api:configurable_contract`) was rolled out for the **phase-6-finalize step-owned params**. This section surveys the remaining centralized-default clusters, id-keyed param maps, and default/description splits across `marketplace/bundles/**` and classifies each for contract adoption. The survey is analysis-only — none of these surfaces are mutated by this plan; the table records the rollout direction without expanding scope.

Classification key:

- **adopt-now** — a genuine step-owned param cluster with a default/description split that the `configurable` contract directly fits; a future migration candidate.
- **adopt-later** — could be expressed via a self-describing contract eventually, but lacks a step owner today or would need a contract extension; defer until a step-owner emerges.
- **not-a-fit** — phase-level / project-level / cross-plan config that is NOT a step-owned param; the contract does not apply by construction.

| Cluster (source) | Kind | Classification | Rationale |
|------------------|------|----------------|-----------|
| `DEFAULT_PLAN_FINALIZE['steps'][*]` step-owned params (`_config_defaults.py`) | keyed-map serial form + nested params | **adopted** | Each finalize step declares its params via the `configurable` contract (`_FINALIZE_STEP_PARAMS` deleted); the seed materializes the canonical keyed map directly (`{step_id: {params}}`, `{}` for config-less steps). |
| `DEFAULT_PLAN_INIT` knobs — `deep_lane`, `escalation`, `init_without_asking`, `branch_strategy`, `use_worktree`, `effort` (`_config_defaults.py`) | flat phase knobs | **not-a-fit** | Phase-level run-at-all gates and lifecycle knobs consumed by the init lane router / orchestrator — no single owning step, decision-machinery inputs not step-body params. |
| `DEFAULT_PLAN_REFINE` knobs — `confidence_threshold`, `compatibility`, `simplicity`, `revalidation`, `effort` (`_config_defaults.py`) | flat phase knobs | **not-a-fit** | Phase-level refine knobs / run-at-all gate; consumed by the light-lane + deep-refine pass, not by a step body. |
| `DEFAULT_PLAN_OUTLINE` knobs — `plan_without_asking`, `q_gate_validation`, `effort` (`_config_defaults.py`) | flat phase knobs | **not-a-fit** | Phase-level outline knobs; `q_gate_validation` (the `off`\|`once`\|`until_clean` re-run knob, not an `auto`\|`always`\|`never` run-at-all gate) is decision machinery, deliberately kept flat. |
| `DEFAULT_PLAN_PLAN` knobs — `execute_without_asking`, `q_gate_validation`, `effort` (`_config_defaults.py`) | flat phase knobs | **not-a-fit** | Phase-level plan knobs; `q_gate_validation` (the `off`\|`once`\|`until_clean` re-run knob) is decision machinery, no step owner. |
| `DEFAULT_PLAN_EXECUTE.cost_size_token_table` (`_config_defaults.py`) | size→token map with a dedicated validator (`validate_cost_size_token_table`) | **adopt-later** | A self-describing default+validator cluster, but it is phase-wide bin-packer tuning consumed by `pack-envelopes`, not owned by any single execute step; defer until/unless a step-owner surfaces. |
| `DEFAULT_PLAN_EXECUTE.per_envelope_budget_tokens` (`_config_defaults.py`) | flat phase scalar | **not-a-fit** | Phase-level bin-packer budget consumed by `pack-envelopes`; not a step-body param. |
| `DEFAULT_PLAN_EXECUTE.per_deliverable_build` (`_config_defaults.py`) | list of `default:verify:{canonical}` ids + prefix validator | **adopt-later** | Has a self-describing validator (`validate_per_deliverable_build`), but the value is a phase-level verify-step list, not a step-owned param object; revisit if verify steps gain owned params. |
| Verify-step registry | `verification_steps` keyed-map seed | **adopted** | Verify-step membership, order, and per-step description are declared in the parameterized `canonical_verify.md` step doc's frontmatter (`canonicals:` enumerates the canonical set) and discovered via `extension_discovery.find_implementors` ([`ext-point-build-verify-step.md`](ext-point-build-verify-step.md)). The seed and `_discover_all_verify_steps()` both expand each implementor's `canonicals` list into `default:verify:{canonical}` ids. Verify steps are param-less; the per-step `configurable` contract becomes worthwhile only once a verify step declares owned params. |
| Finalize-step registry | keyed-map serial form | **adopted** | Finalize-step membership, order, default-seed inclusion, preset membership, and per-step description are all declared in each step doc's frontmatter and discovered via `extension_discovery.find_implementors` ([`ext-point-finalize-step.md`](ext-point-finalize-step.md)). |
| `DEFAULT_BUILD_QUEUE` — `max_retries` (`_config_defaults.py`) | flat `build.queue` block | **not-a-fit** | Project-wide, cross-plan build-queue resource under top-level `build.*` (peer to `build.map`); not a plan step param. `max_retries` is its only member — the slot cap and the reap threshold are machine-global and are not `marshal.json` keys at all (see [Machine-global build configuration](#machine-global-build-configuration-not-marshaljson)). |
| `build.map` (`classify_globs()` / `classify_build_class()`) | seeded write-once glob→build-class map | **not-a-fit** | Project architecture data, not a step-owned param; consumed by architecture derive-verification. |
| `DEFAULT_SYSTEM_RETENTION` / `DEFAULT_PROJECT` / `DEFAULT_SYSTEM_DOMAIN` (`_config_defaults.py`) | system/project config blocks | **not-a-fit** | Project- and system-scoped config (skill domains, retention, base branch); no step owner. |
| `BUILD_SYSTEM_DEFAULTS` (`_config_defaults.py`) | build-system detection defaults | **not-a-fit** | Build-system abstraction defaults, not plan step params. |
| run-configuration.json `commands.{tool}:{cmd}.timeout_seconds` / `{tool}.acceptable_warnings` | learned/user build knobs | **not-a-fit** | Build-execution tuning in `run-configuration.json`, outside the plan step model. |
| `manage-locks` queue / mutex tunables | lock-primitive constants | **not-a-fit** | Cross-session coordination primitives, not plan config. |
| `manage-metrics` accumulator / boundary knobs | metrics-pipeline constants | **not-a-fit** | Internal metrics-pipeline constants, not user-facing step params. |

The **adopt-later** surfaces (`cost_size_token_table`, `per_deliverable_build`) become contract candidates only if/when a step owner emerges for them. Every other cluster is **not-a-fit** by construction — phase-level gates, project/system config, build-queue/architecture data, and pipeline-internal constants are not step-owned params.
