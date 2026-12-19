# First-Run Wizard Flow

Sequential structured setup for new projects. Execute steps in order.

The wizard splits into two sections: **Bootstrap** (Steps 1-4) runs before the executor exists and uses direct Python calls; **Configuration** (Steps 5 onwards) runs against the generated executor. The maintenance menu's "Full Reconfigure" re-enters this flow at Step 5 (Initialize marshal.json).

**Bootstrap error recovery** (Steps 1-4): If any bootstrap step fails, report the error and abort the wizard. The user must resolve the issue (e.g., file permissions, missing Python) before re-running `/marshall-steward --wizard`.

---

# Bootstrap (Steps 1-4)

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Step 1: Gitignore Setup (BOOTSTRAP)

Configure `.gitignore` for `.plan/` directory with tracked file exceptions.

**BOOTSTRAP**: Use a DIRECT Python call (no executor yet). Resolve the script path deterministically via `bootstrap_plugin resolve` (`${BOOTSTRAP}` was located in SKILL.md Prerequisites) and read `resolved_path` from the TOON as `{GITIGNORE_SETUP}`:

```bash
python3 "${BOOTSTRAP}" resolve --bundle plan-marshall --path skills/marshall-steward/scripts/gitignore_setup.py
```

Then invoke the resolved script directly:

```bash
python3 "{GITIGNORE_SETUP}"
```

**Output (TOON)**:
```toon
status	created
gitignore_path	/path/to/.gitignore
entries_added	4
```

The generated block looks like:

```text
# Planning system (managed by plan-marshall)
# Runtime state (plans, run-configuration, lessons-learned, memory, logs — managed by plan-marshall)
.plan/*
!.plan/marshal.json
!.plan/project-architecture/
.plan/local/worktrees/
```

The `.plan/*` rule already covers `.plan/local/` (where runtime state
lives); the documentation comment above it explains the layout for
human readers.

**Tracked Files**:
- `.plan/marshal.json` - Project configuration
- `.plan/project-architecture/` - Project architecture data

| status | Meaning |
|--------|---------|
| `created` | New .gitignore created with planning entries |
| `updated` | Existing .gitignore updated with planning entries |
| `unchanged` | Planning entries already present |

**NOTE**: `execute-script.py` is NOT tracked because it contains local absolute paths and must be regenerated per-machine.

---

## Step 2: Update Project Documentation (BOOTSTRAP)

**BOOTSTRAP**: Use a DIRECT Python call (executor not yet available). Resolve the script path deterministically via `bootstrap_plugin resolve` (`${BOOTSTRAP}` was located in SKILL.md Prerequisites) and read `resolved_path` from the TOON as `{DETERMINE_MODE}`:

```bash
python3 "${BOOTSTRAP}" resolve --bundle plan-marshall --path skills/marshall-steward/scripts/determine_mode.py
```

Then invoke the resolved script directly:

```bash
python3 "{DETERMINE_MODE}" fix-docs
```

Interpret the output:
- `fix_status: ok` → No action needed, continue.
- `fix_status: fixed` → Content was appended deterministically. The `fixes` field lists what was fixed (e.g., `plan_temp:CLAUDE.md,file_ops:CLAUDE.md`).

---

## Step 3: Ensure Executor Permission (BOOTSTRAP)

Add the executor permission to project-local settings so script execution doesn't prompt — but **consult the current permission state first**. This step is a consult-before-add gate: the steward MUST read the existing project permission state before widening the executor allow-list, and MUST NOT widen it without a prior consult. The widening is deterministic — driven by the consult result, not by an unconditional `ensure` write.

**BOOTSTRAP**: Use a DIRECT Python call (no executor yet). Resolve the script path deterministically via `bootstrap_plugin resolve` (`${BOOTSTRAP}` was located in SKILL.md Prerequisites) and read `resolved_path` from the TOON as `{PERMISSION_FIX}`:

```bash
python3 "${BOOTSTRAP}" resolve --bundle plan-marshall --path skills/tools-permission-fix/scripts/permission_fix.py
```

**Consult (mandatory, read-only) — read the current permission state before any widening.** Run `ensure-executor` in `--dry-run` mode against the project target. The dry run previews whether the executor permission is already present without modifying any settings file, so it is the read-only consult of the current allow-list state:

```bash
python3 "{PERMISSION_FIX}" ensure-executor --target project --dry-run
```

Interpret the consult result before deciding whether to widen:

| dry-run result | Meaning | Action |
|----------------|---------|--------|
| permission already present | The executor allow-list already covers `Bash(python3 .plan/execute-script.py *)` | No widening needed — record the consult and skip the write below. |
| permission absent | The executor permission is missing from project settings | Proceed to the widening write below — the consult has cleared the gate. |

**Widen only when the consult shows the permission is absent.** Do NOT issue the write unconditionally — the consult above is the gate that authorizes it. When the consult shows the permission is absent, invoke the resolved script to add it:

```bash
python3 "{PERMISSION_FIX}" ensure-executor \
  --target project
```

**Output (TOON)**:
```toon
status	added
permission	Bash(python3 .plan/execute-script.py *)
target	project
settings_file	/path/to/.claude/settings.local.json
```

| status | Meaning |
|--------|---------|
This ensures script execution works without prompting, independent of global settings.

**Target Variations:**
- On **Claude Code**, permissions use `Bash(python3 .plan/execute-script.py *)` stored in `.claude/settings.local.json` (or `.claude/settings.json`).
- On **Google Antigravity**, permissions use `command(python3 .plan/execute-script.py)` stored in `~/.gemini/config/projects/<project_uuid>.json` (project-scoped `permissionGrants.permissionGrants.allow`). `permission_fix` handles target detection and grammar automatically.
- On **OpenCode**, permissions use `"bash": { "python3 .plan/execute-script.py *": "allow" }` stored in `opencode.json` (or `.opencode/opencode.json` or `~/.config/opencode/opencode.json`). `permission_fix` handles target detection and configuration automatically.

---

## Step 4: Generate Executor (BOOTSTRAP)

**BOOTSTRAP**: Use DIRECT Python call with glob (executor doesn't exist yet):

**Worktree detection**: Before invoking generate_executor, detect whether the wizard is running inside a git worktree (as opposed to the main checkout). Two signals:

1. The repo top-level path resolves to something under `.plan/local/worktrees/`:
   ```bash
   git -C . rev-parse --show-toplevel
   ```
   Capture this value as `REPO_ROOT`. If `REPO_ROOT` contains the `/.plan/local/worktrees/` segment, the wizard is running inside a worktree.

2. As a secondary check, `git -C . rev-parse --is-inside-work-tree` returns `true` when inside any working tree (not specific to worktrees, but combined with the path check above it confirms a valid git context).

When the wizard is running inside a worktree, pass the worktree absolute path to `generate_executor.py` via `--marketplace-root <REPO_ROOT>` so the generated executor's script mappings resolve against the worktree's `marketplace/bundles/` rather than the main checkout (or the plugin cache). When running against the main checkout, omit the flag and let the script auto-detect the plugin cache.

**Inside a worktree** (path under `.plan/local/worktrees/`): resolve the script path deterministically via `bootstrap_plugin resolve` (`${BOOTSTRAP}` was located in SKILL.md Prerequisites) and read `resolved_path` from the TOON as `{GENERATE_EXECUTOR}`:

```bash
python3 "${BOOTSTRAP}" resolve --bundle plan-marshall --path skills/tools-script-executor/scripts/generate_executor.py
```

**Refuse-or-scaffold guard (worktree only)**: a worktree executor-gen MUST NOT run until the worktree owns its own `.plan/local` directory. Without it, `generate_executor` climbs to the *main* checkout's `.plan/local` (the nearest ancestor that has one) and overwrites main's `.plan/execute-script.py`. Before invoking `generate_executor` from a worktree, run the guard:

```bash
python3 "{DETERMINE_MODE}" check-worktree-plan-local --repo-root "{REPO_ROOT}" --scaffold
```

(`{DETERMINE_MODE}` is the steward `determine_mode.py` resolved via `python3 "${BOOTSTRAP}" resolve --bundle plan-marshall --path skills/marshall-steward/scripts/determine_mode.py`, reading `resolved_path` from the TOON.) The guard returns:

| status | Meaning | Action |
|--------|---------|--------|
| `ok` | The worktree already owns `.plan/local` (or `REPO_ROOT` is the main checkout) | Proceed to generate the executor. |
| `scaffolded` | The worktree lacked `.plan/local`; the guard created it | Proceed to generate the executor. |
| `refuse` | The worktree lacks `.plan/local` and `--scaffold` was omitted | ABORT — do NOT generate; surface `detail` to the operator. |

With `--scaffold` (as shown), the guard creates the missing `<REPO_ROOT>/.plan/local` rather than refusing, so the wizard can proceed cleanly. The manual workaround when running the guard without `--scaffold` and it returns `refuse` is `mkdir -p <REPO_ROOT>/.plan/local`. Then invoke generate_executor directly with the worktree root captured above as `{REPO_ROOT}`:

```bash
python3 "{GENERATE_EXECUTOR}" generate --marketplace-root "{REPO_ROOT}"
```

**Outside a worktree** (main checkout, default path): resolve `{GENERATE_EXECUTOR}` the same way (via `python3 "${BOOTSTRAP}" resolve --bundle plan-marshall --path skills/tools-script-executor/scripts/generate_executor.py`, reading `resolved_path` from the TOON), then invoke it without the marketplace-root flag:

```bash
python3 "{GENERATE_EXECUTOR}" generate
```

**Output (TOON)**:
```toon
status	scripts_discovered	executor_generated	logs_cleaned
success	109	.plan/execute-script.py	0
```

The script auto-detects the plugin cache location and generates `.plan/execute-script.py` with all script mappings embedded. When `--marketplace-root` is supplied, mappings are anchored to the supplied path instead of the auto-detected cache.

**Verify syntax**:
```bash
python3 .plan/execute-script.py plan-marshall:tools-script-executor:generate_executor verify
```

**Output**: "Executor ready with N script mappings"

**Configure local harness state**:
Once the executor is ready, invoke `configure_harness` to record the active harness state, verify paths and emitted rules, and persist `.plan/local/harness/{harness}.json`:

```bash
python3 .plan/execute-script.py plan-marshall:marshall-steward:configure_harness
```

**Output (TOON)**:
```toon
status	success
harness	antigravity
target_source	env
configured	true
config_path	.plan/local/harness/antigravity.json
dist_manifest_sha	<sha256>
```

**NOTE**: From this point on, all script calls use: `python3 .plan/execute-script.py {notation} ...`

---

# Configuration (Steps 5 onwards)

## STEWARD audit trail (applies to every Configuration step)

From Step 4 (executor present) onward, the wizard emits a **STEWARD audit entry** for every decision it makes — one entry per `AskUserQuestion` answer the operator gives AND one per auto-decision the wizard takes without prompting (auto-selected provider, detected default, skipped step). The entries use `manage-logging`'s first-class global/no-plan path (the wizard runs before any plan exists, so `--plan-id` is omitted) under the stable `[STEWARD] (plan-marshall:marshall-steward)` prefix — see `manage-logging` SKILL.md § "Global / no-plan logging path" and § "STEWARD audit namespace".

**One entry per answer / auto-decision — coalescing is forbidden.** Every individual operator answer and every individual auto-decision MUST produce its own separate audit entry. The wizard MUST NOT coalesce multiple answers or auto-decisions into a single combined entry, MUST NOT summarize a group of decisions (e.g. all of Step 11's per-step toggles) under one rolled-up line, and MUST NOT defer emission to a batch flush at the end of a step or at wizard completion. A multi-question `AskUserQuestion` call yields one entry per answered question; a multi-select answer that resolves N toggles yields N entries (one per toggle decided); a step that prompts once and then auto-decides twice yields three entries. The audit trail must be reconstructable down to each discrete decision, so the entry-to-decision mapping is strictly one-to-one — never one-to-many.

- **Operator answers** to an `AskUserQuestion` and **auto-decisions** are decision-class — log them with the `decision` subcommand (the file is the category, so no `[DECISION]` prefix; the `[STEWARD]` bracket names the namespace):

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --level INFO \
    --message "[STEWARD] (plan-marshall:marshall-steward) {what was decided and why}"
  ```

- **Status/progress** notes (a step ran, a check passed) are work-class — log them with the `work` subcommand and a `[STEWARD]` category bracket:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    work --level INFO \
    --message "[STEWARD] (plan-marshall:marshall-steward) {what happened}"
  ```

This audit trail makes a plan-less steward run reconstructable from `.plan/local/logs/decision-{date}.log` and `.plan/local/logs/work-{date}.log`. Each Configuration step below that prompts or auto-decides emits at least one such entry; do NOT pass a fabricated plan id to force a global fallback — the omitted-`--plan-id` path is the supported global path.

## Step 5: Initialize Marshal.json

Initialize marshal.json early to establish the `skill_domains` structure needed by later steps.

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config init
```

**If marshal.json already exists**:
- The command will fail with "marshal.json already exists"
- Check if existing config has required structure: `skill-domains list`
- If that fails with "skill_domains not configured", use `--force` to recreate:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config init --force
```

**Output**: "Created .plan/marshal.json with defaults"

**Note**: marshal.json contains configuration only. The module list comes from `_project.json["modules"]` (Step 8), which is the source of truth — per-module derived data is computed lazily off that index on demand by `crawl_module_derived`. Supported `runtime.target` values include `claude` (default), `opencode`, and `antigravity`.

**Effort defaults are seeded at init**: `get_default_config()` seeds per-phase `effort` keys (`plan.<phase>.effort`) plus the plan-wide `plan.effort` fallback, mirroring the `economic` named preset's expanded shape. A freshly-initialized project therefore gets per-phase model tuning out of the box — `effort resolve-target` resolves a concrete `execution-context-{level}` rather than silently falling back to `level: inherit`. The post-wizard **Effort menu** (see [effort-menu.md](../standards/effort-menu.md)) still tunes these after init via `apply-preset` or per-phase edits; init seeding and the menu are complementary (seed-then-tune), not redundant.

---

## Step 5b: Effort Ladder & Pin Setup (Optional)

Seed-then-tune for machine-local model pins and effort ladders, parallel to the Step 5 effort seeding above. Seed the machine-local effort ladder defaults (`.plan/local/effort-ladder.json`) for the configured targets:

```bash
python3 .plan/execute-script.py plan-marshall:marshall-steward:effort_pins ensure-defaults
```

Then validate the ladder schema:

```bash
python3 .plan/execute-script.py plan-marshall:marshall-steward:effort_pins validate
```

- **`status: success`** → the ladder is readable and schema-valid. For open-model-set harnesses, materialize and hand off to the harness provisioning seam (never through `manage-config effort`):
  ```bash
  python3 .plan/execute-script.py plan-marshall:marshall-steward:effort_pins materialize --harness open
  ```
  Do NOT apply the emitted pins via the `manage-config effort` verbs — `effort set` validates `--level` against `ALLOWED_LEVELS` and cannot persist model references; `manage-config effort` stays the effort-level configuration surface only. The emitter is read-only; hand each emitted `level=model` pair to the harness provisioning seam — the PLAN-01 post-resolve slot per ADR-021 — then verify the `inherit` fallback on unpinned levels with `effort resolve-target`. The full operator flow lives in [menu-pins.md](menu-pins.md); the map contract lives in [pin-provisioning.md](../standards/pin-provisioning.md).
- **`status: error`** → malformed ladder. Fails closed — report detail and fix the file, never hand-edit the levels to compensate.

---

## Step 6: Project Default Base Branch

Seed `project.default_base_branch` so `phase-1-init` can populate `references.base_branch` without falling back to whatever branch happens to be checked out at plan-creation time. The value is the project's canonical base branch — typically `main` or `master` for legacy projects.

**On non-first-run invocations** the prompt is skipped when `project.default_base_branch` is already set:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  project get --field default_base_branch
```

If the call returns the default value (or `field_not_found` in the legacy schema), proceed with the prompt below.

**Resolve the suggested default** from `git symbolic-ref refs/remotes/origin/HEAD`. Parse the output `refs/remotes/origin/{branch}` for the `{branch}` suffix and use it as the default suggestion. If the symbolic ref is unset (fresh clone without an `origin/HEAD` tracking ref), fall back to `main` as the last-resort default:

```bash
git -C . symbolic-ref refs/remotes/origin/HEAD
```

Treat a non-zero exit as the unset case — silently fall through to `main`.

**Prompt the operator** via `AskUserQuestion`:

```text
AskUserQuestion:
  questions:
    - question: "Every plan branches off one long-lived branch and merges back into it. Asking your git host which branch that is gave {detected_default}. Is that the one to use?"
      header: "Base branch"
      description: |
        Each new plan starts from this branch, and you can still point an individual plan somewhere else afterwards.

        **Detected** (from `git symbolic-ref refs/remotes/origin/HEAD`): {detected_default}
      options:
        - label: "{detected_default} (recommended)"
          description: "Plans branch off {detected_default} and merge back into it — this is what your git host reports as the main line"
        - label: "main"
          description: "Plans branch off main instead, for a repository whose git host has not been told which branch is the main line"
        - label: "Custom"
          description: "Plans branch off a branch you name next, for a repository that develops on something other than these two"
      multiSelect: false
```

When the operator selects `Custom`, follow up with a free-text `AskUserQuestion` for the branch name.

**Every option persists** — the detected default and `main` exactly as much as a `Custom` answer. Resolve the selection to `{branch_name}`, the canonical branch name, before writing: `{detected_default}` for the first option, `main` for the second, and the free-text answer for `Custom`. The ` (recommended)` suffix on the first label is a **display marker**, not part of the branch name, so strip it — persisting the label verbatim writes a branch that does not exist. Then persist:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  project set --field default_base_branch --value {branch_name}
```

Persisting on every option is what makes the answer stick: `phase-1-init` reads `default_base_branch` and falls back to the checked-out branch when the key is unset, so an option that writes nothing silently discards the operator's choice.

---

## Step 6b: Interaction Mode

Ask how plan-marshall should interact with the operator and persist the answer as the top-level `interaction_mode` scalar (`basic` | `advanced` | `expert`, default `advanced`). The modes are described by user experience, never by system behaviour — see [`manage-config/standards/interaction-mode.md`](../../manage-config/standards/interaction-mode.md) for the mode-to-behaviour mapping the answer opts into.

**On non-first-run invocations** the prompt is skipped when a mode is already persisted:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  interaction-mode get --field interaction_mode
```

If the call returns `set: true`, keep the persisted value and continue. If it returns `set: false` (a pre-`interaction_mode` config that `sync-defaults` has not back-filled yet), proceed with the prompt below — answering seeds the key explicitly rather than leaving the implicit `advanced` fallback.

**Prompt the operator** via `AskUserQuestion`:

```text
AskUserQuestion:
  questions:
    - question: "How much do you want plan-marshall to involve you while it works? Short check-ins at the important moments, the full standard surface, or terse output while you drive with explicit overrides?"
      header: "Interaction mode"
      description: |
        This only changes how much you are told and asked — never what gets built or which checks run.

        **Advanced** is the default: the full standard surface, a question whenever a decision is genuinely yours.
      options:
        - label: "Basic"
          description: "Short answers and key points only — you check in at the important moments and otherwise stay out of the way"
        - label: "Advanced (recommended)"
          description: "The full standard surface — context where it matters, a question whenever a decision is genuinely yours"
        - label: "Expert"
          description: "Terse output for operators who drive with explicit overrides; never asks twice, never re-enables retired prompts"
      multiSelect: false
```

**Every option persists** — including `Advanced`. Resolve the selection to `{mode}` (`basic`, `advanced`, or `expert`) and persist:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  interaction-mode set --field interaction_mode --value {mode}
```

Persisting the default explicitly is what makes the choice deliberate: an unset key silently resolves to `advanced` on every read, so skipping the write would leave no record that the operator ever chose it.

---

## Step 7: Discover and Activate Providers

See [provider-setup.md](provider-setup.md#provider-discovery-and-activation-step-7) for the full discovery and activation workflow; the CI sub-step auto-selects the CI provider on high-confidence detection with manual fallback.

---

## Step 8: Project Architecture

Apply extension config defaults, discover the project's module architecture, document build commands, resolve Maven-profile matters, and run the LLM architectural analysis (including the architecture-refresh tier knobs).

See [architecture-setup.md](architecture-setup.md) for the full workflow.

---

## Step 8b: Seed the Build Map

After the project architecture is discovered (the extension set AND the module set are now known), seed `build.map` so the file-to-build contract reflects the project's *applicable* registered domain extensions. **This is the sole authoritative seed point** — the build map is NOT seeded at Step 5 (`init`) or by `sync-defaults`, because applicability scoping needs the discovered modules to decide which domains apply, and those modules only exist after Step 8. On a clean first run this reports `action: seeded` (the block did not previously exist). The write-once guard makes this first explicit seed authoritative; a wizard re-run reports `action: preserved` and picks up newly-added domain extensions only for domains not already in the block.

See [build-map-setup.md](build-map-setup.md) for the seed/read commands, the `action` (`seeded` / `preserved` / `re-derived`) interpretation, the `--force` clean re-derivation, and the menu re-seed operation.

---

## Step 9: Configure Skill Domains

Determine applicable skill domains from the architecture analysis, configure the `system` and technical domains, set active profiles, register execute-task skills, attach project-level skills, bulk-populate `skills_by_profile`, register recipes, and verify the result.

See [skill-domains-setup.md](skill-domains-setup.md) for the full workflow.

---

## Step 10: Plan Phase Settings (Optional)

Ask the user to accept defaults (`branch=feature`, `compatibility=breaking`, `commit_and_push=true`) or configure each field interactively. If configuring, apply each choice via manage-config:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-1-init set --field branch_strategy --value {direct|feature}
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-2-refine set --field compatibility --value {breaking|deprecation|smart_and_ask}
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-5-execute set --field commit_and_push --value {true|false}
```

---

## Step 11: Quality Pipeline Configuration (Optional)

Ask the user to accept defaults (all generic verify steps + the default-on finalize steps, default iterations) or configure individually. The default finalize steps are the `default_on: true` built-in finalize-step implementors discovered via `extension_discovery.find_implementors` (the SOLE finalize-step discovery path — membership, order, and default-seed inclusion are declared in each step doc's frontmatter, NOT a hand-maintained constant). The authoritative default-on roster is whatever that query returns, ordered by each step's declared `order`; consult the discovery contract in [`ext-point-finalize-step.md`](../../extension-api/standards/ext-point-finalize-step.md) for the live set rather than relying on a roster snapshot here. `pre-push-quality-gate` is a built-in default whose activation is derived from `build.map` — it activates whenever the live footprint touches a glob registered in the build_map (those globs are the explicit `(pattern, role)` routes each *applicable* extension declares via `classify_globs()`, seeded at Step 8b, not author-shipped static literals). CI completion is a dispatcher-resolved precondition (`requires: [ci-complete]` declared on `ci-verify`, `automated-review`, and `sonar-roundtrip` frontmatters), not a sibling step. If configuring, discover available steps and apply.

**Verification steps** (phase-5-execute) — discover the project's canonical verify steps, then per-step multi-select.

The phase-5-execute verification pipeline is configured through the `verification_steps` list under `plan.phase-5-execute`. Each entry is a parameterized canonical-verify step ID of the form `default:verify:{canonical}` — the step-id vocabulary (which canonicals exist, how each derives a matrix role, and the module-scoped vs whole-tree distinction) is owned by the central canonical-verify standard at [`../../phase-5-execute/standards/canonical_verify.md`](../../phase-5-execute/standards/canonical_verify.md). Do NOT inline-copy the step IDs here; consult that doc for the authoritative set.

**Discover the project's canonical verify steps.** The set of canonicals the wizard offers is derived from the project architecture discovered in Step 8 — the build system and its resolvable commands determine which canonicals apply (e.g. a project with no integration-test profile does not surface `default:verify:integration-tests`). Enumerate the available steps via `list-verify-steps` (which reflects the discovered architecture) rather than hard-coding a list:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config list-verify-steps
```

**Present the discovered steps for selection** and write the chosen `verification_steps` list. The default selection is the project's discovered whole-tree canonicals (the end-of-phase-5 sweep gates — typically `quality-gate`, `module-tests`, and `coverage`, plus any whole-tree `integration-tests` / `e2e` the architecture resolved); operators may decline individual steps via the multi-select. Persist the chosen list with `set-steps`, which writes the `verification_steps` key:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-5-execute set-steps --steps {selection}
```

The `verification_steps` list feeds the whole-tree end-of-phase-5 sweep; the module-scoped per-deliverable build is configured separately via `per_deliverable_build` (see [data-model.md](../../manage-config/standards/data-model.md) § phase-5-execute). Whole-tree-only gates such as `integration-tests` / `e2e` belong in `verification_steps`, never in `per_deliverable_build` — see [`../../phase-5-execute/standards/canonical_verify.md`](../../phase-5-execute/standards/canonical_verify.md) § "Module-scoped vs whole-tree invocation".

**Finalize steps** (phase-6-finalize) — preset-first, with a Custom escape hatch. Present the finalize-step preset picker BEFORE the per-step `list-finalize-steps` / `set-steps` flow, mirroring the single-AskUserQuestion preset-picker pattern documented in [effort-menu.md](../standards/effort-menu.md) (do not inline-copy that flow — the normative contract lives there). The three preset descriptions are sourced verbatim from `FinalizeStepPresets.describe(name)` (`finalize_step_presets.py`), and the Custom option falls through to the existing per-step multi-select escape hatch.

Optionally detect the current preset first — deep-equality of `plan.phase-6-finalize.steps` against `FinalizeStepPresets.get(name)` for each name in `FinalizeStepPresets.all_names()` — and surface it as `Current: {name} preset` / `Current: custom (manually edited)`. This comparison is performed here, in the wizard: unlike the effort menu's Step 1, which delegates to the deterministic `manage-config effort identify` recogniser, `finalize-steps` exposes no equivalent verb, so there is nothing to hand the deep-equality walk to.

Both halves of each preset option are **derived from the registry** — the label from `FinalizeStepPresets.all_names()`, the description from `FinalizeStepPresets.describe(name)`. Do not hard-code the preset names here: a hand-written option set drifts the moment a preset is added, renamed or removed, and the descriptions are already sourced this way, so a hardcoded label is the only half that can disagree with the registry. Render one option per name, labelled `Apply {name} preset`, ordering `standard` first and appending ` (recommended)` to its label alone. `Custom` is always the final option. Should `all_names()` ever return enough presets that the options exceed the `AskUserQuestion` 4-option cap, paginate across successive calls — never drop a registered preset to fit.

```text
AskUserQuestion:
  question: "Finished work goes through a fixed sequence of shipping steps — committing, pushing, opening a pull request, reviewing, merging. A few ready-made sequences cover the usual cases. Which one fits this project?"
  header: "Shipping"
  options:
    # One option per name in FinalizeStepPresets.all_names(), standard first:
    - label: "Apply {name} preset"          # + " (recommended)" on the standard entry
      description: <FinalizeStepPresets.describe(name)>
    - label: "Custom"
      description: "None of the ready-made sequences fits — you pick the individual steps yourself on the next screen"
  multiSelect: false
```

On a preset choice — whichever `{name}` the operator selected from the options `all_names()` produced — apply that name and skip the per-step multi-select. The registry is the authority for which names are selectable here, exactly as it is for the options above; do not re-derive the set from a literal list:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  finalize-steps apply-preset --preset {name}
```

On `Custom`, fall through to the per-step multi-select escape hatch. The Custom path is **deterministic**, not a free-form add-on builder — it MUST be driven entirely by the `list-finalize-steps` enumeration, with the discipline below:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config list-finalize-steps
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-6-finalize set-steps --steps {selection}
```

**Custom-path discipline (mandatory — no improvisation):**

- **Drive the multi-select from `list-finalize-steps` verbatim.** `list-finalize-steps` already enumerates the full discovered set — built-in (`default:*`), project (`project:`), and bundle-optional skill steps — sourced from the `extension_discovery.find_implementors` query. Present exactly those steps. The wizard MUST NOT invent thematic "Add-ons" questions, MUST NOT group steps into invented categories, and MUST NOT couple semantically-unrelated steps under one toggle (e.g. bundling `sonar-roundtrip` with `plan-retrospective`, which forces a nonsense "retrospective but not sonar" undo). When the discovered step count exceeds the `AskUserQuestion` 4-option cap, **paginate** the multi-select across successive `AskUserQuestion` calls over the same `list-finalize-steps` output — never collapse the set into improvised thematic groups to fit the cap.
- **Pre-check built-in defaults; offer bundle-optional and project-local steps opt-in.** Present every step `list-finalize-steps` enumerates, but pre-select only the `default_on: true` built-in (`default:*`) steps. Bundle-optional (`{bundle}:{skill}`) and project-local (`project:*`) steps are surfaced UNCHECKED so the operator opts into them deliberately — they are absent from the default seed by design and MUST NOT be pre-selected. Among the pre-checked built-ins, a step is REMOVED from the selection ONLY when the operator explicitly declines it; a built-in (e.g. `default:finalize-step-print-phase-breakdown`) MUST NOT be silently omitted because it fits no invented group — every built-in default is pre-checked and survives unless the operator declines it.
- **Thread prior decisions; pre-exclude, never re-ask.** Decisions already made earlier in the wizard (e.g. a `sonar-roundtrip` the operator declined at provider/credential setup) MUST be threaded into the Custom selection: the declined step and any step that `requires:` it are PRE-EXCLUDED from the offered set, never re-surfaced for a second decline. The Custom path reads the already-recorded decisions rather than re-prompting for an answer the operator has already given.

If `set-steps` returns `missing_order` or `order_collision`, resolve it at the **config layer** — the steward sequences the explicit `phase-6.steps` array directly. The `phase-6.steps` array is runtime-authoritative; a step's source `order:` frontmatter (frontmatter on built-in standards docs / `SKILL.md` for `project:` and bundle-optional steps) only governs the seed/presentation sort `marshall-steward` applies when first writing the array. To resolve a collision or a missing order, set the desired sequence in the `phase-6.steps` array via `set-steps` and re-run.

The steward MUST NEVER mutate a shared skill's source `order:` frontmatter to resolve a config-layer ordering concern. Editing a shared skill's `order:` to break a sort tie leaves an uncommitted source mutation in the worktree that risks leaking into an unrelated plan's commit, and changes the global seed order for every project — a config-layer concern resolved by a source-layer side effect. Sequence the array, never the source.

For max iterations (verification default 5; finalize default 3, the rounds each requesting step may spend):

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-5-execute set-max-iterations --value {n}
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-6-finalize set-max-iterations --value {n}
```

---

## Step 11b: Resolve Adversarial Infra Elements (lane:ask) — MANDATORY

Two adversarial finalize elements seed with a `lane: ask` override:
`plan-marshall:automatic-review` (PR-review bots) and `default:sonar-roundtrip`
(the Sonar new-code roundtrip). Their inclusion is answered by the operator
HERE — this prompt ALWAYS runs at setup and is **not skippable**, so a
genuinely-unresolved `ask` never reaches compose. A resolved answer persisted
here is a RESOLVED ask that the compose-time drop-when-no-provider safety net
never drops (only an UNRESOLVED `ask` with an absent provider is dropped).

**Enumerate the ask-tier elements** — the list is authoritative; do NOT
hard-code the two ids, read them from the verb so a future third infra element
is surfaced automatically:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  finalize-steps list-ask-lane
```

The verb returns `ask_steps` (the finalize step ids whose lane override is still
`ask`). For **EACH** id in `ask_steps`, prompt the operator and persist the
answer — one `AskUserQuestion` and one `set-lane` write per element.

Each id needs a human label for its prompt. Two ids have a hand-written one:
`plan-marshall:automatic-review` → "PR-review bots (CodeRabbit / Sourcery / …)";
`default:sonar-roundtrip` → "Sonar new-code roundtrip". That pair is a wording
convenience for the elements shipping today — it is **not** the population, which
is whatever `ask_steps` returns. For any id it does not carry, **derive** a label
rather than skipping the element or rendering it blank: take the step doc's own
`description` frontmatter when it has one, otherwise humanise the id itself (drop
the `default:` / `{bundle}:` prefix and turn hyphens into spaces). Every id in
`ask_steps` is prompted, with a readable label, whether or not it is in the pair
above.

```text
AskUserQuestion:
  question: "Nothing in this project's setup says whether it has {human label for the element}, and guessing wrong either wastes a wait or skips a real check. Does it?"
  header: "Reviewers"
  description: |
    This one depends on a service outside this repository, so it can only be
    answered per project. Answering keeps finished work from waiting on
    something you do not have.
  options:
    - label: "Yes"
      description: "Plans wait for it and act on what it reports, except on the quickest runs"
    - label: "Yes, always"
      description: "Plans wait for it and act on what it reports on every run, however small"
    - label: "No"
      description: "Plans never wait for it; nothing here is checked against it"
  multiSelect: false
```

Persist the answer as the element's resolved lane override (`No` → `off`;
`Yes` → `standard`; `Yes, always` → `full`):

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  finalize-steps set-lane --step-id {element_id} --lane {off|standard|full}
```

Emit one STEWARD audit entry per element answered (per the audit-trail contract
above) naming the element and the resolved lane. When `ask_steps` is empty (a
re-run where every ask element was already resolved), record a single
auto-decision audit entry and skip the prompts.

**Then show which lane settings are actually in force.** A stored lane is a
request, and the composer does not grant every one of them: an `off` on a
mandatory-floor element is neutralized and the step keeps running. Read the
declared-versus-effective report and display its rows, so the operator sees the
outcome of what they just persisted rather than only the request:

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  lanes preview
```

`--plan-id` is omitted deliberately: the wizard configures the project, not a
plan, so the report covers the project channel alone and its `channels_covered`
field says so. Display each `lane_report[]` row branching on `declared`: a row
whose `declared` is `-` (no stored setting) as `{step}: no setting stored,
running at {effective}`; a row with a real `declared` value as `{step}: asked
for {declared}, running at {effective}`. The branch matters — `declared: -` is
not a claim that a request was ignored (see `manage-execution-manifest/SKILL.md`'s
`lanes preview` output contract), and the single-template render would say so
for every undeclared step. For any row whose `binds` is `false` AND whose
`reason` is non-empty, show the `reason` verbatim — that is the one case where a
stored setting is not doing what it appears to say.

---

## Step 12: Review Gates (Optional)

Configure whether phase transitions pause for user review or auto-continue. The defaults are a partition, not "all pause": auto-continue is the default for `init_without_asking` (phase 1→2), `execute_without_asking` (phase 4→5), `finalize_without_asking` (phase 5→6), and `loop_back_without_asking` (phase 6→5 reverse), all of which default to `true`. Only `plan_without_asking` (phase 3→4) defaults to `false` (pause) — it is the single deliberate human checkpoint in the plan lifecycle, placed where the work about to be committed to is still cheap to redirect.

Ask user which transitions should auto-continue (multi-select):
- "Init without asking" → init (phase 1) to refine (phase 2). Defaults to `true` (auto-continue).
- "Plan without asking" → outline (phase 3) to planning (phase 4). Defaults to `false` (pause).
- "Execute without asking" → planning (phase 4) to execution (phase 5). Defaults to `true` (auto-continue).
- "Auto-continue plan lifecycle (both directions)" → the symmetric `finalize_without_asking` + `loop_back_without_asking` pair. Forward direction: execution (phase 5) to finalize (phase 6). Reverse direction: a finalize (phase 6) `loop_back` outcome, which re-enters execute (phase 5) inline when the recorded `loop_back_target` is `5-execute`, or replays the loop-back-marked finalize step in place when it is `6-finalize`. Both default to `true`: a finalize-side fix is corrective work inside a plan the user already approved, so re-entering execute for it needs no fresh consent, and `phase-6-finalize.max_iterations` is the ceiling that terminates the cycle rather than a prompt. The "accept defaults" branch persists `finalize_without_asking=true` and `loop_back_without_asking=true`. Treat them as a paired gate — setting either to `false` is the explicit choice to be asked at that boundary.

Apply each selection via manage-config:
```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-1-init set --field init_without_asking --value {true|false}
```
```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-3-outline set --field plan_without_asking --value {true|false}
```
```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-4-plan set --field execute_without_asking --value {true|false}
```
```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-6-finalize set --field finalize_without_asking --value {true|false}
```
```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-6-finalize set --field loop_back_without_asking --value {true|false}
```

The `loop_back_without_asking` knob is the structural counterpart to `finalize_without_asking`: forward gates the `5-execute → 6-finalize` transition, reverse gates both loop-back tiers when a phase-6-finalize step records `outcome: loop_back` (FIX disposition, `pr-comment-overflow`, sonar-roundtrip FIX) — the `5-execute` target's inline re-dispatch, and the `6-finalize` target's in-place replay of the loop-back-marked step, which never enters execute at all. Both default to `true`, so the lifecycle runs unattended in both directions once planning has been approved. Set either to `false` to be asked at that boundary. Reverse loop-back is bounded by `phase-6-finalize.max_iterations` (default 3) per requesting step and per cause, with `phase-6-finalize.max_wait_iterations` (default 10) bounding the rounds a step may spend WAITING on an external quota — a wait round spends neither the step's fix rounds nor another step's. The dispatcher refuses a further loop-back from the step that has spent the relevant rounds, even with the flag set, and leaves every other step's rounds untouched. It halts on a distinct terminal outcome: for a fix round the findings that round raised are recorded but their fixes are unreviewed; for a wait round no fix round was spent at all and the reviewer simply has not answered. That refusal is what keeps the auto-continuing default from looping without end, and it is deliberately not the ordinary halt-and-prompt of the `false` branch — reporting it as one would tell an operator the run merely paused where in fact the review chain ended a round short.

---

## Step 13: Detect CI Provider and Configure Credentials (Optional)

Detect the CI provider, verify its CLI tool, and optionally configure credentials for external tools.

See [provider-setup.md](provider-setup.md#ci-provider-detection-step-13) for CI detection and [provider-setup.md](provider-setup.md#credential-setup-step-13-optional) for credential setup.

---

## Step 13.5: Merge-Queue Provisioning (Optional)

Probe the platform merge queue and, on an eligible-but-unconfigured project, ask
once and configure it — an idempotent probe→ask→configure step that runs after
CI provider detection (it requires an authenticated `gh` / `glab`). It introduces
no provider branching of its own — it calls the provider-agnostic `ci repo
merge-queue probe` / `ci repo merge-queue enable` verbs and persists the
`use_merge_queue` opt-in via `manage-config`.

See [merge-queue-setup.md](merge-queue-setup.md) for the full provisioning flow.

---

## Step 14: Permission Setup (Optional)

```text
AskUserQuestion:
  question: "Setup is otherwise done. Without a few standing approvals, routine commands will stop and ask you to confirm them one at a time. Grant those approvals now?"
  header: "Permissions"
  options:
    - label: "Yes (recommended)"
      description: "Approves the routine commands once, so later runs proceed without interrupting you"
      value: "yes"
    - label: "Later"
      description: "Approves nothing now; you confirm each command as it comes up, and can grant them from the maintenance menu"
      value: "no"
  multiSelect: false
```

If yes, run these two commands sequentially — the first applies project-scope fixes; the second installs a narrow global allow rule for the `TERM_PROGRAM` detection pattern used by workflow auto-open / IDE hand-off steps (eliminates the `simple_expansion` permission prompt):

```bash
python3 .plan/execute-script.py plan-marshall:tools-permission-fix:permission_fix apply-fixes --scope project
```

```bash
python3 .plan/execute-script.py plan-marshall:tools-permission-fix:permission_fix ensure --permissions 'Bash(echo "TERM_PROGRAM=$TERM_PROGRAM")' --target global
```

The `ensure` subcommand is idempotent — re-running the wizard does not duplicate the entry.

---

## Step 14b: OpenCode Enforcement Apply (Optional, opencode-only, singular)

On opencode-target projects only, apply enforcement once per project:
copy the permission rules (D1) into the project's `opencode.json`
and place the guard plugin (D2) under `.opencode/plugin/guard.js`. The
sources are the shipped artifacts documented in
`doc/developer/opencode.adoc` — the landed `opencode.json` `permissions`
list (shell catch-all first, then deny/ask/allow rows, with per-agent
overrides in `agents.*.permissions`) and the
`tool.execute.before` guard plugin.

**Gate.** This step runs only when the project's configured runtime target
is `opencode` (Step 5's `runtime.target`). On any other target, skip
silently with a STEWARD audit entry and continue to Step 15.

**Singular apply semantics.** One apply action per project, no
re-prompting on re-entry. Check each artifact independently — a missing
artifact never triggers a rewrite of the artifact that is already in
place:

- `opencode.json`: when the file is absent, copy the shipped
configuration. When it is present, merge the two-tier permission rules
into the existing file and preserve every project-specific setting;
never overwrite the file wholesale.
- `.opencode/plugin/guard.js`: when the path is absent, install the
shipped plugin. When the path is occupied, back the existing file up to
`.opencode/plugin/guard.js.bak` (overwriting a stale backup) and then
install the shipped plugin.

When `opencode.json` already carries the two-tier block AND
`.opencode/plugin/guard.js` matches the shipped D2 plugin, the step is already
applied — record a single auto-decision STEWARD audit entry and continue
to Step 15 without prompting. Otherwise apply per the rules above, then
record one auto-decision audit entry per artifact action taken
(one entry per artifact: copied / merged / installed /
updated-with-backup), preserving the audit trail's one-to-one decision
mapping.

**Apply operation.** The apply is an executable operation, not bare file
placement. Run it in order; every command below exists — never substitute
an invented verb:

1. **Read the runtime target.** Resolve `harness` from the platform
runtime (config-driven via `runtime.target` in `.plan/marshal.json`):

   ```bash
   python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime runtime-info
   ```

   Branch on `harness`: `opencode` continues below; anything else records
   a STEWARD skip audit entry and continues to Step 15.

2. **Check applied state.** Read the project's `opencode.json` for the
two-tier permission rules (the OpenCode 2 `permissions` list, or the OpenCode 1
`permission` map in a file that still carries it) and compare
`.opencode/plugin/guard.js` with
the shipped D2 plugin. When both checks pass, the step is already
applied — record a single auto-decision STEWARD audit entry and continue
to Step 15 without prompting. When the guard file is present but differs
from the shipped plugin, follow the occupied-path backup-and-install rule
in step 3 instead of treating the step as applied.

3. **Install the artifacts** per the singular-apply rules above:
   - `opencode.json`: merge the D1 two-tier rules through the routed,
     target-aware fix verb (idempotent; never overwrite):

     ```bash
     python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime permission fix --scope project --operation ensure --permissions '{D1 two-tier rule intents}'
     ```

     `--permissions` carries JSON semantic intent records in the same
     shape `permission configure` takes (see
     `platform-runtime/standards/contract.md` § `permission fix`); the
     intents are the D1 deny/ask rows from `doc/developer/opencode.adoc`.
   - guard plugin: Read the shipped `.opencode/plugin/guard.js` from the
     installed plan-marshall distribution and Write it to the project's
     `.opencode/plugin/guard.js`, applying the occupied-path backup rule.

4. **Record the audit decision.** Emit one STEWARD audit entry per
artifact action taken (copied / merged / installed /
updated-with-backup / already-applied), following the audit-trail
contract above:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     decision --level INFO \
     --message "[STEWARD] (plan-marshall:marshall-steward) Step 14b {action}: {artifact} ({reason})"
   ```

No new script entry point backs this step: `upgrade.py` remains a
pure-function four-stage emitter over `(integrate, project_kind)`; the
operation above composes existing verbs.

---

## Step 15: Summary

Output final summary:

```toon
status: success
operation: wizard_complete

gitignore: configured
executor:
  path: .plan/execute-script.py
  script_count: 45
marshal:
  path: .plan/marshal.json
project_architecture:
  path: .plan/project-architecture/
  modules_count: 3
skill_domains:
  - documentation
  - plan-marshall-plugin-dev

next_steps:
  - Run /plan-marshall to create a new plan
  - Use /marshall-steward for maintenance tasks
```

## Step 16: Step-Ordering + End-of-Run Landing Cycle

After the summary, run the deterministic config-materialization + step-ordering
pass — **materialize the finalize lanes first, then sort** — then invoke the
shared End-of-Run Landing Cycle hook — the SAME behaviour as menu mode — so a
first-run wizard also offers to land the steward-created artifacts (a freshly
seeded `marshal.json`, the executor, `.gitignore`) rather than leaving the working
tree dirty. Sequencing sync-defaults ahead of the sort mirrors the menu-mode
Re-Run Remediation Pass ordering (step (e) `sync-defaults` then step (f)
`steps-sort`): materializing first makes the finalize step-set fully explicit on
a fresh wizard, and the sort then restores canonical frontmatter order over the
now-complete set.

**(a) Materialize the finalize step-set via `sync-defaults`** (silent, idempotent).
Deep-merge every default key — including every default finalize step — into
`marshal.json`, so a fresh wizard's `plan.phase-6-finalize.steps` becomes the
fully explicit step-set rather than only the operator-selected subset:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config sync-defaults
```

See the `manage-config` `sync-defaults` command for the deep-merge + re-stamp
contract. The call is idempotent — an already-current config is left byte-stable.

> **Interaction note.** `sync-defaults` deep-merges every default finalize step
> into `plan.phase-6-finalize.steps`, materializing any not-yet-present step (the
> `default_on: false` ones arrive with `lane: off`), so the post-materialize step
> count grows but the effective running set is unchanged — a newly-materialized
> step arrives `lane: off` and stays off until the operator opts in (opt-in
> preserved).

**(b) Sort `phase-6-finalize.steps` into frontmatter order** (silent, idempotent).
The wizard seeds `phase-6-finalize.steps` in seed/discovery order and step (a) may
have appended freshly-materialized steps; this restores the canonical ascending
frontmatter `order` on disk, reusing the manifest composer's sort choke-point (no
duplicated order table). Its potential reorder diff feeds the landing-cycle
detection below:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config steps-sort
```

See the `manage-config` Canonical invocations (`steps-sort`) for the verb shape.
The call is idempotent and value-preserving; `phase-5-execute.verification_steps`
is out of scope.

**(c) Invoke the End-of-Run Landing Cycle hook.** When an uncommitted
plan-marshall artifact diff is present, offer to land it. Load and execute the
shared procedure:

```text
Read references/landing-cycle.md
```

The hook is the same one the menu-mode Quit path fires — see [`../SKILL.md` §
"End-of-Run Landing Cycle"](../SKILL.md#end-of-run-landing-cycle). With no
uncommitted plan-marshall diff it is a silent no-op.

After the landing-cycle hook settles, the wizard is complete. Exit skill execution.
