# Data Model

JSON structure and field definitions for project configuration.

## File Location

`.plan/marshal.json`

## Complete Structure

```json
{
  "providers": [
    {
      "skill_name": "plan-marshall:workflow-integration-github",
      "category": "ci",
      "verify_command": "gh auth status",
      "description": "GitHub CI provider via gh CLI"
    }
  ],
  "project": {
    "default_base_branch": "main",
    "working_prefixes": ["feature/", "fix/", "chore/"],
    "pr_strategy": "compact",
    "pr_compact_max_changed_files": 150,
    "merge_queue_managed_externally": false,
    "user_language": "auto"
  },
  "orchestrator": {
    "effort": {
      "default": "level-4",
      "analyze": "level-5",
      "decompose": "level-4",
      "reader": "level-3",
      "max": "level-6"
    },
    "parallelization_scope": 3,
    "auto_emit": false,
    "use_worktree": false,
    "decision_confidence_threshold": 90,
    "epic_md_warn_bytes": 80000
  },
  "plan": {
    "open_in_ide": true,
    "finding_raw_input_max_bytes": 65536,
    "coverage": {
      "thoroughness": "inherit",
      "scope": "inherit"
    },
    "phase-1-init": {
      "branch_strategy": "feature",
      "use_worktree": true,
      "init_without_asking": true,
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
      "simplicity": "lean",
      "revalidation": "auto"
    },
    "phase-3-outline": {
      "plan_without_asking": false,
      "q_gate_validation": "once"
    },
    "phase-4-plan": {
      "execute_without_asking": true,
      "q_gate_validation": "once"
    },
    "phase-5-execute": {
      "commit_and_push": true,
      "max_iterations": 5,
      "per_deliverable_build": [
        "default:verify:compile",
        "default:verify:module-tests"
      ],
      "cost_size_token_table": {
        "XS": "5K",
        "S": "25K",
        "M": "60K",
        "L": "130K",
        "XL": "260K",
        "XXL": "520K"
      },
      "per_envelope_budget_tokens": "400K",
      "worktree_setup_commands": [],
      "verification_steps": [
        "default:verify:quality-gate",
        "default:verify:module-tests",
        "default:verify:coverage"
      ]
    },
    "phase-6-finalize": {
      "max_iterations": 3,
      "checks_wait_timeout_seconds": 600,
      "finalize_without_asking": true,
      "loop_back_without_asking": true,
      "steps": {
        "default:finalize-step-simplify": {},
        "default:functional-review": {},
        "default:code-review": {},
        "default:push": {},
        "default:create-pr": {},
        "plan-marshall:automatic-review": {
          "required_bots": "",
          "optional_bots": "",
          "bot_lists_provenance": "never_asked",
          "review_bot_buffer_seconds": 180,
          "lane": "ask"
        },
        "default:sonar-roundtrip": {
          "touched_file_cleanup": "new_code_only",
          "do_transition": false,
          "ce_wait_timeout_seconds": 600,
          "lane": "ask"
        },
        "default:lessons-capture": {},
        "default:branch-cleanup": {
          "pr_merge_strategy": "squash",
          "final_merge_without_asking": true,
          "auto_rebase_threshold": "no_overlap_only"
        },
        "default:record-metrics": {},
        "default:archive-plan": {}
      }
    }
  },
  "build": {
    "map": {
      "python": [
        { "glob": "marketplace/targets/*.py", "role": "production", "build_class": "compile" },
        { "glob": "marketplace/bundles/pm-dev-java/skills/plan-marshall-plugin/*.py", "role": "production", "build_class": "compile" },
        { "glob": "marketplace/bundles/plan-marshall/skills/manage-config/scripts/*.py", "role": "production", "build_class": "compile" },
        { "glob": "test/plan-marshall/manage-config/*.py", "role": "test", "build_class": "module-tests" }
      ]
    },
    "queue": { "max_retries": 10 }
  },
  "code_intelligence": {
    "corpus_language_server": { "enabled": false }
  },
  "credentials_config": {
    "plan-marshall:workflow-integration-sonar": {
      "organization": "cuioss",
      "project_key": "cuioss_plan-marshall"
    }
  },
  "interaction_mode": "advanced",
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
  }
}
```

> **`effort` keys** — every phase block may additionally carry an `effort` key (a string level such as `level-3`, or a polymorphic `{default, <role>}` object) that selects the model tier per phase and role. The `effort` resolver and its valid levels are documented separately — see [`../../plan-marshall/standards/effort-variants.md`](../../plan-marshall/standards/effort-variants.md) and the user-facing [efforts page](../../../../../../doc/user/efforts.adoc). The `effort` dial is orthogonal to every behavioural field tabled below.

## Section: providers

A top-level JSON array registering the external tool providers (CI, version-control, …) the project depends on. Each entry is verified live by `manage-providers`; the array seeds with an empty list on `init` and is populated by provider registration.

### Fields (per array entry)

Required-ness is **per transport lane**: an entry carries the common fields below plus the field set of exactly one lane, and a declaration's own fields select which. The declaration-side split this mirrors is tabled in [`ext-point-provider.md`](../../extension-api/standards/ext-point-provider.md) § "Return Structure".

**Common to both lanes:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `skill_name` | string | Yes | Fully-qualified `bundle:skill` reference to the provider integration skill (e.g. `plan-marshall:workflow-integration-github`) |
| `category` | string | Yes | Provider category — `ci`, `version-control`, … |
| `description` | string | No | Human-readable description of the provider |
| `url` | string | No | Provider endpoint or repo URL. Derived rather than declared, and not every provider resolves one — see [`ext-point-provider.md`](../../extension-api/standards/ext-point-provider.md) § "Persisted vs Wizard-time Fields" for the per-lane derivation. A CI CLI-lane provider resolves none, and the key is omitted rather than written empty |

**System-auth (CLI) lane:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `verify_command` | string | Yes | Shell command run to verify the provider is authenticated/available (e.g. `gh auth status`). Its presence is what selects this lane |

**Token-auth (REST) lane:**

Carries no `verify_command` — a REST-lane provider is verified by an HTTP round-trip instead, so the key is absent from its persisted entry. The lane's remaining declaration fields are wizard-time only and are never persisted here.

## Section: project

Project-level settings (committed, shared via git). Seeded on `init` and back-filled into existing projects by `sync-defaults`.

### Structure

```json
{
  "project": {
    "default_base_branch": "main",
    "working_prefixes": ["feature/", "fix/", "chore/"],
    "pr_strategy": "compact",
    "pr_compact_max_changed_files": 150,
    "merge_queue_managed_externally": false,
    "user_language": "auto"
  }
}
```

### Fields

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `default_base_branch` | string | "main" | The project's canonical base branch. `phase-1-init` seeds `references.base_branch` from it; the wizard derives the suggestion from `origin/HEAD`, falling back to `main`. Per-plan overrides via `manage-references set --field base_branch`. |
| `working_prefixes` | list[string] | `["feature/", "fix/", "chore/"]` | The closed set of allowed working-branch prefixes. `manage-status create` validates `--worktree-branch` against this set. The literals live in `constants.py` (`DEFAULT_BRANCH_PREFIX_WORKING`) as the fail-closed fallback. A structural test (`test_branch_prefix_allowlist.py`) asserts every prefix is covered by a `.github/workflows/python-verify.yml` push trigger, so a dropped prefix that would make a PR unmergeable fails CI. |
| `pr_strategy` | string | `"compact"` | PR-consolidation policy. `compact` ⇒ follow-up / config-migration / ad-hoc changes ride an already-pending related PR when the changed-file count stays within `pr_compact_max_changed_files`; `distinct` ⇒ always open a separate PR. The `manage-config project pr-decision --changed-files N` verb resolves this knob (with `pr_compact_max_changed_files`) into a `ride|split` decision — see `manage-config` Canonical invocations → `project pr-decision`; it is the consult surface every PR-opening guidance references rather than re-deriving the comparison. |
| `pr_compact_max_changed_files` | int | `150` | The compact-strategy ceiling: under `pr_strategy: compact`, a change riding an existing PR splits into its own PR once the changed-file count exceeds this value. Resolved together with `pr_strategy` by the `manage-config project pr-decision --changed-files N` consult verb (see `manage-config` Canonical invocations → `project pr-decision`). |
| `merge_queue_managed_externally` | bool | `false` | Declares that the repository's merge queue is owned by an org- or externally-managed ruleset rather than by plan-marshall. When `true`, `marshall-steward` never prompts to create or enable a queue and never reconciles a foreign ruleset — it only aligns the `use_merge_queue` step param to the detected platform state (see `marshall-steward/references/merge-queue-setup.md` § Step MQ-0). It also short-circuits the probe-backed set-time validation of `use_merge_queue`, since plan-marshall has neither the standing nor necessarily the token scope to adjudicate a foreign queue's eligibility. |
| `user_language` | string | `"auto"` | The language plan-marshall answers the user in. `auto` means "follow the language the user is writing in"; any other value is a pin the rule prefers over inference — e.g. `manage-config project set --field user_language --value de`. The value is prose an agent reads, not a tag a parser consumes, so no BCP-47 grammar is enforced (`de`, `German`, and `pt-BR` are all legitimate); `validate_user_language` rejects only a non-`str` or empty value, which is what stops `_coerce_value` from persisting a `bool` for `--value false`. The rule that consumes it — including which surfaces are in scope and which are not — is [`persona-plan-marshall-agent/standards/user-communication.md`](../../persona-plan-marshall-agent/standards/user-communication.md). |

## Section: orchestrator

A top-level block **sibling of `plan`** (not a child of it) governing the epic-orchestration identity (`plan-orchestrator`). It carries six key families: the `effort` sub-block (per-surface effort of the orchestrator's read-only dispatch surfaces behind an uplift ceiling), the `parallelization_scope` scalar (the per-epic ask's project default), the `auto_emit` autonomy knob (the orchestrator-tier analog of the plan-tier `finalize_without_asking` / `loop_back_without_asking` family), the `decision_confidence_threshold` scalar (the `handle-open` verb's decide-vs-present boundary), the `epic_md_warn_bytes` scalar (the advisory `epic.md` compaction threshold), and the `use_worktree` switch (whether the ledger store lives in the shared ledger worktree). `init` seeds the block with all six key families at their effective defaults — `auto_emit` at its safe default (`false`), the `effort` sub-block as an empty object (`{}`), `parallelization_scope` at its effective default (`1`), `decision_confidence_threshold` at the orchestrator's standing figure, `epic_md_warn_bytes` at the figure the compaction report's own measurements bound, and `use_worktree` off (`false`); `sync-defaults` back-fills the block non-destructively into existing projects (the same deep-merge `project` relies on). Every knob is materialised so it is discoverable in `marshal.json`, and each resolves exactly as it did before it was seeded — surfacing changes discoverability, not behaviour. The empty `effort` object still falls through to `plan.effort` for the orchestrator's three read-only dispatch surfaces (the uplift ceiling stays an unset-no-op), `parallelization_scope` `1` is the ask's hard-coded default, so a materialised `1` pre-fills the per-epic ask exactly as the unset key did, and a materialised `use_worktree: false` keeps the store on the cwd-relative tier an absent key selects. `save_config` orders the block canonically immediately after `plan` (see `CANONICAL_TOP_LEVEL_KEY_ORDER` in `_config_core.py`). The scalar knobs are additively shaped: `orchestrator get`/`set --field` and its known-field whitelist are the extension seam a future scalar knob folds into without a schema rework.

### Structure

```json
{
  "orchestrator": {
    "effort": {
      "default": "level-4",
      "analyze": "level-5",
      "decompose": "level-4",
      "reader": "level-3",
      "max": "level-6"
    },
    "parallelization_scope": 3,
    "auto_emit": false,
    "use_worktree": false,
    "decision_confidence_threshold": 90,
    "epic_md_warn_bytes": 80000
  }
}
```

`effort` may also be a bare string (single-level shorthand applying to every orchestrator surface) instead of the object form above. A block carrying only `auto_emit`, or one missing any of the six key families (as a legacy pre-materialisation config does), is equally legal — every field below resolves to its documented fallback when absent.

### `orchestrator.effort`

Reuses the polymorphic **string-or-object** shape of `plan.<phase>.effort` verbatim, extended with one clamp key:

| Field | Type | Default (when absent) | Description |
|-------|------|------------------------|-------------|
| `orchestrator.effort` (bare string) | string (effort level) | — | Single-level shorthand: the same level applies to every orchestrator surface (`analyze` / `decompose` / `reader`). |
| `orchestrator.effort.{analyze\|decompose\|reader}` | string (effort level) | falls through to `default`, then `plan.effort`, then `inherit` | Per-surface override for one of the three read-only orchestrator dispatch surfaces. |
| `orchestrator.effort.default` | string (effort level) | falls through to `plan.effort`, then `inherit` | In-block fallback consulted by any surface without its own override. |
| `orchestrator.effort.max` | string (effort level) | unset = no-op (no clamp) | Uplift **ceiling** that CLAMPS the resolved surface level on the `level-1`..`level-7` ordinal ladder (`min(resolved, max)`) — it is NOT an explicit level that replaces resolution. |

**Per-surface resolution precedence** (surface ∈ `{analyze, decompose, reader}`):

```text
orchestrator.effort.{surface}  →  orchestrator.effort.default (or the bare-string shorthand)  →  plan.effort  →  inherit
                          then CLAMP to orchestrator.effort.max  (min(resolved, max) on the level-1..level-7 ordinal ladder; unset max = no-op)
```

The `reader` surface resolves a LEVEL exactly like the other two; the dispatch site composes the read-only `execution-context-reader-{level}` variant from that resolved level (untrusted-text ingestion runs under the reader variant, never the write-capable one) — `effort resolve-target` itself still returns the plain `execution-context-{level}` target name.

Read via `manage-config effort read --role orchestrator[.{surface}]` / `effort resolve-target --role orchestrator[.{surface}]`; write via `manage-config effort set --scope orchestrator[.{surface}|.default|.max] --level LEVEL`. See [`api-reference.md` § Noun: effort](api-reference.md#noun-effort).

### `orchestrator.parallelization_scope`

| Field | Type | Default (when absent) | Description |
|-------|------|------------------------|-------------|
| `parallelization_scope` | int (`>= 1`) | the ask's hard-coded `1` default | Project-level default that pre-fills the per-epic `parallelization_scope` `AskUserQuestion` in `plan-orchestrator` init. Still fully operator-overridable per epic; the stored per-epic answer and the ask's own positive-integer validation are unaffected — this knob only supplies the initial suggestion for a NEW epic's first ask. `bool` is rejected even though it is an `int` subclass, mirroring the sibling numeric validators. |

Read/write via `manage-config orchestrator get/set --field parallelization_scope`. See [`api-reference.md` § Noun: orchestrator](api-reference.md#noun-orchestrator).

### `orchestrator.auto_emit`

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `auto_emit` | bool | `false` | Governs the epic orchestrator's post-landing queue-fill emit (the `plan-orchestrator` `next` verb, and the proactive emit in `analyze`). When `false` (default, the safe posture), the emit is stage-and-wait: the orchestrator produces the copy-paste block and records each plan's `launched` transition only on operator-confirmed launch. When `true`, the emit auto-fills toward `parallelization_scope` — the `launched` transition for every selected candidate in the emitted `N − R` block is auto-recorded, under the unchanged disjointness + prep-readiness + "only if sensible" guards, the operator's answer to a multi-file overlap among them: the knob bypasses none of these. **`auto_emit` automates the *emit* (marking each emitted plan `launched`), NEVER the *start*: the operator-confirmed `launched → running` transition stays operator-owned under both knob values — the emit≠running invariant is absolute.** A shortfall (no qualifying candidate) emits nothing and logs the blocking reason under both values; `auto_emit=true` never emits a candidate the launch gate did not admit — a multi-file overlap the operator declined, an indeterminate comparison, a blocked or unprepared plan — and never answers the overlap prompt itself: a multi-file overlap is the operator's decision under both values. See [`persona-plan-orchestrator/standards/orchestration-model.md` § Parallelization by Surface Disjointness](../../persona-plan-orchestrator/standards/orchestration-model.md#parallelization-by-surface-disjointness). |

Read/write via `manage-config orchestrator get/set --field auto_emit`: `get` returns the persisted value, falling back to the canonical default (`false`) from `DEFAULT_ORCHESTRATOR` when the key is unset; `set` bool-coerces (`true`/`false`) and persists, rejecting any unknown field with `status: error` / `error_type: unknown_field`.

### `orchestrator.use_worktree`

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `use_worktree` | bool | `false` | Repository-wide, not per epic. When `false`, the orchestrator ledger store (`.plan/orchestrator/**` and `.plan/archived-orchestrators/**`) resolves on the git-tracked, cwd-relative config tier of the checkout the caller runs in. When `true`, it resolves inside ONE shared, long-lived ledger worktree that every checkout reaches — its location and branch are owned by `tools-file-ops` (see [`../../tools-file-ops/SKILL.md`](../../tools-file-ops/SKILL.md)), not restated here. A different tier from the plan-scoped `plan.phase-1-init.use_worktree`, which decides whether a PLAN runs in its own worktree. |

The knob is read AND written only against the **main checkout's** `marshal.json`, so main and every plan worktree agree on it:

- `get --field use_worktree` returns the main-anchored effective value — the value the store seam actually uses — together with whether the main checkout's file sets it and the `knob_path` it was read from; a `get` issued from a plan worktree therefore reports main's value even when the worktree's own `marshal.json` disagrees. A read that cannot decide is not a value: a file that cannot be read, is not valid JSON, is not a JSON object, or whose `orchestrator` block is not a dictionary makes the read fail with `status: error` naming the file and carrying a `reason` (`unreadable`, `invalid_json`, `not_object`, `block_not_object`) — in the caller's own `marshal.json` and in the main-anchored one alike — instead of reporting a `false` that the store seam would have answered. An absent file, block or key is the only unset answer (`false` with `set: false`). The store seam's own read keeps its fail-soft `false` for the failed cases; `get` refuses them, so the two differ exactly where the seam cannot tell an unset knob from an unreadable file, and the difference is deliberate.
- `set --field use_worktree` refuses with `use_worktree_requires_main_checkout` (naming both `write_path` and `knob_path`) unless the `marshal.json` it would write IS that main-anchored file, and writes nothing.
- Before persisting a value that differs from the stored one, `set` runs the **cutover refusal**: switching ON is refused with `ledger_cutover_refused` while the main checkout holds uncommitted or unlanded ledger paths, and switching OFF is refused on the same terms while the shared ledger worktree does; `dirty_paths` names every offending path. A drift check git cannot answer refuses with `ledger_drift_unevaluable` rather than reading as clean. A same-value re-set skips the check. On any refusal `marshal.json` is left byte-unchanged.

Read/write via `manage-config orchestrator get/set --field use_worktree`. See [`api-reference.md` § Noun: orchestrator](api-reference.md#noun-orchestrator).

### `orchestrator.decision_confidence_threshold`

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `decision_confidence_threshold` | int (`0`–`100`) | `90` | The confidence an open item must STRICTLY exceed before the `plan-orchestrator` `handle-open` verb decides it; `100` means nothing is decided without the operator. It is the decide-vs-present boundary only — the verb's subject set, the confidence cap and the bounded decision acts are the [§ Handle-Open Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#handle-open-contract). A per-run `threshold` argument overrides the knob for one run; a threshold that cannot be read, or an argument outside `0`–`100`, resolves to `100` for that run, so an unreadable setting never licenses a decision. `bool`, a non-integer string, a float, a negative number and a number over `100` are refused by both `set` and the block validator, and nothing is written. |

Read/write via `manage-config orchestrator get/set --field decision_confidence_threshold`; `get` on an unset field returns the seeded figure with `set: false`. See [`api-reference.md` § Noun: orchestrator](api-reference.md#noun-orchestrator).

### `orchestrator.epic_md_warn_bytes`

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `epic_md_warn_bytes` | int (`>= 1`) | `80000` | The `epic.md` byte size above which the `plan-orchestrator` READ verbs — `status`, `next` and `resume-summary` — raise the ADVISORY compaction flag, whose `cleanup` value names the remedy. The default sits in the LOWER HALF of the band two measured sizes bound: an uncompacted 108,721-byte `epic.md` trips it, and the 69,499 bytes that same epic held after one `cleanup` pass does not. Sitting low is deliberate — an epic that has GROWN past a compaction and left the next pass deferred must trip it too, which is the under-delivery the flag exists to surface. The flag never blocks a verb, never suppresses a candidate and never changes an admission test. A size or a knob that cannot be read reports `unknown` rather than a clean "below the knob"; what a CLOSED epic reports, and why the threshold is not read there, is stated once at [`plan-orchestrator/SKILL.md`](../../plan-orchestrator/SKILL.md) § resume-summary. `bool`, a non-integer string, a float and a non-positive number are refused by both `set` and the block validator, and nothing is written. |

Read/write via `manage-config orchestrator get/set --field epic_md_warn_bytes`; `get` on an unset field returns the seeded figure with `set: false`. See [`api-reference.md` § Noun: orchestrator](api-reference.md#noun-orchestrator).

### Validation

The whole block is validated by `validate_orchestrator_block` (`_config_defaults.py`): the seeded shape (every key at its documented default, § Structure above) passes trivially, as does a legacy block carrying only `{"auto_emit": false}`; a populated block rejects any top-level key outside `{effort, parallelization_scope, auto_emit, use_worktree, decision_confidence_threshold, epic_md_warn_bytes}`, any `orchestrator.effort` object key outside `{analyze, decompose, reader, default, max}`, any non-`ALLOWED_LEVELS` effort value, a `parallelization_scope` that is not an int `>= 1`, an `auto_emit` or `use_worktree` that is not a bool, a `decision_confidence_threshold` that is not an int in `0..100`, and an `epic_md_warn_bytes` that is not an int `>= 1`.

## Section: interaction_mode

A top-level scalar **sibling of `plan`** (not a child of it) naming how plan-marshall interacts with the operator. Seeded on `init` at its default and back-filled into existing projects by `sync-defaults`' non-destructive deep-merge; `save_config` orders it canonically between `credentials_config` and `project` (see `CANONICAL_TOP_LEVEL_KEY_ORDER` in `_config_core.py`).

### Structure

```json
{
  "interaction_mode": "advanced"
}
```

### Fields

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `interaction_mode` | string (`basic`\|`advanced`\|`expert`) | `"advanced"` | How much the operator is told and asked while work runs — never what gets built or which checks run. `basic` ⇒ short check-ins at the important moments; `advanced` ⇒ the full standard surface; `expert` ⇒ terse output for operators who drive with explicit overrides (e.g. `--domain-override`), never re-enabling retired prompts. The per-mode behaviour contract is [`interaction-mode.md`](interaction-mode.md). |

Read via `manage-config interaction-mode get --field interaction_mode`: returns the persisted value, falling back to the canonical default (`advanced`) from `DEFAULT_INTERACTION_MODE` when the key is unset. Write via `manage-config interaction-mode set --field interaction_mode --value {basic|advanced|expert}`: the field routes through the shared provisioning-write guard (`reject_unknown_provisioning_field`) and the value through `validate_interaction_mode`, so a typo'd field or an out-of-schema value fails closed with `status: error` instead of persisting silently. See [`api-reference.md` § Noun: interaction-mode](api-reference.md#noun-interaction-mode).

## Section: plan.phase-6-finalize step params — review-bot participation

The `plan-marshall:automatic-review` step owns three participation params nested in its entry of the
`phase-6-finalize.steps` keyed map. They replace the retired `enabled_bots` knob outright — there is
no deprecation shim. The participation SEMANTICS (required-vs-optional meaning, the ask posture, the
failure taxonomy) are owned by
[`../../automatic-review/standards/bot-participation-contract.md`](../../automatic-review/standards/bot-participation-contract.md);
this section documents only the storage shape and defaults.

### Structure

```json
{
  "plan-marshall:automatic-review": {
    "required_bots": "",
    "optional_bots": "",
    "bot_lists_provenance": "never_asked"
  }
}
```

### Fields

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `required_bots` | string (CSV of `bot_kind`) | `""` (EMPTY) | Bots whose participation is REQUIRED. A required bot's silence is a failure and gates the `review_completeness` quorum. Each entry must have a registry doc at `automatic-review/standards/{bot_kind}.md`. |
| `optional_bots` | string (CSV of `bot_kind`) | `""` (EMPTY) | Bots whose participation is OPTIONAL. Classified and reported for visibility but NEVER gating — an optional bot's silence never blocks mark-done. |
| `bot_lists_provenance` | enum(`never_asked`\|`migrated`\|`answered`) | `never_asked` | How the two lists came to hold their current value. See the provenance table below. |

### Why both defaults are EMPTY

The empty default is load-bearing, not a placeholder. It keeps a **never-asked** key distinguishable
from an **answered-empty** value. Collapsing the two would make "the operator has not been asked yet"
indistinguishable from "the operator deliberately chose no required bots" — two states that warrant
opposite handling (the first is re-asked, the second is not). `bot_lists_provenance` is what carries
that distinction.

These lists have **one default: EMPTY**. The standard roster
(`required_bots: coderabbit`, `optional_bots: sourcery`) is not a default but an
**upgrade seed**, written only by the upgrade-time migrations below (`migrated` provenance). A plain
`sync-defaults` never writes it — the roster back-fill is opt-in via
`sync-defaults --backfill-bot-roster`, which only the `marshall-steward` upgrade's Stage-2
`reconcile-marshal-json` sub-step passes (see [`../SKILL.md`](../SKILL.md) § "Workflow: Sync
Defaults"). A `required_bots` / `optional_bots` the operator has not answered is therefore left
exactly as it is.

| Provenance | Meaning | Set by |
|------------|---------|--------|
| `never_asked` | The wizard has not put the question to the operator. The empty value is a placeholder, not an answer. | The seeded default. |
| `migrated` | Seeded by an upgrade-time migration — the standard roster, not an operator answer. | The `marshall-steward` upgrade's Stage 2: the `reconcile-marshal-json` sub-step runs `sync-defaults --backfill-bot-roster`, and the `migrate-bot-lists` sub-step auto-maps a retired `enabled_bots` list. That sub-step also strips every RETIRED bot kind from both lists in every state, because a name no registry answers to classifies `unregistered_kind` and would block that consumer's merge. |
| `answered` | The operator was asked and answered — **including an explicit answer of none**. An answered-empty value is a real answer and is never re-asked. | The `marshall-steward` wizard question. |

An EMPTY `required_bots` with provenance `answered` is a fully valid configured state: the
completeness quorum is **vacuously satisfied** and nothing is awaited.

### Warn-but-ingest

The two lists carry **classification, not admission**. A comment from a bot in NEITHER list is
**still ingested** into the findings store, and the run records a warning naming the unclassified bot
(`github_pr fetch_findings` returns it in `unclassified_bots`). Dropping such a comment would let a
configuration omission silently destroy real review signal precisely when the operator had not yet
considered that bot; warning-and-ingesting fails safe instead.

### Access

Read/write through the nested step-param verb (never a dotted `--field` path):

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config plan phase-6-finalize step set \
  --step-id plan-marshall:automatic-review --param required_bots --value "coderabbit,sourcery"
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config plan phase-6-finalize step get \
  --step-id plan-marshall:automatic-review
```

## Section: code_intelligence

Opt-in switches for presentation surfaces over the code- and corpus-intelligence substrates. The block is **absent by default**, and absence means every surface it governs is off. It is project-level and version-controlled (unlike the machine-local `language_servers` section of the run configuration, which binds a *locally-installed third-party* server): the surfaces here ship with the marketplace, so their invocation is identical for every developer and a machine-local store would make each one re-enter the same constant.

`save_config` orders it canonically between `build` and `credentials_config` (see `CANONICAL_TOP_LEVEL_KEY_ORDER` in `_config_core.py`).

### Structure

```json
{
  "code_intelligence": {
    "corpus_language_server": {
      "enabled": true
    }
  }
}
```

### Fields (`corpus_language_server`)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `enabled` | boolean | No | Whether the corpus language server answers at all. Absent ⇒ `false`. Only a literal `true` enables it — a truthy non-boolean (e.g. `"yes"`) reads as disabled, so a malformed config can never switch the surface on. |
| `corpus_path` | string | No | Corpus root, relative to the project root. Absent ⇒ `marketplace/bundles`. A configured path that does not exist yields `not_configured`, not an error. |

Every unreadable or ambiguous configuration — absent file, malformed JSON, non-dict section — resolves to *disabled*. When disabled the server advertises no capabilities, answers every request emptily, and never builds its index. See [`tools-corpus-language-server`](../../../../pm-plugin-development/skills/tools-corpus-language-server/SKILL.md).

## Section: credentials_config

Non-secret per-provider configuration (committed, shared via git), written by `manage-providers credentials edit --extra` / `configure --extra`. Holds the non-secret extra fields a provider integration needs (e.g. SonarCloud `organization` / `project_key`); the secret token is stored separately in the out-of-tree credential file under `~/.plan-marshall/credentials/` (the machine-global home root, overridable via `PLAN_MARSHALL_HOME`), never here. The block is keyed by the fully-qualified `bundle:skill` provider name. It is absent until the first `--extra` upsert; `save_config` orders it canonically between `code_intelligence` and `project` (see `CANONICAL_TOP_LEVEL_KEY_ORDER` in `_config_core.py`).

### Structure

```json
{
  "credentials_config": {
    "plan-marshall:workflow-integration-sonar": {
      "organization": "cuioss",
      "project_key": "cuioss_plan-marshall"
    }
  }
}
```

### Fields (per provider entry)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `<key>` | string | No | A non-secret provider-config field (e.g. `organization`, `project_key` for SonarCloud). Keys are provider-defined; `manage-providers` upserts them idempotently via `--extra KEY=VALUE`. |

## Section: Runtime Target Resolution and Legacy Keys

The active runtime target is resolved dynamically via the cascade in `target_context.py` rather than being persisted in the shared `.plan/marshal.json`:

1. **Ambient Environment** — platform-injected environment variables (`ANTIGRAVITY_AGENT=1` → `antigravity`, `OPENCODE=1` → `opencode`, `CLAUDE_CODE_SESSION_ID` → `claude`).
2. **Machine-Local Harness State** — machine-local harness configuration in `.plan/local/harness/{target}.json` (written by `platform_runtime project initial-setup`) or `.plan/run-configuration.json`.
3. **Fallback** — defaults to `claude`.

Neither `runtime` nor `project_dir` is written to `marshal.json` by `project initial-setup`. Shared repository configuration stays portable and independent of individual developer harnesses.

### Legacy Configuration Keys

For backwards compatibility with projects carrying legacy keys:
- `project_dir`: Legacy absolute project directory recorded by older setups.
- `runtime`: Legacy object carrying `{"target": "<id>"}`.

Both keys are tolerated in `marshal.json` and recognized by `CANONICAL_TOP_LEVEL_KEY_ORDER` (in `_config_core.py`) so `normalize-keys` orders them canonically without flagging them as unrecognized. Neither key is required or written during project initialization or setup.

## Section: skill_domains

Skill configuration per domain. See [skill-domains.md](skill-domains.md) for complete domain structure, profiles, validation rules, and technical domain catalog. See [skill-domains-operations.md](skill-domains-operations.md) for resolution commands and usage patterns.

Key structural summary:
- **System domain**: Contains `defaults` and `optionals`
- **Technical domains**: Reference a `bundle` and declare `workflow_skill_extensions` (outline, triage, marker-detect)
- **Profiles**: Loaded at runtime from `extension.py`, not stored in marshal.json
- **Domain inclusion (optional)**: A `skill_domains.{domain}` entry MAY carry two inclusion keys — `always_on` (bool, default absent ⇒ `false`) and `file_globs` (list[str], seeded from the owning domain extension's `provides_file_globs()`; absent when that accessor returns empty). Their full semantics — which passes read them, and in which direction each pass may move the set — live in [skill-domains.md § Domain Inclusion](skill-domains.md) and are deliberately not restated here. The defaults are asymmetric: `always_on` is genuinely absent by default (no seed), while `file_globs` is seeded at the `convert_extension_to_domain_config` seam whenever the key is absent, so an already-configured project is backfilled on its next `configure`; an operator value set via `set-inclusion` wins over the seed. Neither key is written into `get_default_config()`, so `sync-defaults` neither adds nor wipes them. Both are validated by `validate_domain_inclusion` (`always_on` must be a bool; `file_globs` must be a list of str) and preserved across a `skill-domains configure` reconfigure. The seeded globs contribute no `build.map` route. A third optional key, `excluded_skills` (list[str] of `bundle:skill` or bare names), is the repository-level veto. It is applied by `manage-personas` when it expands a domain cell for a module, by architecture enrichment when it builds a module's `skills_by_profile` and when a re-enrichment merges into the already-persisted map, and again at the architecture read seam so a map persisted before the exclusion was configured cannot leak the skill into a task — see [skill-domains.md § Skill Exclusions](skill-domains.md).

## Section: build.map

The file-to-build contract: a domain-keyed inventory of `{glob, role, build_class}` entries that maps every changed path to the build action it requires. The build map lives at the top-level `build.map` block (its owning block, peer to `build.queue`) and is the persisted, user-adaptable layer of the contract; the deterministic deriver (`architecture derive-verification`) reads the effective map to emit a task's verification command set.

### Source, applicability scoping, write-once semantics, and fail-closed read

`build_map` is **seeded from the domain extensions**, not hand-authored, and its globs are **explicit `(pattern, role)` routes**, not author-guessed literals. Each registered extension's `classify_globs()` declares those routes directly — a concrete glob pattern paired with one of the three resolved roles (see [extension-contract.md](../../extension-api/standards/extension-contract.md) § `classify_globs`); the aggregator collects them verbatim via the `script-shared` route collector. `classify_build_class(glob, role)` then stamps each route with its canonical-named `build_class`; the aggregator collects these into the `{domain: [{glob, role, build_class}]}` structure. Patterns use single-`*` fnmatch globs (never recursive `**`): because `fnmatch` lets a single `*` span `/`, a compact route like `marketplace/bundles/*.py` covers every nested `.py` under `marketplace/bundles/` — including each `marketplace/bundles/<bundle>/skills/plan-marshall-plugin/extension.py` — and `marketplace/targets/*.py` covers `marketplace/targets/generate.py` and any file beneath `targets/`. A bare config-file basename route (no `/` — e.g. `pom.xml`, `package.json`, `tsconfig.json`) is matched by basename anywhere in the tree, so a config file that lives only in subdirectories is kept in the seed and matched at build-decision time, not only a repo-root instance. Completeness is enforced by a separate **git-tracked completeness validator**: it scans `git ls-files` and flags any tracked source file (suffix `.py`) no declared `production`/`test` route covers, so a forgotten production module surfaces as an uncovered path while untracked `target/` / `.venv/` output is never flagged. The predicates stay in extension Python — they are **not** migrated into config; `build_map` is the seeded snapshot of the collected routes.

**Applicability scoping.** `aggregate_build_map()` includes a domain's routes only when that domain applies to the project. It consults each domain's owning extension's `applies_to_module()` against the discovered project modules (`discover_project_modules`, keyed off the tracked-config parent) and keeps the domain's routes only when `applies_to_module()` reports `applicable: True` for at least one discovered module — the same applicability predicate architecture enrichment uses. A Python-only project therefore never receives `java` / `oci` / `javascript` routes merely because those bundles are installed. Because applicability is resolved against discovered modules, the seed is **post-architecture-only**: when module discovery yields no modules (architecture not yet discovered) the aggregation is empty. Each `applies_to_module()` call is defended so a single misbehaving extension cannot crash the seed.

Seeding is **write-once**: an existing `build.map` block is never clobbered by a default re-seed, so a correction made directly to the seeded block survives. The build map is **not** seeded at `init` or by `sync-defaults` — `get_default_config()` does not include a `build.map` block. The wizard's Step 8b (`build-map seed`, run after architecture discovery so applicability scoping has discovered modules) is the **sole authoritative seed point**; the write-once guard makes that first explicit seed authoritative. Re-seed (preserving the existing seed) via `build-map seed`; force a clean re-derivation that discards the existing block via `build-map seed --force`; read the effective map via `build-map read`. The read **fails closed**: when `build.map` is absent the read returns a structured error rather than an empty map, so a missing seed surfaces instead of silently yielding a no-build. There is no separate override layer; corrections are made directly to the seeded entries.

### Structure

```json
{
  "build": {
    "map": {
      "python": [
        { "glob": "marketplace/targets/*.py", "role": "production", "build_class": "compile" },
        { "glob": "marketplace/bundles/pm-dev-java/skills/plan-marshall-plugin/*.py", "role": "production", "build_class": "compile" },
        { "glob": "marketplace/bundles/plan-marshall/skills/manage-config/scripts/*.py", "role": "production", "build_class": "compile" },
        { "glob": "test/plan-marshall/manage-config/*.py", "role": "test", "build_class": "module-tests" }
      ]
    }
  }
}
```

The `python`-domain globs above are a representative sample — the real seed carries the compact `(pattern, role)` routes each extension's `classify_globs()` declares (e.g. `build.py`, `marketplace/bundles/*.py`, `marketplace/targets/*.py`, `test/*.py`), each stamped with its `build_class`. Single-`*` fnmatch patterns span `/`, so a handful of routes cover files in nested directories, and a bare config-file basename route matches the file at any tree depth; the git-tracked completeness validator confirms none is left uncovered.

### Fields (per entry)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `glob` | string | Yes | The path glob the entry classifies. Precedence is **longest-glob-wins** (the existing aggregator specificity): when two entries match a path, the more specific glob claims it. |
| `role` | string | Yes | File role — one of `production`, `test`, `config`. |
| `build_class` | string | Yes | The deterministic build action for the `(glob, role)` pair — one of the closed four-value enum below. |

### build_class enum

Closed four-value set, **named for the canonical command directly** — the `build_class` value IS the canonical command name, with no name-to-name indirection map. The single source of truth is `BUILD_CLASSES` in `script-shared`'s extension constants, shared by `BuildExtensionBase.classify_build_class()`, the build extensions that override it, and their tests.

| `build_class` | Role it attaches to | Derived verification |
|---------------|---------------------|----------------------|
| `compile` | production | `compile` for the changed module |
| `module-tests` | test | `test-compile` + `module-tests` for the changed module |
| `verify` | config | `verify` (full reactor for the changed module) |
| `none` | any | No command — a changed set whose only role yields `none` derives no build |

Managed via:
- `build-map seed` (re-seed `build.map` from applicable extensions — write-once)
- `build-map seed --force` (clear any existing block and re-derive a clean one — bypasses the write-once guard)
- `build-map read` (return the effective map from `build.map`; fail-closed when absent)

## Section: build.queue

The per-repo half of the build-queue configuration, at the top-level `build.queue` block (peer to `build.map`, not under `plan.*`) because the build queue is a project-wide, cross-plan resource. It carries exactly one key.

### Structure

```json
{
  "build": {
    "queue": { "max_retries": 10 }
  }
}
```

### Fields

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `max_retries` | int | 10 | Number of times the build wrapper re-polls a `blocked` admission before giving up. Legitimately per-repo: it bounds only THIS caller's own wait loop and is never evaluated against another caller's entries. Seeded by `init` and back-filled by `sync-defaults` (`DEFAULT_BUILD_QUEUE`). |

### The slot cap, the memory reserve and the reap threshold are not `marshal.json` keys

All are **machine-global** — one value per host, shared by every checkout contending for the one machine-global `build-queue.json` — so none is seeded into `marshal.json`, and a copy sitting there takes no effect. A per-caller value over a shared queue is a value two callers can disagree on while competing for the same slots, which is why it does not live here.

| Setting | Home | Managed with |
|---------|------|--------------|
| `build.queue.max_slots` (the build-slot cap, default `5`) | `~/.plan-marshall/marshalld/machine-config.json`, beside `registry.json` (home root overridable via `PLAN_MARSHALL_HOME`) | `manage_build_server config get` / `config set --max-slots N` / `config migrate` |
| `build.queue.memory_reserve_mb` (the memory that must stay available before one more build starts) | the same `machine-config.json` | `manage_build_server config get` / `config set --memory-reserve-mb N` |
| `upper_limit_seconds` (the adaptive stale-reclaim threshold) | a top-level field of `~/.plan-marshall/build-queue.json` — the queue state whose entries it governs | `build_queue limit get` / `limit set --value N` |

A `build.queue.max_slots` key present in a repository's `marshal.json` **is not in effect**: the admitted cap is resolved cwd-independently from the machine-global file alone, and the resolution names its own source (`machine_config` / `default` / `invalid` / `unreadable`) so a configured value is never confused with a fallback. Every `build_queue acquire` reports the per-repo key as `per_repo_max_slots: {value, in_effect: false}` and carries a `per_repo_max_slots_not_in_effect` warning. `manage_build_server config migrate` moves it in one step — copying the value machine-wide **only when nothing is set there**, then removing the per-repo key, and changing **neither** file when the two values differ.

A `build.queue.upper_limit_seconds` key present in the main-anchored `run-configuration.json` is inert in the same way: `build_queue limit get` reports it as `per_repo_value` with `in_effect: false`.

Each contract is documented where its script is — [`manage-build-server/SKILL.md`](../../manage-build-server/SKILL.md) for the cap verbs and the daemon-reported cap, [`manage-locks/SKILL.md`](../../manage-locks/SKILL.md) for the queue result fields and `limit get|set`.

## Section: system

System-level infrastructure settings.

### Structure

```json
{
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
    },
    "provisioned_version": "0.1.42",
    "config_seed_fingerprint": "a1b2c3…"
  }
}
```

### Retention Fields

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `logs_days` | int | 1 | Days to keep execution logs |
| `archived_plans_days` | int | 5 | Days to keep archived plans |
| `lessons_superseded_days` | int | 0 | Days to keep superseded lessons before removal (`0` = remove immediately on the next maintenance pass) |
| `no_plan_body_days` | int | 7 | Days to keep prepared CI body files under the plan-less `NO_PLAN` sentinel — see the sentinel-retention semantics below |
| `build_results_days` | int | 5 (tracks `archived_plans_days`) | Days to keep a NON-live plan's build results — see the build-results retention semantics below |
| `temp_on_maintenance` | bool | true | Clean temp on maintenance |
| `plugin_cache_keep_versions` | int (`>= 1`) | 5 | Number (`N`) of numerically-newest plugin-cache version dirs kept per bundle by the `marshall-steward` `cache_retention sweep` |
| `plugin_cache_keep_days` | int (`>= 0`) | 3 | Age (`D`, in days) below which a plugin-cache version dir is kept by the same sweep (`0` disables this arm of the union, not the union) |

**Plugin-cache retention semantics (the canonical home).** `plugin_cache_keep_versions` (`N`) and `plugin_cache_keep_days` (`D`) are two arms of a **union** keep-set, not a conjunction: the sweep keeps a version directory when **any** keep-rule holds — the newest `N`, younger than `D` days, the newest-on-disk dir, the `system.provisioned_version` dir, the cache-root `dist-manifest.json` dir, or the version dir the sweep itself is executing from. A version is removed only when **no** rule keeps it. The knobs therefore only ever **widen** the keep-set; raising either value keeps strictly more, and neither value can force a delete. The `.orphaned_at` marker is advisory and is never consulted as a keep-or-delete oracle. Every other surface that enumerates these keys (`api-reference.md`, `manage-config/SKILL.md`, `marshall-steward/references/menu-maintenance.md`) xrefs this section rather than restating the semantics.

**What this is NOT — the axis this model is most often mis-remembered on.** The bullet below states the mechanism positively and names the belief it forecloses. It is stated because no inventoried file asserts the mistaken model, so a reader arriving here should not go hunting for a wrong sentence to correct. That is a first-party finding rather than an assumption — a complete content sweep of the crawled inventory found no instance of the belief in any inventoried file, with nothing unreadable, nothing elided, and no result truncated, so the negative is trustworthy under the complete-coverage rule rather than merely empty. The scope word is load-bearing: the crawled inventory is strictly smaller than the repository — it excludes `.claude/**`, `.github/**`, and every `.gitignore`d path — so the sweep speaks for the inventoried files and not for those trees. See [`client-api.md`](../../manage-architecture/standards/client-api.md) § search for the coverage contract.

- **There is no marker-age expiry rule, and marker presence or absence is not a keep-oracle.** `cache_retention.py` never reads `.orphaned_at` at all — not even its existence — and its keep-set is exactly the union stated above: newest-`N` (default 5) ∪ younger than `D` days (default 3) ∪ newest-on-disk ∪ `system.provisioned_version` ∪ manifest-named ∪ the version dir the sweep is itself executing from. Absence of a marker is not a keep-reason and presence of one is not a delete-reason; in particular there is no seven-day `.orphaned_at` expiry.

No version-selection or retention code under this repository consults the `.orphaned_at` marker. The `marshall-steward` `cache_retention sweep` prunes by the union above, and both the shared `select_live_version_dir` selector and the executor's embedded runtime resolver pick the numerically-newest *eligible* version dir, ignoring the marker (which has a foreign co-producer this repository neither owns nor versions) — see [`tools-script-executor` SKILL.md](../../tools-script-executor/SKILL.md) § "Version-aware bundle-path resolution".

**Sentinel-body retention semantics (the canonical home).** `no_plan_body_days` bounds the lifetime of the prepared CI body files that genuinely plan-less callers write under the `NO_PLAN` sentinel (`plans/NO_PLAN/work/ci-bodies/*.md`). The sentinel is a **shared, permanent** plan directory: unlike a real plan it is never archived, so `archived_plans_days` never reaches it and, without this knob, its body files would accumulate forever. The `manage-run-config` `cleanup` verb's `no-plan-bodies` target removes only the aged `*.md` body files; the sentinel directory, its `work/` subtree, and its `status.json` marker are **never** removed, because deleting that marker would make `resolve_plan_context` report the sentinel as not-found and break every plan-less body caller. A missing sentinel directory is a clean no-op, not an error. The default (7) is deliberately the longest in this block — longer than `logs_days` (1), which would otherwise reap a body mid-operation, and no shorter than `archived_plans_days` (5). Every other surface that enumerates this key (`api-reference.md`, `manage-config/SKILL.md`, `manage-run-config/SKILL.md`, `marshall-steward/references/menu-maintenance.md`) xrefs this section rather than restating the semantics.

**Build-results retention semantics (the canonical home).** `build_results_days` bounds the lifetime of the per-plan build-results trees (`plans/{plan_id}/build-results/`) that the build wrappers write through `file_ops.get_build_results_dir`. Two rules govern it:

- **Co-lifetime with the plan artifact.** A build's output belongs to the plan that caused it, so the knob tracks `archived_plans_days` rather than carrying an independent literal. The shipped default is DERIVED from the same declared value, and an absent `build_results_days` backfills from the project's *effective* `archived_plans_days` — a project that lengthened plan archival lengthens build-result retention in lock-step. An explicitly configured `build_results_days` always wins over that backfill.
- **Live-plan guard.** The `manage-run-config` `cleanup` verb's `build-results` target enumerates plan directories from the plan store and skips a LIVE plan's tree entirely — a plan is live for as long as its directory carries a `status.json` marker. A live plan's results appear in neither the `cleanup` nor the `cleanup-status` population: they are never counted as reclaimable, not merely spared deletion. Only two populations age out — a plan directory whose `status.json` is absent, and the `NO_PLAN` sentinel, which is never archived and therefore has no other lifecycle. A finished plan does not rely on this target at all: `archive-plan` moves it under `archived-plans/`, where `archived_plans_days` ages the whole directory.

Every other surface that enumerates this key (`api-reference.md`, `manage-config/SKILL.md`, `manage-run-config/SKILL.md`, `marshall-steward/references/menu-maintenance.md`) xrefs this section rather than restating the semantics.

### Provisioning Fields

Runtime-stamped by `stamp_provisioning_fields()` (in `_config_defaults.py`) at both `init` and `sync-defaults` time — NOT part of `get_default_config()`. They record the marketplace version and default-config-seed fingerprint this `marshal.json` was last provisioned against, so the `generate_executor preflight` verb can signal executor/config staleness against the installed `dist-manifest.json`. Neither follows the key-exists preservation in `manage-config/SKILL.md` § "Workflow: Sync Defaults", but their override conditions differ: `config_seed_fingerprint` is re-stamped unconditionally on every `sync-defaults` run, while `provisioned_version` advances only when `read_provisioned_version()` returns a real (non-empty) version — an empty read (unstamped/absent executor) preserves any pre-existing `provisioned_version` instead of blanking it.

| Field | Type | Description |
|-------|------|-------------|
| `provisioned_version` | string | The `MARSHALL_VERSION` (`0.1.N`) the executor/config was provisioned at, from the installed `dist-manifest.json`. Compared against `dist-manifest.json`'s `config_changed_at_version` to advise a steward reconcile on config-seed drift. |
| `config_seed_fingerprint` | string | Canonical-JSON hash of `get_default_config()` at provisioning time (the same hash the target generator stamps as `config_seed_fingerprint` in `dist-manifest.json`). |

## Section: plan

Phase-specific configuration for the 6-phase workflow model. Each phase with configurable settings has its own sub-section.

> **Phase naming**: JSON keys use the `phase-{N}-{name}` prefix form (e.g., `phase-1-init`). The canonical phase name is `1-init` — see [manage-contract.md](../../ref-workflow-architecture/standards/manage-contract.md) for the standard phase list.

### Plan-level (non-phase) fields

These fields live directly under `plan`, outside any phase block.

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `open_in_ide` | bool | true | Whether Plan Marshall attempts to open the plan/worktree in the IDE on creation. A missing key is also treated as `true` by `manage-files open-in-ide`. Set `false` to suppress IDE auto-open. |
| `finding_raw_input_max_bytes` | int | 65536 | Per-field byte cap for quarantined `raw_input.{field}` free-text in the findings ledger. Every producer files untrusted free-text (PR-comment body, Sonar message, …) under the `raw_input.{field}` quarantine sub-namespace; the ledger caps each field at this many bytes, keeping the head and tail and eliding the middle (a cap too small for a pair keeps the head plus a `[truncated]` marker). The 64 KiB default is corpus-grounded (p99 ≈ 21 KB, max ≈ 68 KB across 399 PR-comment findings), retaining the full body for effectively every real finding while bounding a hostile oversized payload. Callers thread the resolved value into `manage-findings ... --raw-input-max-bytes`. |

(The plan-wide `plan.coverage` two-dial cell is documented under [Coverage cell](#coverage-cell-per-phase--plan-wide) below.)

### phase-1-init

```json
{
  "plan": {
    "phase-1-init": {
      "branch_strategy": "feature",
      "use_worktree": true,
      "init_without_asking": true,
      "deep_lane": "auto",
      "escalation": "auto",
      "auto_route_recipe": true,
      "auto_route_recipe_threshold": 0.6,
      "lane_selection": "ask",
      "lane_prune_thresholds": {
        "confidence_complete": 95,
        "linear_change_max_deliverables": 1
      }
    }
  }
}
```

| Field | Type | Default | Values |
|-------|------|---------|--------|
| `branch_strategy` | string | "feature" | direct, feature |
| `use_worktree` | bool | true | Whether the plan allocates an isolated worktree. `true` (default, with `branch_strategy: feature`) materialises a worktree at `.plan/local/worktrees/{plan-id}/` during `phase-5-execute` Step 2.5; `false` runs against the main checkout. |
| `init_without_asking` | bool | true | Auto-continue from `phase-1-init` to `phase-2-refine`. `true` (default) skips the gate; `false` stops after init and waits for the user. |
| `deep_lane` | enum(`auto`\|`always`\|`never`) | auto | `gate_mode` gate for the precondition-driven deep planning lane. Consumed by the phase-1-init `planning-lane route`. `always` forces deep; `never` forces light (the DQ3 hard-escalation ratchet still fires unless `escalation` is also `never`); `auto` defers to the DQ1 signal set. Validated by `validate_gate_mode` at set-time. |
| `escalation` | enum(`auto`\|`always`\|`never`) | auto | `gate_mode` gate for the hard-escalation safety ratchet (DQ3 explosion / build-break / premise). `auto` keeps it live; `never` is the explicit full-speed-full-risk opt-in. Validated by `validate_gate_mode` at set-time. |
| `auto_route_recipe` | bool | true | Tier 1 recipe-match auto-route gate. `true` (default) ⇒ a high-confidence recipe match (top confidence ≥ `auto_route_recipe_threshold`) auto-routes to the matched recipe without prompting; `false` ⇒ the orchestrator proposes the ranked matches via `AskUserQuestion` first. Mirrors the sibling `init_without_asking` boolean-knob pattern. Bool-coerced by `_coerce_value`, so it carries no bespoke `validate_*` helper. |
| `auto_route_recipe_threshold` | float | 0.6 | Confidence at or above which a top recipe match counts as high-confidence and may auto-route (when `auto_route_recipe` is `true`). The `0.6` default is the ceiling keyword-overlap-only confidence reaches: a free-form request carries no plan domain/scope, so the recipe-match verb's own `--threshold` default and the request-aspect classifier share the same value. |
| `lane_selection` | enum(`ask`\|`auto`) | ask | Whether init PROMPTS for the execution-profile posture (`ask` surfaces the minimal/standard/full dialogue) or silently takes the computed projection (`auto`). Validated by `validate_lane_selection`. The per-element lane vocabulary (closed `lane.class` enum, class→default tier table, prune-predicate names) is owned by [`../../extension-api/standards/ext-point-lane-element.md`](../../extension-api/standards/ext-point-lane-element.md). |
| `lane_prune_thresholds` | dict | `{confidence_complete: 95, linear_change_max_deliverables: 1}` | Tunable numeric thresholds the `standard` posture evaluates its prunable-element predicates against at manifest-compose time. `confidence_complete` (int 0–100) is the post-init confidence floor that prunes `refine`; `linear_change_max_deliverables` (int ≥ 1) is the deliverable-count ceiling that prunes the 4-plan decomposition element. The boolean predicates (`no_code_delta`, `footprint_no_lesson_component`) carry no threshold. Validated by `validate_lane_prune_thresholds` (exact key set + range enforcement). |

**Per-element lane override** (`plan.<phase>.steps.<step>.lane`, value ∈ `off`\|`minimal`\|`standard`\|`full`\|`ask`, validated by `validate_lane_override` **on the `finalize-steps set-lane` verb**): pins any lane-participating element to a fixed posture cutoff via the same nested step-param channel finalize-step params use. `off` never runs an `adversarial`/`prunable` element (a real opt-out), but a weakening `off` on a `derived-state`/`core` floor element is **immune** — it is ignored at compose time, the element stays at its class-default tier, and an informational note records the neutralized override; `minimal` force-keeps it in every posture; `standard`/`full` pin its tier; `ask` always surfaces it individually in the init dialogue. Absent by default — the shipped per-element default lives in each element's frontmatter `lane:` block, and the override channels carry only the project / plan overrides.

**A class-inert `off` is refused at the writer, so it is never stored.** Because a weakening `off` on a `derived-state` / `core` floor element is ignored at compose time, persisting one records a setting that can never take effect — the stored value and the element's actual behaviour disagree from the moment of the write. BOTH lane writers therefore reject it before persisting, through one shared predicate (`_cmd_quality_phases._inert_off_refusal`), so the generic per-element writer (`plan phase-6-finalize step set --param lane --value off`) and `finalize-steps set-lane` refuse identically and stay interchangeable. The refusal fires only on a class that RESOLVED and is in the immune set, and only for the value `off`; the verbatim message and the fail-toward-permitting rule for an unresolvable class are owned by [api-reference.md § Class-immunity set-time validation](api-reference.md#class-immunity-set-time-validation-lane-off).

**Two declaration channels, one merged source.** The marshal.json path above is the project-wide channel. Its plan-scoped sibling is `status.metadata.finalize_step_overrides` — the same id-keyed map of nested param objects, the same key forms, the same enum, but scoped to ONE plan and never written into marshal.json, so an answer given about one plan does not become policy for every later plan. Both are written by the single verb `manage-config finalize-steps set-lane`, where the optional `--plan-id` is the channel selector (see [api-reference.md § Noun: finalize-steps](api-reference.md#noun-finalize-steps)). The composer merges them **plan-local ▸ marshal**, per step key and per knob (shallow), into the one map every per-element reader consults — the lane resolution, the scope gate's declared-lane immunity, and the five finalize ceremony gates alike. The precedence ordering and the channel contract are owned by [`../../extension-api/standards/ext-point-lane-element.md`](../../extension-api/standards/ext-point-lane-element.md) § "Per-element override knob".

### phase-2-refine

```json
{
  "plan": {
    "phase-2-refine": {
      "confidence_threshold": 95,
      "compatibility": "breaking",
      "simplicity": "lean",
      "revalidation": "auto"
    }
  }
}
```

| Field | Type | Default | Values |
|-------|------|---------|--------|
| `confidence_threshold` | int | 95 | Confidence threshold for refinement completion |
| `compatibility` | string | "breaking" | breaking, deprecation, smart_and_ask |
| `simplicity` | string | "lean" | lean, pragmatic, defensive — how aggressively the implementation favours the minimum viable surface over speculative structure. `lean` (default) implements the strict minimum; `pragmatic` keeps low-risk structure that aids readability; `defensive` retains belt-and-suspenders guards/seams where uncertain. |
| `revalidation` | enum(`auto`\|`always`\|`never`) | auto | `gate_mode` gate for the premise / narrative-vs-code safety check (light lane + deep refine). `never` disables the safety check. Validated by `validate_gate_mode` at set-time. |

### phase-3-outline

```json
{
  "plan": {
    "phase-3-outline": {
      "plan_without_asking": false,
      "q_gate_validation": "once"
    }
  }
}
```

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `plan_without_asking` | bool | false | Auto-proceed from outline to task creation without user review |
| `q_gate_validation` | enum(`off`\|`once`\|`until_clean`) | once | Planning-time q-gate validation knob consumed by the deep-lane outline dispatch. `off` skips q-gate validation; `once` (default) runs a single validation pass without re-looping on findings; `until_clean` re-runs validation until it reports no blocking findings. Validated by `validate_q_gate_validation`. Replaces the retired planning-time `qgate` run-at-all gate. |

### phase-4-plan

```json
{
  "plan": {
    "phase-4-plan": {
      "execute_without_asking": true,
      "q_gate_validation": "once"
    }
  }
}
```

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `execute_without_asking` | bool | true | Auto-continue to execute phase after task creation |
| `q_gate_validation` | enum(`off`\|`once`\|`until_clean`) | once | Planning-time q-gate validation knob consumed by phase-4-plan over the emerging task plan. `off` skips q-gate validation; `once` (default) runs a single validation pass without re-looping on findings; `until_clean` re-runs validation until it reports no blocking findings. Validated by `validate_q_gate_validation`. |

### phase-5-execute

Execute phase with integrated verification pipeline. Contains the `commit_and_push` boolean, iteration limits, and a `verification_steps` map for verification. `verification_steps` serializes on disk as the canonical keyed map (a JSON object keyed by step id, `{}` for each config-less verify step — verify steps own no params). Key insertion order is the execution order. The reader consumes the keyed map directly; it is the sole on-disk shape both read and written.

```json
{
  "plan": {
    "phase-5-execute": {
      "commit_and_push": true,
      "max_iterations": 5,
      "per_deliverable_build": [
        "default:verify:compile",
        "default:verify:module-tests"
      ],
      "cost_size_token_table": {
        "XS": "5K",
        "S": "25K",
        "M": "60K",
        "L": "130K",
        "XL": "260K",
        "XXL": "520K"
      },
      "per_envelope_budget_tokens": "400K",
      "worktree_setup_commands": [],
      "verification_steps": {
        "default:verify:quality-gate": {},
        "default:verify:module-tests": {},
        "default:verify:coverage": {}
      }
    }
  }
}
```

| Field | Type | Default | Values |
|-------|------|---------|--------|
| `commit_and_push` | bool | true | true=commit per-deliverable + push at finalize; false=local-only run (push/PR steps stripped by the manifest `commit_push_disabled` pre-filter) |
| `max_iterations` | int | 5 | Maximum verify-execute-verify loops |
| `per_deliverable_build` | list[string] | `["default:verify:compile","default:verify:module-tests"]` | A list of `default:verify:{canonical}` step IDs — the canonical-verify rungs phase-5-execute runs for the changed module at each per-deliverable chain-tail point (Step 10). The default runs `compile` + the module's scoped `module-tests`. Set to `[]` to disable the focused build (the whole-tree sweep at end-of-phase remains the only build). Each entry must be a `default:verify:{canonical}` ID; the retired enum strings (`off` / `compile-only` / `compile+scoped-test` / `full`) are rejected with a migration error. |
| `cost_size_token_table` | dict | `{"XS":"5K","S":"25K","M":"60K","L":"130K","XL":"260K","XXL":"520K"}` | Size→token table mapping each T-shirt `cost_size` (`XS`/`S`/`M`/`L`/`XL`/`XXL`) to a predicted-token magnitude. The phase-4-plan bin-packer (`manage-tasks pack-envelopes`) reads it to map a task's derived `cost_size` to its `predicted_cost_tokens`. Keys must be exactly `XS`/`S`/`M`/`L`/`XL`/`XXL`; each value parses via `sensible_number.parse_sensible_int`. Validated by `validate_cost_size_token_table`. The four original magnitudes (`S`≈25K / `M`≈60K / `L`≈130K / `XL`≈260K) are calibrated to the forensic 134K–392K per-dispatch range; `XS`≈5K labels deterministic ≈0-token bookkeeping and `XXL`≈520K the heaviest elements. The magnitudes are tunable to recalibrate the cost model. |
| `per_envelope_budget_tokens` | string | "400K" | Per-envelope packing budget — the token ceiling the phase-4-plan bin-packer accumulates `predicted_cost_tokens` against before opening a new envelope group. Consumed at PLAN time by the bin-packer (`manage-tasks pack-envelopes`), NOT a runtime comparand. The `_tokens` suffix names the unit; the human-friendly value form (`"400K"`) parses to an int via `sensible_number.parse_sensible_int`. The 400K default leaves headroom below a typical context window. |
| `worktree_setup_commands` | list[list[string]] | `[]` | Project-declared commands that build git-ignored derived state a fresh plan worktree lacks (a generated output tree, a cache). Each entry is an argv list — e.g. `[["<generator>", "--output", "<dir>"]]` — run by `prepare_execute` with `cwd` pinned to the worktree, without a shell, on both the fresh move-in and the re-entry path. Non-fatal: each command's outcome (command, exit code, last stderr line) is reported in the move-in payload's `worktree_setup[]`, and a failing command never fails or rolls back the move-in. A malformed entry is reported and skipped, never run. The `[]` default is a no-op. Read from the worktree's own `.plan/marshal.json`; the `set --field` verb does not take a nested list, so declare it by editing the tracked file. See [`workflow-integration-git/standards/worktree-handling.md`](../../workflow-integration-git/standards/worktree-handling.md) § "Worktree Setup Commands". |

#### Verify step ID scheme

Both `verification_steps` and `per_deliverable_build` reference verify steps by step ID. There is exactly one parameterized built-in verify step, encoded as `default:verify:{canonical}` — the trailing `{canonical}` segment (e.g. `quality-gate`, `module-tests`, `coverage`, `compile`, `test-compile`, `integration-tests`, `e2e`) is the parameter phase-5-execute feeds to `architecture resolve --command {canonical}`. The legacy fixed-name IDs (`default:quality_check` / `default:build_verify` / `default:coverage_check`) are retired. The composer derives the decision-matrix role from the canonical segment through its single authoritative `_CANONICAL_TO_ROLE` table (`manage-execution-manifest/scripts/_manifest_core.py`); see [`phase-5-execute/standards/canonical_verify.md`](../../phase-5-execute/standards/canonical_verify.md) for the parameterized-step contract and role mapping reference.

#### Verification Steps

The `verification_steps` field serializes on disk as the canonical keyed map (a JSON object keyed by step id). Verify steps own no params, so every value is an empty `{}` object. Key insertion order is the execution order. The reader consumes the keyed map directly. Two key types:

- **Built-in steps** (`default:verify:{canonical}`): the parameterized canonical-verify step — e.g. `default:verify:quality-gate` (run quality-gate), `default:verify:module-tests` (run full test suite), `default:verify:coverage` (coverage threshold).
- **Project steps** (`project:verify-step-*`): project-local verify-step skills discovered under the active target's project-local skill root (`.claude/skills/` on Claude; resolved via the platform-runtime `layout skill-roots` op).

Built-in step keys are always first in the default map; project `verify-step-*` skills follow. The `skill-domains configure` verb seeds the map with the built-in verify steps.

Managed via (the step verbs operate on the keyed map, preserving key insertion order and any existing per-step params):
- `plan phase-5-execute set-steps --steps default:verify:quality-gate,default:verify:module-tests`
- `plan phase-5-execute add-step --step my-bundle:my-verify-step`
- `plan phase-5-execute remove-step --step default:verify:quality-gate`
- `plan phase-5-execute step get --step-id default:verify:quality-gate` (returns the step's complete nested param object in one call)
- `plan phase-5-execute step set --step-id {id} --param {k} --value {v}` (writes one step-owned param into the step's nested object — the compose-time default + wizard global-config write target)
- `plan phase-5-execute set --field per_deliverable_build --value default:verify:compile,default:verify:module-tests` (comma-separated list; empty value disables the focused build)
- `plan phase-5-execute remove-field --field steps` (delete an arbitrary persisted key under the phase section — e.g. removing the legacy `steps` key; see [remove-field](#remove-field) below)

The keyed-map serial form in `marshal.json` is the **compose-time default + wizard global-config write target**. The **plan-local runtime source** is the execution manifest: the composer snapshots each selected step's resolved params into the manifest body at compose time, and phase-5/6 runtime consumers read params via `manage-execution-manifest step-params get` (plan-local, per-plan overridable via `step-params set`), NOT from `marshal.json`. See [manage-execution-manifest/standards/manifest-schema.md](../../manage-execution-manifest/standards/manifest-schema.md) § `step_params`.

#### remove-field

`plan {phase} remove-field --field {key}` deletes an arbitrary scalar/list key from the *persisted* phase section of `marshal.json`. It is available on every phase sub-noun (`phase-1-init` … `phase-6-finalize`).

- Operates on the on-disk section only — NOT the defaults-merged read view. Removing a key the defaults still seed re-exposes the default value on the next `get`; the verb removes an explicit override, it cannot suppress a default.
- Removing a key with no default (e.g. the legacy `plan.phase-5-execute.steps` key left over from before `verification_steps` was introduced) deletes it cleanly.
- Removing a key that is not present in the persisted section returns an error (`Field '{key}' not present in {phase}`) rather than a silent no-op, so callers get an explicit signal.

Example — drop the retired `steps` key from a migrated config:

```text
plan phase-5-execute remove-field --field steps
```

### phase-6-finalize

Finalize pipeline with a `steps` keyed map. `steps` serializes on disk as a JSON object keyed by step id: a config-less step maps to `{}`; a param-owning step maps to its nested param object. Step-owned params (`review_bot_buffer_seconds` under `plan-marshall:automatic-review`; `touched_file_cleanup` / `do_transition` / `ce_wait_timeout_seconds` under `default:sonar-roundtrip`; `pr_merge_strategy` / `final_merge_without_asking` / `auto_rebase_threshold` under `default:branch-cleanup`) nest inside their owning step's value. Key insertion order is the execution order. The reader consumes the keyed map directly; it is the sole on-disk shape both read and written.

**All finalize steps are materialised** — the default config seeds EVERY discovered finalize-step implementor into the `steps` map; a step's exclusion is expressed as a `lane: off` override (in its param object), never as absence. A `default_on: false` step therefore appears in the seed carrying `lane: off`.

**`sync-defaults` materialises an explicit `lane` on every RESOLVABLE lane-less finalize step.** After the deep-merge, `manage-config sync-defaults` fills a `lane` value into every `plan.phase-6-finalize.steps` entry that carries none. A step already carrying an explicit `lane` (`off` / `ask` / a resolved tier) is left untouched, so the pass is idempotent. The fill is decided by TWO inputs together — the row's **provenance** (freshly deep-merged from the defaults, or already present in the config) and its **element class** — never by provenance alone:

| Provenance | Element class | Fill |
|------------|---------------|------|
| freshly-merged default row | resolvable, NOT immune to `off` | `lane: off` (opt-in) |
| freshly-merged default row | resolvable, immune to `off` (`core` / `derived-state`) | its **effective lane** — never `off` |
| freshly-merged default row | unresolvable | `lane: off` (an unknown class is not a shielded one) |
| pre-existing step | unresolvable | left lane-less and NOT reported |
| pre-existing step | resolvable | its **effective lane** |

The **effective lane** is the value the composer would apply with no override (declared `lane.tier` ▸ class default: `core` / `derived-state` → `minimal`, `adversarial` / `prunable` → `standard`) — a semantic no-op that surfaces the implicit default as an explicit value.

Two rows in that matrix are the ones a reader is most likely to get wrong, and each is a consequence of the same immunity rule. A weakening `off` on a `core` / `derived-state` floor element is **immune** at compose time — ignored, with the element kept at its class-default tier — so filling a freshly-merged floor row with `off` would leave the config advertising a disabled step the composer runs on every plan, a row whose stored value and actual behaviour disagree from the moment it is written; the floor row therefore takes the effective-lane fill instead. An **unresolvable** class is *not* immune — the class is unknown, not shielded — which is why a freshly-merged unresolvable row still takes the `off` opt-in, while a **pre-existing** unresolvable one is left untouched and unreported: there, materialising a value the resolver cannot derive would not be a no-op. The same immunity rule is also what makes the whole pass safe: materialising the finalize set to a fully-explicit shape can never silently drop a correctness-floor step, because a hand-written `off` on such a step is inert.

**The five finalize ceremony gates ride the `lane` channel, not a run-at-all knob.** `qgate` / `functional_review` / `code_review` / `simplify` / `security_audit` are each governed by their owning step's per-element `steps.<step>.lane` override — read from the merged plan-local-over-marshal source, so a plan-scoped declaration governs a ceremony gate exactly as a project-wide one does — and resolved by the manifest ceremony transform (`off→never`, `minimal→always`, every other value `→auto`). There is no flat `qgate` sibling and no `simplify` / `functional_review` / `code_review` run-at-all param. The owning steps are `default:pre-push-quality-gate` (qgate), `default:functional-review` (functional_review), `default:code-review` (code_review), `default:finalize-step-simplify` (simplify), and `default:finalize-step-security-audit` (security_audit). The `default:functional-review` and `default:code-review` steps are config-less, and each review's gate is its own setting: turning one off leaves the other running.

**The two adversarial infra elements seed `lane: ask`.** `plan-marshall:automatic-review` and `default:sonar-roundtrip` seed a `lane: ask` override so `marshall-steward` always prompts about them at setup / update-config and persists a resolved `off`/`standard`/`full`; a genuinely-unresolved `ask` whose provider is absent is dropped at compose time by the drop-when-no-provider safety net.

```json
{
  "plan": {
    "phase-6-finalize": {
      "max_iterations": 3,
      "checks_wait_timeout_seconds": 600,
      "finalize_without_asking": true,
      "loop_back_without_asking": true,
      "steps": {
        "default:finalize-step-simplify": {},
        "default:functional-review": {},
        "default:code-review": {},
        "default:push": {},
        "default:create-pr": {},
        "plan-marshall:automatic-review": {
          "required_bots": "",
          "optional_bots": "",
          "bot_lists_provenance": "never_asked",
          "review_bot_buffer_seconds": 180,
          "lane": "ask"
        },
        "default:sonar-roundtrip": {
          "touched_file_cleanup": "new_code_only",
          "do_transition": false,
          "ce_wait_timeout_seconds": 600,
          "lane": "ask"
        },
        "default:lessons-capture": {},
        "default:branch-cleanup": {
          "pr_merge_strategy": "squash",
          "final_merge_without_asking": true,
          "auto_rebase_threshold": "no_overlap_only"
        },
        "default:record-metrics": {},
        "default:archive-plan": {}
      }
    }
  }
}
```

**Flat phase-level fields** (no single owning step):

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `max_iterations` | int | 3 | The number of loop-back rounds each requesting step may spend on a `fix` round. The count is kept per requesting step AND per cause, so one step exhausting its rounds leaves every other step's rounds untouched, and a wait round spends neither; it is not a total for the plan. See [`phase-6-finalize/SKILL.md`](../../phase-6-finalize/SKILL.md) Step 3 item 7b for the admission gate. |
| `max_wait_iterations` | int | 10 | The number of WAIT rounds each requesting step may spend on an external quota (a refused-awaitable bot return, or a rate-window loop-back). Admitted under the `{source}#await` key of `loop_back_budgets`, separate from `max_iterations`, so waiting cannot consume the rounds a step holds for reviewing the fixes its last round raised. A wait exhaustion halts on its own count with its own grant remedy; the default matches the operator's standing review-quota policy of ten waits. See [`phase-6-finalize/SKILL.md`](../../phase-6-finalize/SKILL.md) Step 3 item 7b. |
| `checks_wait_timeout_seconds` | int | 600 | Default timeout (seconds) for the CI-completion polling commands consumed by `ci_base.py` (`ci checks wait`, `ci pr wait-for-comments`, `ci checks wait-for-status-flip`, and the two `issue wait-for-*` polls). An explicit `--timeout` CLI flag always wins; the 600s fallback covers callers running outside a plan-marshall project. This is a cross-step finalize wait-policy with no single owning step, so it **stays flat** (phase-level). |
| `finalize_without_asking` | bool | true | Forward auto-continuation: auto-continue into finalize after execute completes. `true` (default) skips the gate. |
| `loop_back_without_asking` | bool | true | Reverse auto-continuation: continue a `phase-6-finalize` `loop_back` outcome unattended, along that step's recorded `loop_back_target` — `5-execute` re-dispatches the execute pipeline against the freshly-allocated fix tasks, `6-finalize` replays the loop-back-marked finalize step in place and dispatches no execute pipeline at all. `true` (default) runs the unattended cycle, capped by `max_iterations` per requesting step for a `fix` round and by `max_wait_iterations` for a wait round; `false` halts at every loop_back and returns control to the user. See [`phase-6-finalize/SKILL.md`](../../phase-6-finalize/SKILL.md) Step 3 § "Loop-back continuation hook" for the routing. |
| — (pre-push-quality-gate activation) | derived | — | The `default:pre-push-quality-gate` finalize step's activation is **derived from `build.map`** — no dedicated config key. The manifest composer consumes the three-value `build-decision` verdict and drops the step on `not_necessary` ONLY (an absent build_map, or a resolvable footprint matching no glob); an `unknown` verdict — the footprint is unresolvable — KEEPS the step, and `build` keeps it. Its ceremony gate (`qgate`) rides `steps['default:pre-push-quality-gate'].lane`, not a flat run-at-all knob. |
| `steps` | dict | (see below) | Keyed map of step references to execute (key insertion order = execution order), persisted sorted ascending by each step's authoritative `order` value. Config-less steps map to `{}`; param-owning steps map to their nested param object. The keyed map is both the internal normalized representation and the on-disk serial form. |

**Step-owned params (nested under their owning step in the `steps` map):**

`plan-marshall:automatic-review`:

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `review_bot_buffer_seconds` | int | 180 | Max seconds to wait after CI for new review-bot comments to arrive (used as `--timeout` for `pr wait-for-comments`; the polling subcommand exits as soon as a new comment is posted, so this is a ceiling, not a fixed delay). |
| `re_review_on_loopback` | bool | false | Trigger gate for the post-branch-update re-review. When `true`, a loop-back that advances HEAD re-requests a bot review of the new commits; `false` (default) suppresses the loop-back re-review. A reviewer declaring `review_complete_after_handling` is never re-triggered for a later HEAD. |
| `re_review_on_branch_cleanup` | bool | true | Trigger gate for the post-branch-update re-review. When `true` (default), a branch-cleanup operation that advances HEAD (rebase/merge during finalize) re-requests a bot review of the updated branch; `false` suppresses it. A reviewer declaring `review_complete_after_handling` is never re-triggered for a later HEAD. |
| `re_review_await_timeout_seconds` | int | 600 | Ceiling (seconds) the step waits for a requested re-review to be submitted by the bot before the `re_review_on_timeout` policy fires. |
| `re_review_on_timeout` | enum(`ask`\|`proceed`\|`defer`) | "ask" | Policy applied when `re_review_await_timeout_seconds` elapses without a submitted bot review. `ask` (default) halts and fires an `AskUserQuestion`; `proceed` advances the unreviewed HEAD to the merge gate (logged at WARNING); `defer` skips the merge for the unreviewed HEAD so finalize is re-entered later. Every branch is decision-logged. |

`default:sonar-roundtrip` (the `sonar_` prefix is dropped within the scoped object):

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `touched_file_cleanup` | enum(`new_code_only`\|`touched_files_zero`) | "new_code_only" | Cleanup-scope for the Sonar roundtrip success criterion. `new_code_only` (default, lean) anchors success on new-code issues == 0; `touched_files_zero` extends the success criterion to also sweep pre-existing issues on the files the plan touched. Consumed by `sonar-roundtrip.md` at the success gate. Validated by `validate_sonar_touched_file_cleanup`. |
| `do_transition` | bool | false | Gate for the server-side SonarCloud dismissal path. `false` (default) routes FALSE-POSITIVE / WON'T-FIX dispositions through in-code suppression (`@SuppressWarnings` / `// NOSONAR`); `true` re-enables the server-side `sonar_rest transition` dismissal. Consumed by triage Step 3c as the fall-through gate for rule classes that cannot be suppressed in-code. |
| `ce_wait_timeout_seconds` | int | 600 | Budget (seconds) for the synchronous in-Python CE-readiness wait performed by `sonar.py fetch_findings` before enumerating new-code issues — the direct sibling of the flat `checks_wait_timeout_seconds`. An explicit `--ce-wait-timeout` flag overrides it. |

`default:branch-cleanup`:

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `pr_merge_strategy` | string | "squash" | squash, merge, rebase — the merge method the branch-cleanup step passes to `pr merge`. |
| `final_merge_without_asking` | bool | true | Whether to merge the PR after CI passes without prompting the operator. `true` (default) merges under the unified `manage-locks:merge_lock` cross-plan mutex (acquired by the branch-cleanup Pre-Merge Gate); `false` prompts the operator before merging. |
| `auto_rebase_threshold` | string | "no_overlap_only" | Gates the pre-merge auto-rebase decision in `branch-cleanup.md`, orthogonal to `final_merge_without_asking`. `no_overlap_only` permits the auto-rebase only when it would touch a disjoint file set; any overlap defers to the operator. |

`default:finalize-step-simplify` is config-less — its `simplify` ceremony gate rides the step's `lane` override (`off`/`minimal`/`standard`), not a run-at-all param.

`default:functional-review` and `default:code-review` are config-less — the `functional_review` and `code_review` ceremony gates each ride their own step's `lane` override, and the manifest composer's `scope_gated_finalize` pre-filter retains any step carrying an explicitly declared, non-`standard` per-element `lane` override in EITHER channel (declared-lane immunity), so no project-wide opt-in knob governs the scope-gated review drop.

**Two-tier source for step params**: the `steps` keyed map in `marshal.json` is the **compose-time default + wizard global-config write target** (read/written via `step get` / `step set`). The **plan-local runtime source** is the execution manifest — the composer snapshots each selected step's resolved params into the manifest body at compose time, and phase-5/6 runtime consumers read params via `manage-execution-manifest step-params get` (plan-local, per-plan overridable via `step-params set`), NOT from `marshal.json`. The execution manifest's `step_params` block is an id-keyed dict — a separate runtime-override surface. See [manage-execution-manifest/standards/manifest-schema.md](../../manage-execution-manifest/standards/manifest-schema.md) § `step_params`.

Managed via (the step verbs operate on the keyed map, preserving key insertion order and existing per-step params):
- `plan phase-6-finalize set-steps --steps default:push,default:create-pr,…`
- `plan phase-6-finalize add-step --step my-bundle:my-finalize-step`
- `plan phase-6-finalize remove-step --step default:sonar-roundtrip`
- `plan phase-6-finalize step get --step-id default:branch-cleanup` (returns the step's complete nested param object in one call)
- `plan phase-6-finalize step set --step-id default:branch-cleanup --param pr_merge_strategy --value rebase` (writes one step-owned param into the step's nested object — the global-config write target)

Default steps (execution order): `default:finalize-step-simplify`, `default:functional-review`, `default:code-review`, `default:push`, `default:create-pr`, `plan-marshall:automatic-review`, `default:sonar-roundtrip`, `default:lessons-capture`, `default:branch-cleanup`, `default:record-metrics`, `default:archive-plan`. Step types: built-in (`default:` prefix), project (`project:` prefix), skill (fully-qualified `bundle:skill`).

### gate_mode planning gates and finalize automation knobs (phase-local)

The three surviving lifecycle gates ride the `gate_mode` enum (`auto|always|never`, validated at set-time by `validate_gate_mode`), each a flat phase-local knob owned by the phase whose decision machinery consumes it: `deep_lane` / `escalation` under `phase-1-init`, `revalidation` under `phase-2-refine`. There is no top-level policy block. `deep_lane` / `escalation` are consumed by the phase-1-init lane router, and `revalidation` by the refine revalidation pass. (The planning-time Q-Gate dispatch on `phase-3-outline` / `phase-4-plan` is governed by the distinct `q_gate_validation` knob — `off`/`once`/`until_clean` — not a `gate_mode` gate; see those phase sections above.)

The five **finalize ceremony gates** — `qgate`, `functional_review`, `code_review`, `simplify`, `security_audit` — no longer ride a run-at-all knob. Each is governed by its owning step's per-element `steps.<step>.lane` override, resolved from the merged plan-local-over-marshal source and consumed by the manifest composer's finalize-selection ceremony transform (`off→never`, `minimal→always`, every other value `→auto`) — see [`manage-execution-manifest/standards/decision-rules.md`](../../manage-execution-manifest/standards/decision-rules.md) § "plan.phase-6-finalize Selection". Under `phase-6-finalize` the flat phase-level knobs are the two automation knobs (`finalize_without_asking` / `loop_back_without_asking`, boolean) and the timeout/iteration knobs; every ceremony gate rides its owning step's `lane` override, and `final_merge_without_asking` remains a step-owned param (see the per-step param sub-tables above).

**Census of every run-halting gate.** For the operator-facing inventory of every gate that can stop a run — its default, its owning config path, and whether this project keeps or has flipped it, including the pause points that carry no knob at all — see `doc/user/configuration.adoc` § "Pause-gate census". That table is the single home for the inventory; this document stays the source of truth for each knob's schema and semantics and does not duplicate it.

**Access shape.** Read/write the `gate_mode` planning gates and the flat automation knobs via the standard `manage-config plan <phase> get/set --field <knob>` verb; read/write the finalize ceremony gates by setting the owning step's `lane` override — project-wide via `step set --step-id <owning-step> --param lane --value <off|minimal|standard>` or `finalize-steps set-lane --step-id <owning-step> --lane <value>`, and for a single plan via `finalize-steps set-lane --plan-id <plan> --step-id <owning-step> --lane <value>` — and the other step-owned knobs (e.g. `final_merge_without_asking`) via the same `step get/set --step-id <owning-step>` verb. See [`manage-config/SKILL.md`](../SKILL.md) § "Phase-Local gate_mode Gates and Automation Knobs".

### Coverage cell (per-phase + plan-wide)

Coverage is a two-dial contract — `thoroughness` (T1–T5) × `scope` (change-set…overall) — orthogonal to the `effort` dial (model tier). A per-phase override lives under the phase entry's `coverage` key; the plan-wide fallback is a single `plan.coverage` object. The resolver walks `plan.<phase>.coverage.<field>` → `plan.coverage.<field>` → `inherit` for each field independently, mirroring the `effort` resolver's polymorphic walk applied per-field.

```json
{
  "plan": {
    "coverage": {
      "thoroughness": "T2",
      "scope": "module"
    },
    "phase-5-execute": {
      "coverage": {
        "thoroughness": "T4",
        "scope": "component"
      }
    }
  }
}
```

| Field | Type | Default | Values |
|-------|------|---------|--------|
| `thoroughness` | string | "inherit" | T1, T2, T3, T4, T5, inherit |
| `scope` | string | "inherit" | change-set, artifact, component, module, overall, inherit |

**Coupling constraint** — `reject thoroughness ≥ T4 ∧ scope < component`. A relation-tracing thoroughness (T4/T5) cannot be honoured below `component` scope because the siblings the relations point at are out of radius. The constraint is enforced at lookup time (from both `coverage read` and `coverage resolve`) with `error_type: coverage_coupling_violation`. An `inherit` on either field is unconstrained. The constraint is defined verbatim in [`persona-plan-marshall-agent/standards/thoroughness.md`](../../persona-plan-marshall-agent/standards/thoroughness.md) § Coupling Constraint.

`plan.coverage` is the project-default knob (seeded `inherit/inherit`); the `read`/`resolve` verbs read `marshal.json` only (no per-plan tier). The per-invocation user-gathered identifier + expanded instruction live in `status.json` metadata per the [coverage-gathering contract](../../persona-plan-marshall-agent/standards/coverage-gathering-contract.md) — the components that implement that contract are coverage's consumers. `coverage resolve` is the project-default tier those components fall back to when no per-invocation cell was gathered.

Resolved via:
- `coverage read --phase phase-5-execute` (resolve a phase's cell, project default)
- `coverage resolve --phase phase-5-execute` (resolve cell + coupling result, project default)
- `coverage read --default` (raw `plan.coverage` lookup)
- `coverage expand --thoroughness T3 --scope component` (static identifier → contract instruction block; `inherit/inherit` → behavior-preserving instruction)

## CI Provider Resolution

There is no top-level `ci` block. The CI provider is resolved from the `providers[]` array (the entry whose `category == 'ci'`, mapping `plan-marshall:workflow-integration-github` → `github` and `plan-marshall:workflow-integration-gitlab` → `gitlab`). The CI-completion polling timeout lives under `plan.phase-6-finalize.checks_wait_timeout_seconds` (a finalize wait-policy — see § `phase-6-finalize`). Tool availability is verified live via `plan-marshall:tools-integration-ci:ci_health verify-all` — it is not persisted, since tool/auth status varies per developer machine and is cheap to check on demand.

## Default Values

Default values are defined in:

```text
plan-marshall/skills/manage-config/scripts/_config_defaults.py
```

The `get_default_config()` function returns the complete default configuration used during `init`.
