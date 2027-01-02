---
name: plan-marshall-manage-status
description: Manage status.json files with phase tracking, metadata, and lifecycle operations for plans, the HEAD-bound and gap-class-bound merge-authorization record the pre-merge barrier gates on, the delete-plan lesson carry-back that resolves the corpus main-anchored and vetoes the deletion when a carried lesson did not land, plus the lean kind=orchestrator status store for orchestrator epics
mode: script-executor
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: plan-marshall
  skill: manage-status
---

# Manage Status Skill

Manage status.json files with phase tracking, metadata, and lifecycle operations. Handles plan status storage (JSON), phase operations, metadata management, plan discovery, phase transitions, archiving, and routing. Additionally serves the lean `kind=orchestrator` epic ledger: `create`/`read`/`metadata` accept `--store orchestrator`, and `update-field` sets the ledger's header fields and resume anchor — no phase-transition machinery applies to the orchestrator kind (see [status-lifecycle.md](standards/status-lifecycle.md)). The ledger's per-concern file layout is owned by the private `_orchestrator_ledger.py` module every orchestrator-store verb reads and writes through.

## Enforcement

> **Base contract**: See [manage-contract.md](../ref-workflow-architecture/standards/manage-contract.md) for shared enforcement rules, TOON output format, and error response patterns.

**Skill-specific constraints:**
- Only valid phase status values: `pending`, `in_progress`, `done`
- Phase transitions must use `set-phase`, `update-phase`, or `transition` commands
- Metadata operations require explicit `--get` or `--set` flags

**Standards:** See [status-lifecycle.md](standards/status-lifecycle.md) for the phase state machine, plan lifecycle, and metadata conventions.
- Do not skip phase transition validation
- Phase transitions are sequential -- you cannot skip phases
- Routing context is read-only; use `get-routing-context` for combined state

## Storage Location

Status is stored in the plan directory:

```text
.plan/local/plans/{plan_id}/status.json
```

---

## File Format

JSON format for storage:

```json
{
  "title": "Plan Title",
  "current_phase": "1-init",
  "title_token": {"owner": "merge-lock", "state": "lock-owned", "set_at": "2026-01-01T00:00:00Z"},
  "phases": [
    {"name": "1-init", "status": "in_progress"},
    {"name": "2-refine", "status": "pending"},
    {"name": "3-outline", "status": "pending"},
    {"name": "4-plan", "status": "pending"},
    {"name": "5-execute", "status": "pending"},
    {"name": "6-finalize", "status": "pending"}
  ],
  "metadata": {
    "change_type": "feature",
    "use_worktree": true,
    "worktree_path": "/abs/path/.plan/local/worktrees/my-feature",
    "worktree_branch": "feature/my-feature"
  },
  "created": "2025-01-15T10:00:00Z",
  "updated": "2025-01-15T14:30:00Z"
}
```

### Schema Fields

| Field | Type | Description |
|-------|------|-------------|
| `title` | string | Plan title |
| `current_phase` | string | Current active phase |
| `title_token` | object (optional) | Transient title-token record `{owner, state, set_at}`. `state` ∈ `lock-waiting`, `lock-owned` (lock-coordination states surfaced as ⏳/🔒 glyphs), `build-busy` (the orchestration-busy state surfaced as a 🔨 icon-slot override, NOT a glyph). `owner` ∈ `build-hook`, `merge-lock`, `cli`. `set_at` is a UTC ISO-8601 instant and is the input to the 3600-second staleness rule — a record older than that reads as absent, and any writer may then overwrite it. Written by `title-token set` (last writer wins); removed by `title-token clear`, which is owner-scoped. Absent when no token is active. Consumed by the `manage-terminal-title` composer for glyph/icon selection; not a persisted plan field — it is ephemeral session state. `build-busy` is set/cleared by the `build-hook` render assist bracketing a Bash build window — see `platform-runtime/standards/terminal-title-architecture.md` § Channel Delivery Contract ruling (c) for the record contract. |
| `phases` | list | Phase objects with name and status |
| `metadata` | table | Key-value metadata (common fields: `change_type`, `confidence`, `domain`, `harness`, `use_worktree`, `worktree_path`, `worktree_branch`, `session_ids`) |
| `created` | string | ISO timestamp of creation |
| `updated` | string | ISO timestamp of last update |

`metadata.change_type` is the **PLAN-scoped** field — the plan's single settled classification, authoritative wherever the two scopes are compared. It is not the identically-named DELIVERABLE-scoped field a `solution_outline.md` deliverable carries in its own `**Metadata:**` block, of which there is one per deliverable. See [`manage-execution-manifest/standards/decision-rules.md` § change_type scope reconciliation](../manage-execution-manifest/standards/decision-rules.md#change_type-scope-reconciliation) for how the composer reconciles the two scopes.

### Phase Status Values

| Status | Description |
|--------|-------------|
| `pending` | Phase not yet started |
| `in_progress` | Phase currently active |
| `done` | Phase completed |

### Title-token log emission is change-gated

`title-token set` emits its `[MANAGE-STATUS] Title token: {state} (owner={owner})`
work-log line **only when the set changes the stored value** — i.e. when the
incoming `(owner, state)` pair differs from the pair already in
`status.title_token`, or no record is stored. A re-assertion of the pair already
present is a silent no-op on the log and reports `changed: false`.

The comparison goes through the **staleness-aware** read, not the raw field: a
record older than the staleness threshold already reads as absent to every
consumer, so re-asserting it is a genuine absent→present change and does log.
Comparing the raw field would stay silent about a token the renderers had
stopped honouring.

The gate exists because the `PreToolUse:Bash` render hook (Claude target —
see `platform-runtime/standards/terminal-title-architecture.md` § Channel
Delivery Contract ruling (c)) re-asserts
`build-busy`/`build-hook` on **every** build command, so an unconditional
emission turned one build bracket into a run of identical lines carrying no new
information. `set_at` is excluded from the comparison by design: it is refreshed
on every call, so comparing it would mark every set as changed and suppress
nothing.

**The gate suppresses the log line, never the write.** A suppressed set still
refreshes `set_at`, so the aged-token staleness predicate keeps seeing a live
token across a long build. This makes the `set` path symmetric with `clear`,
which already logged only on an actual removal.

### Worktree Metadata Convention

`status.metadata` is the canonical source of truth for whether a plan
runs in an isolated git worktree. `create` seeds only `use_worktree`;
`worktree_branch` and `worktree_path` are persisted at phase-5
materialization, and `get-worktree-path` reads all three:

| Field | Type | When set | Description |
|-------|------|----------|-------------|
| `use_worktree` | bool | Always (seeded by `create`) | `true` when the plan runs in an isolated worktree, `false` when it runs against the main checkout. Never absent on plans created via `create`. |
| `worktree_path` | string | Persisted at phase-5-execute Step 2.5 (absent until then) | Absolute path to the worktree root. Used by `get-worktree-path`, build wrappers (`--plan-id` resolution), and phase-entry assertions. Phases 1-4 record no path; phase-5-execute Step 2.5 persists the resolved path once `git worktree add` runs. |
| `worktree_branch` | string | Persisted at phase-5-execute Step 2.5 (absent until then) | Feature branch ref (`feature/{plan_id}`) derived and checked out at materialization. Recorded for the audit trail and consumed by `workflow-integration-git` worktree subcommands. |

Downstream consumers MUST read these fields via `get-worktree-path`
rather than re-deriving the path from filesystem layout. Re-derivation
breaks if the platform-neutral worktree root constant ever changes
again, and it duplicates logic that `manage-status` already owns.

### Harness Metadata Convention

`status.metadata.harness` names the harness the plan runs on (`claude`,
`opencode`, `antigravity`), stamped by the phase-1-init Step 8a.6 preflight
hook. It is the field that tells every downstream reader — metrics,
landing payload, retrospective — which harness produced the run, and which
`transcripts` capability (`full` vs `none`, see
`platform-runtime/standards/runtime-info.md`) explains its token figures:

| Field | Type | When set | Description |
|-------|------|----------|-------------|
| `harness` | string | Stamped at phase-1-init Step 8a.6 (absent when the preflight hook could not resolve one) | Harness identifier for this plan's runs. Absent reads as "not stamped", never as a default harness. Consumers MUST NOT guess it from environment or history. |

### Sibling-worktree resolution (read verbs only)

Under ADR-002 a phase-5+ plan's directory **moves into its own worktree**, so it is absent from every other checkout by design. A read that answers that absence with a bare "not found" is structurally incapable of returning presence for such a plan, so its refusal is evidence of nothing — and reading it as "the plan is dead" has already destroyed live coordination state.

The **read** verbs therefore widen their resolution: on a local miss they consult `git-workflow locate-plan-checkout` and return the plan's real status from the checkout that holds it.

| Verb | Widened? |
|------|----------|
| `read` (alias `get`) | Yes |
| `progress` | Yes |
| `get-context` | Yes |
| `metadata --get` | Yes |
| `metadata --set` / `--set --append` | No — write |
| `set-phase`, `update-phase`, `transition`, `title-token` | No — write |
| `get-worktree-path` | No — see below |
| `list` | Unchanged — it already scans worktrees and already publishes `scope` |

⛔ **The fallback is read-only and is never default-on.** The same gate serves the write verbs, and every one of them commits through a **locally** resolved path. A write verb that read a sibling plan through the fallback would then write the document into the wrong tree — strictly worse than the absence being fixed.

⛔ **`get-worktree-path` stays strict on purpose.** `locate-plan-checkout` calls straight back into it, so opting it in would make the consult call itself. Every verb on the locator's own call path stays strict; the locator's structural probe already covers the moved-in-from-main case.

**Which checkout answered.** Every widened read publishes its provenance, so a caller can tell a local read from a sibling-worktree one:

| Field | Meaning |
|-------|---------|
| `resolved_from` | `current` — read from the locally resolved tree; `worktree` — adopted from the checkout that holds the plan |
| `resolved_checkout` | The holding checkout's absolute path. Present only when `resolved_from: worktree` |

**An absence from a non-`main` scope is `unknown`, not absence.** When no reachable checkout holds the plan, the refusal keeps its `error: file_not_found` code and adds the discriminator:

| Field | Meaning |
|-------|---------|
| `scope` | How wide the look reached — `main`, `worktree_local`, or `unknown`. The same vocabulary `list` publishes, from the same predicate |
| `plan_visibility` | `absent_anywhere` — the locator rendered a verdict **and** the scope was `main`, which observes main and every sibling worktree, so the absence is authoritative. `not_visible_from_this_scope` — everything else: a strict gate that never consulted, a locator that could not answer, or a scope blind to sibling worktrees |

Only the conjunction substantiates absence. `not_visible_from_this_scope` means the plan was not found **here** and says nothing about whether it exists elsewhere — never treat it as proof that a plan is gone.

```toon
status: error
plan_id: my-feature
error: file_not_found
message: "status.json not found: plan 'my-feature' is not visible from this scope (scope=worktree_local). ..."
scope: worktree_local
plan_visibility: not_visible_from_this_scope
```

---

## Operations

Script: `plan-marshall:manage-status:manage-status`

### create

Create status.json with initial phases. Optionally records the
worktree intent (`use_worktree`) into `status.metadata`; the branch and
the resolved `worktree_path` are derived and persisted later, at phase-5
materialization.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status create \
  --plan-id {plan_id} \
  --title {title} \
  --phases {comma-separated-phases} \
  [--force] \
  [--use-worktree]
```

**Parameters**:
- `--plan-id` (required): Plan identifier (kebab-case)
- `--title` (required): Plan title
- `--phases` (required): Comma-separated phase names in execution order (e.g., `1-init,2-refine,3-outline,4-plan,5-execute,6-finalize`). Order matters — it determines progress calculation and transition sequence.
- `--force`: Overwrite existing status.json
- `--use-worktree` (optional): Mark the plan as running in an isolated git worktree. Seeds only `status.metadata.use_worktree=true`; the feature branch (`feature/{plan_id}`) and the resolved `worktree_path` are derived and persisted later by phase-5-execute Step 2.5 once `git worktree add` runs. When `--use-worktree` is omitted, `status.metadata.use_worktree=false` is seeded explicitly so downstream resolvers never have to treat absence-of-metadata as "main-checkout".

**Output — main-checkout** (TOON):
```toon
status: success
plan_id: my-feature
file: status.json
created: true
plan:
  title: My Feature
  current_phase: 1-init
use_worktree: false
```

**Output — worktree (intent recorded)** (TOON):
```toon
status: success
plan_id: my-feature
file: status.json
created: true
plan:
  title: My Feature
  current_phase: 1-init
use_worktree: true
```

The branch and `worktree_path` are absent here — phase-5-execute Step 2.5 derives `feature/{plan_id}` and persists both at materialization.

### read

Read entire status.json content.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read \
  --plan-id {plan_id}
```

**Output** (TOON):
```toon
status: success
plan_id: my-feature
plan:
  title: My Feature
  current_phase: 2-refine
  phases: [...]
  metadata: {...}
resolved_from: current
```

A plan that has moved into its own worktree answers from there instead, carrying the holding checkout — see [Sibling-worktree resolution](#sibling-worktree-resolution-read-verbs-only):

```toon
status: success
plan_id: my-feature
plan: {...}
resolved_from: worktree
resolved_checkout: /abs/path/.plan/local/worktrees/my-feature
```

### set-phase

Set current phase (marks phase as in_progress).

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status set-phase \
  --plan-id {plan_id} \
  --phase {phase_name}
```

**Output** (TOON):
```toon
status: success
plan_id: my-feature
current_phase: 2-refine
previous_phase: 1-init
```

### update-phase

Update a specific phase's status.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status update-phase \
  --plan-id {plan_id} \
  --phase {phase_name} \
  --status {pending|in_progress|done}
```

**Output** (TOON):
```toon
status: success
plan_id: my-feature
phase: 1-init
phase_status: done
```

### progress

Calculate plan progress percentage.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status progress \
  --plan-id {plan_id}
```

**Output** (TOON):
```toon
status: success
plan_id: my-feature
progress:
  total_phases: 6
  completed_phases: 3
  current_phase: 4-plan
  percent: 50
resolved_from: current
```

**Progress formula**: `percent = floor(completed_phases / total_phases * 100)`. A phase counts as "completed" only when its status is `done`. Phases with status `in_progress` or `pending` are not counted.

### metadata

Get, set, or append to metadata fields.

**Set metadata**:
```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
  --plan-id {plan_id} \
  --set \
  --field {field_name} \
  --value {value}
```

**Append to a list-valued metadata field** (`--append` is a modifier for `--set`):
```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
  --plan-id {plan_id} \
  --set --append \
  --field {field_name} \
  --value {value}
```

Use this for any identity a plan can legitimately hold more than one of — the session identity (`session_ids`) is the canonical case, since every resume adds a session rather than correcting the previous one. A scalar field modelling such an identity does not merely lose precision, it is DESTRUCTIVE: the field has one slot, so the second writer overwrites the first, and the surviving value is well-formed enough that no consumer downstream can tell.

Semantics: an absent field becomes `[value]`; an existing list gains `value` unless it is already present (so a repeated capture is idempotent); a field already holding a NON-list returns `error: metadata_field_not_a_list` and leaves the document **byte-identical** — the scalar is never silently coerced into a container. The read-modify-write runs inside the same `rmw_json` critical section every other `status.json` writer commits through, so a concurrent append cannot be lost.

**Protected keys.** `--set` and `--set --append` refuse `criteria_integrity` and `functional_review_override_heads` with `error: protected_metadata_key`, writing nothing. Each is the outside-the-file binding of an owning verb: the criteria freeze, the verdict seal and the review round record `criteria_integrity`, and `loop-back close` records the override-closed heads. A generic metadata write would race or forge those records, so it is not a supported edit surface. `snapshot_frozen` is NOT protected: it is an inner key of the `criteria_integrity` block, no owning verb writes it at the top level, and a top-level write of that name is an inert sibling that cannot forge the recorded freeze.

**Get metadata**:
```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
  --plan-id {plan_id} \
  --get \
  --field {field_name}
```

**Output (set)** (TOON):
```toon
status: success
plan_id: my-feature
field: change_type
value: feature
previous_value: bug_fix
```

**Output (get)** (TOON):
```toon
status: success
plan_id: my-feature
field: change_type
value: feature
resolved_from: current
```

`--get` is the only branch of this command that resolves a sibling-worktree plan; `--set` and `--set --append` write, so they keep the strict local gate — see [Sibling-worktree resolution](#sibling-worktree-resolution-read-verbs-only).

### mark-step-done

Record the outcome of a phase step inside `status.metadata.phase_steps`. Phase skills use this to persist intra-phase progress (e.g., discovery, drift-detection) so that resuming a phase can skip completed steps. Outcomes are `done`, `skipped`, `loop_back`, or `failed`. An optional `--display-detail` one-line string is persisted alongside the outcome so downstream renderers (phase-6-finalize vertical-steps block, etc.) can surface user-facing step summaries. Loop-back outcomes carry a mandatory `--loop-back-target` granularity classifier (see "Loop-back target classification" below). For a `6-finalize` step the terminal write ALSO emits a fused `[STEP] … Completed step:` work-log line as a side effect (see "Fused completion emission" below).

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} \
  --phase {phase_name} \
  --step {step_id} \
  --outcome {done|skipped|loop_back|failed} \
  [--display-detail "one-line user-facing detail"] \
  [--head-at-completion <sha>] \
  [--loop-back-target {5-execute|6-finalize}] \
  [--loop-back-cause {fix|await}] \
  [--fact KEY=VALUE]... \
  [--no-completion-log] \
  [--build-verdict-override "reason"] \
  [--operator-answer "selected option"] \
  [--override-label "option shown"] \
  [--force]
```

**Parameters**:
- `--plan-id` (required): Plan identifier
- `--phase` (required): Phase name (e.g., `5-execute`)
- `--step` (required): Step identifier within the phase. For a `6-finalize` step this must name a member of the composed manifest `phase_6.steps` roster — the CLOSED yield-name set — and any other name is refused with `unknown_yield_name` before anything is written. Other phases carry no centrally composed roster and are recorded without a membership check (see "CLOSED yield-name set" below).
- `--outcome` (required): `done`, `skipped`, `loop_back`, or `failed`
- `--display-detail` (optional at CLI level, required-by-convention for phase-6-finalize steps per the phase-6-finalize interface contract): One-line user-facing detail string. Persisted as `null` when omitted. This is the progress channel: a bare control token (`done`, `skipped`, `loop_back`, or `failed`, case-insensitively) restates the outcome instead of documenting progress and is refused with `display_detail_is_control_token` before anything is written — control intent rides `--outcome` / `--loop-back-target`, progress rides `--display-detail` (see "Progress separated from control" below).
- `--head-at-completion` (REQUIRED when `--outcome=done` on a step declaring `head_dependent: true`, optional otherwise): Git SHA captured at step completion. Persisted alongside outcome and consulted by resumable phase dispatchers (e.g., phase-6-finalize `pre-push-quality-gate`) to detect HEAD advancement. Omitting it on a head-dependent `done` is refused with `missing_head_at_completion` and nothing is written. On `--outcome=done` a supplied revision is resolved against the local object store (`git rev-parse --verify {sha}^{commit}`) before anything is persisted, and the record carries the resolved full-hex commit ID — never the supplied spelling, so `HEAD`, a branch name, or `HEAD~1` cannot move under the record. A revision resolving to no commit is refused with `unknown_head_at_completion` and nothing is written, so a fabricated anchor can never enter a `done` record. The resolution binds `done` alone: on `skipped` outside the build-evidence set, and on `failed` and `loop_back`, the supplied value is persisted as given, unresolved and unvalidated, because those records are not verdicts scoped against a tree. A `skipped` on a build-gated step is a completion claim for the build-verdict tie, but it carries no anchor obligation: the tie reads the worktree hash directly.
- `--loop-back-target` (REQUIRED when `--outcome=loop_back`, FORBIDDEN otherwise): Loop-back target phase. Must be one of `5-execute` (full phase rollback for fix-task-required dispositions) or `6-finalize` (inline replay for inline-fixable dispositions). See "Loop-back target classification" below.
- `--loop-back-cause` (optional; `fix` or `await`; default `fix`; FORBIDDEN on any other outcome): What the loop-back round is FOR, which is what selects the budget the dispatcher spends it from. `fix` is an ordinary fix-and-recheck round; `await` is a round that only waits on an external quota (a refused-awaitable bot return, or a rate-window loop-back). Persisted beside `loop_back_target`; an unknown value is refused with `invalid_loop_back_cause` and nothing is written.
- `--fact` (optional, repeatable): Record one structured `KEY=VALUE` per-step fact. See "Structured step facts" below.
- `--no-completion-log` (optional): Suppress the fused `[STEP] … Completed step: {step} (outcome={outcome})` work-log line this call would otherwise emit for a `6-finalize` step (see "Fused completion emission" below). Pass it ONLY on a call that RE-STAMPS an already-emitted step outcome — the phase-6-finalize item-5f `head_at_completion` re-stamp — so the completion line is emitted exactly once per step. A first terminal recording never passes it.
- `--build-verdict-override` (optional): The operator's explicit reason for completing a build-gated step over a refused build verdict (see "Build-verdict tie" below). It admits the write and is recorded on the entry as `build_verdict_override = {reason, refused, worktree_sha, build_status, operator_answer, answered_at}` — recorded only when it actually waived a refusal, because over a green verdict there is nothing to override. A blank reason is refused with `invalid_build_verdict_override`; a reason with no RECORDED operator answer on this step's answered escalation is refused with `build_verdict_override_provenance_required`.
- `--operator-answer` / `--override-label` (optional corroboration beside `--build-verdict-override`; supplied together, and each must name the recorded selection): the option label the caller believes the operator selected and the label they were shown. They are NOT the provenance — the provenance is the halt's recorded `answer.selected`, written only by `halt answer`. A supplied pair that disagrees with the recorded answer, or one half supplied without the other, is refused with `operator_answer_not_the_override_option` / `operator_answer_incomplete`. `BUILD_OVERRIDE_LABELS` in `scripts/_cmd_mark_step.py` is the closed option population, whose one label is `Override the build verdict (record reason)`. The override sequence:
  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt record \
    --plan-id {plan_id} --phase 6-finalize --step {step_id} --outcome halted \
    --reason "the build gate refused" --escalate-ask \
    --option "Override the build verdict (record reason)"
  python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt answer \
    --plan-id {plan_id} --phase 6-finalize --step {step_id} \
    --selected "Override the build verdict (record reason)"
  python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
    --plan-id {plan_id} --phase 6-finalize --step {step_id} --outcome done \
    --head-at-completion {sha} \
    --display-detail "build verdict overridden on the operator's recorded answer" \
    --build-verdict-override "{reason}"
  ```
- `--force` (optional): Admit an outcome change the unforced transition table refuses. A retry or re-fire needs no flag. It is still needed for two things: a transition outside that table, and the legacy bare-string migration. The table is `_TRANSITIONS_LEGAL_WITHOUT_FORCE` in `scripts/_cmd_mark_step.py` — the single source, described under "Semantics" below and not enumerated a second time here.

**Structured step facts**:

`--fact` is repeatable; the accumulated pairs are parsed into a single `dict[str, str]` persisted under the record's `facts` key. This is what lets `display_detail` be a *rendering* of recorded facts rather than their sole record, so a retrospective can ask structured questions of a step record instead of parsing prose.

- **Parsing**: each token splits on the FIRST `=`. The value half may contain `=` and may be empty; only the key is constrained. A repeated key takes its last value.
- **Rejection**: a token with no `=`, or with an empty key, returns `status: error`, `error: invalid_fact` with the offending token echoed as `offending_token` — a malformed fact is never silently dropped.
- **Optionality**: omitting `--fact` entirely produces the byte-identical historical record shape (no `facts` key), so every pre-existing call site stays valid.
- **Which keys are legal**: the keys a step may record are declared by that step's `records_facts` frontmatter obligation — see [ext-point-finalize-step.md](../extension-api/standards/ext-point-finalize-step.md) § "Structured step facts" for the governing discriminator, the declaration-is-union / obligation-is-per-branch reconciliation rule, and the `work_performed` cross-cutting fact. This command does NOT validate keys against that declaration; it only parses and persists. The declaration-vs-wiring agreement is enforced by the finalize-step contract test, not here.

**Loop-back target classification**:

The `--loop-back-target` flag encodes the granularity invariant from the phase-6-finalize "Loop-back Target Contract" section. Two legal values:

- `5-execute` — full phase rollback for **fix-task-required** dispositions. Use when triage allocated one or more fix tasks (`fix_tasks_created > 0`) or deferred any findings to overflow (`overflow_deferred > 0`). The continuation hook re-dispatches `phase-5-execute` against the freshly-allocated fix tasks before re-entering the finalize FOR loop.
- `6-finalize` — inline replay for **inline-fixable** dispositions. Use when triage resolved every finding via SUPPRESS, narrow-rationale ACCEPT, or single-annotation FIX (no fix-task allocation, no overflow). The continuation hook stays in `6-finalize`, does NOT call `set-phase`, and re-fires the loop-back-marked step from the resumable re-entry check.

The flag is REQUIRED on every `loop_back` outcome (returns `error: missing_loop_back_target` when absent) and FORBIDDEN on every other outcome (returns `error: unexpected_loop_back_target`). The `argparse` `choices` enforce the two-value enumeration at parse time. There is no backwards-compat fallback — every loop-back-emitting call site MUST classify the disposition before persisting the outcome.

**CLOSED yield-name set**:

Every yield names itself from a CLOSED set — the phase's composed step roster — so the orchestrator routes on a name the plan actually contains rather than on free text. For `6-finalize` the set is the composed manifest's frozen `phase_6.steps` list, read through the manifest reader (never re-derived from live configuration, which `reconcile` may have moved since compose). A `6-finalize` yield naming anything outside that set is refused with `error: unknown_yield_name` and **writes nothing**; there is no `--force` override, because `--force` governs outcome conflicts, not the record's own well-formedness. Both spellings reconcile before the check (the shared `canonicalize_step_key` resolver runs first), so a `default:`-prefixed variant of a member still matches.

Phases without a centrally composed step list are recorded WITHOUT a membership check — phase-5 yields are task-level records in the manage-tasks store, and phases 1-4 run inline — and that absence is stated here rather than hidden. When the roster is owed (`6-finalize`) but underivable (manifest reader unimportable, manifest missing or unreadable, `phase_6.steps` absent or empty), the record IS written and carries a `warning` naming the unresolved derivation, following the same diagnosable-WARNING idiom as head-dependence below: an unresolvable derivation must not manufacture an unsubstantiated refusal, but must not pass silently either.

**Build-verdict tie (build-gated phase-6 steps)**:

A `done` or `skipped` resolution of a phase-6 step in the build-evidence set is a completion claim — the tree passed its build gate — so it is tied to the change-ledger's recorded verdict. The set is REUSED from `manage-execution-manifest`'s `_BUILD_EVIDENCE_PHASE_6_STEPS` (`pre-push-quality-gate` is its one member today) — never restated here, so the two cannot drift. `skipped` is held to the SAME tie and refuses with the same codes; the refusal payload's `requested_outcome` distinguishes the two. The reason is the push freshness gate: `head_gate_refusal` (`workflow-integration-git/scripts/_push_gate.py` § `head_gate_refusal`) passes on an absent or matching `head_at_completion` and never reads a build verdict, so a `skipped` record over a red build would clear the gate exactly as a `done` would.

For such a step the command reads the ledger's `kind=build` rows through the STRICT reader `_ledger_core.read_entries_strict` — not the tolerant `read_entries`, whose prefix read would silently retire a later red row. ONE rule decides every completion claim, at first completion and at the re-stamp: a READABLE row is superseded only by a LATER row of the SAME arm, scope and goal set; an UNREADABLE row (one whose command arguments the shared scope reader cannot parse into an arm/scope identity) only by a later READABLE success of the SAME ARM that covers the WHOLE TREE (the arm includes the command's `-P` profile and `-D` define arguments, so a plain `verify` never clears a `verify -Ppre-commit` row), or by the operator override; and every row not superseded must carry a readable `success`. A scoped red therefore refuses even when a newer, narrower green follows it, because that green has a different arm and scope; a same-scope rerun's newer row supersedes the older red; and a row of a different goal set (`clean test` against `clean compile`, both canonical `clean`) does not supersede either, because the goals it ran are part of what it observed. An unreadable row therefore stays visible instead of silently vanishing, and the tree stays recoverable through a same-arm whole-tree run or the override path. The row is selected by the TREE it observed, the ARM it ran, the SCOPE it claimed AND the GOAL SET it ran: one shared ledger, and a build row is evidence about a tree — but a green narrower arm (`module-tests`) at the same tree is not a green gate, `quality-gate {module}` is not a green whole tree, and a `clean compile` is not a `clean test`, so all of those are part of the row's identity. A row written under another plan for this same tree is still an observation of this tree; the re-stamp carve-out below is the one place the plan matters.

**Which scopes a green row speaks for.** A whole-tree row speaks for the whole tree and for no narrower scope. A module-scoped row speaks for its own scope only, never for the whole tree — so it admits no completion of this whole-tree claim. There is ONE exception, and it exists because a project can be unable to run a whole-tree arm at all: [`../phase-6-finalize/standards/pre-push-quality-gate.md`](../phase-6-finalize/standards/pre-push-quality-gate.md) § "Honest-degradation branch" completes the step on its per-bundle rows when the whole-tree invocation cannot run in that project. Where the LEDGER holds no whole-tree gate row at all, those scoped rows are the gate's evidence — but each scope speaks for ITSELF: the reader takes the newest row of EVERY distinct scope at the tree and requires every one to be a readable `success`, so one bundle's green never admits another bundle's red. A rerun that follows a red at the SAME scope is the expected shape, and there the newer row of that scope decides. The degraded shape changes WHICH rows are the gate's evidence, never the supersession rule: a row whose scope cannot be read is judged exactly as the ordinary reader judges it, so it is cleared only by a later readable whole-tree success of the same arm. The exception is keyed on the whole ledger, not on this plan: one whole-tree gate row anywhere proves the arm can run, and from then on a scoped green never stands in for it.

Every unknown is a refusal with its own code, and each writes nothing. A refusal's `worktree_sha` is the tree it observed when that tree could be resolved; when the current tree could not be resolved it is `None` — the `build_worktree_sha_unresolvable` refusal, and the ledger-unreadable, `build_verdict_absent`, `build_verdict_no_gate_arm` and `build_gate_set_unreadable` paths reached while the tree is unresolved. An unknown tree is never the same tree for the override's consumption binding (see "A recorded answer is spent by the refusal it answered"). The codes:

| Code | Meaning |
|------|---------|
| `build_ledger_unreadable` | the ledger could not be read whole — an `OSError` mid-read, a byte that is not valid UTF-8, or a line that is not a JSON object (a torn final append included) |
| `build_verdict_absent` | the ledger holds no `kind=build` row at all |
| `build_verdict_no_gate_arm` | build rows exist, but none records a gate arm (`quality-gate` or `verify`), so no row can be read as the gate's verdict |
| `build_worktree_sha_unresolvable` | the current tree hash could not be computed, so no row can be matched |
| `build_verdict_no_own_gate_row` | no gate row counts as gate evidence for this tree and this plan has recorded none that does, so a completion (or a re-anchor) has no own observation to rest on |
| `build_verdict_other_head` | the ledger holds gate rows, but none for this tree; the payload carries the governing observation's `recorded_worktree_sha`, `build_status` and `log_file` |
| `build_verdict_no_whole_tree_gate_row` | build rows observed this tree but none is a whole-tree gate row — a narrower arm (or a module-scoped gate run) is the only observation here, and a scoped observation cannot speak for the gate. Reached only where the ledger holds a whole-tree gate row somewhere, so the honest-degradation shape below is not mistaken for it |
| `build_verdict_newest_row_unhashed` | no row matches this tree AND this plan's newest gate evidence row carries no tree hash, so which tree it observed is unknown and no prior row stands in for it |
| `build_verdict_unreadable` | an observation of this tree not superseded by a later row of the same arm, scope and goal set — or an unreadable row not cleared by a later readable whole-tree success of the same arm — carries no readable `status`, or records command arguments whose arm or scope cannot be read AND carries no readable `success` — the unreadable arm may conceal a failed build, which a readable `success` rules out |
| `build_verdict_not_success` | an observation of this tree not superseded by a later row of the same arm, scope and goal set carries a status other than `success` (red, timed out, killed or undetermined) — a same-scope rerun's newer green supersedes the older red, but a green of a different arm, scope or goal set does not |
| `build_verdict_restamp_not_success` | a re-stamp's own build observation not superseded by a later own row of the same arm, scope and goal set carries a readable status other than `success` — any own observation the tie reads (EVERY own row, including one before the newest gate evidence row) refuses the anchor move |
| `build_verdict_restamp_unreadable` | a re-stamp's own build observation not superseded by a later own row of the same arm, scope and goal set carries no readable status, or records command arguments whose arm cannot be read |
| `build_gate_set_unreadable` | the build-evidence set itself could not be derived, so no step can be shown to be outside the gate — refused rather than skipped, because here the absence would disable a check rather than withhold an extra one |
| `invalid_build_verdict_override` | `--build-verdict-override` was passed with a blank reason |
| `build_verdict_override_provenance_required` | `--build-verdict-override` was passed with no RECORDED operator answer on this step's answered escalation |
| `halt_unreadable` | the step's halt store could not be read, so no recorded answer can be verified |
| `operator_answer_incomplete` | only one of `--operator-answer` / `--override-label` was supplied beside a recorded answer |
| `operator_answer_not_the_override_option` | the recorded answer — or a supplied corroborating pair — is not the override option the gate offers |
| `build_verdict_override_answer_consumed` | the recorded answer was already spent on a different refusal (another code, or another tree), or the tree is unresolved on either side (`None` is never the same tree), so it does not carry over to this one — the operator must be asked again; an identical replay is admitted |

`--build-verdict-override "reason"` is the operator's explicit way past a refusal: the write proceeds and the entry carries `build_verdict_override = {reason, refused, worktree_sha, build_status, operator_answer, answered_at}`, so a waived refusal travels visibly on the record that claims completion. It is never the default, and it is recorded only when it actually waived a refusal — it waives both a build-row refusal and `build_gate_set_unreadable`. **The reason alone is not enough, and neither is the label**: the override is admitted only when THIS step's halt carries a RECORDED operator answer — `halt record --escalate-ask --option "Override the build verdict (record reason)"` followed by `halt answer --selected "…"` — and the option that answer stored must be one of `BUILD_OVERRIDE_LABELS`. A caller that prints the published label with no recorded answer is refused with `build_verdict_override_provenance_required`, so a leaf can never mint the operator's selection from public text. `--operator-answer` / `--override-label` remain accepted as corroboration and must then name the recorded selection; they are never required. The provenance is read only where the override actually waives a refusal, so a leftover override argument over a green verdict records nothing.

**A recorded answer is spent by the refusal it answered.** An answer exists because the operator was asked about ONE refusal — one code at one tree — and nothing clears an answered halt: `mark-step-done --outcome failed` never overwrites an existing record, and time does not either. So the first override an answer admits stamps `consumed = {refused, worktree_sha}` onto that answer, and any later override on the same answer naming a different pair is refused with `build_verdict_override_answer_consumed` — one operator decision never authorises a second, later build. A MISSING tree on either side is never a match: `None == None` is not the same tree, so an answer consumed on a refusal that recorded no tree does not admit a later override while the tree stays unresolvable. Repeating the identical admission is admitted, so an idempotent re-call still reports `changed: false` — the one exception, and it is the identical replay whose written override is the one already on the record; a marking that call newly stamps IS persisted, so a record written before the marking existed — or one another writer restored — cannot leave the answer reusable. And a fresh decision (`halt answer` again, or a re-recorded halt) carries no consumption, so the operator's new answer works.

**One narrow exemption — the item-5f re-anchor.** When the step already holds a `done` record AND the ledger has no gate evidence row for the current tree (`build_verdict_other_head`), the write is admitted ONLY when this plan's build history was green at its newest point. A tree some narrower build DID observe is not this shape: it is refused as `build_verdict_no_whole_tree_gate_row`, because the exemption covers a tree no build observed and a scoped observation of a tree is not its gate's verdict. Two facts decide it: this plan's newest own gate evidence row carries `status: success` — the gate's own last verdict, or, in the degraded shape, the newest per-bundle gate row, since a module-scoped gate row is a scoped green and cannot stand in for a whole-tree one — and no own observation the tie reads is red or unreadable unless a later own row of the same arm, scope and goal set superseded it. The rows it reads are EVERY own row — so a red or unreadable own observation before the newest gate evidence row refuses the anchor move exactly as first completion refuses it, and one bundle's red is refused even where another bundle's green is the newest gate evidence. The supersession rule itself, and what clears an unreadable row, are stated once above. A red or status-less observation that is not superseded refuses with `build_verdict_restamp_not_success` / `build_verdict_restamp_unreadable`, and a gate evidence row with no tree hash is unknown (`build_verdict_newest_row_unhashed`) — an older green row never stands in for it. Another plan's row is not consulted: a foreign green row says nothing about this plan's build, and a foreign red row must not block an anchor move this plan's own gate earned. The exemption is scoped to exactly that fact, never to "the record already says `done`": a re-fired step that DID run a build leaves a row for the new tree, and the same rule judges it. A waiver the record already carries is preserved across an admitted anchor move, so the operator's reason is never silently dropped.

The two re-anchoring facts are therefore distinguishable without guessing: a tree no build row of this plan's observed cannot have been gated by this plan, and this plan's own observations say whether its build history was green where it last looked.

The exemption's admission condition is exactly those two facts, and this check reads no third one: a re-fire that moves the anchor over an EDITED tree with no build of it is admitted on the same terms as the item-5f re-anchor (stored `done`, no build row of this plan's at the new tree, newest own observations green). That is a limit of what the TIE reads, not of what the store holds: the change-ledger's `kind=change` rows name the step that produced each commit — `deliverable_id` (or `task_id`), and the constant `finalize-commit` for a `6-finalize` commit that names no step — so which commit came from a step's own edit is recorded. A `kind=change` row says nothing about a build's verdict though, so this plan's own green observations remain the boundary this check can defend.

A re-stamp refused this way writes nothing and leaves the recorded anchor unchanged, so the step re-fires on the next resume: re-run the gate and record its row rather than retrying the re-stamp.

Because the check runs before the idempotency comparison, an unchanged re-call on a step whose stored outcome is not `done` is refused rather than reported as an unchanged re-stamp; the record on disk is untouched either way.

**Progress separated from control**:

A yield record carries control and progress on separate channels that must not trade places. Control rides the closed vocabularies — `outcome` (`done` / `skipped` / `loop_back` / `failed`) and `loop_back_target` (`5-execute` / `6-finalize`) — enforced by enumeration at parse time and at the API layer. Progress rides `--display-detail`, free text describing what the step did. A `display_detail` that IS a bare control token restates the outcome instead of documenting progress — the narrative channel is empty while control sits in both — and is refused with `error: display_detail_is_control_token` before anything is persisted, on every phase and every outcome, with no `--force` override. The refusal is what keeps the split structural rather than conventional: a completion marker naming only the step already says how it finished via its outcome suffix, and the detail beside it must say what happened.

**Head-anchor refusal on a `done` outcome**:

A step whose authoritative doc declares `head_dependent: true` MUST supply `--head-at-completion` when recording `--outcome done`. When it does not, the command returns `status: error`, `error: missing_head_at_completion` and **writes nothing**. There is no `--force` override for this branch: `--force` governs outcome conflicts, not the record's own well-formedness.

A SUPPLIED anchor is resolved against the local object store before anything is persisted: when `--head-at-completion` resolves to no commit (`git rev-parse --verify {sha}^{commit}` fails — a fabricated string, a non-commit object, or a leading-`-` option-injection shape), the command returns `status: error`, `error: unknown_head_at_completion` and **writes nothing**. The check is object presence, not ref reachability: a commit object present in the local store passes even when no branch or tag reaches it — reachability from a ref is neither required nor checked. The persisted value is the resolved full-hex commit ID, never the supplied spelling: a symbolic anchor (`HEAD`, a branch name, `HEAD~1`) would otherwise move under the record and break every later delta the record scopes. Presence without resolvability is a fabricated anchor, and a fabricated anchor records a verdict nobody can locate in history — so it is refused rather than persisted, on every `done` outcome, whether the step declares `head_dependent: true`.

The refusal exists because the recorded SHA carries two independent loads, and a missing anchor breaks both silently — the dispatcher's re-entry check has no SHA to compare the live HEAD against, and a step that re-fires across loop-back rounds has no anchor to scope its next round's delta against (`default:functional-review` and `default:code-review` review the delta since that SHA on a delta round). The obligation is declared by [ext-point-finalize-step.md](../extension-api/standards/ext-point-finalize-step.md) § "The fail-closed anchor obligation"; this command is its enforcement point.

**How head-dependence is derived**: through the finalize-step registry's OWN discovery path — `find_implementors()` for the population and `extension_discovery._read_frontmatter_fields` for the fact — so no second frontmatter parser exists to drift from the one the dispatcher and the derivation guard already read. Both the discovered step name and the supplied `--step` are canonicalized before comparison, because discovery names a built-in step `default:{bare}` while callers write the bare canonical key.

**Derivation scope and the warning branch**: the check runs only on `--outcome done`, so no other outcome pays the discovery cost. A step that is simply ABSENT from the finalize-step population resolves to *not head-dependent* and raises nothing — this command records steps for every phase, and a phase-5 step legitimately matches no finalize-step implementor. When the derivation machinery cannot run AT ALL (discovery unavailable, or it discovers no implementors), the record IS written and carries a `warning` field naming the unresolved derivation: an unresolvable derivation must not manufacture an unsubstantiated refusal, but must not pass silently either. The `warning` key is omitted entirely when no warning applies, so the ordinary record keeps its historical shape.

**Review-round tie (finalize review steps)**:

`--outcome done` on the `6-finalize` steps `functional-review` and `code-review` claims that the review closed at `--head-at-completion`. The claim rests on the review's own recorded round: every `review_support validate` answer records its round (kind, the head checked out when it validated, `may_close`, digest of the graded file) under `metadata.criteria_integrity`, and a later round of the same kind replaces it. A record that could not be written is reported in that answer as `round_recorded: false`. The call is refused, and **writes nothing**, unless the recorded round of that kind may close and its head is exactly the claimed one. A first completion, a re-stamp of an existing `done` and a `--force` write are held to the same check. The outcomes `skipped`, `loop_back` and `failed`, and every other step, are not.

| Code | Meaning |
|------|---------|
| `review_round_absent` | no round of that kind is recorded, so no review is known to have run (`recorded_head: none`) |
| `review_round_unreadable` | a record exists but cannot be read — the store or the record is not an object, or its kind, head or `may_close` is missing or malformed — so no round was observed (`recorded_head: unknown`) |
| `review_round_other_head` | the recorded round graded another head, or a head that could not be resolved when it was recorded (`recorded_head: unknown`) |
| `review_round_not_closing` | the recorded round graded the claimed head and may not close the review |

Every refusal carries `claimed_head` and `recorded_head` and names both in `message`. The remedy is the same for all four: run the review at the claimed head. Its round records itself, and a closing one admits the call.

**One route is exempt.** [`loop-back close`](#loop-back-close) records a review step `done` as an operator override, which rests on no closing round. The exemption belongs to that route and not to what a call says: a `mark-step-done` command line that passes the same facts, with or without `--force`, is refused like any other. The check lives in `scripts/_review_round_tie.py`.

**Fused completion emission**:

For a `6-finalize` step, the terminal write emits a `[STEP] (plan-marshall:phase-6-finalize) Completed step: {step} (outcome={done|skipped|loop_back|failed})` work-log line as a side effect of the write (`_cmd_mark_step.py::_emit_completion_marker`). The line carries the outcome because the writer already holds it — a marker naming only the step said that a step finished without saying how, so a reader counting completions had to re-open `status.metadata.phase_steps` to tell a `done` from a `failed` or a `loop_back`. Its shape comes from the shared `_step_completion_marker` module, which binds the three surfaces two different ways. The `--no-completion-log` help text interpolates the same `COMPLETION_MARKER_TEMPLATE` constant the producer formats from, so it cannot describe a line that is not emitted. The audit's read pattern is a *separate* literal in that module (`COMPLETION_MARKER_RE`, whose `(outcome=…)` suffix is deliberately optional so historical lines still count) — co-location alone would not couple it, so a round-trip test (`test/plan-marshall/manage-status/test_step_completion_marker.py`) requires the pattern to recover the same `step` and `outcome` from a line the template actually formats. An edit that moves the emitted shape out from under the audit fails that test. This fuses the operational-log completion marker to the handshake: recording a finalize step's outcome and emitting its completion line are ONE action, so the step-completion invariant and the log line cannot diverge. The emission is scoped to the `6-finalize` phase — every other phase's `mark-step-done` writes no such line, so the marker's population (and the dispatch audit's `completion_count`) is unchanged for them. It rides only a real write: an idempotent no-change re-call emits nothing. `--no-completion-log` suppresses it on the one call that re-stamps an already-emitted outcome (the phase-6-finalize item-5f `head_at_completion` re-stamp), so the line is emitted exactly once per step; a first terminal recording never passes the flag.

**Storage shape**:

```json
status.metadata.phase_steps[{phase}][{step}] = {
  "outcome": "done" | "skipped" | "loop_back" | "failed",
  "display_detail": <string> | null,
  "head_at_completion": <sha> | absent,
  "loop_back_target": "5-execute" | "6-finalize" | absent,
  "facts": {"<key>": "<value>", ...} | absent,
  "firing_count": <int> | absent,
  "prior_firings": [{"outcome": ..., "loop_back_target": ... | absent}, ...] | absent,
  "refire_waiver": {"head": <sha>, "basis": <string>} | absent
}
```

`refire_waiver` is the one key in this shape that `mark-step-done` never writes. It is stamped onto an existing `done` record by [`loop-back close`](#loop-back-close) or [`loop-back waive-refire`](#loop-back-waive-refire) and is described under "Re-fire waiver (`refire_waiver`)" below.

Both the `metadata` and `phase_steps` containers are created on demand. Without `--force`, a non-dict (bare-string) entry is rejected with `error: legacy_string_entry`; `--force` migrates it to the dict shape above and preserves its prior outcome — see conflict semantics below. The `head_at_completion`, `loop_back_target`, and `facts` keys are only present when the corresponding flag was supplied (per the `_build_entry` helper); `loop_back_target` is structurally guaranteed to be present iff `outcome == "loop_back"`.

The `warning` field described under "Head-anchor refusal" is a **response** field only — it reports that head-dependence could not be derived for this call and is never persisted into the stored record.

**Firing history (`firing_count` / `prior_firings`)**:

A step can fire more than once — the ordinary shape for a phase-6-finalize step is `loop_back` → re-fire → `done`. These two keys retain every superseded firing, so a reader can tell a step that succeeded first time from one that looped back twice before succeeding.

- `firing_count` — how many times the step has now fired.
- `prior_firings` — the SUPERSEDED firings in order, oldest first. Each carries its `outcome`, plus its `loop_back_target` when one was set. The trail is **append-only**: an existing entry is never rewritten, only extended.
- `outcome` continues to mean the **LATEST** firing, and keeps its position and meaning exactly. Nothing is nested under a history key and the entry stays a dict — which is what leaves the `phase_steps_complete` handshake hash unperturbed (its capture rejects a bare-string entry, requires `outcome == 'done'`, and hashes only the sorted required step NAMES, never the entry contents).
- Both keys follow the same omit-when-absent convention as `head_at_completion` / `loop_back_target`: they appear only from the **second** firing onward, so a step fired once writes the byte-identical historical record shape.
- An unchanged re-call is idempotent and appends nothing (see the semantics below) — only a write that CHANGES the entry folds the superseded firing into the trail.

**Re-fire waiver (`refire_waiver`)**:

A head-dependent step whose `done` record sits at an older HEAD is re-fired when HEAD advances. `refire_waiver` is the operator's recorded decision that the step is NOT re-fired at one specific HEAD.

- `head` — the HEAD the waiver holds for, as a full commit SHA. A reader honours the waiver only while the live HEAD equals it; at any other HEAD the waiver is void and the step re-fires as it would with no waiver at all.
- The readers are the phase-6-finalize dispatcher's re-entry table (which skips the step) and [`pre_merge_gate merge`](../phase-6-finalize/scripts/pre_merge_gate.py) (whose head binding does not count the step as ungated at its waiver head), and both apply that same equality. No other script reads the key: [`test_refire_waiver_readers.py`](../../../../../test/plan-marshall/manage-status/test_refire_waiver_readers.py) enumerates every script under the bundles that names it, so a third reader fails there until it is classified.
- `basis` — why the re-fire was waived: the operator's rationale, prefixed `operator close of {step}: ` when a close stamped it and `operator waiver: ` when `waive-refire` did.
- The waiver is a **sibling** key. The record's `outcome`, `head_at_completion`, `facts` and firing history are left exactly as they were: the step stays `done` at the anchor it actually completed at, and the waiver says only that its staleness at `head` was accepted. It is never recorded as a `skipped` outcome — the `phase_steps_complete` handshake counts `skipped` on a required step as incomplete, and overwriting the anchor would claim the step ran against a tree it never saw.
- It is written only by `loop-back close` and `loop-back waive-refire`, and only onto a step that already holds a `done` record. A step with any other outcome, or with no record, is refused.
- It does not survive a real re-fire. A `mark-step-done` that changes the record builds the new entry from its own arguments, so the waiver is dropped with the record it answered for. An unchanged, idempotent re-call writes nothing and so leaves it in place.

**Semantics**:
- **Idempotent on identical outcome AND display_detail AND head_at_completion AND loop_back_target AND facts**: If the step already has the requested outcome and all five fields match, no file write occurs, `changed: false` is returned, and NO firing is appended to the trail.
- **Detail / head / loop_back_target / facts update**: If the outcome matches but any of `display_detail`, `head_at_completion`, `loop_back_target`, or `facts` differ, the command updates the entry in place, appends the superseded firing to `prior_firings`, and returns `changed: true`. A re-call that changes ONLY the facts is therefore reported as a change, never silently swallowed.
- **Outcome change — decided by the transition table**: A write that CHANGES a recorded outcome is decided by one table, `_TRANSITIONS_LEGAL_WITHOUT_FORCE` in `scripts/_cmd_mark_step.py`. That table is the single source for which `(recorded, requested)` pairs are legal without `--force`; read the pairs there rather than from a copy in this document. It holds the transitions a retried or re-fired step takes on its ordinary path, so a retry (a stored `failed`) and a re-fire (a stored `loop_back`, or a stored `done` that is re-fired and aborts or loops back) record without the flag. A pair outside the table returns `error: conflict` with the existing outcome surfaced in the response and writes nothing unless `--force` is supplied; the pairs a finalize step can actually reach there are a `skipped` written over a stored `done` and any other outcome written over a stored `skipped`. `--force` admits every transition. Either way the write replaces the stored value (and detail / head / loop_back_target / facts) and appends the superseded firing to the trail. The table governs outcome changes alone: every well-formedness refusal on this command is evaluated before it and is not overridable.
- **Bare-string entry rejection (without `--force`)**: If the existing entry is a bare string rather than a dict and `--force` is NOT supplied, the command returns `error: legacy_string_entry` and refuses to write; the response surfaces the bare string as `existing_outcome`. Only the dict shape above is written.
- **Bare-string migration (with `--force`)**: `--force` migrates the legacy entry to the dict shape and PRESERVES its prior outcome — the bare string becomes the first `prior_firings` item (`{"outcome": "<the bare string>"}`) and `firing_count` is `2`. The bare string is a readable firing (it is the very value the rejection above reports back), so the migration folds it into the trail instead of dropping it; otherwise a migrated record would be indistinguishable from a genuine first firing.

> **Forward reference — `phase_steps_complete` invariant**: Downstream phase skills and verification helpers treat `status.metadata.phase_steps[{phase}]` as the authoritative record of which intra-phase steps have been marked `done` or `skipped`. A phase is considered `phase_steps_complete` when every step in the phase's declared step list has a dict entry with `outcome == 'done'`. The invariant reader rejects bare-string entries. Consumers must not fabricate entries by other means — always go through `mark-step-done`.

**Output — idempotent no-op** (TOON):
```toon
status: success
plan_id: my-feature
phase: 5-execute
step: discovery
outcome: done
display_detail: null
changed: false
```

**Output — state changed** (TOON):
```toon
status: success
plan_id: my-feature
phase: 5-execute
step: discovery
outcome: done
display_detail: Discovered 3 drift candidates across deliverables 2 and 4
changed: true
previous_outcome: null
previous_display_detail: null
```

**Output — state changed with facts** (TOON):
```toon
status: success
plan_id: my-feature
phase: 6-finalize
step: finalize-step-sync-baseline
outcome: done
display_detail: no-op rebase, already current with base
facts:
  action: noop
  upstream_commit_count: 0
  work_performed: true
changed: true
previous_outcome: null
previous_display_detail: null
previous_facts: null
```

**Output — conflict** (TOON):
```toon
status: error
plan_id: my-feature
error: conflict
phase: 5-execute
step: discovery
existing_outcome: skipped
requested_outcome: done
message: Step 'discovery' in phase '5-execute' already marked as 'skipped'; use --force to overwrite with 'done'
```

**Output — missing head anchor on a head-dependent `done`** (TOON, nothing written):
```toon
status: error
plan_id: my-feature
error: missing_head_at_completion
phase: 6-finalize
step: code-review
message: Step 'code-review' declares head_dependent: true, so --head-at-completion is required when --outcome=done. Nothing was written.
```

**Output — unresolved head-dependence derivation** (TOON, record written with a warning):
```toon
status: success
plan_id: my-feature
phase: 6-finalize
step: push
outcome: done
display_detail: pushed 3 commits
changed: true
previous_outcome: null
previous_display_detail: null
warning: find_implementors('plan-marshall:extension-api/standards/ext-point-finalize-step') discovered no finalize-step implementors, so head-dependence could not be derived for any step
```

**Output — malformed fact** (TOON):
```toon
status: error
plan_id: my-feature
error: invalid_fact
phase: 6-finalize
step: finalize-step-sync-baseline
offending_token: work_performed
message: --fact expects KEY=VALUE with a non-empty KEY, got: 'work_performed'
```

**Output — legacy drift** (TOON):
```toon
status: error
plan_id: my-feature
error: legacy_string_entry
phase: 5-execute
step: discovery
existing_outcome: done
requested_outcome: done
message: Step 'discovery' in phase '5-execute' has legacy bare-string storage ('done'); migrate status.metadata.phase_steps to the dict shape {"outcome": ..., "display_detail": ...} before retrying.
```

### assert-step-recorded

Read-only verdict over `status.metadata.phase_steps[{phase}][{step}]`: does a terminal step record exist? The phase-6-finalize dispatcher calls this after every dispatched (Task-agent) step returns, to detect the silent gap where a step returns `status: success` but skips its mandated `mark-step-done` side-effect — the omission that otherwise stays invisible until the `phase_steps_complete` handshake deadlocks the phase transition with no per-step attribution. The verb performs **zero writes** to `status.json`.

A record counts as *recorded* iff a dict entry with a terminal `outcome` in `{done, skipped, loop_back, failed}` is present (a `loop_back` record counts as terminal for guard purposes — the dispatcher re-fires it via the resumable re-entry check). Bare-string legacy entries and missing entries both report `recorded: false`.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status assert-step-recorded \
  --plan-id {plan_id} \
  --phase {phase_name} \
  --step {step_id} \
  [--require-terminal]
```

**Parameters**:
- `--plan-id` (required): Plan identifier
- `--phase` (required): Phase name (e.g., `6-finalize`)
- `--step` (required): Step identifier within the phase
- `--require-terminal` (optional): Escalate a missing terminal record to a `status: error` verdict instead of returning `recorded: false`. Two error branches are distinguished: `step_record_mismatched_key` when the queried step has no record BUT a terminal record exists under a different (near-miss) key in the same phase — the dispatched step recorded under the wrong key; `step_record_missing` when no terminal record exists under any key in the phase. The post-dispatch guard passes this flag so a missing record is a branchable failure verdict rather than a soft boolean.
- `--min-firing-count` (optional, positive integer): Guard against a stale prior-firing record. A matched terminal record counts as recorded only when its `firing_count` reaches this floor (a record without the field counts as firing 1); below the floor the verdict is `step_record_missing` naming `expected_firing_count` vs `observed_firing_count`. The post-dispatch guard passes the pre-dispatch count + 1 on re-fires so a re-fired step that returned without marking cannot hide behind its earlier record. Omit for the legacy existence check. Every success payload carries the observed `firing_count` (`null` when nothing matched).

**Output — recorded** (TOON):
```toon
status: success
plan_id: my-feature
phase: 6-finalize
step: automated-review
recorded: true
outcome: done
```

**Output — not recorded (no `--require-terminal`)** (TOON):
```toon
status: success
plan_id: my-feature
phase: 6-finalize
step: automated-review
recorded: false
outcome: null
```

**Output — missing record under `--require-terminal`** (TOON):
```toon
status: error
plan_id: my-feature
error: step_record_missing
phase: 6-finalize
step: automated-review
recorded: false
outcome: null
finding_type: missing-yield
finding_severity: error
finding_title: Missing yield: step 'automated-review' in phase '6-finalize' returned without a terminal record
finding_detail: status.metadata.phase_steps[6-finalize] has no terminal record for step 'automated-review'
message: No terminal record for step 'automated-review' in phase '6-finalize': the dispatched step returned without recording a mark-step-done outcome (expected one of ['done', 'skipped', 'loop_back', 'failed']).
```

The `finding_*` fields make the absent yield fileable: instead of merely logging the error, the dispatcher files them to the Q-Gate findings store so a missing yield surfaces as a finding, never as silence. Exit code stays `0` — the guard branches on the TOON `error` field. The filing call is exact — `qgate add --type` has no `missing-yield` member, so the dispatcher maps the verdict into the accepted vocabulary rather than passing the finding type through verbatim (which the parser rejects):

```bash
python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings qgate add \
  --plan-id {plan_id} --phase {phase} --source qgate --type triage \
  --title "{finding_title}" --detail "{finding_detail}" \
  --severity {finding_severity} --rule missing-yield \
  --component "plan-marshall:phase-6-finalize"
```

`--type triage` (the verdict is a triage event: the operator dispositions it between finalize boundaries), `--rule missing-yield` (preserves the discriminator the `--type` enum cannot carry), `--severity` forwarded from `finding_severity`, `--title`/`--detail` verbatim from `finding_title`/`finding_detail`. The same mapping applies to the stale-firing `step_record_missing` variant, whose `finding_*` fields carry the expected-vs-observed firing counts.

**Output — mismatched key under `--require-terminal`** (TOON): the queried step has no record, but a terminal record exists under a near-miss key in the same phase.
```toon
status: error
plan_id: my-feature
error: step_record_mismatched_key
phase: 6-finalize
step: plan-marshall:plan-retrospective
recorded: false
outcome: null
orphan_key: plan-retrospective
orphan_outcome: done
message: No terminal record for step 'plan-marshall:plan-retrospective' in phase '6-finalize', but a terminal record exists under the near-miss key 'plan-retrospective' (outcome 'done'). The dispatched step recorded its mark-step-done outcome under the wrong key — expected the queried step name 'plan-marshall:plan-retrospective'.
```

#### Canonical step-key contract (shared resolver)

`mark-step-done` (write) and `assert-step-recorded` (read) both route the `--step` value through the single shared resolver `canonicalize_step_key` (`script-shared/scripts/_step_key_canonical.py`) BEFORE touching `status.metadata.phase_steps`. The resolver reconciles a step id to the same canonical (bare) manifest key: it maps a promoted built-in-equivalent bundle id via `PROMOTED_BUILTIN_STEP_IDS` (`plan-marshall:automatic-review` → `automatic-review`), strips a leading `default:` prefix (`default:push` → `push`), and preserves `project:` / other `bundle:skill` ids verbatim; it is idempotent on already-canonical input.

Because the write key and read key are computed identically, the record/assert keys reconcile to the manifest `step_id` regardless of which spelling each caller used: a step recorded via `mark-step-done` with one variant (`default:push`) is resolved as a canonical MATCH by `assert-step-recorded` queried with the other variant (`push`) — `recorded: true`, no `step_record_mismatched_key`. The same resolver is consumed by `manage-execution-manifest`'s `record-step` handler and every manifest-bundle boundary-normalization call site, so execution-log keys, phase-step keys, and the manifest `step_id` all agree. The `step_record_mismatched_key` verdict is now reserved for a genuine mismatch — a typographic near-miss orphan (edit-distance) that is not a canonical variant — which stays the fail-loud verdict.

### merge-authorization

Bind a merge-gate authorization to the HEAD it was granted against AND to the gap class it was granted over, then refuse it once either stops matching. The record lives in `status.metadata.merge_authorizations`, keyed by authorization `kind`, beside the `phase_steps` map. It is deliberately **not** a `phase_steps` entry: those keys are the finalize step roster and feed the `phase_steps_complete` handshake, and the host step `default:branch-cleanup` correctly declares no `head_dependent` fact because it records an action performed rather than a HEAD-dependent verdict.

The authorization population — which kinds exist, which are bound by `grant`, which gap class each authorizes, and where each grant site lives — is declared by the **Merge-Authorization Roster** in [`phase-6-finalize/standards/branch-cleanup.md`](../phase-6-finalize/standards/branch-cleanup.md), not by this parser. `--kind` and `--gap-class` accept any non-empty token so a mechanism added to the roster later needs no parser change.

**Two conditions, not one.** HEAD-binding answers "is this ruling still bound to the tree in hand"; the gap class answers "was this ruling given over the gap I am reporting". Both are required, because several kinds are granted at sites that run BEFORE a given gate, at the SAME HEAD, over a DIFFERENT gap — so a consumer routing on HEAD-validity alone would find a valid record on essentially every merge and skip its own gate universally. See the roster's § "Gap classes — why HEAD-binding alone is not authorization".

#### merge-authorization grant

Persist a HEAD-bound, gap-class-bound authorization record. A re-grant at a new HEAD **overwrites** the record — that overwrite IS the sanctioned re-seek, so there is no revoke verb.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status merge-authorization grant \
  --plan-id {plan_id} \
  --kind {kind} \
  --head {sha} \
  --gap-class {gap_class} \
  --granted-over {gap_description} \
  --reason {reason} \
  [--covered-finding-ids {id1,id2}] \
  [--operator-answer {selected_option} --override-label {override_option}]
```

**Parameters**:
- `--plan-id` (required): Plan identifier
- `--kind` (required): Authorization kind, as declared by the Merge-Authorization Roster (e.g., `barrier-ask-override`, `pre-merge-consent`, `red-ci-override`, `rereview-timeout-override`)
- `--head` (required): Git SHA the authorization is granted against
- `--gap-class` (required): The gap class this ruling authorizes past — the machine token naming WHICH gate the operator was answering (e.g., `review-barrier-gap`, `merge-action`, `red-ci-gate`, `rereview-timeout`). Each roster row declares the token its site must pass, via that row's `authorizes:` claim.
- `--granted-over` (required): What the authorization was granted over — the gap as the granting site saw it (e.g., the pending count and the `unproven_bots` list). Persisted verbatim so a later reader can re-evaluate the ruling against a later delta. This is the free-prose companion to `--gap-class`: prose for a human, token for routing. Routing never reads it.
- `--reason` (required): The operator's (or policy's) stated reason
- `--covered-finding-ids` (optional, comma-separated): the foreign finding ids this ruling covers. A `review-barrier-gap` grant made over a plan whose store holds unanswered findings filed for another pull request MUST name every one of them: the pre-merge barrier reports that set and requires the grant to cover it, so a grant that names fewer ids is inadmissible and names the uncovered ones. Persisted as `covered_finding_ids` on the record.
- `--operator-answer` / `--override-label` (required for `--kind barrier-ask-override`; optional otherwise): the answer the operator gave, VERBATIM, and the override option label they were offered. A `barrier-ask-override` grant is refused with `error: operator_answer_required` when neither is supplied, and with `error: operator_answer_not_the_override_option` when the answer is not the label (compared after whitespace/case normalisation). This is what makes the record an authorization for a SELECTION rather than for whatever free text arrived: "try now" or "wait another round" can never be minted into one. Both values are persisted on the record as `operator_answer` / `override_label`.

**Output** (TOON):
```toon
status: success
plan_id: my-feature
kind: barrier-ask-override
head: 76c7200b6
gap_class: review-barrier-gap
granted_over: 2 unhandled, unproven_bots=coderabbit
reason: operator accepted the gap
granted_at: "2026-01-15T14:30:00Z"
```

`previous_head` is additionally reported when the grant overwrote a record already held under the same `kind`.

#### merge-authorization check

Return every authorization record with its HEAD verdict AND its admissibility for the gap class the caller is reporting. There is deliberately **no `--kind` flag**: the caller asks one question — "is there an admissible authorization for the gap I am reporting" — and a per-kind filter would let one valid authorization mask a lapsed sibling.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status merge-authorization check \
  --plan-id {plan_id} \
  --head {sha} \
  --gap-class {gap_class} \
  [--require-covered-finding-ids {id1,id2}]
```

**Parameters**:
- `--plan-id` (required): Plan identifier
- `--head` (required): The HEAD the caller is about to merge
- `--gap-class` (required): The gap class the CALLER is reporting. Required rather than optional, so no caller can fall back to routing on HEAD-validity alone.
- `--require-covered-finding-ids` (optional, comma-separated): the foreign finding ids the caller is reporting as unanswered. A record is admissible only when its `covered_finding_ids` holds EVERY one of them; the ids it leaves out are reported per record as `uncovered_finding_ids` and at the top level, so a grant over some other gap's ids cannot admit a merge. Omitted or empty keeps the class-only reading, and `required_finding_ids` echoes the parsed set.

Per record the HEAD verdict is `valid` when `record.head` equals `--head`, and `lapsed` otherwise. Per record `admissible` is `true` only when the verdict is `valid`, `record.gap_class` equals `--gap-class`, AND — when `--require-covered-finding-ids` names a set — `record.covered_finding_ids` covers every one of them. Both are **fail-closed**: a malformed record and a record from a superseded HEAD both resolve to `lapsed`, a record carrying no `gap_class` matches no class, and an empty store returns `any_authorized: false` / `any_admissible: false` with empty lists — `absent` is never collapsed into `valid`.

**Admissibility narrows the ROUTING, never the REPORT.** A `valid` record granted over a different gap stays in `authorized_kinds` (it really is bound to this tree) and is additionally listed in `inadmissible_kinds`, and a lapsed sibling still appears in `lapsed_kinds`. Nothing is filtered out, so a caller can always name exactly which ruling expired and which one is live but covers a different gap.

#### Unattended consent prompt distinction

An unattended-order consent prompt renders with the distinct header
`Merge Authorization — Unattended Order` and the machine prefix
`[UNATTENDED-CONSENT gap-class={gap_class} head={head} kind={kind}]` naming
the gap class and HEAD it authorizes (see
`format_unattended_consent_prompt` in `_cmd_merge_authorization.py`). The
wording is visually distinct from a blocking-question prompt; grant/check
verdicts and gap-class routing are unchanged. The formatter is a pure
rendering helper: neither `merge-authorization grant` nor
`merge-authorization check` calls it, and no `manage-status` verb emits this
prompt text.

**Output** (TOON):
```toon
status: success
plan_id: my-feature
head: 76c7200b6
gap_class: review-barrier-gap
any_authorized: true
any_admissible: false
authorized_kinds[1]:
  - pre-merge-consent
lapsed_kinds[1]:
  - barrier-ask-override
admissible_kinds[0]:
inadmissible_kinds[1]:
  - pre-merge-consent
records[2]{kind,head,verdict,gap_class,admissible,granted_over,reason,granted_at}:
  barrier-ask-override,d4f1a02c9,lapsed,review-barrier-gap,false,2 unhandled unproven_bots=coderabbit,operator accepted the gap,2026-01-15T14:30:00Z
  pre-merge-consent,76c7200b6,valid,merge-action,false,operator confirmed merge of PR #42 at this HEAD,operator selected 'Yes merge',2026-01-15T14:41:00Z
```

### halt

The persisted **halt state** of a phase step: why a step stopped, and — for a stop that hands the decision to the operator — whether that decision has been made. The store lives in `status.metadata.halts`, keyed by phase and then by step, beside `phase_steps` and `merge_authorizations`. It is deliberately **not** a `phase_steps` entry: `phase_steps` is the roster the `phase_steps_complete` handshake counts, and a halt is not a completion — writing one there would make a stopped step look terminally fired.

**Storage shape**:

```json
status.metadata.halts[{phase}][{step}] = {
  "outcome": "failed" | "halted",
  "reason": "<why the step stopped>",
  "escalate_ask": true | false,
  "recorded_at": "<iso-8601 UTC>",
  "options": ["<option label>", "..."],
  "answer": null | {"selected": "<offered option label>", "answered_at": "<iso-8601 UTC>",
                    "answered_by": "main" | "leaf" | "unknown",
                    "consumed": null | {"refused": "<refusal code>", "worktree_sha": "<tree or null>"}}
}
```

`options` is present only on an escalated halt. Every read and write canonicalizes the step key through the shared resolver `mark-step-done` uses, so a halt recorded under one spelling is found by the other. A stored entry that is not a mapping reads as **unreadable**, never as "no halt" — the two are different facts, and only the second may admit a resolution.

`answered_by` names the dispatch context that answered the escalation, declared from the platform-runtime seam. The seam exposes no dispatch-context value for a script call and cannot distinguish a dispatched leaf from the main context (its `runtime-info` reports harness/model/effort and no dispatch context; the only sub-agent identity reader reads a Claude PreToolUse hook payload a script call never carries), so `halt answer` records `unknown` — never a guess of `main`. The resolution gate refuses a recorded `leaf` answer with `error: halt_answer_leaf_sourced` and an unreadable context with `error: halt_answer_context_unreadable`; an `unknown` context — the seam's declared value, or an answer recorded before the field existed, which reads as `unknown`, never as `main` — is admitted with a warning that the gate cannot enforce that the answer came from the operator rather than a leaf. The landing audit reads the same field and flags a `leaf` answer as refused and an `unknown` (or legacy) answer as unenforceable rather than authenticated operator consent.

`outcome` is a two-value vocabulary of its own, deliberately narrower than the `mark-step-done` outcomes: `failed` means the step ended without a completion and produced a phase-steps record, while `halted` means it stopped without recording any outcome (an `escalate_ask` return, a harness cancellation). `halted` is not a `mark-step-done` outcome and is refused there.

**Two writers, one shape.** `halt record` is the explicit writer. `mark-step-done --outcome failed` is the other: the finalize roster counts that outcome as a halt, so the handler stamps a non-escalating halt beside the phase-steps record whenever the step holds none. An existing halt always wins — an unanswered escalation is the operator's to resolve, and no failure overwrites it.

**Operations**:

- `record` — written by a dispatch guard or a step gate. Required: `--phase`, `--step`, `--outcome`, `--reason` (non-empty — a halt nobody can explain is indistinguishable from an ordinary skip). `--escalate-ask` marks a stop that hands the decision to the operator and REQUIRES at least one `--option` (the offered labels are what makes the answer checkable); `--option` without `--escalate-ask` is refused. A new record **replaces** the previous one, except that an existing halt whose escalation is still unanswered is protected: it is refused with `escalation_open` unless `--replace-escalation` is passed, because replacing it would erase a decision the operator has not made yet.
- `answer` — records the option the operator selected on an escalated halt, matched against the recorded `options` (case- and whitespace-insensitive only; a paraphrase is refused with `selected_not_offered`, and a record that claims an escalation but offers no labels is refused with `options_missing`), and records `answered_by` as the platform-runtime seam's declared value (`unknown` while the seam cannot distinguish a leaf from the main context). This is the only writer of `answer`, and it refuses a halt that does not exist (`no_halt_record`), one that raised no escalation (`no_escalation`), and one that cannot be read (`halt_unreadable`): an answer to a question nobody asked would record consent nobody gave.
- `read` — read-only. With `--phase` and `--step` it reports that record, `recorded`, `unreadable`, and `escalation_unanswered`; with neither it reports every record in the plan, plus `unreadable_phases[]` naming any phase entry it could not parse — a skipped entry would make a corrupt store read as an empty one.

**The unanswered escalation is a gate, not a note.** A halt whose `escalate_ask` is true and whose `answer` is null is an operator decision that has not been made. `mark-step-done` reads that state and refuses a `done` or `skipped` resolution with `error: escalation_unanswered` — writing nothing — until `halt answer` records the selection; an unreadable halt record refuses the same resolution with `error: halt_unreadable`. A recorded answer's source is gated the same way: a `leaf`-sourced answer is refused as `halt_answer_leaf_sourced`, an unreadable `answered_by` context as `halt_answer_context_unreadable`, and an `unknown` context (including one recorded before the field existed) is admitted with a warning that the platform-runtime seam cannot distinguish a leaf from the main context, so the gate cannot enforce the answer's source. `failed` and `loop_back` stay writable, because they record further trouble rather than a completion claim. There is no `--force` override: `--force` governs outcome conflicts, not authority to resolve an operator's decision.

**Consumers.** The continuation decision over this state — which continuations a halt admits, and the closed set that names them — is `plan-marshall:phase-6-finalize:halt_continuation check`, declared in `phase-6-finalize/SKILL.md` § "Halt continuation roster". This skill owns the state and its one write-boundary refusal; the roster that reads it lives there.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt record \
  --plan-id {plan_id} --phase {phase} --step {step} --outcome {failed|halted} \
  --reason "{why the step stopped}" [--escalate-ask --option "OPTION LABEL" ...]
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt answer \
  --plan-id {plan_id} --phase {phase} --step {step} --selected "{option label}"
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt read \
  --plan-id {plan_id} [--phase {phase} --step {step}]
```

**Output — record** (TOON):
```toon
status: success
plan_id: my-feature
phase: 6-finalize
step: create-pr
halted: true
outcome: failed
reason: post-dispatch guard: step returned without a terminal record
escalate_ask: false
recorded_at: 2026-01-15T14:30:00Z
```

**Output — resolution refused over an unanswered escalation** (TOON, from `mark-step-done`):
```toon
status: error
plan_id: my-feature
error: escalation_unanswered
phase: 6-finalize
step: automatic-review
requested_outcome: done
halt_outcome: halted
halt_reason: "escalate_ask{reason: re_review_timeout}"
message: Step 'automatic-review' in phase '6-finalize' halted with an operator escalation ('halted': 'escalate_ask{reason: re_review_timeout}') and no operator answer is recorded, so the 'done' resolution was refused and nothing was written. Ask the operator, record the selected option with `manage-status halt answer --phase 6-finalize --step automatic-review --selected "<option>"`, then record the outcome.
```

### loop-back

Budget finalize loop-back rounds **per requesting source and cause**. Every source that can request a loop-back — a finalize step, or the dispatcher-owned unified triage — spends rounds from its own count, so one source exhausting its rounds cannot starve another of rounds it never used. Within one source the CAUSE selects the count: a `fix` round spends the fix-and-recheck budget, an `await` round spends the separate wait budget at the `{source}#await` key. The store lives in `status.metadata.loop_back_budgets`, keyed by budget key, beside the `phase_steps` and `merge_authorizations` maps.

**Storage shape**:

```json
status.metadata.loop_back_budgets[{budget_key}] = {
  "spent": <int>,
  "granted": <int>,
  "grants": [
    {
      "rounds": <int>,
      "reason": <string>,
      "granted_by": <string>,
      "granted_at": <UTC ISO-8601>,
      "spent_at_grant": <int>
    }, ...
  ] | absent
}
```

`{budget_key}` is `{source}` for a fix-and-recheck round and `{source}#await` for a round that only waits on an external quota, so one source holds two independent counts.

`spent` is how many rounds the budget key has been admitted for. `granted` is how many rounds beyond the configured ceiling it has been given. A budget key with no entry has spent nothing and been granted nothing, and the entry is created by the first admission or the first grant. `grants` holds one record per `loop-back grant` call, oldest first, and is absent until a round has been granted; `granted` is the sum of the `rounds` those records carry.

**The retired scalar is never read.** A `status.json` that still carries `metadata.loop_back_iteration` is treated as carrying no budget: the scalar is attributed to no source, and every source starts at zero.

#### loop-back admit

The admission gate. Admits the source's next round when `spent + 1 <= ceiling + granted`, and persists the increment in the same call — the decision and the write cannot come apart. A refusal writes nothing.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back admit \
  --plan-id {plan_id} \
  --source {source} \
  --ceiling {ceiling} \
  [--cause {fix|await}]
```

**Parameters**:
- `--plan-id` (required): Plan identifier
- `--source` (required): The requesting source whose budget is spent — the finalize `step_ref` that recorded the `loop_back` outcome, or the fixed name the dispatcher passes for its own unified triage. Any non-empty token is accepted and none is checked against the step roster, so a mistyped source gets a budget of its own. The reserved `#` delimiter is refused (`invalid_source`), because it introduces the wait-budget key.
- `--ceiling` (required, non-negative integer): The configured number of rounds the source may spend for this cause — `plan.phase-6-finalize.max_iterations` for a `fix` round, `plan.phase-6-finalize.max_wait_iterations` for an `await` round
- `--cause` (optional; `fix` or `await`; default `fix`): What the round is FOR, and therefore which budget key it spends. `fix` spends the source's own count at `loop_back_budgets[{source}]`; `await` — a round that only waits on an external quota — spends the source's separate WAIT count at `loop_back_budgets[{source}#await]`. An omitted cause reads as `fix`, so every caller that predates the cause keeps its budget, and a value outside the two is refused with `invalid_cause` and nothing written.

**Return fields**:

| Field | Meaning |
|-------|---------|
| `admitted` | `true` when the round was admitted and the increment persisted; `false` when it was refused and nothing was written |
| `source` | The BUDGET KEY the verdict applies to, echoed — the source itself for a `fix` round, `{source}#await` for a wait round |
| `cause` | The cause the round was admitted against, echoed |
| `iteration` | The round the call decided on — `spent + 1` for that budget key. On an admission it is the round now spent; on a refusal it is the round that was requested and not given |
| `effective_ceiling` | `ceiling + granted` — the bound `iteration` was compared against |
| `ceiling` | The configured ceiling, echoed |
| `granted` | The rounds beyond the configured ceiling this source holds for this cause |

Both verdicts exit `0` with `status: success` — branch on `admitted`, never on the exit code.

**Output — admitted** (TOON):
```toon
status: success
plan_id: my-feature
admitted: true
source: automatic-review
iteration: 2
effective_ceiling: 3
ceiling: 3
granted: 0
```

**Output — refused** (TOON, nothing written):
```toon
status: success
plan_id: my-feature
admitted: false
source: automatic-review
iteration: 4
effective_ceiling: 3
ceiling: 3
granted: 0
```

A store the verb cannot interpret — `loop_back_budgets` that is not a map, a source entry that is not a record, a `spent` / `granted` value that is not a non-negative integer, or a `grants` value that is not a list — returns `error: invalid_budget_store` and writes nothing. It is not read as an empty budget, because that would hand the source rounds it may already have spent. `loop-back grant` refuses the same store on the same terms.

#### loop-back grant

Add rounds to one named source's budget and record who granted them and why. **This verb is one of the two sanctioned ways past a ceiling refusal** — it buys the source another round; [`loop-back close`](#loop-back-close) is the other, and ends the loop instead. A refused `admit` is answered by one of the two, never by editing `loop_back_budgets` through `metadata --set`: a metadata write leaves no record of who extended the budget or why, and a grant leaves both.

⛔ **Name the same `--cause` the refused `admit` named.** A grant extends one of the source's two budgets; extending the other leaves the refusal standing and spends the grant on rounds nobody was waiting for.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back grant \
  --plan-id {plan_id} \
  --source {source} \
  --reason {reason} \
  [--rounds {rounds}] \
  [--cause {fix|await}] \
  [--granted-by {granted_by}]
```

**Parameters**:
- `--plan-id` (required): Plan identifier
- `--source` (required): The ORIGINAL requesting source whose budget is extended — the token passed to `admit` (the `step_ref`, or the triage's fixed name), NOT the `source` field that call returned. `admit` returns the budget key (`{source}#await` for a wait round); re-passing that key with `--cause await` would append the suffix twice and extend a budget nobody was refused on. A grant to one budget never admits another.
- `--reason` (required): Why the rounds are granted. Persisted on the grant record. A blank reason is refused with `blank_reason` and nothing is written.
- `--rounds` (optional, integer of at least one; default `1`): How many rounds to add to the source's `granted` total for this cause. A value below one is refused with `invalid_rounds` and nothing is written.
- `--cause` (optional; `fix` or `await`; default `fix`): Which of the source's two budgets the grant extends — `fix` for `loop_back_budgets[{source}]`, `await` for `loop_back_budgets[{source}#await]`. A value outside the two is refused with `invalid_cause` and nothing is written.
- `--granted-by` (optional; default `operator`): Who granted the rounds. Persisted on the grant record.

Each call adds `--rounds` to the source's `granted` total and appends one record to its `grants` list:

| Record field | Meaning |
|--------------|---------|
| `rounds` | The rounds this grant added |
| `reason` | The stated reason, with surrounding whitespace removed |
| `granted_by` | Who granted the rounds |
| `granted_at` | When the grant was recorded, as a UTC ISO-8601 instant |
| `spent_at_grant` | The source's `spent` value when the grant was recorded — how far past its configured ceiling the source was being let |

The grant changes `granted` only. It does not admit a round: the next `loop-back admit` for the same source does, against the raised `effective_ceiling`.

**Decision-log line.** Once the grant is persisted, the verb writes one line to the plan's `decision.log` naming the source, the rounds, the reason and `granted_by`:

```text
(plan-marshall:manage-status:loop-back-grant) Granted {rounds} loop-back round(s) to {source}: {reason} (granted_by={granted_by})
```

The line is written after the grant and cannot undo it. A line that could not be written leaves the grant in place and the call still returns `status: success`; the return says which happened:

- `decision_logged: true` — the line was written.
- `decision_logged: false` — the grant is persisted but the line is not. `decision_log_error` carries why. The grant record in `loop_back_budgets` still holds every fact the line would have carried.

A refused grant writes no line, and its error return carries no `decision_logged` field.

**Output** (TOON):
```toon
status: success
plan_id: my-feature
source: automatic-review
rounds: 1
granted: 1
spent: 3
reason: one more review round for the last fix
granted_by: operator
granted_at: "2026-01-15T14:30:00Z"
grant_count: 1
decision_logged: true
```

**Output — blank reason** (TOON, nothing written):
```toon
status: error
plan_id: my-feature
error: blank_reason
source: automatic-review
message: --reason must state why the rounds are granted; a blank reason is refused. Nothing was written.
```

#### loop-back close

Close a `6-finalize` step on named residual findings, recorded as an **operator override**. Where `grant` extends a source's budget so the loop can run another round, `close` ends the loop: the operator decides the remaining findings are acceptable and the step is recorded `done` on that decision. It reads and writes no budget.

The close is recorded so it can never be mistaken for a close the step reached itself. A step that closes on its own verifier records `may_close=yes` / `acceptance=accepted`; an operator close records `may_close=operator_override` / `acceptance=operator_override`. That pair of facts, not the `done` outcome, is what tells the two apart.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back close \
  --plan-id {plan_id} \
  --step {step} \
  --head {full_sha} \
  --rationale {rationale} \
  [--accept {hash_id}]... \
  [--waive-refire {step}]...
```

**Parameters**:
- `--plan-id` (required): Plan identifier
- `--step` (required): The `6-finalize` step being closed — a member of the composed manifest `phase_6.steps` roster
- `--head` (required): The closing HEAD as a **full** commit SHA, resolved with `git rev-parse HEAD`. An abbreviation is refused with `invalid_head`: a re-fire waiver is honoured by comparing this value for equality against the live HEAD, and an abbreviation never equals it.
- `--rationale` (required): The operator's reason for closing on these findings. A blank rationale is refused with `blank_rationale`.
- `--accept` (optional, repeatable): Hash id of a pending `6-finalize` Q-Gate finding the operator accepts. A close with no `--accept` closes the step on no residual finding at all.
- `--waive-refire` (optional, repeatable): A head-dependent step whose re-fire at `--head` is waived. It must be a step other than `--step` that already holds a `done` record.

**Everything is validated before the first write.** A blank rationale, a `--head` that is not a full SHA, a `--waive-refire` step with no `done` record (`step_not_waivable`), or an `--accept` hash id that is not a pending finding of the `6-finalize` Q-Gate store (`finding_not_pending`) refuses the call, and nothing is written — no step record, no finding resolution, no waiver.

**Order of work**, once validation has passed:

1. The step is recorded `done` through the same write `mark-step-done` performs, with `--head` as its `head_at_completion`, the display detail `operator close: {N} finding(s) accepted`, and the facts `may_close=operator_override`, `acceptance=operator_override`, `work_performed=true`. No `--force` is applied: a step whose stored outcome is `skipped` is refused by the transition table, and the refusal is returned as `step_not_recorded` with nothing written.
2. When the closed step is `functional-review`, the closing HEAD is appended to `metadata.functional_review_override_heads`. The close is that key's owning writer (a generic `metadata --set` / `--set --append` naming it is refused); the append is idempotent, so a head already on the list is not added twice.
3. Exactly the named findings are resolved `accepted`, each with the rationale as its resolution detail. No other finding is touched.
4. The step's own pending **state findings** are resolved `accepted`, citing the closing HEAD. They are selected by rule key through `manage-findings qgate resolve-by-rule`, and the key is derived from the step name as `{step}-state` — the state findings of `code-review` carry `code-review-state`. A step that files no state findings has none under that key, and the resolution reaches nothing.
5. Each `--waive-refire` step's `done` record gains `refire_waiver = {head, basis}` — see "Re-fire waiver (`refire_waiver`)" under [mark-step-done](#mark-step-done).

**Return fields**:

| Field | Meaning |
|-------|---------|
| `step` | The step that was closed, as its canonical key |
| `outcome` | Always `done` |
| `head` | The closing HEAD recorded as the step's `head_at_completion` and as each waiver's `head` |
| `may_close` / `acceptance` | Both `operator_override` — the facts recorded on the step |
| `rationale` | The rationale, with surrounding whitespace removed |
| `accepted_count` / `accepted` | How many named findings were resolved `accepted`, and their hash ids |
| `state_rule` | The rule key the step's state findings were resolved by |
| `state_findings_resolved` | How many pending state findings that key reached |
| `waived_steps` | The steps whose `done` record now carries the waiver |
| `override_head_recorded` | Whether this close appended its head to `functional_review_override_heads` (`false` for a non-functional-review step or an already-present head) |
| `override_head_error` | Present when the append could not be written: the close is reported `close_incomplete` rather than a silent success |

**Output** (TOON):
```toon
status: success
plan_id: my-feature
step: code-review
outcome: done
head: 76c7200b6f1d2c3a4b5e6f708192a3b4c5d6e7f8
may_close: operator_override
acceptance: operator_override
rationale: operator accepted the two residual findings
accepted_count: 2
accepted[2]:
  - a3f2c1
  - b4e3d2
state_rule: code-review-state
state_findings_resolved: 1
waived_steps[1]:
  - pre-push-quality-gate
```

**Output — a named finding is not pending** (TOON, nothing written):
```toon
status: error
plan_id: my-feature
error: finding_not_pending
step: code-review
message: "Each --accept hash id must name a pending finding of the 6-finalize Q-Gate store; these do not: b4e3d2. Nothing was written."
not_pending[1]:
  - b4e3d2
```

A failure after step 1 is not a refusal, because the step is by then recorded `done`. It returns `error: close_incomplete` carrying the same fields as a success plus `not_accepted`, `state_error` and `waiver_refusals`, so the caller can see exactly which part of the close did not land. A finding already resolved is no longer pending — drop it from `--accept` on a re-run.

#### loop-back waive-refire

Record the operator's re-fire waiver on completed `6-finalize` steps, and close nothing.

**When to use it instead of a close.** `close` ends a step on residual findings at the head the step was validated at, and refuses any other head with `close_head_not_validated`. Use `waive-refire` when the steps are already `done`, HEAD has moved since, and the operator decides they need not run again at the new head. That is the state [`pre_merge_gate merge`](../phase-6-finalize/scripts/pre_merge_gate.py) refuses with `merge_candidate_not_gated`, and its message prints the calls below with every value but the rationale filled in.

⛔ A waiver is the operator's decision. The verb reads it from the [`halt`](#halt) record of the `branch-cleanup` step, never from the run's judgement that a change looks harmless. Three calls record it, in this order:

1. Record the question. Its one option names the steps and the full head: `Waive the re-run of {step}, {step} at {full_sha}`, with the steps sorted.

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt record \
     --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --outcome halted \
     --reason 'merge_candidate_not_gated' --escalate-ask --option '{label}'
   ```

2. Ask the operator, offering that option. When the operator selects it, record the answer:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt answer \
     --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --selected '{label}'
   ```

3. Record the waiver:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back waive-refire \
     --plan-id {plan_id} \
     --step {step} [--step {step}]... \
     --head {full_sha} \
     --rationale '{rationale}'
   ```

When the operator decides against the waiver, record no answer. Close the question with `halt record --outcome halted --replace-escalation` and the operator's decision as its `--reason`, because an open question blocks the step's later `done`.

When `halt record` answers `escalation_open`, a question is already open on that halt; `halt read` shows its option. If it is the option above, skip the first call and ask the operator. If it names another head or other steps, an answer to it cannot admit this waiver: show the operator that question and the new one, and on their instruction repeat the call with `--replace-escalation`.

**The answer holds for exactly what it names.** The verb builds the option from its own `--step` and `--head` values and compares it with the recorded selection. The order of the steps does not matter. A list with one step more or one step fewer, or another head, is a different question. An answer whose source is `unknown` is admitted with a `warning`, on the terms [`halt`](#halt) states for `answered_by`.

**Parameters**:
- `--plan-id` (required): Plan identifier
- `--step` (required, repeatable): A `6-finalize` step whose re-fire is waived. Each must hold a `done` record.
- `--head` (required): The current HEAD of the plan's worktree as a **full** commit SHA. For a plan with no worktree it is the HEAD of the checkout the call runs in.
- `--rationale` (required): The operator's reason. It is persisted in the waiver's `basis`. A blank value and a placeholder left as printed (`{rationale}`) are refused.

Each named step's `done` record gains the waiver described under "Re-fire waiver (`refire_waiver`)" in [mark-step-done](#mark-step-done), and nothing else changes: no finding is resolved, no outcome changes, and no `head_at_completion` moves. The next commit voids the waiver, and a new head needs a new answer.

**The list is waived whole or not at all.** Every input is validated before the write, and the steps are checked again under the status guard. A refusal carries `steps`, an empty `waived_steps` and one of these codes; [Error Responses](#error-responses) states each cause: `invalid_argument`, `blank_rationale`, `placeholder_rationale`, `invalid_head`, `step_not_waivable`, `worktree_head_unreadable`, `head_not_current`, `halt_unreadable`, `waiver_answer_required`, `halt_answer_leaf_sourced`, `halt_answer_context_unreadable`, `waiver_answer_mismatch`, `waiver_not_recorded`.

**Return fields**:

| Field | Meaning |
|-------|---------|
| `waived_steps` | The steps whose `done` record carries the waiver, as canonical keys |
| `head` / `basis` | The values stamped on each waiver |
| `changed` | `false` when every named step already carried this exact waiver; nothing is written or logged then |
| `decision_logged` | Present when `changed` is `true`: whether the decision-log line naming the steps, the head and the rationale was written |
| `decision_log_error` | Present when that line was not written; the waiver stays in place |
| `warning` | Present when the recorded answer's source is `unknown`: the gate cannot enforce that the operator gave it |

**Output** (TOON):
```toon
status: success
plan_id: my-feature
waived_steps[2]:
  - code-review
  - functional-review
head: 76c7200b6f1d2c3a4b5e6f708192a3b4c5d6e7f8
basis: "operator waiver: the last commit only rewords a comment"
changed: true
warning: "the recorded halt answer has answered_by=unknown: the platform-runtime seam cannot distinguish a leaf from the main context, so this gate cannot enforce that the answer came from the operator"
decision_logged: true
```

### get-context

Get combined status context (phase, progress, metadata) in one call.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status get-context \
  --plan-id {plan_id}
```

**Output** (TOON):
```toon
status: success
plan_id: my-feature
title: My Feature
current_phase: 2-refine
total_phases: 6
completed_phases: 1
change_type: feature
resolved_from: current
```

**Note**: All metadata fields are promoted to top level for convenience (flattened from `metadata` object). The fields shown depend on what has been set via `metadata --set`. `resolved_from` (and `resolved_checkout`) are merged AFTER that flattening, so a metadata field sharing either name cannot shadow the read's provenance — see [Sibling-worktree resolution](#sibling-worktree-resolution-read-verbs-only).

### get-worktree-path

Resolve the persisted worktree path for a plan from `status.metadata`.
Allows callers (build wrappers, `git-workflow`, phase-entry assertions)
to look up the active worktree by `--plan-id` alone — without
re-deriving the path from filesystem layout, and without taking a
`--project-dir` argument.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status get-worktree-path \
  --plan-id {plan_id}
```

**Parameters**:
- `--plan-id` (required): Plan identifier

**Behavior** (tri-state, discriminated by `worktree_state`):
- When `metadata.use_worktree == false` (or metadata is absent) → `worktree_state: disabled`, `worktree_path: ''`. Callers interpret this as "plan runs against the main checkout".
- When `metadata.use_worktree == true` and `metadata.worktree_path` is set → `worktree_state: materialized`, `worktree_path: <abs>`. The worktree directory has been created.
- When `metadata.use_worktree == true` and `metadata.worktree_path` is missing/empty → `worktree_state: pending`, `worktree_path: ''`, `not_yet_materialized: true`. The plan opted into worktree mode but the directory has not been materialized yet (pre-materialization). Callers MUST fall back to the main checkout cwd.

The `worktree_unresolved` error path is owned by `phase_handshake verify`, which validates filesystem-resolvability of a non-empty `worktree_path`. This subcommand never returns that error; it returns `pending` for the pre-materialization state instead.

**Output — disabled (main checkout)** (TOON):
```toon
status: success
plan_id: my-feature
use_worktree: false
worktree_state: disabled
worktree_path: ""
```

**Output — materialized** (TOON):
```toon
status: success
plan_id: my-feature
use_worktree: true
worktree_state: materialized
worktree_path: /abs/path/.plan/local/worktrees/my-feature
worktree_branch: feature/my-feature
```

**Output — pending (pre-materialization)** (TOON):
```toon
status: success
plan_id: my-feature
use_worktree: true
worktree_state: pending
worktree_path: ""
not_yet_materialized: true
```

### list

Discover all plans, optionally filtered by current phase.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status list \
  [--filter PHASE]
```

**Parameters**:
- `--filter` (optional): Comma-separated phase names to filter by

**Output** (TOON):
```toon
status: success
total: 2
scope: main

plans[2]{id,current_phase,status,location}:
my-feature,3-outline,in_progress,current
bugfix-123,5-execute,in_progress,worktree
```

`scope` names how wide the enumeration reached — `main`, `worktree_local`, or `unknown` — from the same predicate the read verbs' `plan_visibility` discriminator is derived from. An absent plan under a non-`main` scope is `unknown`, not absence; see [Sibling-worktree resolution](#sibling-worktree-resolution-read-verbs-only).

Each entry carries a `location` field: `current` (the plan directory lives on the cwd checkout) or `worktree` (the plan directory was moved into its worktree at phase-5 entry, ADR-002). The merged list is deduped by plan id (a moved-in plan appears exactly once) and sorted by id.

**Concurrent-session visibility**: per [ADR-002](../../../../../doc/adr/002-Plan-scoped_operations_move_into_a_cwd-pinned_hermetic_worktree.adoc), a plan's non-git-controlled runtime state (its plan directory) MOVES into the plan's own worktree at phase-5 entry and moves back to main at finalize. While a plan is executing (phase-5+), its plan directory therefore lives in its worktree, not on main. `cmd_list` discovers both sources: it enumerates the main checkout's plans (`location: current`) AND scans `get_worktree_root()`'s child worktrees for moved-in plans (`location: worktree`), so a `list` run from the main checkout DOES surface a plan that is mid-flight in its worktree — the ADR-002 move-in is exactly why the worktree scan is necessary. See `marketplace/bundles/plan-marshall/skills/workflow-integration-git/standards/worktree-handling.md` for the worktree lifecycle that produces this property.

### census

Count every plan store **separately**, from the **main checkout**, whatever the caller's cwd — and name any store it could not read. Read-only: it writes nothing.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status census
```

**Parameters**: none. The verb is store-wide rather than plan-scoped, so it declares **no `--plan-id`** — appending one is an `unrecognized arguments` rejection.

**How it differs from `list`.** `list` resolves through the cwd-relative `get_plans_dir()` / `get_worktree_root()` family and reports a `scope` field naming whether that resolution happened to land on main. `census` never depends on where it was called from: every cohort resolves through the main-anchored resolver ([ADR-002](../../../../../doc/adr/002-Plan-scoped_operations_move_into_a_cwd-pinned_hermetic_worktree.adoc)'s single sanctioned exception), so a phase-5+ caller pinned inside a worktree gets the same answer a main-checkout caller does. `list` answers "which plans can I see from here"; `census` answers "how many plans does each store hold".

**Cohorts** — three, counted separately and **never blended into a total**. A live plan, a plan moved into its worktree, and an archived plan are three different populations; a single sum would hide which store a number came from.

| `cohort` | Resolved under the anchor | `id` shape |
|----------|---------------------------|------------|
| `live` | `plans/` | plan id |
| `worktree` | `worktrees/{wt}/.plan/local/plans/` (one level deeper — a phase-5+ plan directory is moved into its worktree) | plan id |
| `archived` | `archived-plans/` | the dated directory name `{YYYY-MM-DD}-{plan_id}` that `archive` writes |

**Population membership** is "a directory carrying a `status.json` file". A directory without one is not a plan and is not counted — that is the orphan population, owned by `list-orphans`.

**Coverage is a tri-state, and an unevaluated cohort publishes no counts at all.**

| `coverage` | Meaning | Keys present |
|------------|---------|--------------|
| `complete` | The cohort was enumerated in full; every member was read. An absent cohort directory under a resolved anchor is `complete` with `population: 0` — the anchor was reachable and the store demonstrably holds nothing. | `population`, `open_phase_count`, `unreadable_count` (0). `reason` **omitted** — there is no shortfall to name. |
| `partial` | The cohort was enumerated, but something in it went unread. Three kinds: a member whose `status.json` would not parse; an entry the census could not examine at all, so its membership was never established; and a member whose `status.json` parsed but whose `phases` could not be read in full, so its open-phase set is unknown. All three count toward the shortfall, and none is silently skipped — skipping any would leave the cohort claiming `complete` over an enumeration it knows fell short. | `population` (established members — an unexaminable *entry* is not one; a member with unreadable *phases* is), `open_phase_count` (over the open phases that WERE established), `unreadable_count` (**non-zero**, summing all three kinds), `reason` naming each kind separately. |
| `unevaluated` | The cohort was **not enumerated at all** (its directory exists but could not be listed). | **`population`, `open_phase_count` and `unreadable_count` are ABSENT** — not zero. `reason` names the condition. |

⛔ **`unevaluated` is not zero.** The count keys are omitted rather than set to `0` because a zero published by a cohort nobody looked at is byte-identical to a verified empty store, and no reader can recover the difference. A consumer branching on `population` finds **no key** and must handle the absence; it must never substitute `0`. The rule covers `unreadable_count` for the same reason it covers the other two — on a store that was never enumerated, "zero unreadable members" is a claim about members nobody examined. Read `coverage` **first**.

A worktree whose plan store exists but cannot be listed may hold any number of plans, none of which were seen. Such a store counts as **one unreadable unit** (its true member count is unknowable) and degrades the cohort to `partial` with that worktree named in the `reason`, so the shortfall is reported with its real shape instead of passing as a single unreadable plan.

**`open_phase_count` counts PHASES, not plans.** A plan holding two `in_progress` phases — the state a loop-back from `6-finalize` to `5-execute` leaves behind — contributes **one** `open_phase_records[]` row naming both, and **two** to its cohort's `open_phase_count`. Counting the rows instead would under-report by exactly the multi-open-phase plans this verb exists to surface.

**The open-phase predicate** is `phase['status'] == 'in_progress'` over `phases[]`, and nothing else. It is deliberately **not** keyed on `metadata.loop_back_reentry`: that marker records that a loop-back was *scheduled*, which is neither necessary nor sufficient for a phase actually being left open — a plan can carry the marker with every phase closed, and a plan with no marker can still hold an `in_progress` phase, which is exactly the population this verb exists to find.

A member whose `phases` is malformed — absent, not a list, holding a row that is not a mapping, holding a row whose `name` is missing / empty / not a string, or holding a row whose `status` is outside the declared vocabulary — does **not** silently contribute `0` open phases. It stays in `population` (its `status.json` established it as a plan), any open phase that WAS established is still reported, and the cohort degrades to `partial` with the plan named in `reason`. See [status-lifecycle.md](standards/status-lifecycle.md) § "An unexaminable `phases` structure is not an empty one" for the shared predicate this and `archive` both read.

**`anchor`** is `main` when the cohorts resolved through the production git-common-dir branch, or `override` when a `PLAN_BASE_DIR` / `set_base_dir()` override stood in for the main-checkout store (the branch every fixture-driven caller takes). `anchor_path` is the resolved base. Reporting both is what lets a reader tell a census of a real checkout from a census of a redirected one.

**Output** (TOON):
```toon
status: success
anchor: main
anchor_path: /abs/path/.plan/local
cohorts[3]{cohort,coverage,population,open_phase_count,unreadable_count,reason}:
  live,complete,3,1,0,""
  worktree,complete,1,1,0,""
  archived,partial,41,2,1,"1 of 41 plan(s) carry an unreadable status.json: 2026-03-02-broken-plan"
open_phase_records[2]{cohort,id,open_phases}:
  live,my-feature,"[\"5-execute\"]"
  worktree,bugfix-123,"[\"5-execute\"]"
```

A cohort row's omitted keys render as empty cells, never as `0` — the `unevaluated` row below is the shape to branch on:
```toon
cohorts[3]{cohort,coverage,population,open_phase_count,unreadable_count,reason}:
  live,unevaluated,,,,"cohort directory /abs/path/.plan/local/plans exists but could not be listed, so no member was enumerated"
```

**Output — anchor unresolvable** (TOON, fail-closed, **no cohort rows**):
```toon
status: error
error: anchor_unresolved
message: "Could not resolve the main-anchored plan root, so no cohort was counted: ..."
```

Without an anchor there is no store to count, so the verb refuses rather than emitting three zeroed cohorts — which would report a thoroughly-surveyed empty machine.

### transition

Mark a phase as done and advance to next phase. Validates phase ordering.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status transition \
  --plan-id {plan_id} \
  --completed {phase_name} \
  [--allow-bare-transition --bare-reason REASON]
```

**Caller obligation.** Any result whose `status` is not `success` means the phase did NOT advance — the caller stops and applies the [refused-transition halt rule](../ref-workflow-architecture/standards/phase-lifecycle.md#refused-transition-halt-rule), never continuing to its next step.

**Phase-completion artifact gate.** Bare `2-refine` / `3-outline` / `4-plan`
transitions are refused unless the phase artifact exists: `2-refine` requires
a clarified/confidence record (`request.md` `## Clarified Request` or
`status.metadata.confidence`); `3-outline` requires a validating
`solution_outline.md`; `4-plan` requires at least one `tasks/TASK-*.json`
file or a composed `execution.toon`. Refusals are fail-closed with errors
`refine_bare_transition`, `outline_bare_transition`, `plan_bare_transition`.
A legitimately artifact-free phase uses the explicit exemption form
`--allow-bare-transition --bare-reason REASON`, which persists to
`status.metadata.phase_exemptions[{phase}]` (`{reason, granted_at}`) and is
decision-logged for retrospectives. An exemption without a reason is refused
with `missing_exempt_reason`.

**Phase-boundary post-condition.** No transition may advance PAST a phase whose
metrics boundary is half-stamped — the phase carries a `start_time` and no
`end_time` in `work/metrics.toon`, i.e. it was opened in the record and never
closed. Advancing past it silently drops that phase's token/duration attribution
(the PLAN-41 case: `4-plan` no end, `5-execute` no start). The phases examined are
the ones BEFORE `--completed` in the plan's own phase list: the phase being
completed is legitimately unclosed at its own transition, because its
`manage-metrics phase-boundary` stamp runs after the status advance by design. A
phase with no metrics row never started recording and is `not_applicable`; a
missing metrics store means the plan recorded no boundaries at all and passes. The
refusal is `phase_boundary_unstamped` (exit 1 — a member of
`VERIFY_REFUSAL_ERRORS`), carrying `boundaries[]` — one `{phase, missing}` record
per offending phase.

**5-execute end-marker post-condition.** Completing `5-execute` additionally
requires every branch commit since the branch diverged from its base
to carry a `kind=change` change-ledger row, whichever phase made it — the
phase-5 Step 10a settlement records a deliverable commit and the gate-bearing
`git-workflow commit` verb records a finalize commit's own (see
[`../workflow-integration-git/SKILL.md`](../workflow-integration-git/SKILL.md)
§ Commit Changes). The clean-tree guard only reads *uncommitted* state, so a
committed-but-unrecorded branch commit is the silent skip it cannot see —
this gate closes it. **It applies to every plan**, not only the isolated-worktree
ones: a main-checkout plan makes the same per-deliverable commits against the same
ledger, and its checkout is the one that owns its plan directory. The divergence
base is `references.json:base_branch` (`main` when absent), compared against
**`origin/{base}` first** so a stale local base branch cannot pull already-landed
base commits into the range; the ledger read is the union of the plan's OWN
checkout ledger (`{root}/.plan/work/change-ledger.jsonl`) and the cwd-resolved one,
so a transition run from another cwd reads the right rows. An unestablishable
commit range refuses fail-closed under `branch_range_unresolvable`; an empty range
or full coverage passes. A main-checkout plan with no readable `references.json`
names no boundary and is `not_applicable` (an isolated-worktree plan keeps the
fail-closed answer — its branch is structurally the plan's). Refusals are
fail-closed with errors `phase_end_markers_missing` (the marker store could
not be read, or holds zero rows while branch commits exist — `recorded_count`
names which; the unreadable-store shape carries NO `unrecorded_commits` key)
and `execute_commits_unrecorded` (both sides read, named commits lack rows,
enumerated in `unrecorded_commits`). Both are members of
`VERIFY_REFUSAL_ERRORS`, so both block the transition and drive the CLI exit-1
wrapper. The single source of truth is `_phase_end_marker_refusal` in
`scripts/_cmd_lifecycle.py` — the refusal codes, payload shapes, and
pass-through conditions are stated there and not restated here.

**`set-phase` into `6-finalize` runs the same gate.** `set-phase` is the second
door into finalize; a path that reaches it without the `kind=change` rows the
boundary requires must be refused exactly as `transition` refuses it, or the weaker verb
is the bypass. The refusal payload is `_phase_end_marker_refusal`'s own and
nothing is written.

#### Refusal surface

No refusal advances the plan: `current_phase` is unchanged and the payload carries **no `mailbox` block**. Two exit codes carry refusals, so a caller branches on `status`, never on the exit code alone:

| Refusal | Exit code | When |
|---------|-----------|------|
| `status: drift` (no `error` key) | 1 | Entering a blocking boundary (`5-execute` → `6-finalize`) and the inline strict handshake verify found invariant drift that no scheduled loop-back re-entry covers. |
| `error` ∈ `VERIFY_REFUSAL_ERRORS` | 1 | Entering a blocking boundary and the inline strict verify or the clean-tree post-condition refused. The member set is the `VERIFY_REFUSAL_ERRORS` constant in `scripts/_cmd_lifecycle.py` — the single source of truth, not restated here. |
| The failed re-capture's own payload | 1 when it is `status: drift` or its `error` ∈ `VERIFY_REFUSAL_ERRORS`, else 0 | Entering a blocking boundary on drift with a scheduled loop-back re-entry marker, and the auto-override re-capture did not succeed; its payload is returned verbatim (fail closed). |
| `error: phases_unexaminable` | 0 | The `phases` structure could not be read in full (absent, not a list, a row that is not a mapping, a row without a non-empty string `name`, or a status outside the declared vocabulary). Carries `unexaminable[]` naming each malformed part. |
| `error: invalid_phase` | 0 | `--completed` names no phase in the plan's `phases`. |
| `error: refine_bare_transition` / `outline_bare_transition` / `plan_bare_transition` | 0 | The phase-completion artifact gate above refused a bare transition. |
| `error: missing_exempt_reason` | 0 | `--allow-bare-transition` was passed without a `--bare-reason`. |
| `error: blocking_findings_present` | 0 | Completing `6-finalize` while an actionable finding is still pending. |
| `error: open_done_when_criteria` | 0 | Completing `6-finalize` while the plan's frozen criteria snapshot still holds a Done-when criterion the functional review has not graded `met`. An empty findings queue beside an unmet criterion is not a clean exit; a plan with no snapshot carries no frozen clauses and is unaffected. Carries `open_count` and `open_criteria[]`. |
| `error: phase_end_markers_missing` | 1 | Completing `5-execute` while the end-marker store cannot prove recording — either the change-ledger marker store could not be read at all (no `unrecorded_commits` key: nothing was enumerated), or the store holds zero `kind=change` rows while worktree-branch commits exist (no row writer ever ran). |
| `error: execute_commits_unrecorded` | 1 | Completing `5-execute` after both sides were read and named worktree-branch commits carry no `kind=change` ledger row, enumerated in `unrecorded_commits` with `recorded_count` / `branch_commit_count`. |
| `error: phase_boundary_unstamped` | 1 | Advancing past a phase whose metrics boundary is half-stamped — the phase carries a `start_time` and no `end_time` in `work/metrics.toon`. `boundaries[]` names each offending phase and the marker it lacks. |

A caller that reads only the exit code sees the exit-0 refusals as success; a caller that reads only an `error` key misses `status: drift`. The [refused-transition halt rule](../ref-workflow-architecture/standards/phase-lifecycle.md#refused-transition-halt-rule) is the single statement of what every caller does with any non-`success` result.

**Output — refused, unexaminable `phases`** (TOON, nothing written):
```toon
status: error
plan_id: my-feature
error: phases_unexaminable
unexaminable[1]:
  - "phases[2] carries name None, not a non-empty string"
message: "Refusing to transition 'my-feature': its phases could not be read in full ..."
```

**Output** (TOON):
```toon
status: success
plan_id: my-feature
completed_phase: 3-outline
next_phase: 4-plan
mailbox:
  checkpoint: phase-transition
  probe: read
  epic: my-epic
  state: present
  count: 2
  live_count: 1
  invalid_count: 1
```

#### The `mailbox` block — the `phase-transition` check-point

A phase transition is one of the two moments a running plan changes hands, so the success payload carries what the plan's own mailbox (`inbox/to/{plan_id}/` in its epic tree) holds. The block is **additive and fail-open**: it never gates the transition, and no failure of it can refuse one. It is the executing site of the `phase-transition` check-point; the check-point SET is enumerated once, by the **Mailbox check-point roster** in [`ref-workflow-architecture/standards/phase-lifecycle.md`](../ref-workflow-architecture/standards/phase-lifecycle.md), not here.

The block rides the **success payload only** — a refusal is not a hand-over, so a transition that did not advance carries no `mailbox` key at all.

`probe` says whether the mailbox read was reached; `state` says what that read saw. The two are separate fields because they answer separate questions, and merging them would let *this plan belongs to no epic* share a representation with *the mailbox was listed and held nothing*.

| `probe` | Meaning | Keys present |
|---------|---------|--------------|
| `read` | The mailbox read ran. | `epic`, `state` (one of the read verb's own `mailbox_state` values), `count`, `live_count`, `invalid_count`. |
| `not_orchestrated` | The plan's `request.md` provenance names no orchestrator plan-spec pointer, so the plan has no epic and no mailbox. A **measured** fact about the plan, not a failure to look. | `reason`. **No `state`, and no count keys.** |
| `unresolved` | The read was not reached at all — the provenance could not be read, the reader could not be imported, the read refused the address, or the probe raised and was contained. | `reason` (naming the contained failure), and `epic` when the address had already resolved. **No count keys.** |

⛔ **The count keys are OMITTED, never zeroed, on both probes that did not read.** A `0` published by a probe that consulted no mailbox is byte-identical to a mailbox that was listed and held nothing, and no reader can recover the difference. Branch on `probe` **first**; a consumer that reads `count` on a non-`read` branch finds no key rather than a false zero.

On the `read` branch the same rule applies one level down: `count: 0` discriminates only when read beside `state`. Only `state: present` means *looked, and nothing is addressed here*; every other value is one of the read verb's could-not-look states. See [`plan-orchestrator/standards/inbox-envelope.md`](../plan-orchestrator/standards/inbox-envelope.md) for that vocabulary — it is owned there and not restated here.

### archive

Archive a completed plan (moves `.plan/local/plans/{plan_id}` to `.plan/local/archived-plans/YYYY-MM-DD-{plan_id}`).

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status archive \
  --plan-id {plan_id} \
  [--dry-run] \
  [--reason REASON]
```

`--reason REASON` persists a human-readable explanation to
`status.metadata.archived_reason` on the archived plan. The field is additive
(omitted when the flag is absent — no schema migration). Used by `plan-doctor`
rule `stuck-low-confidence-archive` as the canonical remediation flag so a
retrospective audit can distinguish intentional abandonment from neglect.

**The reason vocabulary is open, and one part of it is gated.** Any non-empty
string is accepted; an empty or whitespace-only `--reason` names no reason and is
refused with `error: invalid_archive_reason` before anything is read or moved.
Surrounding whitespace is stripped from every accepted reason, and the stripped
value is what `archived_reason` records. The reason decides which path the
archive takes:

| Reason | Path |
|--------|------|
| absent | **Gated** — the completion archive `archive-plan` issues. |
| empty or whitespace-only | **Refused** with `error: invalid_archive_reason`; nothing is moved. |
| `normal_completion` | **Gated** exactly like an absent reason. A reason that asserts the plan completed is the close the blocking-findings gate exists to guard, so naming it can never disarm that gate. The membership test is case-insensitive over the stripped value, so `Normal_Completion` and ` normal_completion` are gated too. The set of completion-asserting reasons is `_COMPLETION_ASSERTING_ARCHIVE_REASONS` in `scripts/_cmd_lifecycle.py`. |
| any other value (e.g. `low_confidence`, `scope_changed`, `superseded_by_<plan_id>`, `orphan_directory`, `dangling_worktree`) | **Exempt but reported** — a deliberate non-completion close. |

A gated archive is refused with `error: blocking_findings_present` while `6-finalize` is open and an actionable finding is pending, and with `error: phases_unexaminable` when the phases cannot be read (below). Both refusals — and the `invalid_archive_reason` refusal above — exit `0` and move nothing.

An exempt archive is never refused by the findings gate, but the findings state is still evaluated, so an exempt close is never silent:

| Result field | Meaning |
|--------------|---------|
| `findings_gate` | `exempted_by_reason` — present only on a reason-exempted archive. |
| `pending_actionable_count` | The number of actionable findings still pending, `0` included, or the literal `unevaluable` when the pending query could not be evaluated. An unevaluable count is never reported as `0`. |

Every reason-exempted archive also writes exactly **one** WARNING decision-log line — unconditionally, a clean store included — naming the reason and the pending count (or the `unevaluable` marker).

**Phase closure and the unexaminable record.** Archive closes every phase recorded `in_progress`, leaves every `pending` phase alone, and writes `current_phase: complete` once the phase structure was read IN FULL and nothing remains open — see [status-lifecycle.md](standards/status-lifecycle.md) § "Phase-closure post-condition". `phase_closure` publishes which of those two paths ran on **every archive response that performs the move**, in the same shape the `census` cohort row uses for its two enumerated verdicts: `complete`, or `partial` with a `phase_closure_reason` naming the shortfall. A response that moves nothing carries no `phase_closure` field at all — `--dry-run` (which returns `status: success` with `dry_run: true` and `would_archive_to`) and every refusal (each returns `status: error`: `invalid_archive_reason`, `blocking_findings_present`, and the gated unexaminable refusal below among them) return before the phase-close write, so none has a closure to report. A record whose `phases` could not be read in full keeps the `current_phase` it already had rather than being written `complete` — an unknown open-phase set is not an empty one.

**A gated archive of such a record is REFUSED.** A gated archive runs the blocking-findings gate, and that gate cannot establish whether `6-finalize` is still open when the phases will not read; it fails closed with `error: phases_unexaminable` and moves nothing. A deliberate non-completion `--reason` archive still proceeds, so an operator is never blocked from closing a structurally broken plan — the decision just goes on the record.

**The findings gate reads the OPEN-PHASE SET, not `current_phase`.** A loop-back from `6-finalize` to `5-execute` leaves both phases `in_progress` while `current_phase` moves to `5-execute`, so a `current_phase` equality test would not fire in exactly the state a loop-back produces — and a gated archive could close both phases with actionable findings still pending.

**Output** (TOON):
```toon
status: success
plan_id: my-feature
archived_to: .plan/local/archived-plans/2026-04-02-my-feature
phase_closure: complete
```

**Output — exempt reason, findings still pending** (TOON):
```toon
status: success
plan_id: my-feature
archived_to: .plan/local/archived-plans/2026-04-02-my-feature
phase_closure: complete
findings_gate: exempted_by_reason
pending_actionable_count: 3
```

**Output — gated archive refused on a pending finding** (TOON, nothing moved):
```toon
status: error
plan_id: my-feature
error: blocking_findings_present
phase: 6-finalize
blocking_count: 2
blocking_types[6]: build-error,test-failure,lint-issue,sonar-issue,qgate,pr-comment
per_type:
  sonar-issue: 2
message: "pending_findings_blocking_count failed for phase '6-finalize': ..."
```

**Output — empty `--reason` refused** (TOON, nothing moved):
```toon
status: error
plan_id: my-feature
error: invalid_archive_reason
message: "Refusing to archive 'my-feature': --reason is empty or whitespace-only. ..."
```

**Output — phases unreadable, archived deliberately with `--reason`** (TOON):
```toon
status: success
plan_id: my-feature
archived_to: .plan/local/archived-plans/2026-04-02-my-feature
phase_closure: partial
phase_closure_reason: "the phases of 'my-feature' could not be read in full, so the open-phase set is unknown and the existing current_phase was preserved rather than written complete: phases[1] is str, not a phase record"
findings_gate: exempted_by_reason
pending_actionable_count: 0
```

**Output — phases unreadable, gated archive** (TOON, fail-closed, nothing moved):
```toon
status: error
plan_id: my-feature
error: phases_unexaminable
unexaminable[1]:
  - "phases[1] is str, not a phase record"
message: "Refusing a completion archive of 'my-feature': its phases could not be read in full ..."
```

### delete-plan

Delete an entire plan directory. Used when user selects "Replace" for an existing plan during plan-init.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status delete-plan \
  --plan-id {plan_id} \
  [--no-restore-lessons]
```

**Parameters**:
- `--plan-id` (required): Plan identifier
- `--no-restore-lessons` (optional): Skip the lesson carry-back entirely. Because the carry-back owns the veto below, opting out of the carry-back also opts out of the veto — the directory is deleted and any lesson it carries is discarded. The payload reports this branch as `lesson_carry_back_action: not_attempted` with `lesson_store_resolution: unresolved`: nothing was scanned and no store was resolved, so it may claim neither the benign scanned-and-empty zero nor a resolution it never performed.

#### Lesson carry-back (and the veto)

A plan directory can hold `lesson-*.md` files moved in by `manage-lessons convert-to-plan`, and for such a lesson the plan directory is the **only copy** — deleting the directory destroys it. `delete-plan` therefore runs a carry-back FIRST, moving every carried lesson back into the corpus, and that carry-back can **veto the deletion**.

The destination is resolved through the **main-anchored** lessons-store handle, never the cwd-keyed `base_path()`. A worktree-pinned `delete-plan` would otherwise restore into the worktree's own ephemeral corpus — a store that is discarded when the worktree goes away, which loses the lesson just as thoroughly as deleting it.

`lesson_carry_back_action` reports which kind of answer the carry-back is giving. Every value it shares with `manage-lessons restore-from-plan`'s `action` vocabulary carries the identical meaning there, so the two lesson-restore surfaces answer the "which kind of zero is this?" question the same way. The sets are **not equal**, and deliberately so: `not_attempted` is producible only here, because only `delete-plan` has an opt-out flag.

| `lesson_carry_back_action` | Meaning |
|----------------------------|---------|
| `restored` | The plan directory was scanned, DID carry lesson files, and **every** one of them landed in the corpus. `restored_lesson_ids` names them; `skipped_lessons` is empty. |
| `restore_incomplete` | The plan directory was scanned and carried lesson files, but at least one did **not** land. `restored_lesson_ids` is legitimately empty when none did. This is the state that fires the veto below. |
| `no_lesson_file` | The plan directory was scanned and carried none. The benign zero. |
| `plan_dir_unresolved` | The carry-back could not look — the directory is gone, or the main-anchored store did not resolve **and** the directory carried lesson files that consequently could not land. `lesson_store_resolution` says which. |
| `not_attempted` | `--no-restore-lessons` opted out: nothing was scanned, no store was resolved, and any carried lesson is discarded with the directory. `lesson_store_resolution` is `unresolved` and `lessons_dir` is empty. |

The last two are the two ways this payload can carry a zero that is **not** evidence the plan carried no lesson. Keeping them out of `no_lesson_file` is what lets an audit tell "deleted a plan that verifiably carried no lesson" from "deleted a plan whose lessons went unexamined" — the same distinction the carry-back exists to make, applied to the branch that can actually destroy one.

**Read both fields — neither answers both questions.** `lesson_carry_back_action` reports what the scan *found*; `lesson_store_resolution` reports whether the corpus was *reachable*. An unresolvable store over a directory that carried lesson files is `plan_dir_unresolved`, because those lessons could not land. The same unresolvable store over a directory carrying **none** is `no_lesson_file` — correctly, since the directory was scanned and there was nothing to land — and `lesson_store_resolution: unresolved` is what carries the could-not-look half of that answer. A consumer branching on `lesson_carry_back_action` alone would read the second case as a fully-verified benign zero.

**The veto**: when `skipped_lessons` is non-empty, at least one carried lesson did NOT land, so the plan directory still holds the only copy of it. The delete is **refused** with `error: lesson_carry_back_incomplete` and the directory is left intact. The refusal is what makes silent corpus loss unreachable on this path: a skipped lesson plus an unconditional delete would destroy the only copy with no signal anywhere. Resolve the cause (or pass `--no-restore-lessons` to delete and discard deliberately), then retry.

Each `skipped_lessons` row carries the `reason` that kept it from landing, over this closed vocabulary:

| `reason` | Meaning |
|----------|---------|
| `destination_exists` | The corpus already holds an entry under that lesson id. The destination is claimed with a no-replace create, so the collision test and the claim are one operation — an incumbent lesson can never be overwritten by a destination that appeared mid-carry-back. |
| `path_traversal` | The lesson id is traversal-shaped, or the destination it produces would land outside the corpus directory. |
| `store_unresolved` | The main-anchored lessons store did not resolve, so the carry-back could not reach the corpus at all. Every carried lesson gets this reason. |
| `unsafe_source` | The `lesson-*.md` entry is not a regular file — a symlink, directory, or other non-regular entry. Carrying it back would relocate whatever it points AT, removing an arbitrary external file, on the very path that deletes the plan directory next. Rejecting it as a reported skip (rather than following it) is what keeps that reachable-only-through-the-veto. |

**Output** (TOON format):

On success:
```toon
status: success
plan_id: my-feature
action: deleted
path: /path/to/.plan/local/plans/my-feature
files_removed: 5
lesson_carry_back_action: restored
lesson_store_resolution: main_anchored
lessons_dir: /abs/path/to/.plan/local/lessons-learned
lesson_restored: true
restored_lesson_ids[1]:
  - 2025-12-02-15-001
skipped_lessons[0]:
```

On refusal (a carried lesson did not land — the directory is NOT deleted):
```toon
status: error
plan_id: my-feature
error: lesson_carry_back_incomplete
action: refused
path: /path/to/.plan/local/plans/my-feature
lesson_carry_back_action: restore_incomplete
lesson_store_resolution: main_anchored
lessons_dir: /abs/path/to/.plan/local/lessons-learned
lesson_restored: false
restored_lesson_ids[0]:
skipped_lessons[1]{lesson_id,reason}:
  2025-12-02-15-001,destination_exists
message: 1 carried lesson(s) could not be restored (2025-12-02-15-001); the plan directory holds the only copy, so it was NOT deleted.
```

On error (plan not found):
```toon
status: error
plan_id: my-feature
error: plan_not_found
message: Plan directory does not exist: /path/to/.plan/local/plans/my-feature
```

**Use case**: Called by plan-init when user selects "Replace" to delete existing plan before creating new one. See `plan-marshall:phase-1-init/standards/plan-overwrite.md` for the full workflow.

**Warning**: This recursively deletes the entire plan directory including all subdirectories (logs, tasks, work artifacts). There is no undo. The carry-back veto is the one guard against that irreversibility taking a lesson with it.

### route

Get skill name for a phase.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status route \
  --phase {phase_name}
```

**Output** (TOON):
```toon
status: success
phase: 3-outline
skill: solution-outline
description: Create solution outline with deliverables
```

### get-routing-context

Get combined routing context (phase + skill + progress in one call).

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status get-routing-context \
  --plan-id {plan_id}
```

**Output** (TOON):
```toon
status: success
plan_id: my-feature
title: Add caching layer
current_phase: 3-outline
skill: solution-outline
skill_description: Create solution outline with deliverables
total_phases: 6
completed_phases: 2
```

### planning-lane

Deterministic planning-lane router with two sub-verbs (`route` / `escalate`). Resolves `planning_lane ∈ {light, deep}` from cheap field reads plus a `request.md` regex — **zero codebase discovery, zero LLM cognition**. The default is `light`; any deep-precondition signal forces `deep`. Escalation is **one-way** (light may ratchet to deep, never deep→light).

**Routing-tier sequencing** — this `planning-lane` router is **Tier 2** of the routing model. Tier 1 recipe-match (`manage-config recipe-match`, phase-1-init Step 5c) runs **ahead** of this `planning-lane route` call (phase-1-init Step 8b): registry-wide recipe scoring precedes the light/deep lane decision. The router's own resolution logic is unaffected by Tier 1 — the sequencing note records ordering only. See `manage-config` Canonical invocations → `recipe-match` for the Tier 1 verb contract and `ref-workflow-architecture/standards/phase-lifecycle.md` for the routing-tier position in the lifecycle.

**route** — evaluate the signal set, resolve the lane, project the recommended execution-profile posture, and (with `--persist`) write `status.metadata.planning_lane` and `status.metadata.execution_profile`. Emits one decision-log line naming every signal value, the winning predicate, the projected posture, the `scope_provenance` block (`distinct_path_count`, `fan_out_marker`, `band_rule`), the signal-resolution `confidence` (resolved-vs-null counts), and any `suppressed_signals` (a signal that fired but was denied the lane) — so both verdicts, the band rule that drove them, and how much of the vector actually resolved are on one line.

The signal set (`deep` IFF any deep-precondition fires; otherwise `light`):

| # | Signal | Source (cheap read) | → deep when |
|---|--------|---------------------|-------------|
| S1 | `plan_source` | `status.metadata.plan_source`, falling back to the `request.md` provenance header (`source: description` + a non-empty `source_id`) when the metadata field is null | source is free-form (absent/unset) **AND** S5 concreteness fails (`lesson`/`recipe` bias light). The fallback bridges the orchestrator-spec pointer phase-1-init records as `source_id` but never seeds into `status.metadata.plan_source`, so an orchestrator-launched plan is no longer read as free-form. Read-time only — it fills the router's own read, it does not write `status.metadata`. |
| S2 | `scope_estimate` | `references.scope_estimate` | ∈ {`multi_module`, `broad`, `none`, unset}. `surgical` and `single_module` do not fire S2, but only `surgical` counts as **narrow** — it alone earns the S3/S4 narrow-and-concrete carve-out, so a `single_module` request keeps its S3/S4 escalation. See the `scope-estimate-heuristic` row of the Scripts table for the band table that produces these values. |
| S3 | `change_type` | `status.metadata.change_type` | ∈ {`feature`, `feature_breaking`} (`bug_fix`/`tech_debt`/`enhancement`/`verification` → light) |
| S4 | `compatibility` | `marshal.json plan.phase-2-refine.compatibility` | == `breaking` |
| S5 | request concreteness | regex over the **whole** `request.md` body (heading-blind: the entire file minus its own `# Request` title line — no section is selected) | body names NO file path **AND** NO concrete fix signal (fenced code block / `python3 .plan/execute-script.py` CLI / `manage-*` notation) |
| S6 | explicit override | `status.metadata.planning_lane_override` (or `--lane-override deep`) | == `deep` forces deep (one-way) |
| S7 | author risk prose | regex over the **whole** `request.md` body | the body carries an explicit scale warning (`multi-PR`, `codebase-wide`, `largest`, `riskiest`, `expect a split`, `foundation`, `epic`, `campaign` — case-insensitive, word-boundary anchored). Deliberately OUTSIDE the carve-out below: the author stating the scale outranks a POSITIVELY-earned narrow band (`surgical`). Bounded by the prose-only corroboration below: S7 does not carry the lane ALONE against a **measured** non-committal middle band (`single_module` reached by the `path_count_middle_band` rule). `epic` additionally excludes the metadata-key form (`epic:`), so an ingested orchestrator spec's preamble is not mistaken for a hand-written warning. |

**narrow-and-concrete carve-out** — when `scope_estimate` is `surgical` **AND** the request is concrete (S5 passes), S3 and S4 (and only those two) are suppressed so a bounded, well-specified change cannot be forced `deep` by its `change_type` or `compatibility` alone. The carve-out requires **actual** narrowness: `single_module` is the catch-all middle band, so it does not qualify. The same predicate governs the execution-profile projection below, so a non-narrow request can neither hide its S3/S4 escalation nor collapse its posture to `minimal`.

**prose-only corroboration** — a prose warning (S7) that is the SOLE fired signal does not carry the lane when a **measurement** contradicts it. All three conditions must hold: `fired == [S7:risk_prose]`, `scope_estimate` is the non-committal middle band (`single_module` — resolved, yet neither deep-biasing nor `surgical`), **AND** the band was measured — `band_rule == path_count_middle_band`, a counted set of distinct paths that landed in the middle. Only then is the warning uncorroborated and the lane stays `light`, with the fired-but-denied signal reported under `suppressed_signals` (`signals.risk_prose` still reads `true`, so the record shows the signal fired and was suppressed). A `single_module` band that counted nothing (`pathless_non_empty_body`) is not a measurement, so it does not suppress: the author's warning keeps the lane. S7 still outranks a POSITIVELY-earned narrow band (`surgical`). A large change that fires any second signal is unaffected (broad/unknown scope → S2, generative change → S3, breaking compat → S4, no anchors → S5), and so is one whose middle band was never measured; the S6 override and the escalation ratchet remain available in every case. This is corroboration, not a provenance exemption: the sensor scores semantic scale vocabulary, not markup, so a genuine warning in a spec body is never blanket-suppressed.

**signal-resolution confidence** — the route reports how much of the signal vector actually resolved, under `confidence` (`signals_total` / `signals_resolved` / `signals_null` / `null_signals` / `low_confidence`). The split is taken over the six **read** signals; `planning_lane_override` is excluded, because its absence is the normal state (no operator override was set) rather than a read that failed. `low_confidence` keys on the four **discriminating** reads — `plan_source`, `scope_estimate`, `change_type`, `compatibility` — and is `true` when two or more of them are null. Keying on those four rather than on a bare majority of the vector matters because `request_concrete` and `risk_prose` are body-derived booleans that are never null: under a majority rule they always padded the resolved side and could outvote a genuine gap.

**deep-lane short-circuit** — `plan.phase-1-init.deep_lane` is read BEFORE the signal set: `always` → force `deep`; `never` → force `light` (the DQ3 hard-escalation ratchet still fires unless `plan.phase-1-init.escalation: never` is also set); `auto` (default) → the signal set decides.

**Execution-profile projection** — `route` also projects a recommended execution-profile posture (`minimal` / `standard` / `full`) over the SAME signals, surfaced under `execution_profile` (and the structured `profile` block). The projection is a pure derivation — `minimal` for a `surgical`, concretely specified change (the narrow-and-concrete case dominates, so it holds even when the change reads generative or breaking), `full` for a generative change that is also broad or clean-slate breaking, `standard` otherwise. It is **independent of the deep-lane gate**: `deep_lane: always` forces `planning_lane=deep` but does NOT coerce the profile to `full` (planning depth and the finalize-step profile are separate axes). The lane contract is owned by [`extension-api/standards/ext-point-lane-element.md`](../extension-api/standards/ext-point-lane-element.md). With `--persist`, the projected posture is written to `status.metadata.execution_profile` as the init-time default; the phase-1-init posture dialogue may override it via `metadata --set --field execution_profile`.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status planning-lane route \
  --plan-id {plan_id} [--lane-override deep|light] [--persist]
```

**Output** (TOON):
```toon
status: success
plan_id: my-feature
planning_lane: deep
ceremony_deep_lane: auto
decision_predicate: signal_set
fired_signals[2]:
  - "S3:change_type"
  - "S4:compatibility"
suppressed_signals[0]:
confidence:
  signals_total: 6
  signals_resolved: 6
  signals_null: 0
  null_signals[0]:
  low_confidence: false
execution_profile: full
profile:
  recommended_posture: full
  candidate_postures[3]: [ minimal, standard, full ]
scope_provenance:
  distinct_path_count: 5
  fan_out_marker: false
  band_rule: path_count_middle_band
persisted: true
classification_validation:
  mismatch_count: 0
  mismatches[0]:
  findings_emitted: 0
```

`scope_provenance` explains **why** the band came out as it did: `distinct_path_count` and `fan_out_marker` are the two measurements the band table reads, and `band_rule` names the row that fired (one of `unscoreable_body`, `scan_incomplete`, `fan_out_marker`, `path_count_at_or_above_multi_module_floor`, `path_count_middle_band`, `path_count_at_or_below_surgical_max`, `pathless_non_empty_body`, in evaluation order — see the `scope-estimate-heuristic` row of the Scripts table). It is observability, not a gate; `--lane-override` / S6 remains the way to disagree with a verdict.

`route` runs the deterministic **classification-validation gate** (see `classification-validate` below) as a pre-route pass and surfaces its result under `classification_validation`. The gate is **flag-not-block** — it never changes the resolved lane; a flagged mismatch only records a Q-Gate finding.

**escalate** — the one-way light→deep ratchet evaluated inside the light-lane envelope. Sets `planning_lane=deep`, `lane_escalated=true`, and records the `escalation_trigger` (`explosion` / `premise` / `cross_cutting`). The `lane_escalated` flag is sticky — a deep lane never reverts, so there is no downgrade verb.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status planning-lane escalate \
  --plan-id {plan_id} --trigger explosion|premise|cross_cutting [--persist]
```

**Output** (TOON):
```toon
status: success
plan_id: my-feature
planning_lane: deep
lane_escalated: true
escalation_trigger: explosion
persisted: true
```

### classification-validate

Deterministic **classification-validation gate** — cross-checks the plan's `change_type` and `scope_estimate` against cheap request signals and emits a phase-1-init Q-Gate finding on a mismatch. **Zero codebase discovery, zero LLM cognition; flag-not-block** — it NEVER gates routing. The gate runs automatically as a pre-route pass inside `planning-lane route`; this subcommand exposes it standalone (e.g., for a phase-1-init invocation that does not route immediately).

Three mismatch classes are flagged, each chosen to raise zero false positives:

- **`feature_as_bug_fix`** — `change_type == bug_fix` while the deterministic change-type heuristic (the same scoring engine `change-type-heuristic` uses) resolves a **non-ambiguous** `feature` winner from the request narrative. A borderline / tied narrative never trips it.
- **`non_empty_affected_files_with_null_scope`** — `references.affected_files` is non-empty while `references.scope_estimate` is null / empty / `none`. Deterministic data-gap check, no heuristic.
- **`scale_mismatch_light_routing`** — `references.scope_estimate` is persisted as `surgical` while the request body names at least 8 distinct file paths (the `multi_module` floor). The safety net for the one residual the pre-route sensor cannot close alone: the sensor is not the only writer of `scope_estimate` (phase-2-refine's module-mapping derivation and phase-3-outline's refinement both write it), so a narrow band can outlive a body that is plainly not narrow — and a narrow band suppresses S3/S4 and projects the `minimal` posture. Exact, not heuristic: it re-derives the count from the same whole-body read the sensor uses, and imports both the threshold and the path counter from the sensor rather than restating them.

Each flagged mismatch records a `warning`-severity `anti-pattern` Q-Gate finding against the `2-refine` phase (the Q-Gate store opens at `2-refine`; `1-init` is not a Q-Gate phase, and `2-refine` is exactly where classification is revisited) and emits one `decision.log` line. Findings dedup by title, so re-running the gate does not duplicate them.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status classification-validate \
  --plan-id {plan_id}
```

**Output** (TOON):
```toon
status: success
plan_id: my-feature
change_type: bug_fix
scope_estimate: null
mismatch_count: 1
mismatches[1]{mismatch,title,finding_status,hash_id}:
  feature_as_bug_fix,Classification mismatch: change_type=bug_fix over a feature-shaped request,success,a1b2c3d4
findings_emitted: 1
blocked: false
```

`blocked` is always `false` — the gate is advisory. When no mismatch fires, `mismatch_count: 0` and `findings_emitted: 0`.

### sibling-collision-check

Init-time **semantic sibling-dedup collision gate** — scans every active (non-archived) sibling plan and flags two collision classes against the plan under init. **Deterministic, read-only; zero LLM, zero writes.** Surfaced through the phase-1-init step (after `planning-lane route`); the step consumes the result and raises the user gate (proceed / rename / abort) before phase-2.

Two collision classes are flagged, in priority order:

- **source-origin match** (primary) — the same audit / lesson / issue `source_id` backs more than one active plan (a same-source fan-out). This plan's `(source, source_id)` is read from its `request.md` header and compared against every active sibling's header; a sibling whose non-empty `source_id` equals this plan's `source_id` is flagged. A description-sourced plan (no `source_id`) can never trip this check.
- **file-path overlap** (secondary) — concrete repo-relative file paths named in this plan's `request.md` body intersect a sibling's `references.json` `affected_files`. Path extraction is deterministic (a repo-relative path regex requiring a `/` segment and a trailing extension) and the match is exact normalized-string equality, so the check raises zero false positives.

Active-plan enumeration mirrors `list` — main-checkout plans merged with worktree-resident plans (a phase-5+ plan moved into its worktree), deduped by id.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status sibling-collision-check \
  --plan-id {plan_id}
```

**Output** (TOON):
```toon
status: success
plan_id: my-plan
source: lesson
source_id: EXAMPLE-SOURCE-ID
active_sibling_count: 3
source_origin_matches[1]{plan_id,source,source_id}:
  sibling-plan,lesson,EXAMPLE-SOURCE-ID
source_origin_match_count: 1
file_overlap_matches[1]{plan_id,overlap_count,overlapping_files}:
  other-plan,2,marketplace/bundles/plan-marshall/skills/manage-status/scripts/manage-status.py;test/plan-marshall/manage-status/test_sibling_collision.py
file_overlap_match_count: 1
collision_detected: true
```

`overlapping_files` joins the per-row file list with `;` (paths never contain `;`) so each row stays a single TOON column. When no collision fires, both match lists are empty and `collision_detected: false`.

### self-test

Verify manage-status health (checks imports, phase routing table, directory access).

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status self-test
```

**Output** (TOON):
```toon
status: success
passed: 4
failed: 0
```

---

## Valid Phases & Routing

Phase set, transition rules, and phase-to-skill routing are defined in [standards/status-lifecycle.md](standards/status-lifecycle.md). The standard 6-phase model (`1-init` through `6-finalize`) is sequential — the `transition` command enforces ordering.

---

## Scripts

**Script**: `plan-marshall:manage-status:manage-status`

| Command | Parameters | Description |
|---------|------------|-------------|
| `create` | `--plan-id --title --phases [--force] [--use-worktree]` | Create status.json (records `use_worktree` intent when `--use-worktree` is present; the branch and `worktree_path` are derived at phase-5-execute Step 2.5) |
| `read` | `--plan-id` | Read full status |
| `set-phase` | `--plan-id --phase` | Set current phase (marks as in_progress) |
| `update-phase` | `--plan-id --phase --status` | Update specific phase status |
| `progress` | `--plan-id` | Calculate progress percentage |
| `metadata` | `--plan-id --get/--set --field [--value]` | Get/set metadata fields |
| `update-field` | `--plan-id --field --value [--store {orchestrator}]` | Set one field of a `kind=orchestrator` epic ledger (orchestrator store only): the header fields `phase` and `workstreams` (JSON-array `--value`), or `resume_anchor`. The plans store has no generic field setter — plan status mutations go through `set-phase`, `update-phase`, `metadata` and `transition`. |
| `title-token set` | `--plan-id --state {lock-waiting\|lock-owned\|build-busy} [--owner {build-hook\|merge-lock\|cli}]` | Write the `{owner, state, set_at}` record into `status.title_token`, replacing any existing record (last writer wins). `--owner` defaults to `cli`. No rendering — `manage-terminal-title` owns title composition + glyph/icon vocabulary. `build-busy` is the orchestration-busy state (🔨 icon-slot override). Returns `changed` — `false` when the set re-asserted the `(owner, state)` pair already stored, in which case the `[MANAGE-STATUS] Title token: …` work-log line is suppressed (see § "Title-token log emission is change-gated"). |
| `title-token clear` | `--plan-id [--owner {build-hook\|merge-lock\|cli}]` | Remove the `status.title_token` record when `--owner` matches the recorded owner or the record is stale (>3600 s). A foreign-owned live record is left intact and reported as `cleared: false, reason: foreign_owner`. Idempotent — a no-op when already absent. |
| `mark-step-done` | `--plan-id --phase --step --outcome [--display-detail] [--head-at-completion] [--loop-back-target] [--loop-back-cause {fix\|await}] [--fact KEY=VALUE]... [--build-verdict-override REASON --operator-answer ANSWER --override-label LABEL] [--force]` | Record phase step outcome (+ optional display detail / HEAD SHA / loop-back target and cause / repeatable structured `facts` / recorded build-verdict override with its operator-answer provenance) in `metadata.phase_steps` |
| `assert-step-recorded` | `--plan-id --phase --step [--require-terminal]` | Read-only verdict: reports `recorded: true` iff a terminal `metadata.phase_steps[phase][step]` outcome exists. The phase-6-finalize post-dispatch guard. With `--require-terminal`, a near-miss orphan record under a different key returns `error: step_record_mismatched_key` (carrying `orphan_key`); a truly-absent record returns `error: step_record_missing`. Zero writes. |
| `merge-authorization grant` | `--plan-id --kind --head --gap-class --granted-over --reason [--covered-finding-ids] [--operator-answer --override-label]` | Persist a HEAD-bound merge authorization as `metadata.merge_authorizations[{kind}] = {head, gap_class, granted_over, reason, granted_at}` (plus `covered_finding_ids` when supplied, and `operator_answer` / `override_label` for a barrier grant). A re-grant at a new HEAD overwrites the record — that overwrite IS the sanctioned re-seek, so there is no revoke verb. `--kind` and `--gap-class` accept any non-empty token; the population and each row's `authorizes:` class are declared by the Merge-Authorization Roster in `phase-6-finalize/standards/branch-cleanup.md`, not by the parser. **`--kind barrier-ask-override` requires the two operator flags**: the grant exists only for the option the operator selected (`error: operator_answer_required` when absent, `error: operator_answer_not_the_override_option` when the answer is not the label), so free text can never be minted into an authorization. A `review-barrier-gap` grant over a store holding foreign unanswered findings must name every such id in `--covered-finding-ids`, or the barrier's coverage check refuses it. |
| `merge-authorization check` | `--plan-id --head --gap-class [--require-covered-finding-ids]` | Return every authorization record with a HEAD verdict (`valid` when `record.head` equals `--head`, `lapsed` otherwise) AND an admissibility verdict (`valid` AND `record.gap_class` equals `--gap-class` AND, when a required set is supplied, `record.covered_finding_ids` covers EVERY id in it), plus `authorized_kinds`, `lapsed_kinds`, `admissible_kinds`, `inadmissible_kinds`, `uncovered_finding_ids`, `required_finding_ids`, `any_authorized` and `any_admissible`. Deliberately takes **no** `--kind` — a per-kind filter would let one valid authorization mask a lapsed sibling. `--gap-class` is required so no caller can route on HEAD-validity alone: several kinds are granted at earlier sites at the same HEAD over a different gap. Fail-closed: a malformed or superseded record is `lapsed`, a record with no `gap_class` matches no class, a grant that does not cover the required ids is inadmissible, and an empty store returns both aggregates false with empty lists (`absent` is never collapsed into `valid`). |
| `loop-back admit` | `--plan-id --source --ceiling [--cause {fix\|await}]` | Admit or refuse the next loop-back round against one of the source's two budgets in `metadata.loop_back_budgets[{budget_key}]` — the source itself for a `fix` round, `{source}#await` for a wait round. Admits when `spent + 1 <= ceiling + granted` for that key and persists the increment in the same call; a refusal returns `admitted: false` and writes nothing. An unknown `--cause` is `invalid_cause`, nothing written. |
| `loop-back grant` | `--plan-id --source --reason [--rounds] [--cause {fix\|await}] [--granted-by]` | Add rounds (default one) to one source's `granted` total for one cause and append the grant record of who granted them and why. A blank reason, fewer than one round, or an unknown cause is refused and writes nothing. The grant admits no round itself. |
| `loop-back close` | `--plan-id --step --head --rationale [--accept HASH_ID]... [--waive-refire STEP]...` | Close a `6-finalize` step on named residual findings, recorded `done` at `--head` as an operator override (`may_close=operator_override`). Resolves the named findings and the step's own state findings `accepted`, and stamps a re-fire waiver on each `--waive-refire` step. Every input is validated before the first write; touches no budget. |
| `get-context` | `--plan-id` | Get combined status context |
| `get-worktree-path` | `--plan-id` | Resolve persisted worktree path (returns empty string when `use_worktree==false`) |
| `list` | `[--filter PHASE]` | Discover all plans across the main checkout and its worktrees (each entry tagged `location: current`/`worktree`), optionally filtered by phase |
| `list-orphans` | _(none)_ | Discover orphan plan directories — entries under `plans/` with no `status.json` file. Inverse of `list`; the archived-plans directory is excluded |
| `census` | _(none)_ | Count each plan store SEPARATELY from the **main checkout**, cwd-independently (every cohort resolves through the main-anchored resolver, so a worktree-pinned caller gets main's answer), and name any store it could not read. Declares **no `--plan-id`** — it is store-wide, not plan-scoped. Returns `anchor` / `anchor_path`, one `cohorts[]` row per store (`live` / `worktree` / `archived`) and one `open_phase_records[]` row per plan still recording an `in_progress` phase. Each row carries its own `coverage` (`complete` \| `partial` \| `unevaluated`) and ONLY the counts that coverage justifies: an `unevaluated` cohort omits `population`, `open_phase_count` and `unreadable_count` entirely, because a zero from a store nobody enumerated is indistinguishable from a verified empty one. Fails closed with `error: anchor_unresolved` and no cohort rows when the anchor will not resolve. Zero writes |
| `transition` | `--plan-id --completed` | Mark phase done, advance to next |
| `archive` | `--plan-id [--dry-run] [--reason REASON]` | Archive completed plan; `--reason` persists to `status.metadata.archived_reason` (used by `plan-doctor stuck-low-confidence-archive` rule) |
| `delete-plan` | `--plan-id [--no-restore-lessons]` | Delete entire plan directory. Runs the lesson carry-back FIRST, resolving the corpus through the **main-anchored** store handle (never the cwd-keyed `base_path()`), and reports `lesson_carry_back_action` over the closed vocabulary enumerated in full under [Lesson carry-back (and the veto)](#lesson-carry-back-and-the-veto) — that table is the single home for the value set — plus `lesson_store_resolution`, `lessons_dir`, `restored_lesson_ids`, and `skipped_lessons`. **Vetoes the deletion** with `error: lesson_carry_back_incomplete` when any carried lesson did not land — the directory holds the only copy, so it is left intact. `--no-restore-lessons` skips the carry-back and therefore the veto. |
| `route` | `--phase` | Get skill name for phase |
| `get-routing-context` | `--plan-id` | Get combined routing context |
| `change-type-heuristic` | `--plan-id [--persist]` | Deterministic change-type classifier for phase-3-outline Step 4. Reads the clarified-request narrative (falling back to original_input) and scores it against a fixed keyword table — returns one of `feature`, `bug_fix`, `tech_debt`, `enhancement`, `verification`, `analysis`, or `ambiguous=true` when no keyword fires / two change types tie / confidence < 0.7. With `--persist`, writes the resolved change_type to the PLAN-scoped `status.metadata.change_type` (skipped in the ambiguous branch so the LLM `detect-change-type` workflow is the single writer there). |
| `scope-estimate-heuristic` | `--plan-id [--persist]` | Deterministic pre-route `scope_estimate` classifier for phase-1-init, run BEFORE `planning-lane route` so the router's S2 signal reads a real value instead of `None`. Scores the **whole** `request.md` body (heading-blind — the entire file minus its own `# Request` title line; no section is selected, so an ingested spec's own `##` headings cannot truncate it) from two measurements taken with zero architecture queries: the count of distinct `dir/name.ext` path references, and the presence of a glob / pattern fan-out marker (`/**`, `**/`, `/*`, `*/`, `*.ext`). The band table, in evaluation order, with the `band_rule` each row reports: body absent / unreadable / empty → `none` (`unscoreable_body`); body not safely scannable in full → `multi_module` (`scan_incomplete`); fan-out marker present → `multi_module` (`fan_out_marker`); ≥ 8 distinct paths → `multi_module` (`path_count_at_or_above_multi_module_floor`); 4–7 distinct paths → `single_module` (`path_count_middle_band`); 1–3 distinct paths and no fan-out marker → `surgical` (`path_count_at_or_below_surgical_max`); no path at all in a non-empty body → `single_module` (`pathless_non_empty_body`). The band line is **scale-truthful in both directions**: a fan-out marker is a declared inability to enumerate the file set, so it **widens** to `multi_module` rather than narrowing, and the `**` alternatives of the marker are path-adjacent (`/**` / `**/`) so markdown bold does not register as fan-out. `scan_incomplete` is the ReDoS-defense counterpart of the same discipline: the path scan is bounded per line and by a total character budget (CWE-1333), so a body too large or adversarially-repetitive to scan in full yields a path total that is a **lower bound, not a count** — that row therefore wins BEFORE the path-count rows are consulted, so a partial total can never be read as an accurate narrow band. `none` is the **declared unknown**, never a band guessed from zero bytes; the companion `scope_resolved` boolean distinguishes a classified band (`true`) from it (`false`), and `none` is a deep-biasing S2 value, so an unscoreable request widens the lane rather than narrowing it. The path counter counts distinct path-shaped **strings**, not work targets: it cannot separate a target from a citation and deliberately requires a directory separator (a bare filename is intentionally excluded) — both residuals push the band up the `surgical` → `single_module` → `multi_module` line, never down. With `--persist`, writes the result to `references.json`'s `scope_estimate` and emits one decision-log line. The deep-lane refine Step 9 module-mapping derivation may later overwrite the coarse guess. |
| `aggregate-confidence` | `--plan-id [--scores-file PATH] [--correctness N] [--completeness N] [--consistency N] [--non-duplication N] [--ambiguity N] [--module-mapping N] [--persist]` | Weighted-math confidence aggregator for phase-2-refine Step 10. Computes the overall confidence from per-dimension scores (0..100) using the fixed weights `correctness 20% / completeness 20% / consistency 20% / non-duplication 10% / ambiguity 20% / module-mapping 10%`. Missing dimensions default to 0 and are recorded in `missing_dimensions`. Scores can be supplied via `--scores-file` (JSON object keyed by dimension) and / or individual CLI flags; flags take precedence on conflict. With `--persist`, the overall confidence is written to `status.metadata.confidence`. |
| `planning-lane route` | `--plan-id [--lane-override deep\|light] [--persist]` | Deterministic planning-lane router. Resolves `planning_lane ∈ {light, deep}` from the DQ1 signal set (S1–S7) plus a `request.md` regex with zero discovery; `plan.phase-1-init.deep_lane` (`always`/`never`/`auto`) short-circuits the signals. Default is light; any deep signal forces deep. Also projects the recommended `execution_profile` posture (`minimal`/`standard`/`full`) over the same signals, independent of the deep-lane gate. A prose-only warning (S7) does not carry the lane alone against a MEASURED non-committal `single_module` scope (`band_rule == path_count_middle_band`) — it moves to `suppressed_signals`; a `single_module` band that counted no paths does not suppress it. The route reports the signal-resolution `confidence` (resolved-vs-null counts over the six read signals, with `low_confidence` keyed on two or more null discriminating reads). With `--persist`, writes `status.metadata.planning_lane` + `status.metadata.execution_profile`. Emits one decision-log line naming every signal value, the winning predicate, the projected posture, the `scope_provenance` block that explains which band rule fired, the `confidence` counts, and any `suppressed_signals`. |
| `planning-lane escalate` | `--plan-id --trigger explosion\|premise\|cross_cutting [--persist]` | One-way light→deep ratchet. Sets `planning_lane=deep` + `lane_escalated=true` + `escalation_trigger`; the flag is sticky and there is no downgrade path. With `--persist`, writes the mutation to `status.metadata`. |
| `classification-validate` | `--plan-id` | Deterministic classification-validation gate (flag-not-block). Cross-checks `change_type` / `scope_estimate` against cheap request signals; flags `feature_as_bug_fix` (bug_fix stamp over a non-ambiguous feature narrative), `non_empty_affected_files_with_null_scope`, and `scale_mismatch_light_routing` (a persisted `surgical` band over a body the scope sensor reads as `multi_module` — naming >= 8 distinct paths, or not safely scannable in full, which the sensor bands `multi_module` because a truncated path total is a lower bound rather than a count), recording a `warning` `anti-pattern` Q-Gate finding against `2-refine` per mismatch. NEVER blocks routing; runs automatically as a pre-route pass inside `planning-lane route`. |
| `sibling-collision-check` | `--plan-id` | Init-time semantic sibling-dedup collision gate (deterministic, read-only). Scans active (non-archived) sibling plans and flags `source_origin_matches` (same audit / lesson / issue `source_id` backing more than one active plan) and `file_overlap_matches` (concrete request-body paths intersecting a sibling's `references.json` `affected_files`); returns a `collision_detected` boolean. phase-1-init raises the user gate (proceed / rename / abort) before phase-2. |
| `self-test` | _(none)_ | Verify manage-status health |

---

## Canonical invocations

The canonical argparse surface for `manage-status.py`. The plugin-doctor `missing-canonical-block` rule checks that this section is PRESENT,
matching its heading only — the body is never read; `manage-invocation-invalid` derives
its accept-set from a live `--help` walk rather than from this section. Consuming skills xref this section by
name (e.g., "see `manage-status` Canonical invocations → `transition`") instead of
restating the command inline.

### create

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status create \
  --plan-id PLAN_ID --title TEXT --phases CSV \
  [--force] \
  [--use-worktree] \
  [--store {plans|orchestrator}]
```

`--phases` is required for the default `plans` store and ignored for `--store orchestrator` (the `kind=orchestrator` header carries a single three-value `phase` field instead of a phase list). `--store orchestrator` writes the epic header `status.json` and an empty `resume_anchor.md`; it creates no queue — an absent `queue/` directory reads as a measured empty queue.

### read

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read \
  --plan-id PLAN_ID [--store {plans|orchestrator}]
```

`read` accepts no `--phase`: phase-scoped step records are returned inside `metadata.phase_steps` of the bare `read` payload, so narrowing needs no flag. A `read --phase X` spelling is rejected at exit 2 naming `--phase` and the sibling verbs that declare it.

With `--store orchestrator`, `plan` is the assembled epic ledger — the header fields, `plans` (every row file, ordered by `(seq, id)`) and `resume_anchor`. A row file that cannot be read is listed under `unreadable_rows` (`file`, `reason`) and is absent from `plans`; it is never reported as a row that does not exist. An anchor that cannot be read or a `queue/` directory that cannot be listed returns `ledger_unreadable`.

### set-phase

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status set-phase \
  --plan-id PLAN_ID --phase PHASE
```

### update-phase

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status update-phase \
  --plan-id PLAN_ID --phase PHASE --status {pending|in_progress|done}
```

### progress

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status progress \
  --plan-id PLAN_ID
```

### metadata

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
  --plan-id PLAN_ID --field FIELD \
  (--get | --set [--append] --value VALUE) \
  [--store {plans|orchestrator}]
```

### update-field

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status update-field \
  --plan-id PLAN_ID --field FIELD --value VALUE \
  [--store orchestrator]
```

Orchestrator store only (`--store` defaults to `orchestrator`). Sets one field of a `kind=orchestrator` epic ledger: the header fields `phase` (`init|orchestrating|closed`) and `workstreams` (JSON-array `--value`), or `resume_anchor` (verbatim string, written to `resume_anchor.md`). The plan queue is not a field: it lives in one `queue/{PLAN-ID}.json` file per row and is written only through `orchestrator queue` (see `plan-orchestrator` Canonical invocations → `queue`), so `--field plans` returns `error: invalid_field` and writes nothing. The plans store has no generic field setter — plan status mutations go through the dedicated verbs.

**The monolithic layout is refused.** Every orchestrator-store verb first probes the epic header. A `status.json` that still carries `plans` or `resume_anchor` returns `error: legacy_layout` with a `remedy` naming `orchestrator migrate-layout --slug {slug}`, and writes nothing — there is no read-fallback. `create` refuses it too, `--force` included, because overwriting the header would drop the queue and the anchor it still carries. A header that exists but does not read as a JSON object returns `error: header_unreadable`, never `file_not_found`, from every verb except `create`, which reports it as `already_exists` (or overwrites it under `--force`). The per-concern layout itself is the contract in `persona-plan-orchestrator/standards/orchestration-model.md` § Directory Layout.

### get-context

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status get-context \
  --plan-id PLAN_ID
```

### get-worktree-path

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status get-worktree-path \
  --plan-id PLAN_ID
```

### list

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status list \
  [--filter PHASES_CSV]
```

### census

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status census
```

Takes **no arguments**. The verb is store-wide rather than plan-scoped, so it declares no `--plan-id` — appending one is an `unrecognized arguments` rejection.

Read-only. Counts each plan store separately from the **main checkout** whatever the caller's cwd, and names any store it could not read:

```toon
status: success
anchor: main | override
anchor_path: /abs/path/.plan/local
cohorts[3]{cohort,coverage,population,open_phase_count,unreadable_count,reason}:
  ...
open_phase_records[N]{cohort,id,open_phases}:
  ...
```

⛔ **`coverage: unevaluated` is NOT zero — read `coverage` before any count.** An `unevaluated` cohort omits `population`, `open_phase_count` and `unreadable_count` **entirely**, because a zero published by a store nobody enumerated is byte-identical to a verified empty store and no reader can recover the difference. A consumer finds **no key** and must handle the absence; substituting `0` is the defect the omission exists to make unreachable. `reason` is present on `unevaluated` and `partial`, omitted on `complete`. A genuinely absent cohort directory under a resolved anchor is `complete` with `population: 0` — that zero IS evidence. When the anchor itself will not resolve the verb fails closed with `status: error`, `error: anchor_unresolved` and **no cohort rows** at all.

See § [census](#census) under Operations for the cohort table, the population-membership rule, the open-phase predicate (`phases[]` status only — never `metadata.loop_back_reentry`), and the worked output.

### transition

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status transition \
  --plan-id PLAN_ID --completed PHASE [--allow-bare-transition --bare-reason REASON]
```

Any non-`success` result means the phase did NOT advance: the caller applies the [refused-transition halt rule](../ref-workflow-architecture/standards/phase-lifecycle.md#refused-transition-halt-rule). See [Refusal surface](#refusal-surface) for refusal codes and their exit codes.

### archive

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status archive \
  --plan-id PLAN_ID [--dry-run] [--reason REASON]
```

### route

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status route \
  --phase PHASE
```

### get-routing-context

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status get-routing-context \
  --plan-id PLAN_ID
```

### delete-plan

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status delete-plan \
  --plan-id PLAN_ID [--no-restore-lessons]
```

The lesson carry-back runs by default and can VETO the deletion: when any carried `lesson-*.md` did not land in the main-anchored corpus, the verb returns `error: lesson_carry_back_incomplete` and leaves the plan directory intact (it holds the only copy). `--no-restore-lessons` skips the carry-back, and therefore the veto, deleting any carried lesson with the directory.

### mark-step-done

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id PLAN_ID --phase PHASE --step STEP_ID \
  --outcome {done|skipped|loop_back|failed} \
  [--force] [--display-detail TEXT] [--head-at-completion SHA] \
  [--loop-back-target {5-execute|6-finalize}] \
  [--fact KEY=VALUE]...
```

### assert-step-recorded

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status assert-step-recorded \
  --plan-id PLAN_ID --phase PHASE --step STEP_ID \
  [--require-terminal]
```

### merge-authorization — grant

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status merge-authorization grant \
  --plan-id PLAN_ID --kind KIND --head SHA --gap-class GAP_CLASS \
  --granted-over TEXT --reason TEXT
```

Writes `metadata.merge_authorizations[KIND] = {head, gap_class, granted_over, reason, granted_at}` and returns that record. A re-grant at a new HEAD overwrites the previous one and additionally reports `previous_head`.

### merge-authorization — check

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status merge-authorization check \
  --plan-id PLAN_ID --head SHA --gap-class GAP_CLASS \
  [--require-covered-finding-ids ID1,ID2]
```

Returns `any_authorized`, `any_admissible`, `authorized_kinds[]`, `lapsed_kinds[]`, `admissible_kinds[]`, `inadmissible_kinds[]`, `uncovered_finding_ids[]`, `required_finding_ids[]`, and a `records[]` table carrying one `verdict` plus one `admissible` flag per record (`valid` when `record.head` equals `--head`; `admissible` when additionally `record.gap_class` equals `--gap-class` and every required finding id is in `record.covered_finding_ids`). There is no `--kind` flag. Fail-closed: an empty store returns both aggregates false with empty lists.

### halt — record

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt record \
  --plan-id PLAN_ID --phase PHASE --step STEP --outcome {failed|halted} \
  --reason TEXT [--escalate-ask --option "OPTION LABEL" ...] [--replace-escalation]
```

Persists `metadata.halts[PHASE][STEP]`, replacing any previous halt for that step. Returns `halted`, `outcome`, `reason`, `escalate_ask`, `options`, `recorded_at`, and `previous_outcome` when a record was replaced. A blank `--reason` is refused with `invalid_argument`, `--escalate-ask` without at least one `--option` likewise (and `--option` without `--escalate-ask` too), and an existing halt whose escalation is still unanswered is refused with `escalation_open` unless `--replace-escalation` is passed. See § [halt](#halt) under Operations for the record shape and for why the store is not a `phase_steps` entry.

### halt — answer

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt answer \
  --plan-id PLAN_ID --phase PHASE --step STEP --selected "OPTION LABEL"
```

Records the operator's selected option as the halt's `answer` (`{selected, answered_at, answered_by}`, replacing any earlier answer and so clearing its `consumed` marking), matched against the recorded `options` (case- and whitespace-insensitive only). `answered_by` is the declared platform-runtime seam value (`unknown` while the seam cannot distinguish a leaf from the main context); the return carries it beside `selected` and `answered_at`. Refuses `no_halt_record` when no halt exists, `no_escalation` when the halt raised none — an answer to a question nobody asked would record consent nobody gave — `halt_unreadable` when the stored record cannot be parsed, `options_missing` when the record claims an escalation but recorded no offered labels, `selected_not_offered` when the label is a paraphrase rather than one of the offered options, and `invalid_argument` on a blank `--selected`. Until an answer is recorded, `mark-step-done` refuses a `done`/`skipped` resolution over that halt with `escalation_unanswered`.

### halt — read

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt read \
  --plan-id PLAN_ID [--phase PHASE --step STEP]
```

Read-only. With a step it returns `recorded`, `unreadable`, the `record`, and `escalation_unanswered`; without one it returns `count`, a `records[]` table of `{phase, step, outcome, escalate_ask, escalation_unanswered, recorded_at}`, and `unreadable_phases[]` naming any phase entry it could not parse. `--phase` and `--step` are supplied together or not at all.

### loop-back — admit

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back admit \
  --plan-id PLAN_ID --source SOURCE --ceiling CEILING [--cause {fix|await}]
```

Admits the source's next loop-back round for the named cause when `spent + 1 <= CEILING + granted`, persisting the increment to `metadata.loop_back_budgets[BUDGET_KEY]` in the same call — `SOURCE` for a `fix` round (the default), `SOURCE#await` for a wait round. `CEILING` is the caller's cause-specific ceiling (`max_iterations` for `fix`, `max_wait_iterations` for `await`). Returns `admitted`, `source` (the budget key), `cause`, `iteration`, `effective_ceiling`, `ceiling` and `granted`; a refusal carries the same fields with `admitted: false` and writes nothing. See § [loop-back](#loop-back) under Operations for the record shape.

### loop-back — grant

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back grant \
  --plan-id PLAN_ID --source SOURCE --reason TEXT \
  [--rounds ROUNDS] [--cause {fix|await}] [--granted-by GRANTED_BY]
```

Adds `ROUNDS` (default `1`) to `metadata.loop_back_budgets[BUDGET_KEY].granted` and appends one `{rounds, reason, granted_by, granted_at, spent_at_grant}` record to that budget's `grants` list. `--cause` selects the budget exactly as it does on `admit`, and a grant must name the cause the refused admit named. After the grant is persisted it writes one `decision.log` line naming the budget key, the rounds, the reason and `granted_by`; a line that cannot be written leaves the grant in place. Returns `source`, `cause`, `rounds`, `granted`, `spent`, `reason`, `granted_by`, `granted_at`, `grant_count` and `decision_logged`, plus `decision_log_error` when the line was not written. A blank `--reason` (`blank_reason`), a `--rounds` below one (`invalid_rounds`), or an unknown `--cause` (`invalid_cause`) is refused and writes nothing. One of the two sanctioned ways past a refused `loop-back admit`; `loop-back close` is the other.

### loop-back — close

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back close \
  --plan-id PLAN_ID --step STEP_ID --head FULL_SHA --rationale TEXT \
  [--accept HASH_ID]... [--waive-refire STEP_ID]...
```

Records the `6-finalize` step `done` at `FULL_SHA` as an operator override (facts `may_close=operator_override`, `acceptance=operator_override`, `work_performed=true`), appends the head to `metadata.functional_review_override_heads` when the step is `functional-review`, resolves exactly the `--accept` findings `accepted` with the rationale, resolves the step's pending state findings by the rule key `{STEP_ID}-state`, and stamps `refire_waiver = {head, basis}` on each `--waive-refire` step's `done` record. Everything is validated before the first write. Returns `step`, `outcome`, `head`, `may_close`, `acceptance`, `rationale`, `accepted_count`, `accepted[]`, `state_rule`, `state_findings_resolved`, `waived_steps[]`, `override_head_recorded` and — when the override-head write failed — `override_head_error` with the close reported `close_incomplete`; a `warning` the completion returned (for example an unknown halt-answer dispatch context) is forwarded on the response, including on `close_incomplete`. See § [loop-back close](#loop-back-close) under Operations.

### loop-back — waive-refire

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back waive-refire \
  --plan-id PLAN_ID --step STEP_ID [--step STEP_ID]... --head FULL_SHA --rationale TEXT
```

Stamps the operator's `refire_waiver = {head, basis}` on each named step's `done` record and changes nothing else. Requires the operator's recorded answer for exactly these steps at exactly this head. Returns `waived_steps[]`, `head`, `basis`, `changed`, `warning`, `decision_logged` and `decision_log_error`. See § [loop-back waive-refire](#loop-back-waive-refire) under Operations.

### change-type-heuristic

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status change-type-heuristic \
  --plan-id PLAN_ID [--persist]
```

### scope-estimate-heuristic

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status scope-estimate-heuristic \
  --plan-id PLAN_ID [--persist]
```

**Output** (TOON):
```toon
status: success
plan_id: my-feature
scope_estimate: surgical
scope_resolved: true
distinct_path_count: 2
distinct_paths[2]:
  - marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md
  - test/plan-marshall/manage-status/test_planning_lane.py
persisted: true
```

`scope_resolved: false` is the **declared unknown** — the request body was unscoreable, so
`scope_estimate` is `none` (a "cannot tell" verdict that biases S2 deep), not a measured
narrow band. Reading `scope_estimate` alone cannot make that distinction.

### aggregate-confidence

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status aggregate-confidence \
  --plan-id PLAN_ID \
  [--scores-file PATH] \
  [--correctness N] [--completeness N] [--consistency N] \
  [--non-duplication N] [--ambiguity N] [--module-mapping N] \
  [--persist]
```

### planning-lane

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status planning-lane route \
  --plan-id PLAN_ID
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status planning-lane escalate \
  --plan-id PLAN_ID --trigger explosion
```

### classification-validate

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status classification-validate \
  --plan-id PLAN_ID
```

### sibling-collision-check

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status sibling-collision-check \
  --plan-id PLAN_ID
```

### self-test

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status self-test
```

---

## Error Responses

> See [manage-contract.md](../ref-workflow-architecture/standards/manage-contract.md) for the standard error response format.
>
> The Exit Code column is the PROCESS exit code. `mark-step-done` returns its refusals as TOON payloads and exits 0 — a caller branches on the `error` field, never on the exit code. Only `transition` can exit non-zero (its strict-drift contract).

| Error Code | Exit Code | Cause |
|------------|-----------|-------|
| `invalid_plan_id` | 1 | Plan ID not in kebab-case format |
| `file_not_found` | 1 | status.json doesn't exist |
| `file_exists` | 1 | status.json already exists (use `--force`) |
| `invalid_phase` | 1 | Phase name not in the phases list (set-phase, update-phase, transition) |
| `invalid_title_token_state` | 1 | `title-token set`: `--state` value not in `lock-waiting`/`lock-owned`/`build-busy`. (Argparse `choices` normally catches this at parse time; this error fires only when the validation is bypassed at the API layer.) |
| `invalid_title_token_owner` | 1 | `title-token set`/`clear`: `--owner` value not in `build-hook`/`merge-lock`/`cli`. (Argparse `choices` normally catches this at parse time; this error fires only when the validation is bypassed at the API layer.) |
| `phase_not_found` | 1 | Phase doesn't exist in this plan's status.json phases array |
| `unknown_phase` | 1 | Phase name not in the static valid phases set (`1-init` through `6-finalize`); only used by `route` command |
| `plan_not_found` | 1 | Plan directory does not exist (delete-plan command) |
| `lesson_carry_back_incomplete` | 1 | `delete-plan`: at least one `lesson-*.md` the plan carries did NOT land in the main-anchored corpus (a destination collision, a traversal-shaped lesson id, or a store that would not resolve), so the plan directory holds the only copy of it. **The directory is NOT deleted.** `skipped_lessons[]` names each un-landed id with its `reason`, and `lesson_store_resolution` reports which substrate was reached. Resolve the collision, or pass `--no-restore-lessons` to delete and discard the lesson deliberately. |
| `not_found` | 1 | Plan directory not found (archive command) |
| `not_found` | 0 | Metadata field doesn't exist — valid query result (returns `value: null`), not an error |
| `conflict` | 0 | `mark-step-done`: the requested outcome differs from the recorded one, the `(recorded, requested)` pair is outside the unforced transition table (`_TRANSITIONS_LEGAL_WITHOUT_FORCE` in `scripts/_cmd_mark_step.py`, the single source), and `--force` was not supplied. Nothing is written. |
| `legacy_string_entry` | 0 | `mark-step-done`: existing entry uses the pre-migration bare-string shape; caller must migrate to dict shape before retrying |
| `invalid_outcome` | 0 | `mark-step-done`: outcome not in `done`/`skipped`/`loop_back`/`failed` |
| `invalid_argument` | 0 | `mark-step-done`: empty `--phase` or `--step`. `loop-back close` / `loop-back waive-refire`: empty `--step`. |
| `missing_loop_back_target` | 0 | `mark-step-done`: `--outcome=loop_back` supplied without `--loop-back-target`. The flag is REQUIRED on every loop_back outcome (no backwards-compat fallback). |
| `invalid_loop_back_target` | 0 | `mark-step-done`: `--loop-back-target` value not in `5-execute`/`6-finalize`. (Argparse `choices` normally catches this at parse time; this error fires only when the validation is bypassed at the API layer.) |
| `unexpected_loop_back_target` | 0 | `mark-step-done`: `--loop-back-target` supplied alongside an outcome other than `loop_back`. The flag is FORBIDDEN on `done`/`skipped`/`failed` outcomes. |
| `invalid_loop_back_cause` | 0 | `mark-step-done`: `--loop-back-cause` value is not `fix`/`await`. Nothing written. (Argparse `choices` normally catches this at parse time; this error fires when the validation is bypassed at the API layer.) |
| `unexpected_loop_back_cause` | 0 | `mark-step-done`: `--loop-back-cause` supplied alongside an outcome other than `loop_back`. The flag is FORBIDDEN on `done`/`skipped`/`failed` outcomes. |
| `invalid_cause` | 0 | `loop-back admit` / `loop-back grant`: `--cause` is not `fix`/`await`. Nothing written. |
| `invalid_source` | 0 | `loop-back admit` / `loop-back grant`: `--source` already contains the reserved `#` budget-key delimiter, so it could alias another source's wait budget. Pass the original source and use `--cause await`. Nothing written. |
| `unknown_yield_name` | 0 | `mark-step-done`: `--step` names no member of the phase's CLOSED yield-name set (`6-finalize`: the composed manifest `phase_6.steps` roster). A yield that names nothing real is refused before anything is written; there is no `--force` override. |
| `invalid_fact` | 0 | `mark-step-done`: a `--fact` token has no `=` separator, or an empty key. The offending token is echoed as `offending_token`; the call is rejected before any write. |
| `display_detail_is_control_token` | 0 | `mark-step-done`: `--display-detail` is a bare control token (`done`/`skipped`/`loop_back`/`failed`, case-insensitively) instead of a progress narrative. Control intent rides `--outcome`/`--loop-back-target`; the call is rejected before any write, with no `--force` override. |
| `missing_head_at_completion` | 0 | `mark-step-done`: `--outcome=done` on a step whose authoritative doc declares `head_dependent: true`, with no `--head-at-completion`. A `done` carrying no SHA records a verdict nobody can anchor to a tree, so the absence is refused rather than tolerated — nothing is written. Resolve the worktree HEAD immediately before the call and pass it. |
| `unknown_head_at_completion` | 0 | `mark-step-done`: `--outcome=done` with a `--head-at-completion` revision that resolves to no commit in the local object store (`git rev-parse --verify {sha}^{commit}` fails — fabricated string, non-commit object, or leading-`-` option-injection shape). The record carries the resolved full-hex commit ID, never the supplied spelling. A fabricated anchor records a verdict nobody can locate in history, so it is refused rather than persisted — nothing is written. Resolve the worktree HEAD immediately before the call and pass the real SHA. |
| `build_ledger_unreadable` | 0 | `mark-step-done`: a completion claim (`done`/`skipped`) on a build-gated step while the change-ledger could not be read whole — an `OSError` mid-read, a byte that is not valid UTF-8, or a line that is not a JSON object (a torn final append included). A failure mid-read must not be read as the complete file, and an unreadable newest row must not be skipped. Nothing is written. |
| `build_verdict_absent` | 0 | `mark-step-done`: a build-gated phase-6 step's completion while the change-ledger holds no `kind=build` row at all. Nothing is written; run the step's build gate, or pass `--build-verdict-override` with the operator's reason and its recorded operator answer. |
| `build_verdict_no_gate_arm` | 0 | `mark-step-done`: build rows exist but none records a gate arm (`quality-gate` or `verify`), so no row can be read as the gate's verdict — a green narrower arm is not a green gate. Nothing is written. |
| `build_worktree_sha_unresolvable` | 0 | `mark-step-done`: a build-gated step's completion while the plan worktree's currency hash could not be computed, so no build row can be matched to it. Nothing is written. |
| `build_verdict_no_whole_tree_gate_row` | 0 | `mark-step-done`: build rows observed the current tree but none is a whole-tree gate row, so the only observation here is narrower than the gate. Reached only where the ledger holds a whole-tree gate row somewhere, so a project whose whole-tree arm cannot run is not refused by it. Nothing is written. |
| `build_verdict_no_own_gate_row` | 0 | `mark-step-done`: no gate row counts as gate evidence for the current tree and this plan has recorded none that does, so a completion (or a re-anchor) has no own observation to rest on. Another plan's row never stands in for it. Nothing is written. |
| `build_verdict_other_head` | 0 | `mark-step-done`: a build-gated step's completion while the ledger holds gate rows but none stamped against the current tree — the recorded build never observed the code being marked done. The payload carries `worktree_sha`, `recorded_worktree_sha`, and the governing observation's `build_status` and `log_file`: this plan's newest own observation when a later one is not a readable green, otherwise its newest gate evidence row. Nothing is written. |
| `build_verdict_newest_row_unhashed` | 0 | `mark-step-done`: no gate evidence row matches the current tree AND this plan's newest gate evidence row carries no tree hash, so which tree it observed is unknown and no prior row stands in for it. Nothing is written. |
| `build_verdict_unreadable` | 0 | `mark-step-done`: an observation of the current tree not superseded by a later row of the same arm, scope and goal set — or an unreadable row not cleared by a later readable whole-tree success of the same arm — carries no readable `status`, or records command arguments whose arm or scope cannot be read AND carries no readable `success`. A readable `success` with an unreadable arm vouches for itself. Nothing is written. |
| `build_verdict_not_success` | 0 | `mark-step-done`: an observation of the current tree not superseded by a later row of the same arm, scope and goal set carries a status other than `success` (red, timed out, killed or undetermined). A same-scope rerun's newer green supersedes the older red; a green of a different arm, scope or goal set does not. The payload carries `build_status` and the row's `log_file`. Nothing is written. |
| `build_verdict_restamp_not_success` | 0 | `mark-step-done`: a re-stamp of an already-`done` build-gated step whose own build observation, not superseded by a later own row of the same arm, scope and goal set, carries a status other than `success` — EVERY own row the tie reads, including one before the newest gate evidence row, is judged this way. The item-5f exemption is admitted only over an unsuperseded green own observation. Nothing is written. |
| `build_verdict_restamp_unreadable` | 0 | `mark-step-done`: a re-stamp of an already-`done` build-gated step whose own build observation, not superseded by a later own row of the same arm, scope and goal set, carries no readable `status`, or whose command arguments name no readable arm. Nothing is written. |
| `build_gate_set_unreadable` | 0 | `mark-step-done`: the phase-6 build-evidence step set could not be derived, so no step can be shown to be outside the build gate. Refused rather than written with a warning, because here the absence would disable the check. Nothing is written. |
| `invalid_build_verdict_override` | 0 | `mark-step-done`: `--build-verdict-override` supplied with a blank reason. An override records the operator's stated decision, and a blank reason records none. Nothing is written. |
| `build_verdict_override_provenance_required` | 0 | `mark-step-done`: `--build-verdict-override` supplied with no recorded operator answer on this step's answered escalation. The label alone is public text, so printing it mints nothing: record the escalation with `halt record --escalate-ask` and its selected option with `halt answer`. Nothing is written. |
| `halt_unreadable` | 0 | `mark-step-done`: this step's halt store cannot be read, so no recorded operator answer can be verified. Repair `status.metadata.halts`, re-record the escalation and its answer, then retry. `loop-back waive-refire`: the same for the `branch-cleanup` halt. Nothing is written. |
| `escalation_unanswered` | 0 | `mark-step-done`: a `done`/`skipped` resolution over an escalated halt with no recorded answer. Ask the operator, record the selected option with `halt answer`, then retry. Nothing is written. |
| `halt_answer_leaf_sourced` | 0 | `mark-step-done` / `loop-back waive-refire`: the recorded halt answer's `answered_by` is `leaf`, so it is not an operator selection; ask the operator and record their answer. Nothing is written. |
| `halt_answer_context_unreadable` | 0 | `mark-step-done` / `loop-back waive-refire`: the recorded halt answer's `answered_by` is not one of `main` / `leaf` / `unknown`; repair the answer record and retry. Nothing is written. |
| `operator_answer_incomplete` | 0 | `mark-step-done`: only one of `--operator-answer` / `--override-label` was supplied beside `--build-verdict-override`; an answer with no option to compare it against proves nothing. Nothing is written. |
| `operator_answer_not_the_override_option` | 0 | `mark-step-done`: the recorded answer, or a supplied corroborating pair, is not the override option the gate offers. Nothing is written. |
| `build_verdict_override_answer_consumed` | 0 | `mark-step-done`: the recorded operator answer was already spent on a different refusal — a different code, a different tree, or an unresolved tree on either side (`None` is never the same tree) — so it does not carry over. One operator decision never authorises a second, later build; an identical replay of the admission is admitted. Re-record the escalation and answer it again. Nothing is written. |
| `step_record_missing` | 0 | `assert-step-recorded --require-terminal`: no terminal record exists under any key for the named phase (the dispatched step returned without recording a `mark-step-done` outcome). The verdict carries reportable finding fields (`finding_type: missing-yield`, `finding_severity: error`, `finding_title`, `finding_detail`) so the absent yield is filed to the Q-Gate findings store instead of staying silent. Exit code is 0 — the post-dispatch guard branches on the TOON `error` field, not the process exit code. |
| `step_record_mismatched_key` | 0 | `assert-step-recorded --require-terminal`: the queried step has no terminal record, but a near-miss orphan terminal record exists under a different key in the same phase (the dispatched step recorded under the wrong key — e.g. a bare skill name instead of its fully-qualified manifest `step_id`). Carries `orphan_key` and `orphan_outcome`. Exit code is 0 — the guard branches on the TOON `error` field. |
| `invalid_budget_store` | 0 | `loop-back admit` / `loop-back grant`: `metadata.loop_back_budgets`, the source's entry, or its `spent` / `granted` / `grants` value does not have the documented shape. Nothing is written, and the store is not read as an empty budget. Exit code is 0 — the caller branches on the TOON `error` field. |
| `blank_reason` | 0 | `loop-back grant`: `--reason` is empty or whitespace only. A round beyond the configured ceiling must be traceable to a stated reason, so nothing is written. Exit code is 0. |
| `invalid_rounds` | 0 | `loop-back grant`: `--rounds` is below one. Nothing is written. Exit code is 0. |
| `blank_rationale` | 0 | `loop-back close` / `loop-back waive-refire`: `--rationale` is empty or whitespace only. An operator decision must be traceable to a stated reason, so nothing is written. Exit code is 0. |
| `invalid_head` | 0 | `loop-back close` / `loop-back waive-refire`: `--head` is not a full commit SHA. An abbreviation is refused because the re-fire waiver is honoured by equality against the live HEAD. Nothing is written. Exit code is 0. |
| `close_head_not_validated` | 0 | `loop-back close`: `--head` differs from the head the step's last record was completed at (`validated_head`). A close at a later head would record the step done at a tree the review never examined, so it is refused; re-run the review at the closing head, then close. Nothing is written. Exit code is 0. |
| `step_not_waivable` | 0 | `loop-back close`: a `--waive-refire` step is the step being closed, or holds no `done` record. `loop-back waive-refire`: a `--step` holds no `done` record. The offending steps are listed as `not_waivable`. Nothing is written. Exit code is 0. |
| `head_not_current` | 0 | `loop-back waive-refire`: `--head` is a full SHA but not the HEAD of the plan's working tree, which the payload carries as `current_head`. A waiver at another head would never be honoured. Nothing is written. Exit code is 0. |
| `worktree_head_unreadable` | 0 | `loop-back waive-refire`: the HEAD of the plan's working tree could not be read, so `--head` is not shown to be current. Nothing is written. Exit code is 0. |
| `placeholder_rationale` | 0 | `loop-back waive-refire`: `--rationale` is nothing but a placeholder (`{…}` or `<…>`) of a printed call. Pass the operator's reason in its place. Nothing is written. Exit code is 0. |
| `waiver_answer_required` | 0 | `loop-back waive-refire`: the `branch-cleanup` halt holds no operator answer — no halt, a halt that asked nothing, or an open question. The payload carries the `expected_option`. Nothing is written. Exit code is 0. |
| `waiver_answer_mismatch` | 0 | `loop-back waive-refire`: the `recorded_answer` is not the `expected_option` built from the call's own steps and head, so the operator answered another question. Nothing is written. Exit code is 0. |
| `waiver_not_recorded` | 0 | `loop-back waive-refire`: the status document could not be updated — the status guard timed out, or a step lost its `done` record after validation. `waiver_refusals` names each cause. Nothing is written. Exit code is 0. |
| `accepted_scope_head_mismatch` | 0 | `loop-back close`: the evidence-root checkout HEAD is not the closing reviewed head; the accepted scope would bind content the review did not grade. The payload carries `checkout_head` and `closing_head`. Nothing is written. Exit code is 0. |
| `accepted_scope_head_unreadable` | 0 | `loop-back close`: the evidence-root checkout HEAD could not be read, so the accepted scope is not bound to reviewed content. Nothing is written. Exit code is 0. |
| `finding_not_pending` | 0 | `loop-back close`: an `--accept` hash id names no pending finding of the `6-finalize` Q-Gate store. The offending ids are listed as `not_pending`. Nothing is written. Exit code is 0. |
| `findings_store_unavailable` / `findings_store_unreadable` | 0 | `loop-back close`: the findings store module could not be imported, or the `6-finalize` Q-Gate store could not be read (`store_error` carries the store's own code). Nothing is written. Exit code is 0. |
| `step_not_recorded` | 0 | `loop-back close`: the step could not be recorded `done` — the underlying `mark-step-done` write refused, and its code is carried as `mark_error`. Nothing is written. Exit code is 0. |
| `close_incomplete` | 0 | `loop-back close`: the step WAS recorded `done`, but a later part of the close did not land. `not_accepted`, `state_error` and `waiver_refusals` name what did not. Exit code is 0. |
| `worktree_unresolved` | 1 | `phase_handshake verify`: `metadata.use_worktree==true` and `metadata.worktree_path` is non-empty but does not resolve on the filesystem. `get-worktree-path` does not emit this error — it returns `worktree_state: pending` for the pre-materialization state. |

---

## Integration

**Called by**: `plan-marshall:plan-marshall` orchestrator for phase transitions, `phase-1-init` for initial status creation, and `phase-6-finalize` for archiving.

### With phase skills

Phase skills read/update status through manage-status:
- phase-1-init: Creates status with `create`
- phase-2-refine onwards: Uses `set-phase`, `metadata`, `get-context`, `transition`
- phase-6-finalize: Uses `archive` for completed plans

### With agents

Agents use `metadata` to store change_type and other classification data.

## Related

- `plan-marshall` — Orchestrator that drives phase transitions
- `phase-1-init` through `phase-6-finalize` — Phase-specific skills routed to by manage-status
- `manage-metrics` — Augments phase tracking with timing and token data
- `manage-config` — System configuration consumed by status operations
