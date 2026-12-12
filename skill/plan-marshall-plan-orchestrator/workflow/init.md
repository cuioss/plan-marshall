# Init Verb Workflow

Workflow doc for the `init` verb: scaffold a new epic tree under `.plan/orchestrator/{slug}/` and write the epic skeleton. The layout, authority, and carve-out contracts are owned by [`persona-plan-orchestrator/standards/orchestration-model.md`](../../persona-plan-orchestrator/standards/orchestration-model.md); when this doc and the standard disagree, the standard wins.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Inputs

| Parameter | Required | Description |
|-----------|:--------:|-------------|
| `slug` | Yes | Epic slug (kebab-case). Names the `.plan/orchestrator/{slug}/` tree. |
| `title` | No | Human-facing epic title. Defaults to the slug when omitted. |

## Workflow

### Step 1: Push the orchestrator terminal title

Per the [Terminal-Title Repaint Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#terminal-title-repaint-contract), push the `Orchestrator-{SlugName}` title through the platform-runtime seam:

```bash
python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime session push-title-token \
  --store orchestrator --slug {slug}
```

On first `init` the epic's `status.json` does not exist yet, so this entry push cannot resolve the epic state and no-ops; Step 3 fires a follow-up repaint once `status.json` exists so the first-init title still renders. Re-running `init` on an existing tree (idempotent re-entry) repaints here directly.

### Step 2: Scaffold the epic tree

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator scaffold \
  --slug {slug}
```

The scaffold is idempotent — re-running against an existing tree creates nothing and fails nothing.

**Resolve the epic tree.** Ask the store seam where this epic lives and which checkout holds the store, and keep `epic_dir` and `store_checkout` from the payload for every later step — every direct file-tool call on a ledger document addresses `{epic_dir}/…` (see the [direct-file-write carve-out](../../persona-plan-orchestrator/standards/orchestration-model.md#direct-file-write-carve-out)):

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator resolve-path \
  --slug {slug}
```

### Step 3: Create the ledger

Create the `kind=orchestrator` machine authority. The call writes the epic header, `status.json` (`--phases` is ignored for this store; the header carries a single three-value `phase` field starting at `init`), and an empty anchor file, `resume_anchor.md`. It creates no `queue/` directory — an absent queue is a measured empty one, and `decompose` stages the first row file:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status create \
  --plan-id {slug} --title "{title}" --store orchestrator
```

Now that `status.json` exists, fire the follow-up terminal-title repaint the Step 1 entry push could not resolve on a first `init` — this is the push that actually renders the `Orchestrator-{SlugName}` title on the very first run:

```bash
python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime session push-title-token \
  --store orchestrator --slug {slug}
```

### Step 4: Ask the parallelization scope (once per epic)

Read the knob first — the ask is idempotent and MUST be skipped when the field is already set **and that stored value survives the reduction below** (an `init` re-entry never re-prompts a valid value):

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
  --plan-id {slug} --get --field parallelization_scope --store orchestrator
```

The read has two branches, and BOTH are gated on the same reduction: a fresh operator answer and a pre-existing stored value are equally untrusted, because a hand-edited header `status.json` can carry a `0`, a negative number, or non-numeric text that no prompt ever validated.

**Positive-integer reduction** (the shared gate). `orchestrate.md`'s `next` verb Step 4 computes `N - R` from the persisted value, so a zero, a negative number, or non-numeric text yields a nonsensical slot count or an unusable comparison downstream. Reduce the candidate value to a positive integer `N ≥ 1`:

- The value parses as an integer `≥ 1` → that integer is `N`.
- The value parses as an integer `≤ 0`, or does not parse as an integer at all → fire the `AskUserQuestion` exactly ONCE, stating that the scope must be a whole number of concurrent plans, `1` or greater, and reduce that answer instead.
- The re-prompted answer still fails the same test → fall back to the documented default `N = 1` (strictly sequential) and record the fallback in the decision log below.

**Branch A — the field is unset**: fire exactly ONE `AskUserQuestion` for the operator's **parallelization scope** — the maximum number of plans the orchestrator may have launched concurrently, `1` meaning strictly sequential and `N` meaning up to `N` concurrent plans. Before firing, read the project-level default that pre-fills the ask's initial suggestion:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config orchestrator get \
  --field parallelization_scope
```

When the returned `set` is `true`, seed the returned `value` as the ask's default suggestion — the operator sees it pre-filled and may accept or override it per epic; when `set` is `false`, keep today's hard-coded default suggestion of `1` (strictly sequential). The pre-fill supplies only the INITIAL suggestion for this NEW epic's first ask; the operator's answer stays fully overridable per epic, and the persisted per-epic value is unaffected by the project default. `init` runs in main context, so the prompt is fired natively here. Run the operator's raw answer through the reduction, then persist the surviving `N`.

**Branch B — the field is already set**: run the STORED value through the same reduction BEFORE treating its presence as sufficient to skip the prompt. A stored value that survives is authoritative — skip the prompt and persist nothing. A stored value that fails is corrected by the reduction (one re-prompt, else the default `1`) and the corrected `N` is persisted through the same call below, so an invalid stored value never reaches `next`.

Only a value that survived the reduction is persisted, so every reader of `parallelization_scope` — `next` included — is guaranteed a positive integer:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
  --plan-id {slug} --set --field parallelization_scope --value {N} --store orchestrator
```

The knob bounds the `next` queue-fill selection — see [Parallelization by Surface Disjointness](../../persona-plan-orchestrator/standards/orchestration-model.md#parallelization-by-surface-disjointness) for the consuming contract. Log the outcome, naming WHICH branch triggered so a reader can tell a fresh operator answer from a corrected stored value — skip the log entirely when Branch B's stored value survived the reduction untouched, since nothing was asked and nothing was written:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging decision \
  --plan-id {slug} --level INFO --message "{parallelization_scope set to N by operator on first init, or corrected on init re-entry from an invalid stored value to N, or defaulted to 1 after an invalid answer}" --store orchestrator
```

### Step 5: Record the plan profile (once per epic)

The epic carries exactly one **plan-profile** — the strategy it creates plans, distributes deliverables over them and handles leftovers by. It is recorded in the `plan_profile` metadata entry, beside `parallelization_scope`, and an epic that records none carries `default`. The documents, the fixed section skeleton and the ADR-019 fallback are described in [`standards/plan-profiles/`](../standards/plan-profiles/).

Read the pointer first — the ask is idempotent and MUST be skipped when a profile is already recorded:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator profile get \
  --slug {slug}
```

- **`source: default`** — nothing is recorded yet. List the documents present with `profile list`, fire exactly ONE `AskUserQuestion` offering those names with `default` as the initial suggestion, and record the answer with `profile set` below. A defaulted answer is still recorded explicitly, so a later reader sees a decision rather than an absence.
- **`source: metadata`** — the pointer is authoritative: skip the prompt and write nothing. A pointer naming a document this install does not hold or cannot read is reported unevaluated with the stated `default` fallback (ADR-019); surface that fact to the operator and leave the pointer standing rather than silently rewriting it. A `pointer_state: invalid` value (a non-string or a name outside the grammar) is the same case: report it, do not overwrite it.

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator profile set \
  --slug {slug} --profile {name}
```

`profile set` validates the name against the documents present and refuses an unknown one, writing nothing. Log the outcome when a value was written, naming whether it came from a fresh answer or the default:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging decision \
  --plan-id {slug} --level INFO --message "plan_profile set to {name} ({fresh operator answer|default})" --store orchestrator
```

**Re-entry reconciles the log.** The metadata write and the decision-log call are two acts in two stores, so an interrupted run can leave the first done and the second missing. On re-entry through the `source: metadata` branch, read the decision log for a `plan_profile set to {name}` line; when it is absent, write it now and record that this was a reconciliation. Never re-prompt for a pointer that is already recorded. Two concurrent first-time `init` runs both propose a value and the header's own read-modify-write serializes the writes, last one wins — exactly as `parallelization_scope` behaves.

### Step 6: Write the epic skeleton

Instantiate `{epic_dir}/epic.md` from [`templates/epic.md`](../templates/epic.md) via the Write tool — direct file access inside the epic's own tree is the direct-file-write carve-out. Fill the Vision section from the operator's framing and leave the `## Queue annotations` zone empty. `epic.md` is hand-written narrative only: START HERE and the Ordered Queue are not in it — they live in the generated `queue-view.md` (Step 7). Optionally seed `{epic_dir}/references.json` (external repos, PRs, source documents) the same way.

### Step 7: Set the resume anchor, render the view, and log

Set the first resume anchor — the exact next action, typically "run /plan-orchestrator decompose slug={slug}". The value is written to the anchor file, `resume_anchor.md`, which Step 3 created empty:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status update-field \
  --plan-id {slug} --field resume_anchor --value "{next action}" --store orchestrator
```

Render the first `queue-view.md` — START HERE with the anchor and an empty Ordered Queue — so the tracked view exists from the start:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator regenerate-view \
  --slug {slug}
```

Log the init decision:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging decision \
  --plan-id {slug} --level INFO --message "{init decision: epic created, vision summary}" --store orchestrator
```

## Output

```toon
status: success | error
display_detail: "epic {slug} scaffolded"
slug: {slug}
phase: init
resume_anchor: "{next action}"
```

`display_detail` is ≤80 chars, ASCII, no trailing period.
