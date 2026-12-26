# Thin Agent Pattern

The plan-marshall bundle uses thin agents that delegate to skills for actual work.

---

## Overview

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                                                                             │
│                         THIN AGENT PATTERN                                  │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                                                                      │  │
│  │   ORCHESTRATOR                                                       │  │
│  │   ════════════                                                       │  │
│  │                                                                      │  │
│  │   /plan-marshall action=outline plan=X                                │  │
│  │         │                                                            │  │
│  │         ▼                                                            │  │
│  │   ┌──────────────────────────────────────────────────────────────┐  │  │
│  │   │                         SKILL                               │  │  │
│  │   │                         ═════                               │  │  │
│  │   │                                                              │  │  │
│  │   │   1. Load system skills                                      │  │  │
│  │   │   2. Load domain extension skills                            │  │  │
│  │   │   3. Spawn Task agents (if needed)                           │  │  │
│  │   │   4. Aggregate results                                       │  │  │
│  │   │                                                              │  │  │
│  │   │   ┌────────────────────────────────────────────────────────┐│  │  │
│  │   │   │                  SPAWNED AGENTS                        ││  │  │
│  │   │   │                  ══════════════                        ││  │  │
│  │   │   │                                                        ││  │  │
│  │   │   │   • Run in parallel (isolated context)                 ││  │  │
│  │   │   │   • Analyze files                                      ││  │  │
│  │   │   │   • Return structured results                          ││  │  │
│  │   │   │                                                        ││  │  │
│  │   │   └────────────────────────────────────────────────────────┘│  │  │
│  │   │                                                              │  │  │
│  │   └──────────────────────────────────────────────────────────────┘  │  │
│  │                                                                      │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Invocation Patterns: Skill vs Task

> **This document is the single source of truth (SSOT) for the leaf/dispatch-topology invariant.** The normative rule is: *a dispatched subagent is a leaf — it cannot spawn further subagents; all cross-envelope `Task:` dispatch originates only from the main-context orchestrator.* Every other document in the marketplace cross-references this section rather than restating the rule or duplicating the diagrams below. When a workflow step running inside a dispatched envelope needs a further dispatch, the leaf returns a signal to the orchestrator, which owns the dispatch.

Understanding when to use `Skill:` vs `Task:` is critical for proper context management.

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                                                                             │
│                    INVOCATION PATTERNS                                      │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                                                                      │  │
│  │  Skill: skill-name                                                   │  │
│  │  ════════════════                                                    │  │
│  │  • Stays in CALLER'S context                                         │  │
│  │  • Inherits caller's ability to spawn Task agents                    │  │
│  │  • No context isolation                                              │  │
│  │  • Use for: phase skills, domain extensions                          │  │
│  │                                                                      │  │
│  ├──────────────────────────────────────────────────────────────────────┤  │
│  │                                                                      │  │
│  │  Task: agent-name                                                    │  │
│  │  ═══════════════                                                     │  │
│  │  • Creates NEW subagent context                                      │  │
│  │  • CANNOT spawn further Task agents (subagent constraint)            │  │
│  │  • Full context isolation                                            │  │
│  │  • Use for: leaf-level analysis, focused work                        │  │
│  │                                                                      │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                                                                      │  │
│  │  KEY CONSTRAINT: Subagents cannot spawn other subagents              │  │
│  │  ═══════════════════════════════════════════════════                 │  │
│  │                                                                      │  │
│  │  Main Conversation                                                   │  │
│  │    → Skill: phase-3-outline      ← STAYS in main context             │  │
│  │      → Skill: ext-outline-workflow ← STAYS in main context             │  │
│  │        → Task: analysis-agent    ← CAN spawn (from main context) PASS   │  │
│  │                                                                      │  │
│  │  Main Conversation                                                   │  │
│  │    → Task: some-agent            ← Creates SUBAGENT context          │  │
│  │      → Skill: some-skill         ← In subagent context               │  │
│  │        → Task: other-agent       ← CANNOT spawn (subagent) ✗         │  │
│  │                                                                      │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Decision Guide (canonical)

This table is the canonical rule for choosing `Skill:` vs `Task:`. A workflow whose logic requires a further `Task:` dispatch MUST run from the main context (via `Skill:`), because a dispatched subagent is a leaf and cannot spawn subagents.

| Scenario | Use | Reason |
|----------|-----|--------|
| Workflow needs `AskUserQuestion` against the user | `Skill:` (main context) | Subagents cannot reach the user |
| Workflow spawns further `Task:` dispatches internally | `Skill:` (main context) | Subagents cannot spawn subagents — the dispatch must originate from the orchestrator |
| Workflow is a focused, self-contained LLM job with a return-TOON contract | `Task: execution-context-{level}` | Pinned model/effort per role key, isolated context |
| Per-iteration parallel work (one envelope per input item) | `Task:` fan-out from the orchestrator | Only when each subagent runs independently; the fan-out originates from the main context |
| A leaf envelope reaches a step that calls for a further dispatch | return a signal to the orchestrator | The leaf does NOT dispatch; the orchestrator reads the return signal and owns the dispatch |

### Dispatch-overload note: in-context `Skill:` load is NOT a `Task:` dispatch

The word "dispatch" is overloaded — guard against reading every `execute-task` reference as a per-task `Task:` subagent dispatch. The `phase-5-execute` envelope LOADS `execute-task` **in-context** once per task (a `Skill:` load — leaf-legal, inheriting no new dispatch capability and spawning no subagent), which is categorically distinct from a `Task:` subagent dispatch. A leaf must therefore **never** return a `leaf_cannot_dispatch_execute_task` signal: loading `execute-task` is an in-context `Skill:` load the leaf performs itself, not a dispatch it needs the orchestrator to perform.

The same note fixes the granularity framing. The phase-5-execute dispatch unit is **budget-bounded** — explicitly NEITHER per-task NOR per-deliverable: one `execution-context` envelope greedily runs the task loop over as many tasks as the per-task budget reserve permits (bundling several small deliverables into one envelope and possibly spanning a single large deliverable across several envelopes), loading `execute-task` in-context per task, and yields to the orchestrator only at a TASK boundary (budget sentinel / `verification_handback` / `triage_required` / `baseline_drift`). Deliverable boundaries govern the Step 10 per-deliverable commit + focused-build **sub-events**, which fire within OR across envelopes and are **NOT** dispatch boundaries.

**One-context-per-phase invariant (durable contract).** Each core phase completes in exactly ONE `execution-context` dispatch per envelope group — `envelope_count` dispatches (typically 1), and NEVER one dispatch per task. The orchestrator's phase-5 dispatch MUST therefore wire its `workflow:` field to `plan-marshall:phase-5-execute/SKILL.md` (the envelope-loop runner that LOADS `execute-task` in-context per task), NOT to `plan-marshall:execute-task/SKILL.md` (the single-task runner). Because the `execution-context` dispatcher **executes the `workflow` doc** (the `skills[]` list is loaded only for context), wiring the single-task runner as the `workflow` makes the leaf run exactly one task and echo `task_complete` — the dispatch defeat. `execute-task`'s `next_action: task_complete` is a **per-task signal** the phase-5-execute envelope loop consumes internally to advance to the next same-`envelope_id` task; it is NEVER the envelope's terminal return. A leaf that returns the bare `task_complete` payload verbatim while pending same-envelope tasks remain has committed the **`task_complete_returned_verbatim`** defect. The envelope's terminal return is always a wrapped phase-5-execute payload — a `budget_yield` yield, a clean-exit success, a fatal error, a `blocked` triage signal, or an `infeasible` verdict — never a bare per-task `task_complete`.

### Leaf cannot fire AskUserQuestion — return a prompt-required envelope

A dispatched `execution-context` leaf **cannot fire `AskUserQuestion`**. Operator input is unreachable inside a dispatched envelope at runtime: a dispatched subagent does not actually receive the `AskUserQuestion` tool (independently reproduced across live dispatches — the tool is absent from the leaf's runtime tool set, so the `execution-context` declaration does not advertise it). A leaf that "fires" `AskUserQuestion` silently falls through to a default instead of prompting, so the operator never sees the question and the choice is made without them.

The `execution-context` agent declaration is reconciled with this runtime reality: it does NOT list `AskUserQuestion` (the prompt-required envelope below is the sanctioned operator-input path). Its declared `Grep` / `Glob` are legitimate search intent, but the harness MAY deny them to a subagent; when it does, the leaf discovers through the structured architecture inventory (`architecture find` / `search --content` / `which-module` / `files`, structured queries first) and scans an already-known file with `Read` — Bash `grep`/`find` and git's `grep` subcommand are blocked unconditionally by the file-operation hard rule and its hook, so they are NOT a fallback. A broad content sweep is served by `architecture search --content --pattern P`, which the leaf reaches for FIRST; only a sweep over a tree the inventory does not walk (`.claude/**`, `.github/**`, gitignored paths) is returned to the orchestrator as a coverage gap — and in neither case may the leaf silently degrade to spot-checks. See [`execution-context.md` § "Runtime tool availability for dispatched leaves"](../../../agents/execution-context.md) for the agent-side contract.

**`architecture find` is a path-name match, not a content search — do not read its zero-result as an empty population.** `find --pattern` matches against inventory PATHS (`fnmatch`), never file bodies; a pattern shaped like content you expect to find inside a file (a renamed enum value, a retired token) can legitimately return `count: 0` while the tree still carries dozens of live occurrences whose paths simply don't contain the pattern. Reach for the sibling verb instead: **`architecture search --content --pattern P` is the sanctioned tree-wide content sweep**, answering "which files CONTAIN this" over the same module-attributed inventory. Add `--literal` for a fixed token. Its `files_scanned` field is what makes a zero trustworthy — `count: 0` with `files_scanned: N` is a real negative, `files_scanned: 0` means nothing was searched — and `unreadable[]` reports any file it could not open rather than dropping it silently. See [`../../manage-architecture/standards/client-api.md`](../../manage-architecture/standards/client-api.md) § search for the response contract and the inventory-scope boundary.

When a deliverable's own acceptance criteria require the sweep to be *pinned as a regression test* (proving zero orphaned references to a retired token stays true), a dedicated pytest module that walks the text files directly and asserts zero hits per token is still the shape to author — see `test/plan-marshall/test_lane_refactor_cleanup_sweep.py`'s `_grep`/`_assert_zero` pair (one assertion per retired token, failure message naming the offending `file:line`). One authoring pitfall to avoid when copying it: gate the walk's skip-list (`__pycache__`, `.git`, `node_modules`, etc.) against each file's path RELATIVE to the walked root, never against the file's absolute `path.parts` — a plan executes from inside a worktree whose absolute path already contains a directory named `.plan` (`.../.plan/local/worktrees/<plan>/...`), so an absolute-path skip-list check matches that segment on every file and silently skips the entire tree, passing every "zero hits" assertion by scanning nothing.

The canonical contract — the direct corollary of the leaf/dispatch-topology invariant above (a leaf cannot spawn a subagent; it likewise cannot reach the operator) — is:

> When a dispatched leaf reaches a point where it would prompt the operator, it MUST NOT call `AskUserQuestion`. Instead it computes everything the prompt needs (the options, the recommended default, any previews) and returns a **prompt-required envelope** — a structured block on its return TOON — for the inline (main-context) orchestrator to own. The orchestrator fires the `AskUserQuestion` and performs any resulting persistence; the leaf performs none of the operator-facing interaction.

This is the same escalation-envelope pattern the marketplace already uses for the other leaf-cannot-do-it cases, generalized from these shipped precedents:

| Dispatched leaf | Prompt-required envelope it returns | Orchestrator that owns the prompt |
|-----------------|-------------------------------------|-----------------------------------|
| `automatic-review/SKILL.md` § "`escalate_ask` return (timeout escalations)" (re-review timeout) | `status: escalate_ask` with `prompt_options[]` | `phase-6-finalize/SKILL.md` Step 3 (item 7a) |
| `phase-3-outline/SKILL.md` Step 12 (open design questions) | `outline_prompt` block on the return TOON | `plan-marshall/workflow/planning-outline.md` § Action: outline |
| `phase-2-refine/SKILL.md` Step 11 (below-threshold confidence-loop clarification) | `refine_prompt` block on the return TOON | `plan-marshall/workflow/planning.md` § 2-Refine Phase |
| `execute-task/SKILL.md` Handle-Verification (scope-deviation / `smart_and_ask` gates) · `phase-5-execute/SKILL.md` Step 11 triage | `status: escalate_ask` with `prompt_options[]` | `plan-marshall/workflow/execution.md` § Post-return `escalate_ask` batched deviation dispatch |

All four entries are **persist-and-continue blocks** (`escalate_ask`, `outline_prompt`, `refine_prompt`): they ride back on an otherwise-complete return, and the orchestrator fires the prompt and applies the resolution post-return (persisting metadata, adjusting references, or baking answers into an at-most-once re-dispatch). None requires the leaf to accept a resolution *input* back into the same leaf turn. Every option string an orchestrator assembles from one of these envelopes obeys the option-text-names-the-branch authoring rule: each option's label MUST name what the branch it selects actually does. [`operator-prompt-authoring.md`](operator-prompt-authoring.md) is the governing authoring standard for every option string in a prompt-required envelope — it defines the two-sided contract, the verify-per-option obligation, and the re-check-both-sides-on-either-change rule.

**Corollary — main-context workflows are exempt.** A workflow that runs in the main context (loaded via `Skill:`, not dispatched via `Task:`) — e.g. `phase-1-init` (which runs inline in the orchestrator, firing all six of its operator prompts natively), `plan-marshall/workflow/planning.md`'s list / cleanup / lessons menus, `triage.md`, `verification-feedback.md`, and the inline `phase-6-finalize` dispatcher steps — CAN and does fire `AskUserQuestion` directly, because it is not inside a dispatched envelope. The contract binds only the dispatched leaf. **Every dispatched-leaf prompt site now routes through this pattern:** `phase-2-refine` Step 11's below-threshold confidence-loop clarification returns a `refine_prompt` envelope owned by `planning.md` § 2-Refine Phase, and the `execute-task` / `phase-5-execute` scope-deviation and `smart_and_ask` gates return an `escalate_ask` envelope owned by `execution.md` § Post-return `escalate_ask` batched deviation dispatch — no dispatched-leaf `AskUserQuestion` call site remains.

### Leaf must record its terminal outcome BEFORE composing its return

A dispatched leaf **must land its terminal `mark-step-done` before it composes its return TOON** — never as a trailing action taken after the return is assembled. This corollary of the leaf/dispatch-topology invariant binds **every dispatched leaf**, not only the external (`project:` / `bundle:skill`) finalize steps whose own contract document happens to spell it out. Once a leaf returns, its turn is over: it has no further opportunity to write, so a record deferred until "after" the return is a record that never happens. The dispatcher then observes a step that reports success while leaving no terminal outcome on `status.metadata.phase_steps`, which deadlocks the `phase_steps_complete` handshake at the phase transition.

The contract is two-sided, and both halves are structural:

> **Leaf side** — before composing the return TOON, the leaf MUST call `manage-status mark-step-done` with its terminal `--outcome` (`done` / `skipped` / `loop_back` / `failed`). Record first, then compose and emit the return. A leaf that treats the record as a post-return step has violated the contract even when its work succeeded.
>
> **Dispatcher side** — a `status: success` return whose step fails `assert-step-recorded --require-terminal` with `step_record_missing` is a **leaf-attributable contract violation**, not a reconcilable condition the dispatcher should paper over. The dispatcher records the violation against the offending step (`mark-step-done --outcome failed`), logs it attributed by step id, and HALTS; it MUST NOT synthesize the missing record on the leaf's behalf, because doing so would launder a broken leaf into an apparently-clean run.

The dispatcher-side guard that detects the violation — `manage-status assert-step-recorded --require-terminal`, run after every dispatched-step return by `phase-6-finalize/SKILL.md` Step 3 item 5d ("Post-dispatch completion guard") — is a **backstop detector, not the fix**. It converts a silent handshake deadlock into an attributed per-step failure, but it cannot make the omitted write happen. The fix is authoring the call in the right place: before the return is composed. Detector and authoring rule are paired, never redundant.

The single sanctioned non-terminal return is the **`escalate_ask` carve-out**: a leaf returning `status: escalate_ask` legitimately records no terminal outcome, because the continuation — firing the operator prompt — is owned by the orchestrator, not the leaf (see § "Leaf cannot fire AskUserQuestion — return a prompt-required envelope" above for why the leaf cannot own that prompt). The dispatcher's completion guard skips the terminality assertion for exactly that return shape; every other return shape is subject to it.

The per-step authoring mechanics — the `--step` composed-manifest-catalog-key contract and the `--display-detail` constraints — are the external-step contract's own concern and live in [`../../phase-6-finalize/standards/external-step-contract.md`](../../phase-6-finalize/standards/external-step-contract.md) § "Required termination". This section owns the invariant; that document owns the mechanics.

### Leaf cannot reap a backgrounded build — run `per_task` inline, hand `orchestrator`-tier back

A dispatched `execution-context` leaf **cannot reap a backgrounded build.** Only the component that owns a build's `run_in_background: true` dispatch receives its completion notification; a leaf that backgrounds a build then returns loses the running job — the orchestrator that re-reads the leaf's return never receives the background-completion signal, and the build's exit status is silently dropped. This is the fourth corollary of the leaf/dispatch-topology invariant above (a leaf cannot spawn a subagent, cannot reach the operator, must record its terminal outcome before composing its return, and cannot reap a backgrounded build), and it is the **single source of truth** for build-tier ownership on the leaf boundary:

> A dispatched leaf runs only `per_task`-tier build/verify steps and branches on `execution_tier`:
> - **`execution_tier: per_task`** — the leaf runs the build **inline** (synchronously) via `Bash` with `timeout: bash_timeout_seconds * 1000`, and reads the result TOON in the same turn. It MUST NOT background a `per_task` build.
> - **`execution_tier: orchestrator`** — the build is not runnable in-leaf: either its stamped bound exceeds the foreground window the seam states for the active target, or the command has never been measured and the resolve failed closed. The leaf MUST NOT run it (inline OR backgrounded); it returns control to the main-context orchestrator, which owns the long build through the [`await-long-running`](../../plan-marshall/workflow/await-long-running.md) detach-and-notify seam. The `await-long-running` seam is the ONLY component permitted to background a build, because it also owns the wake-on-notification reap.
>
> In neither tier does a leaf dispatch a build-class command with `run_in_background: true`. Backgrounding a build is exclusively the orchestrator-owned `await-long-running` path for the non-daemon fallback, never for a daemon-routed build. One runnable rule: the wrapper call for a daemon-routed build returns within a bound below the per-call ceiling with a terminal result or a live running status plus job id, and the orchestrator re-attaches with a bounded wait on that id; backgrounding (`run_in_background`) is named only for the non-daemon fallback, never for a daemon-routed build.
>
> Single running hand-back contract on every tier: a `running` hand-back (live running status plus daemon `job_id`) is never a verdict the leaf consumes — on `per_task` and `orchestrator` alike the leaf carries the step id in `pending_verify_steps[]`, sets `verification_handback: true`, and returns control so the orchestrator re-attaches with a bounded `wait` on that id.

**The tier is resolved live, at the moment the leaf would run the build.** `execution_tier` is derived from two run-config quantities `manage-architecture` reads — whether the command key has been **measured at all**, and the **adaptive learned build duration** behind `bash_timeout_seconds` — and every intervening build moves both. An unmeasured step tiers `orchestrator` until its first observed run, and a step whose learned duration sits near the foreground window (the `foreground_window_seconds` the `harness bash-timeout-ceiling` seam states beside the ceiling, resolved per active target) crosses that window in ordinary operation, so no compose-time value can stand in for the tier at execute time. The leaf accordingly resolves the tier itself, immediately before running each build/verify step, and branches on that live verdict.

`manage-execution-manifest` `compose` also stamps each `phase_5.verification_steps` entry's compose-time `execution_tier` into `phase_5.step_execution_tier` (a per-step record list), but that stamp is **advisory** — it tells the orchestrator how many orchestrator-tier steps to expect and gives a retrospective the compose-time picture. When the stamp and the live resolve disagree, the **live resolve wins**; `plan-marshall/workflow/execution.md` § "Orchestrator-tier phase-5 verification" is the handler for the yield the leaf returns when the live tier is `orchestrator`. See [`../../manage-execution-manifest/SKILL.md`](../../manage-execution-manifest/SKILL.md) § "Per-step execution_tier stamping" and [`../../manage-execution-manifest/standards/decision-rules.md`](../../manage-execution-manifest/standards/decision-rules.md) § "execution_tier Stamping" for the composer contract.

This mirrors the escalation-envelope pattern of the other leaf-cannot-do-it cases: the leaf does the work it *can* do (run the `per_task` build inline) and hands back the work it *cannot* (the `orchestrator`-tier long build) rather than attempting a backgrounded run it can never reap. The tier-agnostic `kind=build` freshness stamp is written at the executor dispatch boundary regardless of which tier ran the build (see [`../../manage-change-ledger/SKILL.md`](../../manage-change-ledger/SKILL.md)), so the orchestrator-detached build is ledger-stamped identically to an inline `per_task` build — the per-deliverable commit that consumes the stamp fires unconditionally at the chain-tail regardless of the tier that produced it.

---

## Foundational Skills: load or fail closed

A skill named in a body's `## Foundational Practices` block is a **precondition of running that body**, not a suggestion. When a declared foundational skill cannot be loaded, the phase **aborts with an error**. It is never skipped, never downgraded to a warning, and never proceeded-with-absent.

> **Load-or-fail-closed.** A foundational skill that fails to load MUST abort the phase with a structured error naming the skill and the load failure. The two forbidden alternatives are the two that read as success: skipping the load silently, and logging a warning and continuing. Either one turns a body whose rules are now half-applied into a run that reports itself as a completed phase.

**Why fail closed, specifically.** Every rule a foundational skill carries is a rule the calling body has deliberately delegated. A body that proceeds without it does not become a smaller version of itself; it becomes a body whose own steps are followed by a set of constraints nobody is applying — the tool-usage discipline, the refusal to improvise script subcommands, the enforcement block. Each of those has a failure mode that produces *plausible output*. A phase that skipped its foundational skill and then improvised a `manage-*` subcommand can emit a complete-looking task list built on an invented verb. A warning makes that indistinguishable on the run's face: the phase advanced, artifacts were written, and the one signal that the rules were not in force has been filed alongside ordinary noise. Failing closed costs a re-dispatch; proceeding costs a wrong artifact that every later gate reads as real.

**This document owns the rule.** The six lifecycle bodies that gate phase progression carry the directive in their `## Foundational Practices` block and **point here** — `phase-1-init`, `phase-2-refine`, `phase-3-outline`, `phase-4-plan`, `phase-5-execute` and `plan-orchestrator`. They do not restate the rule, because six restatements of one rule is six documents free to drift, and a drift between two phases means the same run enforces the same requirement in one place and not the other.

**The coverage rule — and its honest boundary.** The ENFORCED surface is the six lifecycle bodies: a body that joins them gains the directive and the pointer in the same change, and `test/plan-marshall/plan-marshall/test_foundational_skill_completeness.py` re-derives the block population on every run, so a new block is a red build rather than an uncovered surface discovered later.

Eight further marketplace bodies carry a `## Foundational Practices` block today and are **not** part of the enforced surface: `automatic-review`, `execute-task`, `plan-retrospective`, the four `recipe-*` bodies (`recipe-code-review`, `recipe-lesson-cleanup`, `recipe-security-audit`, `recipe-surgical-fix`) and `pm-plugin-development`'s `recipe-fix-argparse-rejection`. The same test module ASSESSES them — it asserts every skill they name resolves, and that a retired notation cannot — so their declarations are known-sound. It does not assert the fail-closed directive on them, and they carry neither the directive nor a pointer here, so a load failure inside one of those eight is **not** fail-closed today. Widening the enforced surface to them is a separate change; this rule states the boundary as it stands rather than implying coverage it does not have. Bodies that declare no foundational skill are outside the rule entirely: there is nothing to fail to load.

**Not a catalogue addition.** This rule is a *rule about loading*, not an entry in the skill index, and is deliberately not added to the always-loaded index. The always-loaded index is a catalogue of what exists; the staleness question this rule answers — does a deployed tree still name a skill the marketplace retired — is a **query over the generated target trees**, and belongs with the query that asks it, not with a list that is loaded on every dispatch.

**Retired notation is a fail-closed trigger too.** A foundational-skill name the marketplace has retired cannot be loaded, so it lands in this rule's own case. Retired vocabulary is not resurrected by a body that names it: the discipline is to delete the name from the body, not to author a new skill so the name resolves. `plan-marshall:dev-agent-behavior-rules` is the canonical worked example — retired, present in no `marketplace/bundles/**` source, and pinned as such by `test/plan-marshall/manage-architecture/test_skills_by_profile_staleness_guard.py`. A body that names it is naming something that does not exist, and the correct repair is on the naming side.

---

## Agent Inventory

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                                                                             │
│                      1 AGENT (plan-marshall bundle)                         │
│                                                                             │
│  ┌──────────────────────┬────────────────────────────────────────────────┐ │
│  │ AGENT                │ PURPOSE                                        │ │
│  ├──────────────────────┼────────────────────────────────────────────────┤ │
│  │                      │                                                │ │
│  │ execution-context    │ Generic dispatcher                             │ │
│  │                      │ • Loads persona-plan-marshall-agent implicitly    │ │
│  │                      │ • Loads caller-specified skills[] in order     │ │
│  │                      │ • Reads + executes the prompt-body `workflow`  │ │
│  │                      │   doc (or `instructions`) to completion        │ │
│  │                      │ • Returns the workflow's declared TOON         │ │
│  │                      │                                                │ │
│  │                      │ Seven emitted variants per ordinal level       │ │
│  │                      │ (level-1…level-7 + canonical inherit) drive    │ │
│  │                      │ every plan-marshall Task:                      │ │
│  │                      │ invocation. Dispatch site resolves the         │ │
│  │                      │ target via `manage-config effort               │ │
│  │                      │ resolve-target --role <key>`.                  │ │
│  │                      │                                                │ │
│  └──────────────────────┴────────────────────────────────────────────────┘ │
│                                                                             │
│  Workflow docs are addressed by the notations listed in extension-api's     │
│  `ext-point-execution-context-workflow.md` § Addressing; the dispatcher     │
│  Read()s the resolved path and follows it as the workflow body.             │
│                                                                             │
│  NOTE: Phases 2-refine, 3-outline, and 5-execute may also load skills     │
│  directly in main context (no Task: dispatch) when the workflow needs    │
│  AskUserQuestion or extensive sub-dispatch.                                │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

The pm-plugin-development bundle defines zero agents — its workflows are dispatched through `plan-marshall:execution-context` like every other workflow in the marketplace, with the workflow body loaded from `pm-plugin-development:{skill}/workflow/{file}.md`.

---

## Agent Structure

Each agent follows the same pattern:

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                                                                             │
│                      AGENT STRUCTURE TEMPLATE                               │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                                                                      │  │
│  │  ---                                                                 │  │
│  │  name: {agent-name}                                                  │  │
│  │  description: {what it does}                                         │  │
│  │  tools: Read, Bash, ...                                              │  │
│  │  implements: plan-marshall:extension-api/standards/...               │  │
│  │  ---                                                                 │  │
│  │                                                                      │  │
│  │  # {Agent Name}                                                      │  │
│  │                                                                      │  │
│  │  ## Input                                                            │  │
│  │  - Parameters received from caller                                   │  │
│  │                                                                      │  │
│  │  ## Task                                                             │  │
│  │  - Steps to perform                                                  │  │
│  │                                                                      │  │
│  │  ## Output                                                           │  │
│  │  - TOON format with status field                                     │  │
│  │                                                                      │  │
│  │  ## Critical Rules                                                   │  │
│  │  - Constraints on behavior                                           │  │
│  │                                                                      │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Agent Constraints

**MUST NOT:**
- Use Read/Write/Edit on `.plan/local/plans/` files
- Use cat/head/tail/ls on `.plan/` directory
- Spawn other agents (subagent constraint)
- Invoke commands (commands are user-facing)
- Hardcode skill names (must resolve from marshal.json)
- Cross scope boundaries (the workflow doc declares its scope; the dispatcher does not extend it)

**MUST DO:**
- Access `.plan/` files ONLY via execute-script.py
- Load system skills (Step 0) before any action
- Resolve workflow skill from marshal.json
- Delegate to skill for actual work
- Return structured TOON output
- Log skill loading decisions

---

## Related

- [skill-loading.md](skill-loading.md) — Two-tier skill loading
- [phases.md](phases.md) — 6-phase model
- [call-graph.md](call-graph.md) — Holistic visual call graph for every dispatch path starting from `plan-marshall` (Mermaid diagrams: per-phase detail, 6-group phase-scoped registry overlay, dispatch-vs-script verdict table)
- [dispatch-walkthrough.md](dispatch-walkthrough.md) — Worked end-to-end traces of three representative dispatches: phase-2-refine entry, phase-6-finalize automated-review with `verification-feedback` (producer=pr-comment), phase-6-finalize architecture-refresh Tier-1 fan-out
- [../../extension-api/standards/dispatch-granularity.md](../../extension-api/standards/dispatch-granularity.md) — Dispatch granularity heuristics: when to dispatch vs script vs inline
