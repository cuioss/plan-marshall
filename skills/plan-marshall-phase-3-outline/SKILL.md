---
name: plan-marshall-phase-3-outline
description: Two-lane solution outline creation - light lane for bounded localized changes, deep lane for codebase-wide discovery
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: plan-marshall
  skill: phase-3-outline
  implements: plan-marshall:extension-api/standards/ext-point-execution-context-workflow
---

# Phase Outline Skill

**Role**: Two-lane workflow skill for creating solution outlines. Routes on the planning lane resolved by the phase-1-init lane router (`status.metadata.planning_lane`).

**Prerequisite**: Request must be refined (phase-2-refine completed); the planning lane (light/deep) is set by the phase-1-init lane router.

## Foundational Practices

```text
Call the `view_file` tool on `plan-marshall-persona-plan-marshall-agent/SKILL.md` before continuing.
```

A foundational skill that cannot be loaded **aborts this phase** with a structured error — never skipped, never downgraded to a warning. The rule and its rationale live in [`ref-workflow-architecture/standards/agents.md`](../ref-workflow-architecture/standards/agents.md) § "Foundational Skills: load or fail closed".

## Enforcement

> **Shared lifecycle patterns**: See [phase-lifecycle.md](../ref-workflow-architecture/standards/phase-lifecycle.md) for entry protocol, completion protocol, and error handling convention.

**Execution mode**: Follow workflow steps sequentially. Each step that invokes a script has an explicit bash code block.

**Prohibited actions:**
- Never access `.plan/` files directly — all access must go through `python3 .plan/execute-script.py` manage-* scripts
- Never skip the phase transition — use `manage-status transition`
- Never improvise script subcommands — use only those documented below
- Never fall back to the light-lane (Simple-Track) authoring procedure when the deep-lane (Complex-Track) flow fails — return error
- **Never mutate source files outside `.plan/local/plans/{plan_id}/`** during outline. The outline phase is strictly analytical: it discovers, classifies, and writes solution documents into the plan workspace. Edits to any path under `marketplace/`, `target/`, `.claude/`, `test/`, `doc/`, or any other repository directory are categorically forbidden — those mutations are the responsibility of phase-5-execute. If a recipe or domain workflow proposes a fix, capture it as a deliverable in `solution_outline.md` rather than applying it directly.
- **Never invoke any `*-doctor` tool (e.g., `plugin-doctor`, `plan-doctor`) carrying `fix`, `apply`, `--apply`, or `--fix`** during outline. Doctor tools may only be invoked in their read-only modes (`verify`, `check`, no flags) to surface findings. The `apply`/`fix`/`--fix`/`--apply` surfaces mutate source files and bypass the per-plan workspace boundary above — they are reserved for phase-5-execute task bodies that the planner explicitly authorized via a deliverable. This applies equally to `Bash`, `Skill:`, and `SlashCommand:` invocation shapes.

**Constraints:**
- Strictly comply with all rules from persona-plan-marshall-agent, especially tool usage and workflow step discipline

## Dispatched workflows vs inline steps

This phase dispatches under one role key: **`phase-3-outline`** (resolves through `phase-3-outline.default`; `track={simple|complex}` is a runtime input — both tracks share the envelope and resolver lookup). The Complex Track bundles Steps 9c (per-deliverable design-intent classification) and 10 (the heavyweight design body) into one `phase-3-outline` envelope — the per-deliverable loop iterates *inside* the dispatch. Mechanical sub-procedures stay inline: Step 4 detect-change-type uses `manage-status:change-type-heuristic` (heuristic-first; when ambiguous the leaf follows [`workflow/detect-change-type.md`](workflow/detect-change-type.md) itself); Simple Track Step 6 target validation is a Bash one-liner; Complex Track Step 9 domain-resolution and Step 10 consumer-sweep run as scripts. Step 11 Q-Gate validation activation is *signaled* by setting `qgate_validation_required: true` in the phase return TOON; the orchestrator (`plan-marshall:plan-marshall/workflow/planning-outline.md`) reads that flag and issues q-gate-validation as a sibling top-level `Task: plan-marshall:{target}` dispatch — the phase body does not spawn it directly; a top-level dispatch belongs to the orchestrator. The flag is set to `false` (no orchestrator dispatch) when the operator's `plan.phase-3-outline.q_gate_validation` knob resolves to `off`, or when the surgical-bypass predicate holds (`scope_estimate == surgical` AND `change_type ∈ {bug_fix, tech_debt, verification}` AND `deliverable_count == 1`). For the rationale see [dispatch-granularity.md](../extension-api/standards/dispatch-granularity.md) § 3–4 (bundle when steps share context; per-iteration only when models differ or parallel).

### Loop-invariant inputs (cached at phase entry)

The Complex Track per-deliverable loop (Steps 9c + 10) iterates over the deliverable list — but the *inputs* feeding the per-deliverable design body are loop-invariant: they are written before the loop begins (phase-2-refine, phase-3-outline entry, Step 9 domain-resolution) and are not mutated by the loop body. The dispatched agent MUST read each of the following inputs ONCE at phase entry and reference the cached values throughout every per-deliverable iteration:

- The clarified request narrative (read via `manage-plan-documents request read --plan-id {plan_id} --section clarified_request`).
- `domains` and `compatibility` (read via `manage-files read --plan-id {plan_id} --file references.json`).
- `module_mapping.toon` if present at `.plan/local/plans/{plan_id}/module_mapping.toon`.
- The architecture topology (read via `manage-architecture overview` at phase entry).
- The resolved domain outline skill notation (resolved once via Step 9 domain-resolution).
- **The relevant ADR summaries** for the plan's declared module(s)/scope, read once via the `manage-adr scan` progressive-disclosure surface. Run `manage-adr scan --affects {module}` (and/or `--tag {topic}`) for each declared module, and load the returned `summary` fields into context so deliverable authoring aligns with established decisions and surfaces superseded/deprecated ADRs as constraints. The metadata that makes this scan cheap is authored per the `manage-adr` skill — see `marketplace/bundles/plan-marshall/skills/manage-adr/SKILL.md` for the scan subcommand contract; do not restate it here. The detailed consultation procedure (which filters to use, how to fold summaries into authoring, the contradiction-is-a-design-signal expectation) lives in [`standards/outline-workflow-detail.md` § ADR consultation](standards/outline-workflow-detail.md#adr-consultation-loop-invariant-input).

**Prohibited actions:**
- Never re-read loop-invariant inputs inside the per-deliverable loop body — re-reading inside the loop is envelope-cost waste; resolve all invariant inputs before the loop begins.

See [`extension-api/standards/dispatch-granularity.md`](../extension-api/standards/dispatch-granularity.md) § 5.1 (Heuristic 2 — bundle when steps share context) for the granularity rationale.

## Operator-input contract: batch open questions into one `outline_prompt` envelope

A dispatched phase-3-outline leaf **cannot fire `ask_question`** — operator input is unreachable inside a dispatched `execution-context` envelope (see [`ref-workflow-architecture/standards/agents.md` § Leaf cannot fire AskUserQuestion](../ref-workflow-architecture/standards/agents.md#leaf-cannot-fire-askuserquestion--return-a-prompt-required-envelope)). When outline authoring surfaces operator-facing design uncertainties or open questions, the leaf MUST NOT prompt in-leaf and MUST NOT silently guess. Instead it **completes the outline fully** — writing `solution_outline.md` with its best-judgment resolution of every open point — and returns ALL open questions together in ONE `outline_prompt` prompt-required envelope on the return TOON (the persist-and-continue envelope shape from agents.md).

The orchestrator (`plan-marshall:plan-marshall/workflow/planning-outline.md`) reads the `outline_prompt` envelope, fires ONE batched `ask_question` covering every question, and re-dispatches phase-3-outline **at most once** with all answers baked in. Batching the questions this way bounds a normal outline to a single answer-laden feedback re-dispatch — never a per-question round-trip.

The envelope rides back on an otherwise-complete `status: success` return; emit it only when at least one genuine open question remains, and omit it entirely when the outline resolved cleanly. Envelope shape:

```toon
outline_prompt:
  questions[N]{id,question,header,options,recommended}:
    ...
```

## cwd for `.plan/execute-script.py` calls

> `manage-*` scripts resolve `.plan/` via the uniform cwd walk-up (ADR-002) — the nearest ancestor of cwd containing `.plan/local`. Phase-3-outline runs on the main checkout, so they resolve to main's `.plan/`; do **NOT** pin cwd, do **NOT** pass routing flags, and never use `env -C`. Build / CI / Sonar scripts accept `--plan-id {plan_id}` (preferred — auto-resolves the worktree via `manage-status get-worktree-path`) or `--project-dir {worktree_path}` (explicit override / escape hatch); the two flags are mutually exclusive. See `plan-marshall:tools-script-executor/standards/cwd-policy.md`.

## Exit-code convention for `manage-*` script calls

Every `manage-*` script call documented below carries the following exit-code contract unless a step explicitly states otherwise:

- **`exit_code == 0`**: parse the returned TOON and use the value as the step describes. **`exit 0` does NOT imply the operation succeeded** — the `manage-*` scripts follow the canonical output contract (`pm-plugin-development:plugin-script-architecture/standards/output-contract.md`), under which an *operation* failure (`file_not_found`, `field_not_found`, `plan_not_found`, validation rejection, already-exists, etc.) exits `0` and carries the verdict in the stdout TOON `status: error` payload. Branch on the TOON `status` / `value` field to detect operation failures; never infer "the field was present" or "the plan exists" from a zero exit code.
- **`exit_code != 0`**: STOP the phase and return an error TOON to the orchestrator carrying the script's stderr verbatim. A non-zero exit is reserved for a genuine **script crash** (exit 1 — uncaught exception, corrupt/non-dict payload, missing required file) or an `argparse_rejection` (exit 2 — silent swallowing of `wrong_parameters` rejections is the prohibited anti-pattern). The phase MUST NOT proceed on a non-zero exit; "log and continue" is equally forbidden.

Step-level exceptions to this default — calls whose non-zero exit is itself the signal (e.g., `manage-files exists` returning `exists: false`, or `manage-status get-worktree-path` returning an empty `worktree_path`) — are documented inline in the step that issues them. Treat the absence of an inline exception as the default "hard-stop" behaviour above.

**Operation-failure carve-out (`manage-*` read verbs):** Because operation failures exit `0`, a step that reads a `manage-*` read verb (`get`, `read`, `get-context`, `set-list`, and the like) to discover whether a field/plan/file is present MUST detect the not-found / validation outcome by inspecting the TOON `status` (`status: error` plus the precise `error` code) — NOT by testing `exit_code != 0`. Reserving `exit_code != 0` for crash/argparse detection and reading the TOON for operation-failure detection are two distinct branches; conflating them (treating any non-zero exit as "field absent") regresses the contract and is forbidden.

**Free text in command arguments**: a command template below that passes on free text — a script's error message, a value read from the request — quotes it the way [§ "Shell-safe free text in command templates"](../phase-6-finalize/workflow/functional-review.md#shell-safe-free-text-in-command-templates) of `functional-review.md` states. The rule is stated there and not repeated here.

---

## Two-Lane Design

The outline runs one of two lanes, selected by `status.metadata.planning_lane` (resolved by the phase-1-init lane router — see Step 4c below). Each lane reuses one of the two deliverable-authoring procedures:

| Lane | Procedure reused | Approach |
|------|------------------|----------|
| **light** | Simple-Track authoring (Steps 6–8) | Bounded-discovery deliverable creation in the collapsed [light-lane envelope](workflow/light-lane.md) — refine-no-loop + Simple-outline + deliverable-derivation folded into one dispatch |
| **deep** | Complex-Track authoring (Steps 9–11) | Load domain skill for discovery/analysis; full Complex-Track outline + q-gate-validation |

**Lane determined by**: the phase-1-init lane router (`manage-status planning-lane route`), persisted to `status.metadata.planning_lane`. There is no separate refine-time track-selection classifier — the lane decision is the sole selector, and `references.json:track` is derived from it (deep ⇒ complex, light ⇒ simple).

---

## Input Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `plan_id` | string | Yes | Plan identifier |

---

## Phase-Entry Worktree Assertion

The Phase Entry Protocol's `phase_handshake verify --phase 2-refine --strict` call (see [`ref-workflow-architecture/standards/phase-lifecycle.md`](../ref-workflow-architecture/standards/phase-lifecycle.md#phase-handshake-verify-phases-2-6)) asserts the worktree-resolution contract before any phase-3-outline work begins. Phase-3-outline runs on the main checkout — the worktree directory and feature branch are not created until phase-5-execute Step 2.5. An empty `worktree_path` while `metadata.use_worktree==true` is ALWAYS `worktree_unresolved` (there is no deferred-window carve-out): a `use_worktree==true` plan carries a real `worktree_path` only once phase-5 materializes the worktree, so an empty path is a metadata defect, not a legitimate transitional state. The strict path-not-found / path-stale failures also fire when `worktree_path` is set but does not resolve cleanly. Plans with `metadata.use_worktree==false` skip the assertion (main-checkout flow). See [`workflow-integration-git/standards/worktree-handling.md`](../workflow-integration-git/standards/worktree-handling.md) for the canonical lifecycle contract.

---

## Workflow Overview

```text
Step 2: Load Inputs → Step 3: Recipe Detection → Step 4: Detect Change Type → Step 4c: Route by Planning Lane → Step 5: Select Authoring Procedure → {light/Simple: Steps 6-8 | deep/Complex: Steps 9-11} → Step 12: Return
```

---

## Step 1: Check for Unresolved Q-Gate Findings

**Purpose**: On re-entry (after Q-Gate or user review flagged issues), address unresolved findings before re-running the outline.

Query pending findings for phase `3-outline`. For each finding: analyze context, verify file paths exist on disk, create assessments or update deliverables as needed, then resolve the finding with `taken_into_account`. Continue with normal Steps 2..12 after corrections are applied. When a finding scopes to one peer of a symmetric data structure (ladder, parallel-array, peer-set, matrix), apply the **symmetric-peer-audit rule**: audit every peer in the same structure for the same defect and apply the same fix in the same outline revision — see [`standards/outline-workflow-detail.md` § symmetric-peer-audit](standards/outline-workflow-detail.md#step-1-check-for-unresolved-q-gate-findings-detail).

For detailed procedures (query commands, finding-type handling, resolution logging), see [`standards/outline-workflow-detail.md`](standards/outline-workflow-detail.md#step-1-check-for-unresolved-q-gate-findings-detail).

---

## Step 2: Load Inputs

**Purpose**: Load track, request, compatibility, and context from phase-2-refine output and sinks.

**Note**: This skill receives `track`, `track_reasoning`, `scope_estimate`, `compatibility`, and `compatibility_description` from the phase-2-refine return output. These values are passed as input parameters.

### Receive Track from Phase-2-Refine Output

The `track` value (simple | complex) is received from the phase-2-refine return output, not read from references.json.

**If track not provided in input**, extract from decision.log:
```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  read --plan-id {plan_id} --type decision | grep "(plan-marshall:phase-2-refine) Track:"
```
Parse the output to extract track value from: `(plan-marshall:phase-2-refine) Track: {track} - {reasoning}`

### Read Request

Read request (clarified_request falls back to original_input automatically):

```bash
python3 .plan/execute-script.py plan-marshall:manage-plan-documents:manage-plan-documents request read \
  --plan-id {plan_id} \
  --section clarified_request
```

### Read Module Mapping (optional)

Check existence first (file is created by phase-2-refine and may not exist):

```bash
python3 .plan/execute-script.py plan-marshall:manage-files:manage-files exists \
  --plan-id {plan_id} \
  --file work/module_mapping.toon
```

If `exists: true`, read it:
```bash
python3 .plan/execute-script.py plan-marshall:manage-files:manage-files read \
  --plan-id {plan_id} \
  --file work/module_mapping.toon
```

If `exists: false`, continue without module mapping — downstream steps will use discovery or request context instead.

### Read Domains

```bash
python3 .plan/execute-script.py plan-marshall:manage-references:manage-references get \
  --plan-id {plan_id} --field domains
```

### Receive Compatibility from Phase-2-Refine Output

The `compatibility` and `compatibility_description` values are received from the phase-2-refine return output.

**If compatibility not provided in input**, read from marshal.json:
```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-2-refine get --field compatibility --audit-plan-id {plan_id}
```

Store as `compatibility` and derive `compatibility_description` from the value:
- `breaking` → "Clean-slate approach, no deprecation nor transitionary comments"
- `deprecation` → "Add deprecation markers to old code, provide migration path"
- `smart_and_ask` → "Assess impact and ask user when backward compatibility is uncertain"

### Receive Simplicity from Phase-2-Refine Output

The `simplicity` and `simplicity_description` values are received from the phase-2-refine return output.

**If simplicity not provided in input**, read from marshal.json (default `lean` when unconfigured):
```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-2-refine get --field simplicity --audit-plan-id {plan_id}
```

Store as `simplicity` and derive `simplicity_description` from the value:
- `lean` → "Implement the strict minimum; remove or inline surplus structure"
- `pragmatic` → "Prefer minimal, but keep low-risk structure that aids readability"
- `defensive` → "Retain belt-and-suspenders structure (guards, abstraction seams) where uncertain"

### Log Context (to work.log - status, not decision)

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message '[STATUS] (plan-marshall:phase-3-outline) Starting outline: track={track}, domains={domains}, compatibility={compatibility}'
```

---

## Step 3: Recipe Detection

**Purpose**: Recipe-sourced plans skip change-type detection and use the recipe skill directly for discovery, analysis, and deliverable creation.

Check `plan_source` metadata. If `recipe`: read recipe metadata (`recipe_key`, `recipe_skill`, and built-in-only fields), resolve `default_change_type` from recipe config, load the recipe skill with input parameters, then skip Steps 4-11 and jump directly to Step 12. Recipe deliverables are deterministic architecture-to-deliverable mappings — Q-Gate is skipped.

If `plan_source != recipe` or field not found: continue with normal Step 4.

For detailed procedures (metadata reads, recipe resolution, skill loading), see [`standards/outline-workflow-detail.md`](standards/outline-workflow-detail.md#step-3-recipe-detection-detail).

---

## Step 4: Detect Change Type

**Purpose**: Determine the change type for agent routing.

Run the deterministic classifier first; follow the LLM workflow only on the ambiguous branch.

**Step 4a — Heuristic classifier (deterministic, no envelope):**

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status \
  change-type-heuristic --plan-id {plan_id} --persist
```

The script reads `clarified_request` (falling back to `original_input`) from `request.md`, scores it against the fixed keyword tables, applies the compound-intent guard and the bug-fix-vs-tech-debt object disambiguation, and either:

- returns one of `feature` / `bug_fix` / `tech_debt` / `enhancement` / `verification` / `analysis` with `ambiguous=false` (and persists to `status.metadata.change_type` with `--persist`), OR
- returns `ambiguous=true` when no keyword fires, the top two scores tie, or confidence falls below `0.7`.

**Step 4b — LLM fallback (only when `ambiguous=true`):**

Follow the `detect-change-type` workflow ([`workflow/detect-change-type.md`](workflow/detect-change-type.md)) yourself, in this context: read it and run its steps with this plan's `plan_id`. This phase runs as a dispatched leaf, and a leaf cannot dispatch (see [`ref-workflow-architecture/standards/agents.md`](../ref-workflow-architecture/standards/agents.md)), so the workflow is never handed to another agent. The workflow persists `change_type` to status.json metadata itself. Skip the workflow when Step 4a resolved without ambiguity — the heuristic already wrote the value.

For detailed procedures (following the workflow, metadata read, post-check override logic), see [`standards/outline-workflow-detail.md`](standards/outline-workflow-detail.md#step-4-detect-change-type-detail).

---

## Step 4c: Route by Planning Lane

The **planning lane** (resolved by the phase-1-init lane router — `status.metadata.planning_lane`) is the structural lane selector that subsumes the legacy Simple/Complex track classifier. Read it once at phase entry:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
  --plan-id {plan_id} --get --field planning_lane
```

- **`planning_lane == light`** → the orchestrator dispatches the [light-lane collapsed scoping workflow](workflow/light-lane.md) (`plan-marshall:phase-3-outline/workflow/light-lane.md`), which folds refine-no-loop + Simple-outline + deliverable-derivation into ONE envelope with discovery bounded to the declared affected files + their one-hop neighbours (cap 25). That doc owns the full light-lane flow including the DQ3 one-way escalation ratchet (`manage-status planning-lane escalate`) that self-promotes to deep when evidence contradicts the cheap classification. The inline Steps 5–12 below are NOT run for a light-lane plan.
- **`planning_lane == deep`** (or absent / unresolved) → run today's Complex-Track flow inline (Step 5 → Step 9 → Step 11 → Step 12). The deep lane is the refine-loop + Complex-outline + q-gate-validation pipeline, unchanged.

The lane decision replaces the Simple/Complex *track-selection classifier* — on an escalation the light-lane envelope returns `outcome: escalate_to_deep` and the orchestrator re-dispatches the deep lane fresh. See `workflow/light-lane.md` and `manage-status` Canonical invocations → `planning-lane`.

## Step 5: Select the Authoring Procedure

The planning lane (Step 4c) determines which deliverable-authoring procedure runs — there is no separate refine-time track classifier:

- **deep lane (inline)** → the **Complex-Track procedure** (Steps 9–11): full discovery + analysis + q-gate-validation. Go to Step 9.
- **light lane** → the **Simple-Track authoring procedure** (Steps 6–8) is reused *inside* the [light-lane envelope](workflow/light-lane.md), bounded per DQ2. The light lane does not run these inline Steps — `light-lane.md` invokes the Simple-Track authoring rules (File-type classifier, deliverable template, Step 9c design-notes) directly. The Steps 6–8 procedure below is the authoritative source those rules reference.

The `references.json:track` value (deep ⇒ complex, light ⇒ simple) is the persisted record of this selection; the lane is the live selector.

---

## Simple-Track Authoring Procedure (Steps 6-8)

For localized changes where targets are already known from module_mapping. The light lane reuses this procedure inside its collapsed envelope (bounded discovery); the deep lane does not run it (deep ⇒ Complex-Track).

| Step | Purpose | Key Action |
|------|---------|------------|
| **6. Validate Targets** | Verify target files/modules exist | `ls -la {target_path}` for each target |
| **7. Create Deliverables** | Map module_mapping to deliverables | **MUST classify each deliverable's `affected_files` against the [File-type classifier](standards/outline-workflow-detail.md#file-type-classifier) (six buckets: `production_only` / `test_only` / `documentation_only` / `mixed_code` / `mixed_with_docs` / `unknown`) BEFORE assigning `profiles[]`.** **For any deliverable that touches an existing skill, MUST also run the [Step 9c design-intent classification](standards/outline-workflow-detail.md#step-9c-read-target-skill-design-intent) and emit the resulting `**Design notes:**` block** — this is track-agnostic and applies on the Simple Track too, so the deliverable self-satisfies §2.17 (Architecture-Mismatch) on the first validation pass. Use deliverable template, resolve verification commands via `architecture resolve`. The resolved bucket MUST be recorded as a comment in the `**Profiles:**` block (see Deliverable Template below). |
| **8. Simple Q-Gate** | Lightweight verification (with surgical bypass) | Bypass when surgical+bug_fix/tech_debt/verification+1 deliverable; otherwise check target existence + request alignment |

### File-type classifier (normative)

Before assigning `profiles[]` to any deliverable, every author MUST classify the deliverable's `**Affected files:**` list against the six-bucket file-type classifier. The buckets, predicates, and profile assignments are documented in [`standards/outline-workflow-detail.md` § File-type classifier](standards/outline-workflow-detail.md#file-type-classifier). The rule is normative — a `documentation_only` deliverable MUST carry the `implementation` profile only and never `module_testing`. The aggregator that produces the bucket lives in `manage-execution-manifest._classify_paths_via_extensions`; the path predicates are owned by each **build** system's `BuildExtensionBase.classify_paths()` override, and owner-less content (documentation, infrastructure config) is recognized by the aggregator's own generic rules. See the detail standard for the stage ordering — do not restate it here.

### Value-change test-sweep rule (normative)

This rule is track-agnostic — it applies to deliverable authoring on both the Simple Track (Step 7) and the Complex Track (Step 10).

When a deliverable changes a **default value, a constant, or an enum member**, the author MUST identify and enumerate every existing test that asserts the old value, add those test files to the deliverable's `**Affected files:**`, and describe the required test update in `**Change per file:**`. The existing-test sweep is a first-class part of the deliverable — it is NOT deferred to any new test file the plan introduces.

To enumerate the affected tests, sweep the test tree by **identifier first, literal value only as a fallback**:

1. **Identifier-first search (primary)** — search for the constant, enum-member, or default's *name* with a word-boundary anchor, not its value: `Grep` with `\b{identifier}\b` (or `architecture find --pattern '*{identifier}*'` for the structured inventory) across `test/`. Anchoring on the symbol name finds every test that references the changed member regardless of how it asserts the value, and the word boundary prevents substring false hits (e.g. `MAX` matching `MAX_RETRIES`).
2. **Literal-value search (fallback only)** — search for the *old literal value* solely when the identifier-first sweep yields nothing (e.g. the value is asserted inline with no named reference). When falling back to a literal, anchor on a word boundary and never sweep bare common literals (`False`, `True`, `0`, `1`, `None`, `""`) on their own — they produce overwhelming false positives. Pair the literal with the surrounding assertion or key context (e.g. `{field_name}.*1`) to keep the match precise.

The deliverable's resolved file-type bucket reflects the added test files: a `documentation_only` or `production_only` deliverable that now enumerates existing tests becomes `mixed_code` (production + test) or `test_only`, so `module_testing` becomes a valid profile per the [File-type classifier](standards/outline-workflow-detail.md#file-type-classifier).

The downstream [phase-4-plan value-change rule](../phase-4-plan/SKILL.md) carries these enumerated existing-test targets into the `module_testing` task's `steps[]` and anchors the obligation into the task `description`, so the executing agent updates every existing test asserting the old value.

**Step 6 may also refine `scope_estimate`**: After deliverables crystalize and the concrete declared file surfaces are known (`Affected files:`, or the survey-scope pair), phase-3-outline MAY downgrade `scope_estimate` (e.g., `single_module` → `surgical`) when the final deliverable composition narrows the actual scope. Persist any change via `manage-references set --field scope_estimate`. Refinement happens BEFORE Step 8 so the bypass rule sees the refined value.

> **Coverage contract**: deliverable composition is where a per-deliverable *scope × thoroughness* cell would be declared — `scope_estimate` is the scope dial; *thoroughness* (coverage breadth + relation-tracing depth) is its orthogonal partner. The coupling constraint `reject thoroughness ≥ T4 ∧ scope < component` means a relation-tracing deliverable forces scope ≥ `component`. See the two-dial ladders, the grade-to-the-floor rule, and the coupling constraint in [`persona-plan-marshall-agent/standards/thoroughness.md`](../persona-plan-marshall-agent/standards/thoroughness.md).

**Step 8 — Q-Gate surgical bypass rule** (evaluated BEFORE dispatching the lightweight Q-Gate checks):

Bypass Q-Gate when ALL of the following are true:
- `scope_estimate == surgical`, AND
- `change_type ∈ {bug_fix, tech_debt, verification}`, AND
- `deliverable_count == 1` (exactly one deliverable was created in Step 7)

When bypass fires, log the decision and skip directly to Step 12:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message '(plan-marshall:phase-3-outline:qgate-bypass) Q-Gate skipped — scope_estimate=surgical, change_type={change_type}, 1 deliverable'
```

Otherwise, run the Simple Q-Gate checks documented in the detail standards. After Step 8, proceed to Step 12.

For detailed procedures (validation commands, deliverable template, verification resolution, Q-Gate checks, bypass rule examples), see [`standards/outline-workflow-detail.md`](standards/outline-workflow-detail.md#simple-track-procedures-steps-6-8).

---

## Complex Track (Steps 9-11)

For codebase-wide changes requiring discovery and analysis.

| Step | Purpose | Key Action |
|------|---------|------------|
| **9. Resolve Domain Skill** | Route to domain-specific or generic instructions | `resolve-outline-skill` with one repeated `--domain` per entry of `references.domains` — it returns the domain-specific skill only when exactly one distinct skill resolves across the roster, else the generic fallback; then load `change-{change_type}.md` |
| **9c. Read Target Skill Design Intent** *(track-agnostic — also runs from Simple Track Step 7)* | For each deliverable that touches an existing skill, classify the skill's design model and record it on the deliverable | Read the target skill's `SKILL.md` and design-intent docs; classify as `script-deterministic`, `LLM-driven`, or `hybrid`; record the classification in the deliverable's `**Design notes:**` block; reroute or justify when the proposed implementation contradicts the model. **This classification is NOT Complex-Track-only** — the Simple Track runs the same procedure from Step 7 when a deliverable touches an existing skill, so the resulting `**Design notes:**` block lets the deliverable self-satisfy §2.17 on the first pass. Detailed procedure: [`standards/outline-workflow-detail.md`](standards/outline-workflow-detail.md#step-9c-read-target-skill-design-intent). |
| **10. Execute Workflow** | Run discovery, analysis, write solution | Follow change-type instructions, resolve verification commands, write `solution_outline.md`. **For each composed deliverable, MUST apply the [File-type classifier](standards/outline-workflow-detail.md#file-type-classifier) to its `affected_files` BEFORE assigning `profiles[]`** — the resolved bucket MUST be recorded as a comment in the `**Profiles:**` block (see Deliverable Template below). Step 10 includes a consumer-sweep when the deliverable deletes/renames a public symbol — see [`consumer-sweep.md`](standards/consumer-sweep.md). |
| **11. Q-Gate Verification** | Signal q-gate-validation requirement (with surgical bypass) | Bypass when surgical+bug_fix/tech_debt/verification+1 deliverable → set `qgate_validation_required: false`; otherwise set `qgate_validation_required: true` in the return TOON so the orchestrator dispatches `plan-marshall:plan-marshall/workflow/q-gate-validation.md` as a sibling top-level Task after the phase returns (see [`standards/outline-workflow-detail.md`](standards/outline-workflow-detail.md) for the activation contract). The orchestrator-dispatched workflow runs phase-3-applicable validators: existing checks 2.1-2.7, consumer-sweep §2.9, **argparse-validator §2.10**, **tier-delta-validator §2.13**, **architecture-mismatch-validator §2.17**. |

**Step 10 deliverable authoring** MUST apply the [Value-change test-sweep rule](#value-change-test-sweep-rule-normative): any deliverable that changes a default value, constant, or enum member enumerates every existing test asserting the old value into its `**Affected files:**`.

**Step 10 may also refine `scope_estimate`**: After Complex Track discovery and deliverable composition, the concrete declared file surfaces (`Affected files:`, or the survey-scope pair) may narrow the actual scope. Phase-3-outline MAY downgrade `scope_estimate` (e.g., `multi_module` → `single_module`, or `single_module` → `surgical`) and persist via `manage-references set --field scope_estimate`. Refinement happens BEFORE Step 11 so the bypass rule sees the refined value.

**Step 11 — `q_gate_validation` knob consult** (evaluated FIRST, before the surgical bypass): read the operator's planning-time Q-Gate knob:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  plan phase-3-outline get --field q_gate_validation --audit-plan-id {plan_id}
```

The value is one of `off` \| `once` \| `until_clean` (default `once`; consult the central standard [`../manage-config/standards/data-model.md`](../manage-config/standards/data-model.md) for the enum semantics — do NOT inline-copy them). When the value is `off`, set `qgate_validation_required: false` in the return TOON and skip directly to Step 12 — Q-Gate validation is opted out entirely, so no orchestrator dispatch happens. When the value is `once` or `until_clean`, proceed to the surgical bypass rule below (the `once` vs `until_clean` re-run distinction is applied by the orchestrator's auto-loop, not by this phase).

**Step 11 — Q-Gate surgical bypass rule** (evaluated after the knob consult, only when `q_gate_validation != off`, BEFORE signaling the Q-Gate validation requirement):

Bypass Q-Gate when ALL of the following are true:
- `scope_estimate == surgical`, AND
- `change_type ∈ {bug_fix, tech_debt, verification}`, AND
- `deliverable_count == 1` (exactly one deliverable was created in Step 10)

When bypass fires, log the decision, set `qgate_validation_required: false` in the return TOON, and skip directly to Step 12:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message '(plan-marshall:phase-3-outline:qgate-bypass) Q-Gate skipped — scope_estimate=surgical, change_type={change_type}, 1 deliverable'
```

Otherwise, set `qgate_validation_required: true` in the return TOON. The orchestrator (`plan-marshall:plan-marshall/workflow/planning-outline.md`) reads that flag after the phase returns and dispatches `plan-marshall:plan-marshall/workflow/q-gate-validation.md` as a sibling top-level Task. The orchestrator aggregates the validator's `qgate_pending_count` into the phase's running count before re-evaluating the existing 3-iteration auto-loop predicate.

### Verification deliverable read-intent-only recognition rule (track-agnostic, thin)

When a deliverable being authored carries `change_type: verification`, the outline MUST recognize that the deliverable is read-only by definition and verify that **every** entry in its `**Affected files:**` list carries intent `read`. A `verification` deliverable that also carries any affected file with intent `write-new`, `write-replace`, or `delete` is self-inconsistent and constitutes an outline authoring error — re-classify it to `bug_fix`, `feature`/`enhancement`, or `tech_debt` (or split out the write-intent files into a separate non-verification deliverable). This rule fires on both tracks — Simple Track Step 7 and Complex Track Step 10. The read-intent-only invariant, the full inconsistency definition, and the corrective-action procedure live once in [`standards/change-verification.md` § Read-Intent-Only Invariant](standards/change-verification.md#read-intent-only-invariant-normative) — **do NOT restate the invariant or the corrective action here or on the deliverable**.

### Integration-test deliverable recognition rule (track-agnostic, thin)

When the request explicitly asks for integration / E2E coverage, or the deliverable being authored changes an **external-facing** surface (an API endpoint, a UI component, a public library API, or configuration that changes runtime behaviour), the outline MUST decide whether a separate integration-test deliverable is owed — and it MUST make that decision from the project's actual IT infrastructure, not from the change alone: an IT deliverable is created only when `architecture modules --command integration-tests` resolves an IT module, and is skipped when the list is empty. When one is created it is a **separate** deliverable targeting that IT module, with `depends:` pointing at the implementation deliverable(s). This rule fires on both tracks — Simple Track Step 7 and Complex Track Step 10.

The decision flow, the change-type→IT-needed table, the IT deliverable template, the IT module / package naming patterns, and the per-build-system IT verification commands live once in [`standards/integration-tests.md`](standards/integration-tests.md) — **do NOT restate them here or on the deliverable**.

### Special-deliverable-class recognition rules (track-agnostic, thin)

Five deliverable classes carry a recurring engineering hazard that the outline MUST recognize at authoring time and route to its canonical home. These rules fire on **both** tracks — Simple Track Step 7 and Complex Track Step 10 — when a deliverable being authored matches the trigger. They are recognition triggers ONLY: the substance (mitigation menu, enumeration procedure, decision checklist, field-declaration semantics, domain-specific classification predicate) lives once in its canonical home — a `dev-general-*` standard, this skill's detail standard for the clean-break and survey-scope rules, or the resolved domain outline implementor for the human-gated harness-config rule — and MUST NOT be restated here or in the deliverable.

1. **Cooperative-lock deliverable class** — Trigger: the deliverable's narrative introduces or modifies a cooperative cross-process lock or shared-state coordination primitive (merge locks, worktree allocation, plan-id reservation, leader election, any "claim a shared resource" flow). Required authoring action: emit a `**Concurrency-correctness note:**` block on the deliverable that names the check-then-act / TOCTOU window and points to the chosen mitigation. The note MUST cross-reference the TOCTOU / check-then-act mitigation menu in [`ref-code-quality/standards/code-organization.md`](../ref-code-quality/standards/code-organization.md#toctou--check-then-act-hazards) — **do NOT duplicate the mitigation menu**.

2. **Value-change deliverable class** — Trigger: the deliverable changes a default value, constant, or enum member that tests may assert against. Required authoring action: scope the old-value test assertions into the deliverable's `**Affected files:**` so the production change and its test-consumer updates form one atomic deliverable. The note MUST cross-reference the enumeration discipline in [`persona-module-tester/standards/testing-methodology.md`](../persona-module-tester/standards/testing-methodology.md#enumerate-existing-test-consumers-before-changing-a-default--constant--enum-value) — **do NOT duplicate the enumeration procedure**.

3. **Clean-break vs migration-shim deliverable class** — Trigger: the deliverable's narrative (`Change per file:` / `Refactoring:` / summary) removes an internal code path — a function, method, parameter, branch, or script notation that is NOT a published cross-bundle public surface. Required authoring action: apply the four-condition clean-break checklist — (1) are all callers of the removed path in-plan? (2) is there no external / cross-bundle consumer? (3) can the removal land atomically in a single PR? (4) are the old-path tests removed or rewritten in the same plan? — and choose the shape: prefer the **clean-break** shape (remove the path outright, no shim) when ALL four conditions hold; otherwise default to a **deprecation shim with a documented removal window**. Cross-reference the checklist body, per-condition rationale, and the clean-break-vs-shim decision table in [`standards/outline-workflow-detail.md`](standards/outline-workflow-detail.md#clean-break-vs-migration-shim-decision-checklist) — **do NOT duplicate the checklist here or on the deliverable**.

4. **Survey-scope deliverable class** — Trigger: the deliverable's description mentions `survey`, `discover`, `classify`, or `case-by-case` (a discovery-style deliverable whose exact mutation set is not fully known at authoring time). Required authoring action: declare two **disjoint** fields on the deliverable — `**Files to survey:**` (the candidate-pool / analysis scope) and `**Files expected to mutate:**` (the mutation-scope upper bound) — and note that the retrospective `affected_files_recall` check runs against the *expected-to-mutate* subset, NOT the survey scope. Cross-reference the field semantics, the worked example, and the `survey_vs_mutation_scope_declared` outline check in [`standards/outline-workflow-detail.md`](standards/outline-workflow-detail.md#survey-scope-vs-mutation-scope-declaration) — **do NOT restate the field semantics or the check here**.

5. **Human-gated harness-config deliverable class** *(domain-routed)* — Trigger: the deliverable's `Affected files` (or its narrative's described writes) touch the Claude Code harness-configuration surface — `.claude/settings.json`, `.claude/settings.local.json`, a `hooks` block, a `.claude/hooks/**` script, or a `permissions.allow`/`permissions.deny` array. Required authoring action: route to the **resolved domain outline implementor** (via Step 9 `resolve-outline-skill`) for the predicate and required action, which classifies the surface as human-gated and splits the unattended authoring from the human-gated activation step. The substance — the permission-prompt + startup-reload activation-latency predicate and the split-vs-annotate required action — lives in the domain implementor; for the `plan-marshall-plugin-dev` domain it is the [Human-Gated Harness-Config Classification](../../../pm-plugin-development/skills/ext-outline-workflow/SKILL.md#human-gated-harness-config-classification) section. **Do NOT restate the predicate or the required action here.** When Step 9 resolved `source: generic`, the deliverable is not auto-classified — note the harness-config touch in the deliverable narrative so the human reviewer can apply the split manually.

The matching trigger predicates and authoring actions are documented as track-agnostic siblings to the Step 9c procedure in [`standards/outline-workflow-detail.md`](standards/outline-workflow-detail.md#special-deliverable-class-recognition-rules-detail).

### Retrospective-lesson recognition rule (track-agnostic, thin)

When a plan or deliverable originates from a **retrospective lesson** — a lesson whose corrective fix has already shipped, but whose body carries a forward-looking / `## Generalisation` rule, with the target component source still editable — the outline MUST emit the **apply-the-wisdom / documentation-port** shape: a `documentation_only` deliverable that lifts the forward-looking rule into the component's canonical docs (its `SKILL.md` or a `standards/*.md`) and cross-references the originating lesson. Do NOT emit a code-change deliverable that re-applies the already-shipped fix — the fix is done; the lesson's residual value is the generalizable wisdom.

This rule fires on both tracks. The retrospective-vs-prospective signals, the documentation-port deliverable template, and the required lesson cross-reference are defined once in [`standards/outline-workflow-detail.md` § Retrospective-vs-prospective lesson classification](standards/outline-workflow-detail.md#retrospective-vs-prospective-lesson-classification) — the same shared definition `recipe-lesson-cleanup` Step 2c consumes (the two skills stay in lockstep by reading one source). Do NOT restate the signals or the template here.

### Lesson-ID-citation validation rule (track-agnostic, thin)

Before writing `solution_outline.md`, the outline MUST scan every composed deliverable body — `**Success Criteria:**`, `**Change per file:**`, and any narrative field — for `YYYY-MM-DD-HH-NNN`-shaped lesson-ID tokens, and validate each token against the live `manage-lessons` inventory. A token that does not resolve to a registered lesson MUST NOT be written as a bare citation: on a not-found result the outline MUST either (a) reword to omit the bare ID and reference the lesson by its logical role, or (b) confine the ID to the deliverable's plan-internal fields only. The outline MUST NOT register the plan's own plan-source lesson to make a citation resolve — under the three-gate lesson-creation policy, Gate 2 would find the current plan IS the covering active plan and direct a fold-into-plan, not a create.

This rule fires on both tracks. The trigger predicate, the `manage-lessons get`/`list` validation mechanism, and the drop-and-reword vs confine-to-plan-internal-fields resolutions are defined once in [`standards/outline-workflow-detail.md` § Validate cited lesson-ID tokens against the live inventory before writing the outline](standards/outline-workflow-detail.md#validate-cited-lesson-id-tokens-against-the-live-inventory-before-writing-the-outline). Do NOT restate the mechanism here. The rule content above is captured directly: the wisdom has a plan-internal provenance, but its raw lesson-ID token MUST NOT appear in this SKILL.md prose (`no-lesson-id-in-skill-prose` would flag it).

**CRITICAL**: If Complex Track skill workflow fails, do NOT fall back to grep/search. Fail clearly.

- Domain-specific ext-outline-workflow skills MUST emit `**Intent gloss:**` per the deliverable template when a deliverable title contains a compound word whose head morpheme is a planning-domain verb (review, check, validate, approve, merge, …). The gloss is a single sentence (≤15 words) that restates the deliverable's goal using the tail morpheme's meaning, and phase-4-plan copies it verbatim into every derived task.description.

For detailed procedures (skill resolution, change-type loading, solution writing, Q-Gate agent interaction), see [`standards/outline-workflow-detail.md`](standards/outline-workflow-detail.md#complex-track-procedures-steps-9-11).

---

## Step 12: Write Solution and Return

---

### Deliverable Template (inline reference)

Each deliverable in solution_outline.md MUST follow this field order. The authoritative schema is in `manage-solution-outline/templates/deliverable-template.md`:

```markdown
### {N}. {Deliverable Title}

**Metadata:**
- change_type: {feature|enhancement|tech_debt|bug_fix|analysis|verification}
- execution_mode: {automated|manual|mixed}
- domain: {domain}
- module: {module}
- depends: {none|N|N,M}

**Intent gloss:** {one-sentence disambiguation, max ~15 words — required when title head morpheme is a planning-domain verb (review, check, validate, approve, merge, …)}

**Design notes:** {required on BOTH the Simple and Complex Tracks for any deliverable that touches an existing skill — names the target skill's design model — `script-deterministic`, `LLM-driven`, or `hybrid` — and a one-sentence rationale showing the proposed implementation extends, not contradicts, that model. The track does NOT gate emission: a Simple-Track deliverable touching an existing skill MUST emit this block just as a Complex-Track one does, so the deliverable self-satisfies the §2.17 Architecture-Mismatch validator on the first validation pass. See Step 9c (Read Target Skill Design Intent), which applies to Simple Track Step 7 as well as Complex Track, and [`standards/outline-workflow-detail.md`](standards/outline-workflow-detail.md#step-9c-read-target-skill-design-intent) for the procedure. Omit only when the deliverable does not touch an existing skill (e.g., docs-only with no skill target, brand-new skill).}

**Profiles:** <!-- bucket: {production_only|test_only|documentation_only|mixed_code|mixed_with_docs|unknown} -->
- implementation
- {module_testing - only if the resolved bucket is production_only, test_only, mixed_code, or mixed_with_docs; never for documentation_only; unknown BLOCKS the deliverable}

**Affected files:**
- `{explicit/path/to/new-file}` (write-new)
- `{explicit/path/to/existing-file}` (write-replace)

**Change per file:** {what changes}

**Verification:**
- Command: `{resolved command}`
- Criteria: {criteria}

**Success Criteria:**
- {criterion 1}
```

The `change_type` written in the `**Metadata:**` block above is the **DELIVERABLE-scoped** field — this one deliverable's local kind, one per deliverable. It is not the identically-named PLAN-scoped field at `status.metadata.change_type`, which carries the plan's single settled classification and is authoritative wherever the two are compared. See [`manage-execution-manifest/standards/decision-rules.md` § change_type scope reconciliation](../manage-execution-manifest/standards/decision-rules.md#change_type-scope-reconciliation) for how the composer reconciles the two scopes.

`**Intent gloss:**` is copied verbatim by phase-4-plan into every derived task.description, so the sentence must stand alone without relying on the surrounding deliverable context.

The `<!-- bucket: ... -->` comment on the `**Profiles:**` line is REQUIRED as the profile audit trail and records the resolved file-type bucket from the [File-type classifier](standards/outline-workflow-detail.md#file-type-classifier). The bucket determines which profiles are valid for the deliverable:

- `documentation_only` → `implementation` only; never paired with `module_testing`. When the changed paths include marketplace skill `.md` bodies (`marketplace/bundles/**/skills/**/*.md`), the Verification command MUST use the rule-complete scoped form: `pm-plugin-development:plugin-doctor:doctor-marketplace quality-gate --paths {skill-dir} --marketplace-root {worktree_path}/marketplace` — NOT the rule-less `list-components` or bare `scan --paths`, because those enumerate without running quality-gate rules and are not CI-equivalent gates. See [`standards/outline-workflow-detail.md`](standards/outline-workflow-detail.md) for the complete verification procedure.
- `production_only` → `implementation` + `module_testing`.
- `test_only` → `module_testing` only (test-only deliverable).
- `mixed_code` → `implementation` + `module_testing` (production + test paths, no documentation).
- `mixed_with_docs` → `implementation` + `module_testing`, with `module_testing` scope narrowed to the production/test paths only (declare the narrowed scope in a `**Module_testing scope:**` block above `**Affected files:**`).
- `unknown` → BLOCKS the deliverable. Because owner-less content (documentation, infrastructure config) is now recognized generically, a surviving `unknown` means a genuinely undeclared file type. Phase-4-plan emits a Q-Gate finding requiring the user to correct the affected-files list, or to have the owning build system's `BuildExtensionBase` declare a route for the unclaimed path(s). See the [File-type classifier](standards/outline-workflow-detail.md#file-type-classifier) for the remedy contract. Never silently route to `documentation_only`.

#### Per-file intent marker (REQUIRED)

Every `**Affected files:**` entry MUST carry a trailing `(intent)` marker — a backticked path, one space, then the intent in parentheses: `` - `path/to/file.ext` (write-new) ``. The marker is required and enum-validated by `manage-solution-outline validate`; an entry without a valid marker fails outline validation.

Classify each affected file's intent from its `**Change per file:**` description:

| `Change per file` description | Intent |
|-------------------------------|--------|
| File is consulted/read but NOT modified by this deliverable | `read` |
| File is created fresh (does not exist yet) | `write-new` |
| File is modified in place (already exists) | `write-replace` |
| File is removed by this deliverable | `delete` |

The intent authoritatively drives the downstream `files_exist` Q-Gate: `read`/`delete` require the file to exist pre-execution, `write-new` requires it to be ABSENT (the gate flags a declared-new file that already exists), and `write-replace` skips the existence check. Classify honestly — a `write-new` marker on a file that already exists, or a `read` marker on a file that does not, surfaces as a Q-Gate finding at plan time.

---

### Write Solution Document (Simple Track only)

For Simple Track, write solution_outline.md. Use `write` on first entry, `update` on re-entry (Q-Gate loop):

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline exists \
  --plan-id {plan_id}
```

If `exists: false` (first entry):
```bash
# 1. Get target path
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline \
  resolve-path --plan-id {plan_id}

# 2. Write content directly via Write tool
Write({resolved_path}) with solution outline content including title, plan_id,
compatibility header, Summary, Overview, and Deliverables from Step 6

# 3. Validate
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline \
  write --plan-id {plan_id}
```

If `exists: true` (Q-Gate re-entry):
```bash
# 1. Update content via Write tool to the same path
# 2. Validate
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline \
  update --plan-id {plan_id}
```

**Note**: Complex Track - skill already wrote solution_outline.md in Step 10.

---

### Prospective Lessons Consult (lane-agnostic, mandatory)

Immediately after `solution_outline.md` has been written and validated — and before the phase returns — consult the lessons corpus for active lessons naming the components this plan is about to edit:

```bash
python3 .plan/execute-script.py plan-marshall:manage-lessons:manage-lessons consult \
  --plan-id {plan_id}
```

This is the single lane-agnostic anchor point: it fires on **every** authoring path this phase owns — the deep-lane Complex Track, the Simple-Track authoring procedure, and the [light lane](workflow/light-lane.md) (which fires the same consult from its own outline write/validate step). No lane is exempt; a lane-gated consult would be vacuous for the light-lane majority.

The consult is the earliest moment the plan's affected-component set exists (it is *derived from* the deliverables) and the last moment it can still be changed cheaply — a surfaced lesson can force a deliverable revision inside this same phase.

**Never auto-apply a surfaced lesson.** The verb surfaces lessons for judgment; it emits no findings and mutates no deliverable. The author records exactly one disposition (`heeded` / `not_applicable` / `stale`) plus a one-line rationale for **every** surfaced lesson, and MUST emit the `## Lessons Consulted` section in the outline — including when `surfaced_count: 0`, which is a valid recorded outcome. The section's structural specification (row shape, ordering, section-order position) is owned by [`manage-solution-outline` standards/solution-outline-standard.md § Lessons Consulted](../manage-solution-outline/standards/solution-outline-standard.md) — this phase owns the *obligation to write it*, not its shape.

The authoritative procedure — the disposition vocabulary, the prohibition on auto-apply, the required action when a lesson is `heeded`, and the `surfaced_count: 0` recording rule — lives in [`standards/outline-workflow-detail.md` § Prospective lessons consult](standards/outline-workflow-detail.md#prospective-lessons-consult). Do NOT restate it here.

---

### Domain Narrowing (lane-agnostic, mandatory)

Immediately after `solution_outline.md` has been written and validated — and before the phase returns — narrow the plan's domain set to what its declared footprint justifies.

This is the one point in the lifecycle where narrowing is both possible and safe. Everything upstream only widens `references.domains`: `domain-detect` unions its legs at init, and phase-2-refine's re-merge widens further. Here the declared footprint has just been derived from the deliverables the plan committed to, and no task has been resolved yet — so no task's skill set can be orphaned by a drop.

1. **Refresh the declared footprint** so the verb reads a current one:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-references:manage-references sync-affected-files \
     --plan-id {plan_id}
   ```

   Nothing is joined into a footprint string: the verb reads `references.affected_files` itself and keeps it a list end to end, so a path containing a comma survives and no repository-controlled path is interpolated into a command line.

   **Branch on the returned `status` BEFORE continuing.** The refresh can fail, and it fails the same way `domain-narrow` does in step 2 — `status: error` with a **zero exit code**, so the exit code is not the signal and the `status` field is the only channel. `outline_not_found`, `outline_unreadable`, and `no_deliverables_parsed` each return `status: error`, and each writes nothing.

   On `status: error`: STOP the narrowing step here. Do NOT invoke `domain-narrow`, do NOT run steps 3, 3b or 4, and do NOT write `domains` or `domains_provenance`. Surface the returned `error` and `message` via a decision-log entry:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     decision --plan-id {plan_id} --level WARNING \
     --message '(plan-marshall:phase-3-outline) Domain narrowing could not start — sync-affected-files returned {error}: {message}. No domains or domains_provenance write was made.'
   ```

   Leaving both keys unwritten is correct here for the same reason it is correct in step 2: an absent `domains_provenance` means "never examined", which is exactly what happened.

   **Why the status matters even though nothing is read back.** The failure that the downstream error branch already catches is the harmless one: when a failed refresh leaves `references.affected_files` ABSENT, `domain-narrow` returns `footprint_unreadable` / `footprint_empty` and step 2 stops the run. The unsafe case is a STALE-but-present list — the refresh fails, the previous run's list survives untouched, and `domain-narrow` evaluates the `file_globs` leg against a footprint that predates the outline this phase has just committed to. It then returns `status: success` with a confident `dropped` set and a full `provenance`, which step 3 persists through `set-list`. Proceeding past a failed refresh therefore narrows against a stale footprint and publishes a confident verdict for a pass that never saw the current one.

2. **Invoke the narrowing verb**, which reads that footprint itself:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-config:manage-config domain-narrow \
     --plan-id {plan_id}
   ```

   **Branch on `status` BEFORE parsing anything else.** The verb has two success shapes and a many-coded error arm, not two outcomes, and on error none of the success fields exist:

   - **`status: error`** — the verb could not evaluate. The reason codes are `plan_dir_not_found`, `domains_unreadable`, `marshal_not_readable`, `no_skill_domains_configured`, `footprint_unreadable`, `footprint_empty`, `task_leg_unreadable`, `deliverable_leg_unreadable`, and `would_empty`; the canonical set with the condition each names is owned by [`manage-config` § Canonical invocations → `domain-narrow`](../manage-config/SKILL.md), which is the source to re-check this list against. `retained`, `dropped`, `provenance`, `report`, and `narrowed` are ABSENT from the payload. STOP the narrowing step here: do NOT parse the success fields, do NOT run steps 3, 3b or 4, and do NOT write `domains` or `domains_provenance`. Surface the returned `error` and `message` instead, via a decision-log entry:

     ```bash
     python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
       decision --plan-id {plan_id} --level WARNING \
       --message '(plan-marshall:phase-3-outline) Domain narrowing could not evaluate — domain-narrow returned {error}: {message}. No domains or domains_provenance write was made.'
     ```

     Improvising past this branch is the prohibited move: a fabricated `domains_provenance` value, an invented empty `report`, or a `set-list` call with no values would each render a verb that could not look as one that looked and found nothing — the exact collapse the verb's three-outcome contract exists to prevent. Leaving both keys unwritten is correct here: an absent `domains_provenance` means "never examined", which is precisely what happened.

   - **`status: success`** — and only then, parse `retained`, `dropped`, `provenance`, `report`, and `narrowed`, and continue to step 2b.

2b. **Domain-alphabet gate — it runs HERE, immediately after `status: success` and before steps 3, 3b and 4.**

   Confirm that every domain name in `{retained_csv}` (step 3), in `{provenance_rendering}` (step 3b), **and in `{report}` (step 4)** matches the domain alphabet `^[a-z][a-z0-9-]*$`.

   **The report is in scope, and naming it explicitly is the point.** `_compose_report` renders `domain-narrow: {N} domain(s) -> {M} retained; dropped {names}` — it EMBEDS the dropped domain names, which are the very names this gate rejects, taken from the same repository-controlled `references.domains`. Step 4 then interpolates `{report}` into a `manage-logging decision --message '...'` command line. The report is therefore a **third interpolation of the same text**, not a derived summary that launders it. A gate scoped to the two writes alone would refuse them, log a refusal, and then hand the same tainted text to a third shell sink one step later — a third-of-three guard that reads like a whole one.

   **On a violation the refusal is TERMINAL for the whole narrowing step.** Make no write, do NOT run steps 3, 3b or 4, and do NOT emit the report to the decision log. The refusal entry below is the ONLY output of this branch, and it MUST stay a fixed string carrying no interpolated value of any kind — quoting the offending name into it would reopen the sink the gate just closed:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     decision --plan-id {plan_id} --level WARNING \
     --message "(plan-marshall:phase-3-outline) Domain narrowing wrote nothing and withheld its report: a domain name falls outside the documented alphabet, and that name is embedded in the report as well as in both writes, so all three interpolations were refused."
   ```

   **`domain_narrow_report` is OMITTED from the phase return on this branch** — the same treatment § Return Results already gives a `status: error` return. The report was withheld rather than produced and dropped, and the refusal entry above is the record that one existed; carrying the field while its decision-log sink was refused would leave the two sinks disagreeing about whether the step reported at all.

   **The alphabet is checked here because no write path guarantees it.** A `--domain` flag validates against exactly this pattern (`validate_domain_name`, owned by [`tools-input-validation`](../tools-input-validation/SKILL.md)), but `manage-references set-list --field domains --values` takes an arbitrary comma-separated string with no per-item check, and `marshal.json` — whose `skill_domains` keys seed the set — is git-tracked and edited by hand. The check is therefore a guard this step performs, not a property it inherits.

3. **On `narrowed: true`**, persist the retained set:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-references:manage-references set-list \
     --plan-id {plan_id} --field domains --values '{retained_csv}'
   ```

   The placeholder is quoted because `retained_csv` is legitimately empty when every domain was dropped — `narrowed` is `true` whenever anything was dropped, so an all-dropped run reaches this call with nothing to interpolate. (An all-USER-dropped run never reaches this call: the verb's `would_empty` guard returns `status: error` first.) `--values` is REQUIRED and takes no default, so an unquoted empty interpolation renders a bare `--values` and argparse rejects the call; quoted, it passes the empty string, which `set-list` accepts as "clear the list" — the correct outcome for that state.

3b. **On BOTH outcomes**, persist the provenance — the write is NOT gated on `narrowed`:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-references:manage-references set \
     --plan-id {plan_id} --field domains_provenance --value '{provenance_rendering}'
   ```

   `{provenance_rendering}` is the compact one-line `{domain}={legs}` form described in [`manage-references` § Schema Fields](../manage-references/SKILL.md) — `none` where no leg claimed the domain. It is written alongside the `domains` key, never instead of it.

   **The quotes are not the only injection defence.** This call and step 3's both interpolate domain names, taken from `references.domains`, into a shell command line. Quoting the placeholder fixes one real failure: the rendering separates domains with `;`, a shell command separator, so an unquoted interpolation truncates the write at the first domain and runs every remaining `{domain}={legs}` word as its own command, persisting a silently-truncated provenance. The single quotes keep the shell from reading `$(...)`, backticks, or backslashes, but only while the text carries no single quote of its own, so the writes do not rest on the quoting alone. What they rest on is the domain-alphabet gate at step 2b, which has already run by the time this call is reached and refuses the whole step — both writes and the report — when any domain name falls outside the alphabet.

   **Why this write is unconditional.** The key's stated purpose is to make a narrowed set distinguishable from an over-provisioned one after the fact. Gating it on `narrowed: true` defeats exactly that: the key would then be equally absent for a plan the narrowing pass EXAMINED and found nothing droppable in, and for a plan the pass never ran on — collapsing "looked and found nothing" into "never looked", which is the failure mode this plan exists to remove. A `narrowed: false` run has a full provenance record (every domain claimed by some leg); writing it is what proves the pass ran.

4. **Emit the returned `report`** — verbatim, on **both** success outcomes — to its two declared sinks. First, a decision-log entry:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     decision --plan-id {plan_id} --level INFO \
     --message '(plan-marshall:phase-3-outline) {report}'
   ```

   Second, the phase return TOON's `domain_narrow_report` field (see § Return Results), which carries the report **verbatim** off this phase without the 80-ASCII-character cap `display_detail` is bound by. `display_detail` is deliberately NOT a sink for it: its shape is fixed by the output contract, so it cannot carry the report verbatim and does not claim to.

   **Both sinks are consumed.** The decision log keeps the report with the plan. The return field is read by the orchestrator: `plan-marshall/workflow/planning-outline.md` § "Post-return `domain_narrow_report`" prints it to the operator verbatim as one line when the phase return carries it, and prints nothing when it is absent.

**A `narrowed: false` result is a valid recorded outcome, not a skip.** Nothing was droppable, and both the report (step 4) and the provenance write (step 3b) still fire — so "nothing to narrow" stays distinguishable from "narrowing never ran". Only step 3's `domains` write is conditional on `narrowed: true`, and only because rewriting an unchanged set is a no-op.

**The phase never narrows on its own judgement.** The verb owns the decision through its four-legged safety bound; this phase invokes it, persists its result, and reports it. The safety bound itself — the `always_on` structural exemption, the `file_globs` leg, the resolved-task leg, and the deliverable-declared `domain:` claim leg — is documented in [`manage-config` § Canonical invocations → `domain-narrow`](../manage-config/SKILL.md) and [`manage-config` standards/skill-domains.md § Domain Inclusion](../manage-config/standards/skill-domains.md). Do NOT inline-copy that decision table here. When the verb returns `would_empty`, the phase writes nothing — the guard, not the phase, owns that refusal.

Like the Prospective Lessons Consult above, this step fires on **every** authoring path this phase owns — the deep-lane Complex Track, the Simple-Track authoring procedure, and the [light lane](workflow/light-lane.md), which fires the same narrowing step from its own envelope. No lane is exempt.

---

### Log Completion

The success criteria are frozen here, at outline approval, before the phase advances. From this point the plan is graded against this record: the functional review compares the current outline with it and files a blocking finding for any criterion the outline no longer carries verbatim, and the finalize completion gate reads the same record for criteria still open.

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline \
  snapshot-criteria --plan-id {plan_id}
```

On a non-`success` result, branch on `error`:

- `refreeze_requires_decision` — the criteria snapshot was already frozen at outline approval. Re-freezing it needs an operator decision, not a phase rollback alone: ask the operator with `ask_question`, and only on their approval run `criteria-refreeze-authorize`, then retry `snapshot-criteria` once. Do NOT read this as an unreadable outline or halt on it.
- Any other error — use the returned `error` and `message` to diagnose the refusal; it is not necessarily an unreadable outline (`snapshot_busy`, for example, means another writer holds the snapshot, which can happen during a FIRST freeze). This result guarantees NO completed freeze, so apply the [refused-transition halt rule](../ref-workflow-architecture/standards/phase-lifecycle.md#refused-transition-halt-rule) and return the refusal as this phase's error return rather than advancing without a freeze.

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[ARTIFACT] (plan-marshall:phase-3-outline) Created solution_outline.md"
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message '(plan-marshall:phase-3-outline) Complete: {N} deliverables, Q-Gate: {pass/fail}'
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message '[STATUS] (plan-marshall:phase-3-outline) Outline phase complete - {N} deliverables, Q-Gate: {pass/fail}'
```

**Add visual separator** after END log:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  separator --plan-id {plan_id} --type work
```

---

### Transition Phase

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status transition \
  --plan-id {plan_id} \
  --completed 3-outline
```

**On any non-`success` result**, the outline phase did NOT advance: apply the [refused-transition halt rule](../ref-workflow-architecture/standards/phase-lifecycle.md#refused-transition-halt-rule) — emit the `[ERROR]` work-log line carrying the refusal payload verbatim and return it as this phase's error return instead of the `status: success` return below.

---

### Return Results

Return minimal status - all data is in sinks:

```toon
status: success
plan_id: {plan_id}
track: {simple|complex}
deliverable_count: {N}
qgate_passed: {true|false}
qgate_pending_count: {0 if no findings}
qgate_validation_required: {true|false}
domain_narrow_report: {the domain-narrow report, verbatim; see § Domain Narrowing}
outline_prompt: {optional — present only when the leaf has open operator questions; see § Operator-input contract}
```

`domain_narrow_report` carries the `report` string returned by `manage-config domain-narrow`, verbatim and unedited, on **both** of the verb's success outcomes — a `narrowed: false` run reports too. It exists because `display_detail`'s fixed shape and 80-character ASCII cap cannot carry the report itself. The orchestrator reads it: `plan-marshall/workflow/planning-outline.md` § "Post-return `domain_narrow_report`" prints it to the operator verbatim as one line; the decision-log entry (§ Domain Narrowing step 4) keeps it with the plan. The field is **omitted** when the verb returned `status: error` — nothing was evaluated, so there is no report, and an empty string would render a pass that could not look as one that looked and found nothing. It is **omitted on the domain-alphabet refusal branch too** (§ Domain Narrowing step 2b): there the verb did produce a report and the step withheld it, so carrying the field while its decision-log sink was refused would leave the two sinks disagreeing about whether the step reported. The refusal decision-log entry is the record that a report existed.

`outline_prompt` is the batched prompt-required envelope described in § "Operator-input contract" — the leaf emits it (alongside an otherwise-complete `status: success`) only when outline authoring surfaced open operator design questions, and omits it entirely when the outline resolved cleanly. The orchestrator fires ONE batched `ask_question` over it and re-dispatches phase-3-outline at most once with the answers baked in.

`qgate_validation_required` is `true` when the phase decided q-gate-validation must run (`plan.phase-3-outline.q_gate_validation != off` AND the surgical-bypass predicate did NOT fire), and `false` otherwise (`q_gate_validation == off`, bypass fired, or recipe path short-circuited at Step 3). The orchestrator (`plan-marshall:plan-marshall/workflow/planning-outline.md`) reads this flag after the phase returns and dispatches `q-gate-validation` as a sibling top-level Task when it is `true`.

---

## Output

The "Return Results" block above (under Step 12) is the single source of truth for the return TOON. The minimum contract every workflow doc that implements `ext-point-execution-context-workflow` MUST return is:

```toon
status: success | error
display_detail: "<track {track}, {deliverable_count} deliverables, {qgate_pending_count} pending>"
qgate_validation_required: {true|false}
```

`display_detail` shape on success: `"track {track}, {deliverable_count} deliverables, {qgate_pending_count} pending"` (e.g. `"track complex, 5 deliverables, 0 pending"`); ≤80 chars, ASCII, no trailing period. On error, carries the short error label from § Error Handling.

`display_detail` is NOT a sink for the domain-narrow report: its shape is fixed above and its 80-character ASCII cap cannot carry the report verbatim. The report rides `domain_narrow_report` instead.

All other fields (`plan_id`, `track`, `deliverable_count`, `qgate_passed`, `qgate_pending_count`, `qgate_validation_required`, `domain_narrow_report`, and the optional `outline_prompt` batched-question envelope) are documented in "Return Results" above.

---

## Error Handling

| Scenario | Action |
|----------|--------|
| Track not set | Return `{status: error, message: "phase-2-refine incomplete - track not set"}` |
| Target not found (Simple) | Return error with invalid target |
| Change type not detected | Return `{status: error, message: "detect-change-type workflow failed to determine change type"}` |
| Skill workflow fails (Complex) | Return error, do not fall back |
| Q-Gate fails | Return with `qgate_passed: false` and findings |
| Request not found | Return `{status: error, message: "Request not found"}` |

**CRITICAL**: If Complex Track skill workflow fails, do NOT fall back to grep/search. Fail clearly.

---

## Integration

**Invoked by**: `plan-marshall:plan-marshall` skill (loaded directly in main context)

**Script Notations** (use EXACTLY as shown):
- `plan-marshall:manage-files:manage-files` - Read module_mapping from work/module_mapping.toon
- `plan-marshall:manage-plan-documents:manage-plan-documents` - Read request
- `plan-marshall:manage-references:manage-references` - Read domains
- `plan-marshall:manage-solution-outline:manage-solution-outline` - Write solution document
- `plan-marshall:manage-lessons:manage-lessons` - Prospective lessons consult
- `plan-marshall:manage-findings:manage-findings` - Q-Gate findings (qgate add/query/resolve)
- `plan-marshall:manage-status:manage-status` - Read/write change_type metadata
- `plan-marshall:manage-logging:manage-logging` - Decision and work logging
- `plan-marshall:manage-config:manage-config` - Resolve outline skill, read compatibility
- `plan-marshall:manage-architecture:architecture` - Resolve verification commands
- `plan-marshall:manage-findings:manage-findings assessment` - Log assessments (domain skills)

**Spawns** (Complex Track):
- `plan-marshall:phase-3-outline/workflow/detect-change-type.md` workflow (Step 4 — change type detection)

**Signals to orchestrator** (Complex Track):
- `qgate_validation_required: true|false` in the return TOON. The orchestrator (`plan-marshall:plan-marshall/workflow/planning-outline.md`) dispatches `plan-marshall:plan-marshall/workflow/q-gate-validation.md` as a sibling top-level Task when the flag is `true` (Step 11 — Q-Gate verification).

**Loads Skills** (Recipe path):
- `{recipe_skill}` (Step 3 - recipe skill with input parameters, built-in or custom)

**Loads Skills** (Complex Track):
- Domain outline skill via `resolve-outline-skill` (Step 9a, e.g., `pm-plugin-development:ext-outline-workflow`)
- Change-type instructions from `standards/change-{change_type}.md` (Step 9b, generic fallback)

**Consumed By**:
- `plan-marshall:phase-4-plan` skill (reads deliverables for task creation)

---

## Related

- [architecture-diagram.md](references/architecture-diagram.md) - Change-type routing architecture (normal plans)
- [recipe-flow.md](references/recipe-flow.md) - Recipe flow architecture (built-in and custom recipes)
- [change-types.md](../ref-workflow-architecture/standards/change-types.md) - Change type vocabulary and agent routing
- [solution-outline-standard.md](../manage-solution-outline/standards/solution-outline-standard.md) - Deliverable structure
- [workflow-architecture](../ref-workflow-architecture) - Workflow architecture overview
- [outline-workflow-detail.md](standards/outline-workflow-detail.md) - Detailed track procedures (Q-Gate re-entry, recipe detection, change-type detection, Simple/Complex track steps)
- [consumer-sweep.md](standards/consumer-sweep.md) - Outline-time procedure that enumerates cross-bundle consumers of deleted/renamed public symbols before deliverable finalization (mandatory when delete/rename language applies to a public symbol) — the *consume-side* sibling of [contract-surface-enumeration.md](standards/contract-surface-enumeration.md)
- [contract-surface-enumeration.md](standards/contract-surface-enumeration.md) - Outline-time procedure that enumerates the *describe-side* surface (docstrings, help strings, SKILL.md command tables/Output examples, cross-referencing standards docs) asserting a script's old contract before deliverable finalization (mandatory when a deliverable changes a contract/semantic surface — output keys, seeding semantics, default-config behavior, verb side-effects, returned schema)
- [dispatch-granularity.md](../extension-api/standards/dispatch-granularity.md) - Dispatch granularity heuristics (10K rule, script-over-dispatch, bundle-over-iterate) — orienting reference for why the Complex Track bundles Steps 9c + 10 into one `phase-3-outline` dispatch rather than dispatching per-deliverable

### Phase-boundary metric bookkeeping

This skill does not invoke `manage-metrics` itself. The orchestrator
(`plan-marshall:plan-marshall` workflows) records the `3-outline → 4-plan`
boundary via the fused `manage-metrics phase-boundary` call — see
`marketplace/bundles/plan-marshall/skills/manage-metrics/SKILL.md` §
`phase-boundary` for the API.

## Sweep declaration form satisfiable by execution

A sweep plan declares an enumerated snapshot that execution can check from the
outline alone. The declaration lists every declared path explicitly, states the
coverage rule over every declared path, names the re-assessment gate that fires
when scope grows, and carries an explicit upper-bound field for
decline-on-merits decisions.

- Declared paths are enumerated individually; glob-only scope is not checkable.
- Coverage rule: every declared path carries one assessment record before
  planning proceeds; a missing record is an outline error.
- Re-assessment gate: adding a path re-runs component assessment for the added
  scope before planning proceeds.
- Upper-bound field: the outline states the mutation list a declined sweep
  would have touched, so the decline is reviewable against a concrete scope.
