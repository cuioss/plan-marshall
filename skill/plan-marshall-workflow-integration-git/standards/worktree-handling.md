# Worktree Handling

Single canonical reference for the worktree mechanism used by plan-marshall: why it exists, where worktrees live, how they propagate through agent dispatch, the git invocation rule that applies inside them, the never-edit-main-checkout invariant, the cleanup ordering, and the `--plan-id` four-state contract that replaces per-call path forwarding.

This document is the source of truth. Sibling skills and standards reference it rather than duplicating the narrative. The per-call-site rule (e.g., "use `git -C` here", "pass `--plan-id` to the build wrapper there") stays at the call site; the worktree-specific application of that rule lives here.

## Why Worktrees

Plans run in **isolated git worktrees** for three independent reasons:

1. **Isolation** — uncommitted edits, generated files, and partial test runs stay confined to the plan's own working tree. A failed or aborted plan never pollutes the main checkout's index, working tree, or branch state.
2. **Parallelism** — multiple plans can execute simultaneously without contending for the main checkout's HEAD. Each worktree has its own branch and index, and under the move-based model (ADR-002) each holds its own authoritative copy of the plan's non-git state moved in at phase-5 start; the only shared state is the `.git/` repository (commits, refs, objects).
3. **No main-checkout pollution** — the main checkout remains the user's primary working environment. The agent never edits, builds, or tests inside the main checkout while a plan is in flight.

A plan opts into worktree mode at `phase-1-init` via `branch_strategy: feature` (the default for new plans). Plans that target the main checkout directly (e.g., docs-only patches with `branch_strategy: main`) skip worktree allocation and run against the main checkout — every rule below that mentions `{worktree_path}` substitutes `{main_checkout}` for those plans.

## Path Convention (Platform-Neutral)

Worktrees live at the platform-neutral location:

```text
<project_root>/.plan/local/worktrees/{plan-id}/
```

Rationale:

- `.plan/` is the canonical plan-state root, and its runtime `.plan/local/**` subtree is git-ignored by every plan-marshall project's `.gitignore` (a handful of files under `.plan/` are tracked — `marshal.json`, the `project-architecture/**` descriptors — but `.plan/local/**` is not). Placing worktrees under `.plan/local/worktrees/` inherits that gitignore coverage without a separate carve-out.
- `local/` signals "host-local, do not transport" — the directory is a per-host scratch space, never published, never archived.
- `{plan-id}/` is the plan identifier (e.g., `my-feature-plan`), one directory per active plan.

The same root holds one reserved non-plan entry: `_orchestrator/`, the shared orchestrator ledger worktree that the orchestrator store resolves into when `orchestrator.use_worktree` is on. Its key cannot collide with a plan id (the plan-id pattern rejects the leading underscore), and every enumeration of the root's children skips it by name, so it is never listed as a plan worktree, never reported as an orphan or dangling worktree, and never offered for removal. The plan lifecycle verbs (`worktree-create`, `prepare_execute`, `worktree-remove`, `integrate_into_main`) address worktrees by plan id only and never create, move into, or remove it — `worktree-create` and `worktree-remove` both refuse the reserved key with `error: reserved_worktree_name` before any path resolution; its own lifecycle is documented in [`tools-file-ops/SKILL.md`](../../tools-file-ops/SKILL.md).

The path is computed by the worktree-handling layer; callers never construct it from string concatenation. Resolve it via:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status get-worktree-path \
  --plan-id {plan_id}
```

The script publishes a `worktree_state` discriminator — `materialized` / `pending` / `disabled` — and returns the absolute path only for `materialized`, an empty string for the other two. Consumers branch on that field; see [Worktree-Resolution Contract](#worktree-resolution-contract) for which of the two empty-path states a caller must distinguish.

## Worktree Lifecycle

A worktree-enabled plan transitions through three distinct lifecycle states between `phase-1-init` and `phase-6-finalize`. The same plan record is read at every state; what changes is whether the worktree directory exists on disk and whether `worktree_path` is populated. Every other rule in this document — Dispatch Protocol, the `git -C` rule, the never-edit-main-checkout invariant, the cleanup ordering — applies **post-materialization only** (state 3 below). The pre-materialization phases run against the main checkout and DO NOT trigger worktree-binding requirements.

`phase-1-init` records only `use_worktree` — it does not seed the feature branch, the worktree path, or any worktree directory. The feature branch (`feature/{plan-id}`) and the worktree directory are created together at the first phase that mutates source code (phase-5-execute Step 2.5). Phases 2-4 are read-only analysis that produce only `.plan/` artifacts — they have no reason to allocate a working tree, and allocating one early would mean carrying an empty worktree through clarification, outline, and planning iterations that may be aborted before any code is touched.

### Lifecycle States

| State | When | `metadata.use_worktree` | `metadata.worktree_branch` / `worktree_path` | Worktree dir on disk | Path-binding rules apply |
|-------|------|-------------------------|----------------------------------------------|----------------------|--------------------------|
| 1. Pre-materialization | `phase-1-init` through `phase-4-plan` | `true` | unset | no | no — main checkout |
| 2. Materialization | `phase-5-execute` Step 2.5 | `true` | populated atomically (references.json + status.metadata) | yes — created | becomes yes during this step |
| 3. Post-materialization | rest of `phase-5-execute` and all of `phase-6-finalize` | `true` | populated | yes | yes — all rules below apply |

The post-materialization state ends when the cleanup ordering below removes the worktree directory; from that point the plan is back to the main checkout for the remaining branch / PR operations.

### Concurrent-Session Visibility

Per ADR-002, the move-based model means a plan's non-git-controlled runtime state — its plan directory (`.plan/local/plans/{plan_id}`) and the executor — MOVES into the worktree at phase-5 materialization (state 1 → state 3) and moves back to main at finalize. While the plan is post-materialization (state 3), there is exactly one authoritative copy of that state and it lives in the worktree; main does not hold it during execution.

The consequence for concurrent sessions: a plan-discovery operation (`manage-status list`) resolves plan directories via the single uniform cwd/worktree-relative rule, so a session operating from the main checkout will NOT see an in-flight plan whose state currently lives in another session's worktree — the plan reappears in the main-checkout listing only after its finalize move-back returns the plan directory to main. A session operating from inside that worktree (the orchestrator running the plan, with cwd pinned to the worktree root) resolves and sees the in-flight plan normally. This is expected behaviour, not a discovery defect: it is the direct corollary of moving (rather than copying) the plan state, which is what removes the reconcile-or-merge problem between a worktree copy and a main copy. The shared corpora (`lessons-learned/`, `archived-plans/`) and the cooperative `merge.lock` stay main-anchored by design and remain visible to every session throughout. The `manage-status list` operation documents the user-facing form of this property — see `manage-status/SKILL.md` § "list" → "Concurrent-session visibility".

### Worktree-Resolution Contract

Every script and skill that consumes `worktree_path` reads it as a boolean disk-presence signal — there is no empty-path sentinel state to carry. The applicability decision is governed by a single materialization predicate (`_worktree_materialized` in the handshake's `_invariants.py`): the worktree is in play when **either** `worktree_path` is present and non-empty **or** the active phase is a materialization phase (`5-execute`, `6-finalize`). The phase term is what lets the predicate treat the transient phase-5 window — after phase entry but before Step 2.5 backfills the path — as materialized even while `worktree_path` is still empty. The three disk-presence observations below are the path-binding consequence of that predicate.

⚠ **These are PRODUCER-side facts, and a consumer does not read them directly.** `manage-status
get-worktree-path` derives exactly this table into a published `worktree_state`
(`disabled` / `pending` / `materialized`, in row order below), and every consumer branches on that
field rather than on the raw pair — re-deriving the state from the primitives cannot distinguish the
second row from the first, and they route differently. The rows remain here because the handshake's
`_worktree_materialized` predicate is producer-side and additionally carries a phase axis this table
describes; a consumer wanting the same question without the phase term calls
`file_ops.derive_worktree_state`.

| Observation | Meaning | Required behaviour |
|-------------|---------|--------------------|
| `use_worktree == false` | plan opted out of worktree mode entirely | bind to main checkout; never expect `worktree_path` to populate later |
| `use_worktree == true` AND `worktree_path` unset | pre-materialization (phases 1-4) — the worktree does not yet exist | bind to main checkout for this call; do NOT auto-create the worktree from outside Step 2.5 |
| `use_worktree == true` AND `worktree_path` non-empty | post-materialization — worktree exists on disk | bind to `worktree_path`; all rules below apply |

The phase-handshake worktree assertion (`_resolve_worktree_assertion`, exercised by both `phase_handshake capture` and `phase_handshake verify --strict`) is the fail-loud guard, and it consults the **same** `_worktree_materialized` predicate — so the assertion and the invariant-applicability gate can never disagree on whether the worktree is in play. Every phase boundary captures and verifies handshake invariants (including the `1-init` capture and the `verify` before `2-refine`), so the assertion *is* invoked during phases 1-4 — but for the on-main planning phases (`1-init` / `2-refine` / `3-outline` / `4-plan`) the predicate reports "not yet materialized" for an empty path, so the assertion treats the empty `worktree_path` as the legitimate pre-materialization state and passes. From phase-5 onward — and whenever the boundary phase is unknown (the fail-closed default) — the predicate reports "materialized", so an empty path while `use_worktree == true` is `worktree_unresolved`. A *set-but-broken* path (missing directory, non-worktree, or stale toplevel) is `worktree_unresolved` at every phase, planning phases included, independent of the predicate. Under cwd-pinning the common path never needs to consult this signal — the inherited cwd binds the caller to the correct tree. The `--plan-id` four-state contract documented below covers the residual escape-hatch callers that still resolve explicitly: invoked with `--plan-id`, they resolve internally and fall back to the cwd-relative plan root when the worktree is not yet materialized.

### Pre-Materialization Bypass

During phases 1-4 there is no worktree on disk and the orchestrator's cwd is the main checkout. Subagents inherit that cwd, so `.plan/` and project content resolve to main cwd-relatively (the uniform walk-up; ADR-002). Bucket A `manage-*` scripts are cwd-agnostic regardless of state, and Bucket B scripts resolve against the inherited cwd without any routing flag.

The practical consequence: phase-2 / phase-3 / phase-4 agents follow the same dispatch shape they would use for a `use_worktree == false` plan. They never construct a worktree path, never forward `--plan-id`/`--project-dir` for path resolution (the inherited main-checkout cwd binds them), and never embed a Worktree Header into subagent prompts (the header is a phase-5+ reminder and would be misleading before materialization).

### Materialization in Phase-5 Step 2.5

The transition from state 1 to state 3 is a single atomic step inside `phase-5-execute` (Step 2.5, after task planning is loaded but before the first task dispatch). The step:

1. Reads `metadata.use_worktree` from status and derives the feature branch `feature/{plan-id}` (phase-1-init persisted neither the branch nor a path).
2. Creates the worktree directory at `<project_root>/.plan/local/worktrees/{plan-id}/` and checks out the feature branch (creating it from the base ref if it does not already exist).
3. Persists `worktree_branch` and `worktree_path` into `references.json` AND `status.metadata` in a single write batch so that no reader can observe one populated and the other empty.
4. From this point forward, every Edit/Write/Read tool call and every Bucket B subprocess MUST resolve against `worktree_path` (the rules below take effect).

If Step 2.5 fails (e.g., branch already checked out elsewhere, base ref missing, worktree directory already occupied with conflicting content), the plan halts before any task dispatch and `worktree_path` remains unset — the plan is still pre-materialization and the operator must either resolve the materialization failure or downgrade the plan to `use_worktree: false`.

### Worktree Setup Commands

A fresh worktree carries only git-tracked content. The executor is the one piece of derived state every worktree needs, and `prepare_execute` produces it itself; any **other** git-ignored state a project's build or tests expect — a generated output tree, a cache — is missing there until something builds it. A project declares the commands that build it under `plan.phase-5-execute.worktree_setup_commands` in its tracked `.plan/marshal.json`: a list of argv lists, e.g. `[["<generator>", "--output", "<dir>"]]`. The field's type and default are tabled in [`manage-config/standards/data-model.md`](../../manage-config/standards/data-model.md) § phase-5-execute.

`prepare_execute` runs each declared command right after the worktree executor is in place, on both paths that end in a usable worktree:

- the **fresh move-in** (`action: moved`), and
- the **re-entry** responder (`action: noop` / `healed`), so re-running `prepare` on an existing worktree builds derived state it still lacks.

Each command runs with `cwd` pinned to the worktree and no shell. The key is read from the worktree's own `.plan/marshal.json`, so the commands describe the tree being set up. Nothing project-specific is hard-coded in the script: an absent or empty key is a no-op, and a project that declares nothing sees no change.

**The seam is non-fatal.** By the time it runs the plan directory is already resident in the worktree, so a failure never fails the move-in and never rolls it back. Every declared entry is reported in the payload's `worktree_setup[]` as `{command, exit_code, detail}` — `detail` carries the last stderr line, or why the command did not run (a malformed entry is skipped and reported, never run; a launch failure or timeout carries `exit_code` `null`). An unreadable or unparseable `marshal.json` is reported as a single record. The remedy for a failed command is to fix the cause and re-run `prepare`, whose re-entry path runs the commands again.

## Dispatch Protocol (cwd-Pinned Inheritance)

**Applies in state 3 (post-materialization) only.** During the pre-materialization phases there is no worktree on disk; the orchestrator's cwd is the main checkout and subagents inherit that cwd, so `.plan/` and project content resolve to main automatically via the uniform cwd walk-up. No header and no path forwarding are required pre-materialization.

Under the move-based, cwd-pinned model (ADR-002), the worktree binding is carried by the **pinned current working directory**, not by per-call parameter forwarding. At phase-5 materialization the orchestrator pins its cwd to the worktree root after `prepare_execute.py` moves the plan directory and the executor in; every subprocess it spawns — and every subagent it dispatches — inherits that cwd. Because `.plan/` resolution is cwd-relative (`file_ops.get_base_dir()` walks up from cwd to the nearest ancestor containing `.plan/local`), a dispatched subagent resolves the worktree-resident state without being told a path. See [`tools-script-executor/standards/cwd-policy.md`](../../tools-script-executor/standards/cwd-policy.md) for the single cwd-unchanged invariant — it is not restated here.

The consequence for dispatch: subagents do NOT forward `--plan-id` or `--project-dir` to working-tree-touching scripts for path resolution. The pinned cwd already binds them to the worktree. The only structured input a dispatched workflow takes is `plan_id` as the *plan-identifier* prompt-body field (selecting which plan's metadata to operate on — unrelated to cwd binding), per the workflow's own input contract (`execute-task`, the per-phase workflow doc loaded by `execution-context-{level}`).

A short header MAY be embedded as a reinforcement reminder so the never-edit-main-checkout invariant stays salient through free-form delegation:

```text
WORKTREE: cwd is pinned to this plan's worktree (ADR-002 cwd-pinned model).
Resolution is cwd-relative — do NOT forward a worktree path; do NOT pass --project-dir.
All Edit/Write/Read tool calls and raw git/mvn/npm commands operate against the pinned cwd.
NEVER edit the main checkout. See tools-script-executor/standards/cwd-policy.md.
```

The header is a reminder, not a path-routing mechanism — the binding holds whether or not the header is present, because cwd-pinning carries it. Child agents inherit the same pinned cwd and MUST NOT re-derive or forward a worktree path into any further dispatch.

`--project-dir <abs>` survives **only as the escape hatch** for callers invoked outside a pinned-cwd context — post-worktree-removal cleanup, fixture-driven test invocations, or ad-hoc invocations from outside any plan. It binds subprocesses verbatim to the supplied path. Inside a phase-5+ pinned-cwd dispatch it is never needed and MUST NOT be forwarded. `--plan-id` and `--project-dir` remain mutually exclusive at every call site; passing both is a hard error.

## The `git -C {path}` Rule (Worktree Application)

**Applies in state 3 (post-materialization) only.** Pre-materialization, `{worktree_path}` is unset and the universal rule already governs main-checkout invocations (`git -C {main_checkout} ...`); the worktree-specific application below activates the moment Step 2.5 materializes the worktree directory.

The universal "no `cd <path> && <tool>`" prohibition is established in [`persona-plan-marshall-agent/standards/tool-usage-patterns.md`](../../persona-plan-marshall-agent/standards/tool-usage-patterns.md) — that document defines the rule for every tool with a native cwd flag.

**Worktree-specific application**: when a plan runs in an isolated worktree, every git command that targets the plan's working tree MUST use the form:

```bash
git -C {worktree_path} <subcommand>
```

`{worktree_path}` is the value returned by `manage-status get-worktree-path --plan-id {plan_id}`. Never derive it from `pwd`, never substitute `cd {worktree_path} && git ...`, never rely on the agent's process cwd.

When a plan runs against the main checkout (no worktree allocated), substitute the main checkout absolute path for `{worktree_path}` — the structural rule is unchanged, only the target tree differs.

The same `<tool> -C / -f / --prefix / --directory / --rootdir` discipline applies to every tool that operates on a working tree (mvn, npm, uv, pytest, ruff). See the native-cwd-flag table in `tool-usage-patterns.md` for the complete mapping.

## Never-Edit-Main-Checkout Invariant

**Applies in state 3 (post-materialization) only.** Pre-materialization the plan legitimately operates against the main checkout (no worktree exists yet); the invariant takes effect at Step 2.5 materialization and remains in effect until the worktree is removed during cleanup.

While a plan is in flight in an isolated worktree, the agent MUST NOT:

- Edit any file under the main checkout via Edit/Write/Read tool calls.
- Run raw build, test, or lint commands against the main checkout.
- Stage or commit changes from the main checkout's working tree.

Every Edit/Write/Read tool call MUST resolve its target against `{worktree_path}`. Editing the main checkout while a plan runs in a worktree:

- Pollutes the main checkout's uncommitted state with content the plan never committed.
- Bypasses worktree isolation, defeating the whole point of running in a worktree.
- Lets tests silently load stale source via PYTHONPATH — the test runner sees the main checkout's PYTHONPATH entries and reports green while the worktree's edits go entirely unexercised.

This invariant is enforced at four layers:

- **Layer A — `manage-*` scripts** resolve `.plan/` via the uniform cwd walk-up (ADR-002): they find the nearest ancestor of cwd containing `.plan/local`. During phase-5+ the orchestrator's cwd is pinned to the worktree, so these scripts resolve the worktree-resident `.plan/` copy moved in at phase-5 start. They are path-stable for a given pinned cwd by construction.
- **Layer B — Bucket B `--plan-id` auto-routing** binds build / CI / Sonar wrappers to the worktree path internally; the main checkout is not reachable from those subprocess trees.
- **Layer C — Raw tool flags** (`git -C`, `mvn -f`, `pytest --rootdir`, etc.) target the worktree explicitly when the agent invokes external CLIs directly. This is the call-site rule documented in `persona-plan-marshall-agent/standards/tool-usage-patterns.md`.
- **Layer D — Phase-handshake strict-verify drift detection** catches free-form filesystem leaks that escape layers A/B/C. See the next section.

## Layer D: Phase-Handshake Drift Detection

Layers A/B/C cover structured tooling (manage-* scripts, build wrappers, raw tool flags), but they cannot constrain free-form filesystem operations: `Edit` / `Write` / `Read` against an absolute path, `Bash` invocations that ignore `git -C`, external CLIs that accept no cwd flag, or scripts that `chdir` mid-execution. Layer D closes that gap **structurally** by detecting filesystem-state drift at every phase boundary instead of relying on prompt discipline.

### Why Not a `PreToolUse` Hook

A `PreToolUse` hook approach for intercepting `Edit` / `Write` / `Read` tool calls and rejecting any call whose path resolves outside `{worktree_path}` is not viable for two structural reasons:

1. **Host-platform-specific.** Hooks live in `.claude/settings.json` and only fire under the Claude Code CLI host. The same plan running under OpenCode (or any future adapter target) silently loses the enforcement — the hook config is not portable across hosts. This violates the bundle's multi-host design contract.
2. **Brittle in practice.** Hook configurations require absolute-path matching, settings.json mutation by `marshall-steward` (with version drift between bundle releases), and case-by-case allow-list tuning for legitimate `.plan/` writes. Operators routinely disable misbehaving hooks, training muscle memory that masks legitimate violations later.

The chosen approach is host-agnostic and lives on the same code surface as the existing handshake invariants: at every phase boundary, the handshake captures the main checkout's dirty-file set; on the next boundary's `verify --strict`, a proper-superset comparison detects new dirty paths and refuses to advance.

### What Layer D Detects

The **`main_dirty_files`** invariant captures the set of paths reported by `git status --porcelain` against the main checkout, with the `.plan/` exemption keyed on git trackedness (the shared `_plan_state_exemption.partition_plan_state_exemption` predicate): UNTRACKED `.plan/` plan-state artifacts (which legitimately live in the main checkout) are dropped, while a dirtied *tracked* `.plan/` file (`marshal.json`, a `project-architecture` descriptor) is retained as a real leak. The set is persisted on every phase boundary inside `handshakes.toon`.

The **`main_dirty_drift`** check (invoked at verify time, not via the registry) compares the live capture against the captured baseline using **proper-superset semantics**: drift fires when

1. The boundary phase is one of the on-main planning phases (`_PLANNING_PHASES_ON_MAIN` = `1-init` / `2-refine` / `3-outline` / `4-plan`) — gate, see the separation note below — AND
2. `metadata.use_worktree == true` (gate — main-checkout plans dirty freely without enforcement), AND
3. The live dirty-file set is a *proper superset* of the captured baseline (contains every baseline path AND at least one new path).

**Separation from the applicability predicate**: the planning-phase set that gates layer D (`_PLANNING_PHASES_ON_MAIN`, phases 1-4) is the **inverse** of the materialization-phase set that drives the `_worktree_materialized` applicability predicate (`5-execute` / `6-finalize`). They are two distinct phase partitions consulted for two unrelated purposes and MUST NOT be conflated: the applicability predicate answers "is the worktree in play, so do the `worktree_sha` / `worktree_dirty` invariants and the phase-entry assertion apply?", whereas the layer-D gate answers "could a free-form write still leak into the main checkout at this boundary?". Layer D fires only on the planning boundaries because after phase-5 materialization the move model structurally closes the leak-into-main surface — there is no main checkout to dirty once the plan's working state lives in the worktree.

On detection, `phase_handshake verify --phase {N} --strict` exits non-zero with the structured payload:

```text
status: error
error: main_checkout_dirtied_during_plan
plan_id: ...
phase: ...
baseline[]: [...]    # paths dirty at the previous boundary capture
observed[]: [...]    # paths dirty at the current verify
newly_dirty[]: [...] # the set difference — exactly the leaked paths
```

Because detection is **filesystem-state-based** at every phase boundary (not tool-call-based), layer D catches every leak channel uniformly:

- `Bash`-driven writes (`echo > /path/in/main`, `cat ... > path`, `sed -i`, etc.).
- External CLI writes (`prettier --write`, `gofmt -w`, IDE formatters, etc.).
- `Edit` / `Write` / `Read` against absolute paths in the main checkout.
- Subprocess invocations that `chdir` mid-execution.

It catches leaks regardless of which tool produced them — the only question layer D asks is "did the main checkout's dirty set grow between boundaries?".

### Granularity Trade-Off

Layer D operates at **per-phase-boundary** granularity rather than per-tool-call. A leak introduced mid-phase is not detected until the next boundary capture, so the agent may complete additional work on top of the polluted main checkout before the verify fires. This is an explicit trade-off:

- **Recovery is identical either way** — the operator must inspect each leaked path's diff and give an explicit disposition for it (revert that one path, or move the change into the worktree branch) before the boundary advances. Per-tool-call detection would surface the leak earlier but would not change the recovery steps.
- **Filesystem-based detection works across hosts**, while a tool-call hook would not. Granularity is the cost; portability is the benefit.

Plans that need finer-grained enforcement can run `phase_handshake capture` / `verify --strict` at intra-phase checkpoints, but the core contract remains per-phase. (The finalize blocking-findings gate is a *separate* mechanism — `pre_merge_gate merge` in `branch-cleanup`, which runs the `findings-check` verdict for `6-finalize` and owns the merge dispatch — that gates pending findings, not the main-checkout drift this layer-D contract covers; it is not a `capture`/`verify --strict` checkpoint.)

### Recovery Loop

When `phase_handshake verify --phase {N} --strict` fails with `error: main_checkout_dirtied_during_plan`, the operator's recovery path is:

1. **Surface the content of every path in `newly_dirty[]`.** The payload lists the exact paths that leaked into the main checkout between captures — but a path is not a change, and nobody can dispose of content they have not seen. Read each one before anything touches it:

   ```bash
   git -C {main_checkout} diff -- {path}
   ```

2. **Obtain an explicit operator disposition for that one path.** A revert is never automatic and never a default; it happens only on an explicit operator decision about the diff just surfaced. `git -C {main_checkout} checkout -- {path}` destroys uncommitted, unstaged content **irrecoverably** — no reflog covers a worktree file, and nothing (`git fsck` included) brings it back.
   - *Revert* — once the operator has decided the change is unwanted: `git -C {main_checkout} checkout -- {path}` drops the dirty state, and only for that one path. The plan's worktree edits remain unaffected.
   - *Relocate* — when the change is intentional but landed in the wrong tree: stage the file in the main checkout (`git -C {main_checkout} add {path}`), copy the staged blob into the worktree branch, and revert the main-checkout staging. The most reliable mechanical form is `git -C {main_checkout} stash push -- {path}` followed by `git -C {worktree_path} stash pop` from the corresponding stash entry.
3. **Re-run the boundary verify.** Once `git status --porcelain` against the main checkout is back to (or below) the baseline, `phase_handshake verify --phase {N} --strict` returns `status: ok` and the boundary advances.

`.plan/marshal.json` is the **highest-risk member** of `newly_dirty[]`. § "Filter Rule" below retains it precisely because it is tracked, so it reaches this loop — and it is the file an operator is most likely to be carrying uncommitted configuration edits in. Its recovery has a single authority, `plan-marshall:plan-marshall/workflow/planning.md` § "Named recovery case — `.plan/marshal.json`", which this section defers to rather than restates.

The proper-superset rule means the operator does not need to *clean* pre-existing dirty paths — only the **newly-dirty** paths must be addressed before the boundary will advance. This keeps the recovery loop scoped to the actual leak rather than demanding a fully-clean main checkout that may carry unrelated dirty state from before the plan started.

### Filter Rule: `.plan/` Paths Are Excluded Only When Untracked

The invariant's `.plan/` exemption is keyed on git **trackedness**, not on the path prefix (the shared `_plan_state_exemption.partition_plan_state_exemption` predicate, applied identically at capture and verify time). The plan-marshall `.plan/` directory holds mostly UNTRACKED runtime state — plan metadata, status files, lessons-aggregate working state — which during phases 1-4 resolves to the main checkout's `.plan/local/` via the uniform cwd walk-up (cwd is main); dirtying that untracked state is normal phase-boundary bookkeeping and is filtered out of both the capture and the comparison. But a number of files under `.plan/` are git-**tracked** (`marshal.json`, every `project-architecture/**/enriched.json` descriptor); a dirtied tracked `.plan/` file is a real leak into the main checkout and is retained, exactly like tracked source outside `.plan/`. Exempting on the bare prefix would hide those tracked writes, so trackedness is the discriminator.

A user-side hook (the original lesson's proposal) would need a complex allow-list of `.plan/`, `.plan/local/`, `.plan/temp/` etc. patterns to avoid false positives. The handshake-driven approach uses a single canonical trackedness predicate applied identically at capture and verify time, eliminating the allow-list-drift class of bug entirely.

### Baseline-Equal Paths Are Not Drift

The proper-superset rule explicitly tolerates **baseline-equal main-dirty state**: a file that was dirty at boundary N and remains dirty (with the same path) at boundary N+1 is not a leak — it predates the current phase boundary and either pre-dated the plan or was already surfaced at a prior boundary. Only **newly-dirty** paths count.

This matches the operator's mental model ("only flag what changed") and keeps the failure payload focused on the paths that actually need attention.

## Cleanup Ordering: Worktree First, Then Branch

**Applies only when the plan reached state 3 (post-materialization).** A plan that aborts pre-materialization has no worktree to remove; cleanup degenerates to a branch deletion against the main checkout. The ordering below assumes the worktree directory exists on disk.

When a plan completes and the feature branch is ready for deletion, the operations MUST happen in this order:

`worktree-remove` applies three script-enforced refusals, in this order, none of them overridable by `--force`: the reserved-key refusal, then the move-back precondition (step 0), then the cwd-containment test (step 1).

**Reserved-key refusal (script-enforced, the first check).** `worktree-remove --plan-id _orchestrator` returns `error: reserved_worktree_name` before any path resolution, structural probe, filesystem touch, or git call. The key is the reserved shared orchestrator ledger worktree (`marketplace_paths.ORCHESTRATOR_WORKTREE_KEY`), not a plan id, and `worktree-remove` never removes it. The refusal has to come first because the verb's structural probe resolves any `.git`-carrying directory under the worktree root, and the shared ledger worktree is one. It precedes `plan_dir_not_moved_back`, so the reserved key is never answered with a move-back remedy that does not apply to it.

0. **Move-back precondition (script-enforced).** The plan directory MUST already have been moved back to the main checkout (via `integrate_into_main`) before the worktree may be removed — until then the worktree holds the sole authoritative plan-state copy (ADR-002 move model), and removing it would destroy that copy. This is not a prose-only invariant: `worktree-remove` itself refuses with `error: plan_dir_not_moved_back` while the plan state has not landed back. The predicate is **main-anchored, not cwd-relative** — it resolves through `marketplace_paths.resolve_main_anchored_path`, the single sanctioned main-anchored resolver, asking for the live `plans/{plan_id}/status.json` that `integrate_into_main` lands and scanning `archived-plans/` for the `{YYYY-MM-DD}-{plan_id}/status.json` that `manage-status archive` writes. Anchoring the probe to main rather than to the caller's own tree is what makes the guard answer about the tree it protects: a probe that walked up from cwd would let a caller standing inside the worktree satisfy the guard with the very plan-state copy the removal is about to destroy. Using *that* resolver rather than a raw `main_checkout_root()` walk is what makes guard and producer agree: it is the same call `integrate_into_main` computes its destination with, and it honours `PLAN_BASE_DIR` / `set_base_dir()`, which a git-common-dir walk does not — under an active override the two name different trees, and a git-derived probe would refuse a plan whose state genuinely landed. (`main_checkout_root()` is still the right resolver for the verb's `git -C` target, which must name a real git checkout.) It fails **closed** — an unresolvable main anchor is never evidence that the move-back happened. The refusal is NOT overridable by `--force` (`--force` keeps its dirty-tree meaning only) — destroying the sole authoritative plan-state copy has no legitimate fast path; an abandonment flow moves or deletes the plan dir first, then removes the worktree.
1. **Remove the worktree.** The local branch cannot be deleted while it is still checked out in a worktree, which is what fixes this step's position in the order. The caller must also be standing outside the worktree, and that condition is enforced by us rather than by git: `git worktree remove` will delete a worktree that is a shell's current working directory — with or without `--force` — so `worktree-remove` applies its own containment test between `Path.cwd()` and the resolved removal target and refuses with `error: cwd_inside_removal_target` for the target itself or any directory beneath it. That refusal is independent of the move-back guard above (two separate defences, not one shared predicate), is likewise NOT overridable by `--force`, and is remedied by changing directory out of the worktree and re-running. Any uncommitted state in the worktree at this point is a fail-loud condition, and `--force` is never the salvage: forcing *instead of* salvaging destroys work git was never holding a copy of. Salvage first — the user may still want to recover it — and only then remove with `--force` deliberately. That deliberate second step is the one refusal the flag addresses at all (`worktree_remove_failed`; the script-owned refusals above are not overridable by it), and it is the same sequence stated in the `worktree-remove` error-handling row in [`../SKILL.md`](../SKILL.md).
2. **Switch the main checkout to the base branch.** `git -C {main_checkout} checkout {base_branch}`.
3. **Pull the merge commit on the base branch.** `git -C {main_checkout} pull`.
4. **Delete the local feature branch.** `git -C {main_checkout} branch -d {head_branch}`.

After step 1, every git call MUST switch from `git -C {worktree_path}` to `git -C {main_checkout}` because `{worktree_path}` no longer exists on disk. Build / CI / Sonar invocations that previously took `--plan-id` MUST omit it after step 1 (the plan still has metadata, but no worktree to bind to).

On any plan abort or failure path, do NOT auto-remove the worktree — leave it in place so the user can inspect, salvage, or replay. Worktree removal happens only on successful cleanup.

## The `--plan-id` Four-State Contract

Build wrappers (`build-maven`, `build-pyproject`, `build-npm`, `build-gradle`), CI scripts (`tools-integration-ci`), the Sonar wrapper (`workflow-integration-sonar`), and any other Bucket B script that touches a working tree accept `--plan-id` as their working-tree binding flag, with `--project-dir` retained as an explicit override.

The contract has four states — the enumerated rows below are the complete set:

| Invocation | Resolution | Effective working tree |
|------------|-----------|------------------------|
| `--plan-id X` (preferred) | Script resolves through `file_ops.resolve_plan_context`, the single plan-context resolver that owns the one `manage-status get-worktree-path` invocation in the codebase, and binds subprocesses to the resolved `worktree_path`. The resolved path is selected by the producer's published `worktree_state` discriminator, never re-derived from the primitive metadata fields. | The worktree at `<project_root>/.plan/local/worktrees/X/` when `worktree_state` is `materialized`; the cwd-resolved checkout root when it is `pending` (opted in, phase-5-execute has not created it yet) or `disabled`. |
| `--plan-id NO_PLAN` (plan-less sentinel) | The same resolver, taking its sentinel branch. The sentinel has no worktree face at all: `has_worktree` is `False` and `worktree_path` is the checkout root. | The **main checkout**, always — the sentinel never binds to a worktree. |
| `--project-dir <abs>` (override) | Script binds subprocesses verbatim to `<abs>`. Used when a caller already holds an absolute path — e.g., post-worktree-removal cleanup, fixture-driven test invocations. | The supplied absolute path. |
| Neither flag | Script binds subprocesses to the plan root resolved cwd-relatively (the nearest ancestor of cwd containing `.plan/local`; ADR-002). | The cwd-resolved tree — main in phases 1-4, the pinned worktree in phase-5+. |

`--plan-id` and `--project-dir` are **mutually exclusive at every call site**; passing both is a hard error.

When a script invoked with `--plan-id X` resolves no worktree path, the script falls back to the cwd-relative plan root and the caller's `--plan-id` becomes a no-op for path resolution. **Two distinct states reach that fallback, and they are not interchangeable:**

- `worktree_state: disabled` — the plan opted out of worktree mode at init time. No worktree will ever exist for it.
- `worktree_state: pending` — the plan opted IN, but phase-5-execute Step 2.5 has not materialized the worktree yet. This is the ordinary reading for every worktree-bound plan during phases 1-4, and it is a `status: success` the producer instructs callers to fall back on — not an error.

A consumer that only needs a usable working tree may ignore the difference. A consumer whose *answer* depends on it — a skip reason, an operator-facing message, a decision about whether evidence could exist — MUST branch on `worktree_state` rather than on `has_worktree`, which collapses both states to `False`.

`NO_PLAN` is an accepted `--plan-id` value because `validate_plan_id` carves it out ahead of the kebab-case regex (see [`tools-input-validation/SKILL.md`](../../tools-input-validation/SKILL.md) § "The `NO_PLAN` sentinel (plan_id carve-out)"). It is correct only for a caller that genuinely has no plan; a `--plan-id` that failed to resolve must be corrected rather than replaced with the sentinel, which is why the `plan_not_found` envelope ships its sentinel `hint` together with a `hint_caveat`.

### Documented resolver exemptions

The resolver-bypass guard (plugin-doctor rule `plan-path-in-scripts`, form C) reports a working-tree-binding consumer that re-derives a worktree path by hand. Its exemptions are deliberate and come in **two different mechanisms** — a doc that claims a flat zero-bypass invariant here would be wrong:

| Mechanism | Surface | Why it is exempt |
|-----------|---------|------------------|
| Whitelist (permanent, by design) | `tools-file-ops/file_ops.py` | It IS the canonical source — the implementation of `resolve_plan_context` itself. |
| Whitelist (permanent, by design) | `manage-status/manage-status.py` | It is the canonical PRODUCER of `get-worktree-path`, the command the resolver shells out to. Routing it through the resolver would close a cycle. |
| Named baseline-straggler set (shrink-only) | a specific enumerated set of consumers, including `platform-runtime/claude_runtime.py` | Deferred, not permitted. `claude_runtime`'s `_resolve_worktree_status_json` is a layout-convention probe on the session-title hook path, where the resolver would put a subprocess behind every terminal repaint — so that one stays a direct path computation on purpose. |

The straggler set may only **shrink**: removing an entry records a migration, and adding one would license a new un-migrated consumer. Its authoritative contents, the population-derivation arms, and the guard's known limitation (the population is not self-closing) are owned by [`pm-plugin-development:plugin-doctor` rule-catalog.md](../../../../pm-plugin-development/skills/plugin-doctor/references/rule-catalog.md) § `plan-path-in-scripts` — not restated here, so this document cannot drift from the live set.

Every other plan-id-to-working-tree consumer resolves through `resolve_plan_context`.

Bucket A `manage-*` scripts MUST NOT accept `--plan-id` for cwd binding — they resolve `.plan/` via the uniform cwd walk-up regardless of how the script was invoked. (Many `manage-*` scripts already accept `--plan-id` as a *plan-identifier* argument that selects which plan's metadata to read or write — that usage is unrelated to the cwd contract here.) See [`tools-script-executor/standards/cwd-policy.md`](../../tools-script-executor/standards/cwd-policy.md) for the authoritative single uniform cwd-relative rule and the merge-lock exception.

## The Consolidated Branch-Cleanup Verbs

Three verbs — `force-push-with-lease`, `switch-and-pull`, and `prune-local-and-remote-ref` — wrap the branch-cleanup git calls that `branch-cleanup.md` sequences. They share a common resolution pattern and are documented here together because they cross the worktree/main-checkout boundary in a structured way.

### Resolution Pattern

All three verbs accept `--plan-id` as the primary resolution path and `--project-dir` as the escape hatch. They are mutually exclusive; passing both is a hard error.

**Primary path (`--plan-id`)**: The verb resolves the working tree through `file_ops.resolve_plan_context`, the single plan-context resolver that owns the one `manage-status get-worktree-path` invocation. For `force-push-with-lease`, the resolved path is the **worktree** (the branch lives there until `worktree-remove` runs).

For `switch-and-pull`, the plan id is a **validity gate, not a path source**: the verb resolves the **main checkout** root by `git rev-parse --git-common-dir` (`marketplace_paths.main_checkout_root`), which names main's `.git` from anywhere in the repository — including from inside a linked worktree. Main-anchoring is required rather than merely tidy. A cwd-relative resolver only lands on main if cwd is already there, and from phase-5 onward cwd is pinned to the plan's **worktree** (ADR-002); the verb would then run `git checkout {base}` against the worktree and be refused with `main is already used by worktree`, at exactly the moment main is stale. The resolver is deliberately `main_checkout_root`, not `resolve_main_anchored_path` — the latter honours the `PLAN_BASE_DIR` / `set_base_dir()` override, and an override directory is not a git checkout, whereas this verb's `git -C` target must name a real one. When git cannot resolve the common dir the verb returns `error_type: project_dir_not_a_git_repo`.

For `prune-local-and-remote-ref`, the verb derives the main checkout root via the uniform cwd-relative resolution (`file_ops.get_base_dir()` / `marketplace_paths._find_plan_root_from_cwd()`), on the premise that it runs after worktree removal with cwd back on main.

**Escape hatch (`--project-dir [--branch|--head]`)**: Useful in post-worktree-removal cleanup, non-plan contexts, or fixture-driven test invocations where the caller already holds the path. All git calls use `git -C {project_dir}`.

### `force-push-with-lease`

Pushes the feature branch to `origin` with `--force-with-lease` — a lease violation indicates the remote moved since the last fetch and is surfaced as `status: rejected` / `error_type: push_rejected_non_fast_forward` rather than silently overwriting remote state.

Resolution: `--plan-id` → `worktree_path` and `worktree_branch` from `resolve_plan_context`.

**Output** (success):
```toon
status: success
operation: force-push-with-lease
plan_id: PLAN_ID
branch: feature/PLAN_ID
remote: origin
remote_sha: {sha after push}
```

**Typed errors**: `status_module_unavailable`, `worktree_resolution_failed`, `worktree_not_materialized`, `missing_required_arg`, `project_dir_not_a_git_repo`, `branch_not_found`, `push_rejected_non_fast_forward`, `lease_check_failed`, `push_failed`. A resolver failure is classified as `worktree_resolution_failed`, never `plan_not_found` — the plan may exist while the resolution is what failed.

### `switch-and-pull`

Checks out `--base` on the main checkout and pulls from `origin` using `git pull origin {base_branch}` (the explicit form; never plain `git pull`). Captures `pre_sha` and `post_sha` and computes `commits_pulled` via `git rev-list --count`.

Two plans that finish together both run this verb on the same main checkout. When the checkout or the pull meets another git process there — a lock, or a ref or `FETCH_HEAD` the other process wrote in the same moment — the verb repeats checkout and pull as a pair, up to `MAX_ATTEMPTS` times with a short wait between; an error after more than one attempt carries `attempts`. Uncommitted changes (`merge_conflict`) and a base branch the remote does not have (`branch_not_found`) are reported at once, with nothing checked out.

Resolution: `--plan-id` validates the plan through `resolve_plan_context` and is a validity gate only; the target is the main checkout root from `marketplace_paths.main_checkout_root` (`git rev-parse --git-common-dir`), which resolves main from inside a linked worktree. See [Resolution Pattern](#resolution-pattern) above for why cwd-relative resolution cannot serve this verb from phase-5 onward.

**Output** (success):
```toon
status: success
operation: switch-and-pull
plan_id: PLAN_ID
base_branch: main
pre_sha: {sha before checkout}
post_sha: {sha after pull}
commits_pulled: N
```

**Typed errors**: `plan_not_found`, `missing_required_arg`, `project_dir_not_a_git_repo`, `branch_not_found`, `merge_conflict`, `pull_failed`.

### `prune-local-and-remote-ref`

Deletes the local feature branch (`git branch -D {head_branch}`) and, in `local_and_remote` mode, prunes the remote-tracking ref `refs/remotes/origin/{head_branch}` via `git update-ref -d`. An internal `show-ref` guard is issued before `update-ref -d` — if the ref is already absent, the verb returns `status: partial` with `remote_ref_deleted: false` and a `remote_ref_warning`, avoiding a non-zero exit for a ref that `git fetch --prune` (or the PR host) may have already cleaned up.

Safety invariants:
1. Never deletes the currently checked-out branch.
2. Uses force-delete (`git branch -D`) — post-merge squash merges make safe-delete (`-d`) refuse.
3. `show-ref` guard before `update-ref -d` — targeted ref deletion only; no `git fetch --prune`.
4. `local_only` mode skips all remote-tracking ref operations.

Resolution: `--plan-id` → `worktree_branch` from `resolve_plan_context`, and main checkout root via the uniform cwd-relative resolution (`file_ops.get_base_dir()`).

**Output** (success — full deletion):
```toon
status: success
operation: prune-local-and-remote-ref
plan_id: PLAN_ID
head_branch: feature/PLAN_ID
mode: local_and_remote
local_deleted: true
remote_ref_deleted: true
```

**Output** (partial — remote-tracking ref already absent):
```toon
status: partial
operation: prune-local-and-remote-ref
plan_id: PLAN_ID
head_branch: feature/PLAN_ID
mode: local_and_remote
local_deleted: true
remote_ref_deleted: false
remote_ref_warning: "remote-tracking ref refs/remotes/origin/feature/PLAN_ID was already absent — no-op"
```

**Typed errors**: `plan_not_found`, `worktree_not_materialized`, `missing_required_arg`, `project_dir_not_a_git_repo`, `branch_delete_failed`, `unexpected_ref_error`.

### Sequencing with `worktree-remove`

The three consolidated verbs are designed to be invoked **after** `worktree-remove` because they target the main checkout; `worktree-remove` is `worktree-first` (it removes the worktree directory before deleting the branch ref). The sequence in `branch-cleanup.md` enforces:

1. `worktree-remove --plan-id {plan_id}` — removes the worktree directory and its local branch ref.
2. `switch-and-pull --plan-id {plan_id} --base {base_branch}` — checks out base and pulls on the main checkout.
3. `prune-local-and-remote-ref --plan-id {plan_id} [--mode ...]` — deletes the local branch (post-removal cleanup) and the remote-tracking ref.

`force-push-with-lease` runs **before** `worktree-remove` (the branch must still be checked out in the worktree when pushing). After `worktree-remove`, the worktree path is gone; callers that need to reference the branch path must switch to `--project-dir {main_checkout}` + `--branch {head_branch}` (the `--plan-id` path for `force-push-with-lease` resolves the worktree path — if the worktree no longer exists, the verb will fail with `project_dir_not_a_git_repo`).

See `phase-6-finalize/standards/branch-cleanup.md` for the canonical sequencing and the Conflict-Severity Classifier that gates interactive confirmation.

## The `worktree-rebase-to` Verb

`git_workflow worktree-rebase-to --plan-id X --base BRANCH` rebases the worktree's branch onto `--base` after detecting which of eight documented worktree states applies. The verb is intentionally narrow — it does not stash, force, or salvage; the caller is responsible for setting the worktree to a rebaseable state before invoking it.

### Resolution

`--plan-id X` resolves the worktree path via `resolve_plan_context`. Every git invocation issued by the verb uses `git -C {worktree_path} <subcommand>` per the rule above; the main checkout is never modified.

### The 8-State Matrix

| State | Detection | Status | Action |
|-------|-----------|--------|--------|
| `clean` | branch and base point at same commit (ahead/behind both 0) | `success` | no-op, returns `action: noop` |
| `dirty` | `git status --porcelain` reports any modified, staged, or untracked entries | `error` | rejects with `dirty_worktree`; caller MUST stash, commit, or discard |
| `ahead` | branch has commits not on base; base has none branch lacks (or both diverge) | `success` | rebases commits onto base via `git rebase {base}`; returns `action: rebased` when the rebase replayed commits, `action: noop` when it replayed none |
| `behind` | base has commits branch lacks; branch has none base lacks | `success` | rebases to incorporate base commits via `git rebase {base}`; returns `action: rebased` when the rebase replayed commits, `action: noop` when it replayed none |
| `conflict` | rebase produces conflicts (`rebase-merge` or `rebase-apply` exists in the worktree's git dir after non-zero exit — resolved with `git rev-parse --absolute-git-dir`, because in a linked worktree `.git` is a pointer file) | `conflict` | leaves rebase in progress with conflict markers; caller resolves and runs `git rebase --continue` or `git rebase --abort` |
| `detached` | `git symbolic-ref --short HEAD` returns non-zero (no checked-out branch) | `error` | rejects with `detached_head`; caller MUST check out a branch first |
| `missing-base` | `git rev-parse --verify {base}^{commit}` returns non-zero | `error` | rejects with `missing_base`; caller MUST fetch or correct the base ref |
| `missing-target` | resolved worktree path is not a directory on disk | `error` | rejects with `missing_target`; caller MUST recreate the worktree (e.g., `worktree-create`) |

The first six states are detected by inspection before any rebase runs; `conflict` is determined by the rebase attempt itself. `clean` is a no-op; `ahead` and `behind` both attempt the rebase (the detected state is preserved in the response so callers can distinguish what was relocated).

**`action` is derived from the rebase's effect, not from the detected state.** The verb compares the pre-rebase and post-rebase HEAD SHAs (returned as `pre_sha` and `post_sha`) and reports `action: rebased` only when the rebase actually replayed commits and moved HEAD; an attempted rebase that replayed nothing reports `action: noop` with `pre_sha == post_sha`. A strictly-`ahead` branch whose commits already sit on top of the base tip is the common case: the state is `ahead`, the rebase runs, and the honest verdict is `noop`. Callers that record whether work was performed MUST read `action`, never infer it from `state`. The SHA pair rides only on the two states that actually attempt a rebase (`ahead` and `behind`); the `clean` state returns `action: noop` from an early return that never runs `git rebase`, so it carries neither SHA.

### Output Contract

```text
status: success | error | conflict
plan_id: {echo}
worktree_path: {resolved}
base: {echo}
state: clean | dirty | ahead | behind | conflict | detached | missing-base | missing-target
head_branch: {when detected}
ahead: {commits ahead of base, when detected}
behind: {commits behind base, when detected}
action: noop | rebased   # success only; derived from pre_sha vs post_sha, not from state
pre_sha: {HEAD before the rebase attempt}    # rebase-attempted success only
post_sha: {HEAD after the rebase attempt}    # rebase-attempted success only
executor_drift: ok | drift | unknown         # success only
executor_regenerated: true | false           # success only
executor_detail: {what the refresh did, or why it did nothing}   # success only
conflicts[N]: [paths]    # conflict only
error: {error_code}      # error or conflict only
message: {human-readable summary}
```

### Post-Rebase Executor Refresh

The per-tree executor (`.plan/execute-script.py`) is **derived state**: it embeds a notation→path map generated from the bundle tree as it stood when the worktree was materialized. A rebase replays the branch onto a newly-fetched `origin/{base}`, so when those upstream commits added, removed, or renamed a bundle script the embedded map stops describing the tree — and every later dispatch in that worktree resolves against a stale map, leaving a notation introduced upstream unresolvable.

`worktree-rebase-to` therefore refreshes the worktree executor as part of a successful rebase. The refresh lives in this verb rather than in any caller because **every** finalize rebase routes through it — this verb is the single seam, and it already knows whether the rebase replayed anything. Callers today include `finalize-step-sync-baseline` (`order: 1`), `automatic-review` (`order: 30`, refusal-recovery path), and `branch-cleanup` (`order: 70`); that roster is illustrative rather than closed, and the placement is chosen precisely so a **new** caller inherits the refresh without having to know it exists.

Three conditions bound it, each observable on the payload:

| Condition | Behaviour |
|---|---|
| The rebase replayed no commits (`action: noop`, including the `clean` early return) | No probe. Nothing entered the tree, so the map cannot have drifted — reported as `executor_drift: ok`, `executor_regenerated: false`. |
| The rebase replayed commits | Probe `generate_executor drift`, which compares the executor's **embedded** mappings against live bundle state — a precise answer to "did the script set change?", not a guess from changed paths. Regenerate only on a positive `drift` verdict. |
| The drift verdict is indeterminate (`executor_drift: unknown`) | **Regenerate nothing.** A tree with no vendored `marketplace/bundles` — every consumer project of plan-marshall — cannot produce a meaningful verdict, and generating there can exit 0 having written nothing, replacing a working executor with an empty one. That is strictly worse than the stale map: a stale map fails one dispatch loudly and is repairable via `/marshall-steward`, while an empty executor breaks every dispatch. The verdict is reported and acted on by nobody. |

**The refresh is non-fatal.** By the time it runs the rebase has already succeeded and moved HEAD, so a refresh failure is reported in `executor_detail` and never converted into a rebase failure — otherwise a caller would abort a rebase that worked.

This is the **worktree-side** regeneration. It is distinct from the meta-project-only, post-merge regeneration of *main's* executor performed by `project:finalize-step-sync-plugin-cache` (`order: 85`), and from the universal generation of a *new* worktree's executor at move-in (`prepare_execute`). All three keep the executor per-tree derived state per ADR-002; none file-moves it.

### Conflict Handling

The default behavior on conflict is **leave-in-place**: the rebase remains in progress and the working tree carries conflict markers. This lets the caller inspect the conflicts (the paths are enumerated in `conflicts[]` via `git diff --name-only --diff-filter=U`) and choose between manual resolution (`git rebase --continue`) and abandonment (`git rebase --abort`). The verb never auto-aborts because the caller — typically a higher-level workflow — owns the decision.

Per the never-edit-main-checkout invariant above, `worktree-rebase-to` operates exclusively against `{worktree_path}`; the main checkout's HEAD, index, and working tree are untouched even when the rebase fails.

## Related

- [`persona-plan-marshall-agent/standards/tool-usage-patterns.md`](../../persona-plan-marshall-agent/standards/tool-usage-patterns.md) — universal "no `cd && <tool>`" rule, native cwd flags for every tool.
- [`tools-script-executor/standards/cwd-policy.md`](../../tools-script-executor/standards/cwd-policy.md) — the single uniform cwd-relative resolution rule and the merge-lock exception for marketplace scripts.
- [`phase-5-execute/SKILL.md`](../../phase-5-execute/SKILL.md) — Dispatch Protocol section anchors the Worktree Header at the orchestration layer.
- [`execute-task/SKILL.md`](../../execute-task/SKILL.md) — execute-task input contract surfaces `plan_id` so the skill can resolve the worktree internally.
- [`tools-integration-ci/SKILL.md`](../../tools-integration-ci/SKILL.md) — CI leaf subcommands accept `--plan-id` for worktree-aware invocation.
- [`phase-6-finalize/standards/branch-cleanup.md`](../../phase-6-finalize/standards/branch-cleanup.md) — applies the cleanup ordering during finalize.
