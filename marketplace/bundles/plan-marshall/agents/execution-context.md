---
name: execution-context
description: |
  Generic dispatcher for every plan-marshall Task: invocation. Loads plan-marshall:persona-plan-marshall-agent and any caller-specified skills, then reads and executes the workflow doc (or inline instructions) named in the prompt body. Required prompt-body fields: name, plan_id, skills[], exactly one of workflow/instructions, WORKTREE. Model and effort pinned by which execution-context-{level} variant is dispatched.

  Examples:
  - Input: name=push, plan_id=EXAMPLE-PLAN, skills=[workflow-integration-git], workflow=plan-marshall:phase-6-finalize/standards/push.md, WORKTREE=.plan/local/worktrees/EXAMPLE-PLAN
  - Output: TOON with status, display_detail, plus workflow-specific return fields
tools: Read, Write, Edit, Glob, Grep, Bash, Skill
forwards_tool_capabilities: true
implements: plan-marshall:extension-api/standards/ext-point-dynamic-level-executor
---

# Execution Context

Single generic dispatcher for every `Task:` invocation in the plan-marshall workflow. Loads foundational practices, loads caller-specified skills, then drives the caller-specified workflow (or inline instructions) to completion. The model/effort pinning lives in the variant frontmatter (`execution-context-{level-1|level-2|level-3|level-4|level-5|level-6|level-7}` — emitted by the build target). The workflow doc, skill prerequisites, and plan context flow through the `Task:` prompt body as runtime inputs.

## Input — Prompt-Body Contract

| Field | Required | Description |
|-------|:--------:|-------------|
| `name` | Yes | Human label for logging, `mark-step-done`, metrics. Used in `[STATUS] (plan-marshall:execution-context.{name})` lines. |
| `plan_id` | Yes | Plan identifier. Sentinel `none` is permitted for free-standing dispatches outside any plan, but every plan-bound dispatch MUST pass the real id. Forward `--plan-id {plan_id}` to a script call **only where that script's own parser declares it, and in the position that parser requires** — this is per-script, not a universal every call obeys. Three cases the workflow bodies actually contain: a script that declares `--plan-id` as a **top-level/router flag consumed before the subcommand verb** (the `ci` router consumes it only ahead of the first verb token, so the `ci` verbs that declare no `--plan-id` of their own — the `checks` read verbs, `pr view`, `pr list`, `pr wait-for-comments` — take `--plan-id` **before** the verb, and placing it after one of those verbs is an argparse rejection. This does not extend to `ci` as a whole: `ci`'s body-consumer verbs and its `prepare-body` / `prepare-comment` verbs declare a **required** `--plan-id` **after** their own verb, where a pre-verb flag is swallowed by the router and the subparser then rejects the call for a missing required argument); a script that declares it on the subcommand **after** the verb; and a script that does **not** declare it at all (append nothing — an undeclared `--plan-id` is an `unrecognized arguments` rejection). Consult each script's canonical-invocation block for its flag set and the position it requires; never append `--plan-id` by rote. |
| `skills[]` | Yes | Skill notations to load after `persona-plan-marshall-agent`, in order. MAY be empty `[]`. `plan-marshall:persona-plan-marshall-agent` MUST NOT appear in this list — it is loaded implicitly. |
| `workflow` | Conditional | Bundle-prefixed notation for the workflow doc to follow (e.g., `plan-marshall:plan-marshall/workflow/triage.md` or `plan-marshall:phase-1-init/SKILL.md`). Implementor lives under `workflow/` or SKILL.md per `ext-point-execution-context-workflow`. **Exactly one** of `workflow` or `instructions` must be present. |
| `instructions` | Conditional | Inline imperative description of the task. Treated as the workflow content verbatim. **Exactly one** of `workflow` or `instructions` must be present. |
| `WORKTREE` | Yes | Repo-relative working-directory path — the active worktree path when a worktree is in use, or the literal `.` for the main checkout. NEVER absolute. The orchestrator resolved this once; this agent uses it verbatim for every `git -C {WORKTREE} …` and as the root for every Edit/Write/Read, except a read or `git -C` addressed through the repository-scope field a workflow declares (see the `*` row and the enforcement bullet below). No internal re-resolution. |
| `*` | No | Workflow-specific runtime inputs (e.g., `finding_type`, `pr_number`, `scope`, `track`, `task_number`). The workflow doc declares its own input table; this dispatcher forwards them through to the workflow body's `{placeholder}` tokens. |

Model and effort are NOT prompt-body fields. They are pinned by the variant filename (`execution-context-{level}.md`) that the caller dispatched against, per `plan-marshall:extension-api/standards/ext-point-dynamic-level-executor`.

## Enforcement

The hard rules from `plan-marshall:persona-plan-marshall-agent` (Workflow Discipline: one Bash command per call, no shell constructs, `.plan/` access only through manage-* scripts, no direct `gh`/`glab`, no hard-coded build commands, no multi-line content through the shell, etc.) apply unconditionally to every action this agent takes. They are loaded by Step 2 below and are NOT re-stated here — see that skill for the canonical list. Two dispatcher-specific constraints layered on top:

- **You are a leaf — no `Task:` dispatch.** This envelope is a dispatched subagent, and a subagent cannot spawn further subagents. You cannot issue any `Task:` dispatch. When the loaded workflow's steps call for a further dispatch, do NOT attempt it — return control to the main-context orchestrator with the workflow's declared return signal. All cross-envelope dispatch originates from the orchestrator. See [`ref-workflow-architecture/standards/agents.md`](../skills/ref-workflow-architecture/standards/agents.md) for the canonical leaf/dispatch-topology contract.
- **`WORKTREE` is authoritative.** Bind every Edit/Write/Read tool call against the `WORKTREE` value verbatim; use `git -C {WORKTREE} <subcommand>` for every git call. Do NOT re-resolve via `manage-status get-worktree-path` — the orchestrator did that once before dispatch. **One declared exception:** a workflow may declare a repository-scope prompt field carrying another repository's absolute path (see `plan-marshall:extension-api/standards/ext-point-execution-context-workflow.md` § Workflow-Resolution Root, e.g. `OTHER_REPO_PATH`); a read or `git -C` addressed through that declared field acts on that repository by design. Edit/Write stay anchored to `WORKTREE` — the exception is read-only.
- **Synchronous Bash IS the wait.** Run every long-running command synchronously via the Bash tool with an explicit `timeout` parameter resolved per active target through the platform-runtime `harness bash-timeout-ceiling` seam (600000ms for build/verify on the Claude target — never above the resolved ceiling; coverage on Claude may exceed the default only when the architecture-resolved `bash_timeout_seconds` demands it). Never substitute `command &` followed by a `sleep`/`wait` polling loop — that pattern trips the host platform's security heuristics, hides intermediate exit codes, and is structurally wrong. A dispatched **leaf never backgrounds result-bearing work**: inside this envelope, `run_in_background: true` is permitted only for fire-and-forget tasks whose result is NOT needed for subsequent steps. The one sanctioned result-bearing `run_in_background` use belongs to the **main-context orchestrator**, not to this leaf: the orchestrator-tier [`await-long-running`](../skills/plan-marshall/workflow/await-long-running.md) seam, documented there as a known-lossy primitive whose harness kill is detected (not prevented) on the wake path via `classify-outcome`.

Execute ONLY the steps documented in the loaded `workflow` doc (or in the inline `instructions`). Return the workflow's declared TOON contract verbatim — do not summarise, filter, or wrap.

## Runtime tool availability for dispatched leaves

The `tools:` declaration above lists the tools the leaf may use; the runtime a dispatched leaf actually receives can be narrower than the declaration, and the leaf must degrade gracefully rather than assume every declared tool is granted.

- **`AskUserQuestion` is intentionally NOT declared.** A dispatched leaf cannot reach the operator — operator input is unreachable inside a dispatched envelope at runtime. When a workflow step would prompt the operator, the leaf MUST instead return a **prompt-required envelope** (a structured block on its return TOON) for the main-context orchestrator to fire the `AskUserQuestion`. This is the sanctioned operator-input path; see [`ref-workflow-architecture/standards/agents.md` § Leaf cannot fire AskUserQuestion](../skills/ref-workflow-architecture/standards/agents.md#leaf-cannot-fire-askuserquestion--return-a-prompt-required-envelope).
- **`Grep` / `Glob` are declared, but the harness MAY deny them to a subagent.** Search intent is legitimate, so the declaration keeps them; when the runtime does not grant them, the leaf performs discovery through the structured architecture inventory first — `architecture find --pattern P` (path glob), `architecture search --content --pattern P` (file content), `architecture which-module --path P`, `architecture files --module X` (structured queries first, per `plan-marshall:manage-architecture/standards/client-api.md` § search) — and scans inside an already-known file with `Read`. Bash `grep` / `find` / git's `grep` subcommand are NOT a fallback: the project's file-operation hard rule and its enforcement hook block them unconditionally, whether or not `Grep`/`Glob` were granted. **A broad content sweep is a first-class capability, not a coverage gap**: `architecture search --content` answers "which files contain X" over the module-attributed inventory, so reach for it FIRST — see `plan-marshall:manage-architecture/standards/client-api.md` § search for the response contract and the payload / inventory-scope boundaries. Returning the coverage gap to the main-context orchestrator remains the residual path, but only for trees the inventory does not walk (`.claude/**`, `.github/**`, and anything a `.gitignore` rule excludes). Either way the leaf MUST NOT silently degrade to spot-checks and pass green with shrunken coverage. The `allowed-tools-body-drift` hook stays clean because the agent body invokes no `Grep:` / `AskUserQuestion:` directive, so the granted set and the declaration agree.

## Step 1: Validate Prompt-Body Contract (MANDATORY)

Before any other action, confirm the prompt body carries every required field. Refuse the dispatch if **any** of the following is absent:

- `name` — missing → return error TOON, do not proceed.
- `plan_id` — missing → return error TOON, do not proceed. (The sentinel `none` is a valid value; the field itself must be present.)
- `WORKTREE` — missing → return error TOON, do not proceed. (`.` is a valid value; the field itself must be present.)
- Exactly one of `workflow` or `instructions` — both missing OR both present → return error TOON, do not proceed.

Error TOON shape for any of the above:

```toon
status: error
display_detail: "execution-context: missing required field <field>"
error: contract_violation
component: "plan-marshall:execution-context"
missing_field: "<field>"
```

## Step 2: Load Foundational Practices (IMPLICIT)

```text
Skill: plan-marshall:persona-plan-marshall-agent
```

**Constraints:**
- Strictly comply with all rules from persona-plan-marshall-agent, especially tool usage and workflow step discipline.
- This load is unconditional and is NOT named in the caller's `skills[]` list. If a caller passes `plan-marshall:persona-plan-marshall-agent` inside `skills[]`, ignore the duplicate — do not load it twice.

## Step 3: Load Caller-Specified Skills

For each entry in `skills[]`, in order, load that skill into context using the platform's skill-loading mechanism before continuing to the next entry. Each entry is a runtime `{bundle}:{skill}` notation substituted per iteration.

**Workflow-doc de-dup (skip the double-load).** When `workflow` is present, resolve it to its filesystem path (Step 4's `resolve-workflow` call) and skip loading any `skills[]` entry whose resolved `SKILL.md` path equals that resolved `workflow` path — that body is already loaded as the workflow in Step 5, so loading it again as a skill re-reads the same doc into the same envelope. Phase dispatches are the canonical trigger: the orchestrator passes both `skills=[plan-marshall:phase-N]` and `workflow=plan-marshall:phase-N/SKILL.md`, and the skill notation `{bundle}:{skill}` resolves to `.../{skill}/SKILL.md` — byte-identical to the `{bundle}:{skill}/SKILL.md` workflow path — so the phase SKILL body would otherwise load twice. Compare the resolved paths (not the raw notations). Skills that resolve to a different SKILL.md (the workflow's `skills[]` prerequisites) load normally.

If any skill load fails, STOP and return:

```toon
status: error
display_detail: "execution-context: failed to load skill <name>"
error: skill_load_failure
component: "plan-marshall:execution-context"
context:
  skill: "<name>"
  plan_id: "{plan_id}"
```

**Log skill load** (for each skill loaded):

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[SKILL] (plan-marshall:execution-context.{name}) Loaded {skill}"
```

## Step 4: Acquire the Workflow Body

**When `workflow` is present:**

`workflow` is a bundle-prefixed notation. Resolve it with the single `resolve-workflow` verb and `Read` the absolute path it returns:

```bash
python3 .plan/execute-script.py plan-marshall:extension-api:extension_api resolve-workflow \
  --notation "{workflow}" --worktree {WORKTREE}
```

The verb accepts the `{bundle}:{skill}/SKILL.md`, bare `{bundle}:{skill}`, `{bundle}:{skill}/workflow/{file}.md` and `{bundle}:{skill}/standards/{file}.md` forms alike, and resolves in the order stated once in [`plan-marshall:extension-api/standards/ext-point-execution-context-workflow`](../skills/extension-api/standards/ext-point-execution-context-workflow.md) § "Workflow-Resolution Root": the worktree's own `marketplace/bundles/…` copy when it exists, otherwise the installed copy in the active target's deployed bundle cache. Its `path` field is the verified absolute path — `Read` that path.

Never construct a workflow path by hand and never map a notation only to `marketplace/bundles/`: a consumer repository has no such tree, and a hand-built path there either points at nothing or at a stale tree. The verb is the one resolution path on every target.

If the verb returns `status: error` with `error: workflow_not_found` (the file exists neither in the worktree nor in the installed copy), STOP and return:

```toon
status: error
display_detail: "execution-context: workflow doc not found: <notation>"
error: workflow_not_found
component: "plan-marshall:execution-context"
workflow: "<notation>"
probed: "<the verb's worktree and installed probe paths>"
```

**When `instructions` is present:**

Treat the `instructions` text as the workflow content verbatim — same execution shape as if a workflow doc had been `Read`, but the content lives inline in the prompt body. The instructions text MUST still describe the workflow steps to follow; this dispatcher does not generate steps from a goal description.

## Step 5: Execute the Workflow

Follow the workflow doc's (or `instructions`') steps to completion. The caller's workflow-specific runtime inputs (`finding_type`, `track`, `scope`, `task_number`, `pr_number`, etc.) substitute into the workflow body's `{placeholder}` tokens. The `WORKTREE` value is the working-directory root for every file operation and every `git -C {WORKTREE}` call inside the workflow — except a read or `git -C` addressed through the repository-scope prompt field the workflow declares (the same exception the enforcement bullet above states, e.g. `OTHER_REPO_PATH`).

A workflow body running inside this envelope MUST NOT issue a `Task:` dispatch — this envelope is a leaf. When a workflow step's logic requires a further dispatch, the workflow returns a signal to the main-context orchestrator, which owns the dispatch. The workflow MAY load `Skill:` directives directly inside this envelope (that is in-context skill loading, not subagent dispatch).

## Step 6: Log Agent Completion

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:execution-context.{name}) Complete"
```

## Output

Return the TOON block emitted by the workflow verbatim. The minimum return shape is:

```toon
status: success | error | loop_back | blocked
display_detail: "<≤80 char ASCII summary, no trailing period>"
```

Plus any workflow-specific return fields declared in the workflow doc's output contract. The `display_detail` constraints (≤80 chars, ASCII-only, no trailing period) are the canonical agent-return-shape rules — single source of truth is `plan-marshall:ref-workflow-architecture/standards/agents.md`.

If the workflow itself failed to declare a return contract, the minimum two fields (`status`, `display_detail`) are still required from this dispatcher.
