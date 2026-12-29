---
name: cloud-plan-lane
description: The complete working contract for a plan under doc/plans/ — the standalone lane that runs OUTSIDE the plan-marshall command lifecycle. Load this first, before any other action, when executing a plan from doc/plans/{epic}/. Covers skill loading, the plan directory lifecycle, the conditional build gate, the pre-PR verification sub-agent, the branch/PR/review-comment cycle, the merge gate, and the persisted run report.
user-invocable: true
mode: workflow
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, Task, Skill, AskUserQuestion
---

# Cloud Plan Lane

The working contract for one plan under `doc/plans/`. It is **self-contained**: it does not use
`/plan-marshall`, `/plan-orchestrator`, `.plan/execute-script.py`, or any of the git-ignored
`.plan/local/` state. It **reads** git-tracked `.plan/` configuration where it needs it, and **writes**
nothing under `.plan/` at all (§ Scope and precedence).

Load this skill as the **first action of every run**, before reading the plan.

## Why this lane exists

`.plan/local/` is git-ignored, so the plan-marshall lifecycle's state — plan directories, orchestrator
ledgers, findings, locks, and the generated executor — exists only on the machine that created it.
A cloud session clones the repository and gets none of it. This lane keeps everything a plan needs
inside git: the plan, the rules, and the report.

## Scope and precedence

This skill **overrides** the `## Hard rules` section of the repository's `AGENTS.md` for the duration
of a `doc/plans/` run. This section is the record of the carve-out; ordinary work, including a cloud
session that is not executing a `doc/plans/` plan, follows the hard rules unchanged.

| `AGENTS.md` hard rule | Status in this lane |
|---|---|
| Build commands resolved via `architecture resolve` | **Superseded** — call `./pw` directly (§ Build gate) |
| CI operations via `tools-integration-ci:ci` | **Superseded** — see § GitHub access |
| GitHub access via the CI abstraction, not the GitHub MCP server | **Superseded** — the GitHub MCP server is the cloud path (§ GitHub access) |
| `.plan/` access through `execute-script.py` | **Narrowed** — the generated executor is git-ignored and absent from a clone, so no `manage-*` script is callable and that half of the rule cannot apply. But `.plan/marshal.json` is **git-tracked**, so a clone carries it: this lane MAY `Read` it directly for configuration it needs — the `automatic-review` step's `required_bots` / `optional_bots` is the case in point, and § Step 7 names the key path rather than it being restated here. Everything under `.plan/local/` is git-ignored, absent from a clone, and out of reach. The access is **read-only**: the lane itself writes nothing under `.plan/`. The git-ignored files `./pw` creates there while it runs are the build's own and are allowed |
| Temp files under `.plan/temp/` | **Superseded** — scratch goes in the system temp dir (`$TMPDIR`), never in the repository and never in `.plan/` |
| Structured queries before Glob/Grep | **Not applicable** — `architecture` needs the executor; use Glob/Grep/Read |
| Findings via `manage-findings` + `ext-triage-*` | **Superseded** — findings go in the run report (§ Report) |
| Harness Sync after editing `marketplace/bundles/` | **Not applicable — and not owed.** `/sync-harnesses` is a machine-local build step: it reads the git-ignored `target/` and writes the harness install locations under the home directory (`~/.claude/` for Claude Code), neither of which this lane has or may touch. A cloud run **neither performs nor owes** a sync — the merged bundle source is authoritative, and refreshing a local cache is a local-developer concern, not a debt this run tracks or records |
| No shell file operations | **Binds, with one clarification** — `git mv` and `mkdir -p` are permitted for Step 2's directory work; the rule's target is reading and searching file content, which still goes through Read/Glob/Grep |
| Bash: one command per call / no shell constructs | **Superseded only where neither enforcement surface is present**, which is the usual Claude cloud clone. There, ordinary shell use is fine, loops, `&&`/`;` and heredocs included. The rule is the documented basis for the PreToolUse hook's **R1** family (`platform-runtime/standards/pretooluse-enforcement.md`) and for the **OpenCode guard**, and R1–R5 bind a **root session of this repository** as well as a plan context. The OpenCode guard (`.opencode/plugin/guard.js`) ships with every clone, so it DOES bind a lane run under that harness. The Claude hook is installed machine-locally into `.claude/settings.local.json`, which a fresh clone does not carry. Where either is present, follow the rule |

Every other rule in `AGENTS.md` still binds — in particular the documentation standards and **No
shell file operations**, whose remedy (the Read/Glob/Grep tools) is fully available in a cloud session. The closed branch-prefix set binds for branches this run
creates; a cloud session's pre-assigned `claude/*` branch is kept as-is (§ Step 2).

## Cloud session affordances

The cloud session this lane runs in is **not** the local machine the plan-marshall lifecycle assumes:
it clones fresh and reaches GitHub only through the MCP server. These facts are stated **once, here**,
so the steps below rely on them instead of each run re-deriving them.

| Affordance | In a cloud session |
|---|---|
| **GitHub access** | The **GitHub MCP server** only. There is **no `gh` CLI**, and Bash cannot reach `api.github.com` (egress-blocked — direct calls return `403`). Every `gh` spelling in this contract has an MCP equivalent (mapping below). |
| **Self-wake / polling** | `send_later` and `subscribe_pr_activity` may be **approval-gated** ("requires approval") **or absent entirely** — an observed run had both return "No such tool available" because the `claude-code-remote` MCP server was not connected, not merely gated. Either way, and because Bash cannot poll GitHub, a run **cannot** reliably block-until-green and re-check inside the session — Step 8's arm-and-hand-off completion exists for exactly this. The GitHub *read* surface (`pull_request_read`) is **not** gated, though, so a session that stays active may instead drive the cycle by manual read-polling on re-entry (§ Step 8, "Manual read-polling"). |
| **Ruleset-config API** | **Not reachable** — the MCP server exposes no branch-protection / ruleset tool, and direct API access is `403`. Read required-ness from `mergeStateStatus` (GitHub applying the ruleset for you), never from a ruleset-config call — § Step 8 condition 1. |
| **Auto-merge arming** | On this merge-queue repo, arming auto-merge while the required checks are green **queues the PR at once** and locks the branch — § Step 8's one-way-door rule. |
| **Writing the tree** | Normally `git push`. The GitHub MCP server is **also** a write-the-tree surface (`create_or_update_file` / `push_files`), which matters only when push is unavailable — § Step 4, "When `git push` stops working mid-run". |
| **Local build** | The build gate triggers on `*.py` only; the merge queue's `merge_group` run verifies docs-only changes before they land — § Step 5. |
| **Harness sync** | `/sync-harnesses` is a machine-local step a cloud run never performs or owes — § Scope and precedence. |

**`gh` ↔ GitHub MCP mapping.** This contract writes commands in `gh` form for a precise, quotable
spelling; in a cloud session use the MCP equivalent. Match by **function**, not by a transcribed name —
the exact MCP tool names vary by server build, so resolve the current names by listing the server's
pull-request **and issue** tools and matching what they do — labelling a PR is an *issue* call, so a
search limited to pull-request tools will not find it:

| `gh` form | GitHub MCP equivalent (observed name — verify against the live tool list) |
|---|---|
| `gh pr create --fill` / `--label L` | `create_pull_request` (it takes **no** `labels` argument); apply the label with the issue-label call *after* create — which is too late for `skip-bot-review`, so use the draft route in § Step 7 |
| `gh pr merge {N} --squash --auto` | `enable_pr_auto_merge` with `mergeMethod: SQUASH` (`disable_pr_auto_merge` disarms but does **not** dequeue — § Step 8) |
| `gh pr checks {N}` | `pull_request_read` with `method: get_status` and `get_check_runs` |
| `gh pr view {N} --json mergeStateStatus,mergeable,state,mergedAt,mergeCommit` | `pull_request_read` with `method: get` — the MCP payload names this field `mergeable_state` (lowercase), **not** `mergeStateStatus`, and omits `auto_merge` (§ Step 8 condition 1) |
| `gh pr view {N} --comments` (issue comments only) | `pull_request_read` with `method: get_comments` — the **issue-comment** surface ONLY. Unlike `gh pr view --comments`, the MCP `get_comments` does NOT fold in review-summary bodies, so it is not sufficient on its own — see the next row |
| `gh pr view {N} --json reviews` | `pull_request_read` with `method: get_reviews` — the **review-summary-body** surface. This is where the principal automated reviewers file their consolidated findings; a run that reads only `get_comments` + `get_review_comments` misses them entirely (observed on an actual run — six bot findings arrived here and nowhere else). MUST be read before the merge gate |
| `gh api repos/{owner}/{repo}/pulls/{N}/comments --paginate` | `pull_request_read` with `method: get_review_comments` — the **inline review-thread** surface (the one the conversation view omits — § Step 7) |

## Step 1 — Load the core skills

Load the work identity, then only the domain skills the plan's surface actually needs. Loading
skills you will not use is pure context cost.

**Read the bundle source by path.** This repository *is* the marketplace, so every skill named below
is a file in the tree — that route works in any session, including a fresh cloud clone. The plugin
notation is an optimization on top of it, not the primary route:

```text
Read: marketplace/bundles/{bundle}/skills/{skill}/SKILL.md
```

The `plan-marshall` plugin is frequently **not** installed in a Claude Code cloud session — this has
been observed, with the plugin cache verified absent — and every `Skill: {notation}` load then fails
with "Unknown skill". So:

1. Optionally try `Skill: {bundle}:{skill}` first; it is cheaper when the plugin happens to be present.
2. On failure — or without trying — `Read` the bundle path. That is the route that always works here.

**Always:**

| Skill | Path |
|---|---|
| `plan-marshall:ref-code-quality` | `marketplace/bundles/plan-marshall/skills/ref-code-quality/SKILL.md` |
| `pm-plugin-development:plugin-script-architecture` | `marketplace/bundles/pm-plugin-development/skills/plugin-script-architecture/SKILL.md` |

**Conditionally, by what the plan touches** — each lives at
`marketplace/bundles/{bundle}/skills/{skill}/SKILL.md`:

| Surface | Load |
|---|---|
| Workflow docs, dispatch topology, skill composition | `plan-marshall:ref-workflow-architecture` |
| Production code (work identity) | `plan-marshall:persona-implementer` |
| Python production code | `pm-dev-python:python-core` |
| Python tests | `pm-dev-python:pytest-testing` |
| `SKILL.md` / bundle structure | `pm-plugin-development:plugin-architecture` |
| `.adoc` documentation | `pm-documents:ref-asciidoc` |
| Security-relevant change | `plan-marshall:persona-security-expert` |

A skill that can be obtained by **neither** route — no plugin, and no file at the bundle path — is
reported in the run report, never silently skipped.

## Step 2 — Resolve and check out the branch

Read [`standards/step-2-branch.md`](standards/step-2-branch.md) before this step. A cloud session keeps its
pre-assigned branch, and the branch is on `origin` before any work starts. The file also covers resuming a run in a
new session on a different assigned branch.

## Step 3 — Establish the plan directory

A plan arrives as a single file, e.g. `doc/plans/truthful-signals/010-my-plan.md`, in the shape
`author-cloud-plan` lists under "The plan's shape". If the plan you
were handed is not in that shape, do not silently proceed on a thinner brief — say so in the report,
and flag any missing section that changes what you would build (deliverables, out-of-scope,
claim labels).

**Enforce the first-instruction block.** Every plan opens with the blockquote that loads this skill.
Check that the plan you were handed carries it, before moving the file:

- **Present** — nothing to do.
- **Absent** — add `Skill: cloud-plan-lane` at the top as part of this step, and record the repair in
  the report. A plan without it is one careless hand-off away from being executed by a session that
  never loads this contract, which is the single failure that silently disables every gate below.

The block is load-bearing rather than decorative, so it is checked, not assumed — and the same check
is repeated at Step 9 against the moved file.

On the branch from Step 2:

1. Create the plan directory: `doc/plans/{epic}/{plan-name}/`
2. Move the plan into it as `plan.md` (`git mv`, so history follows).

**The plan file's numeric priority prefix is preserved by the move.** Cloud plans are named
`{NNN}-{slug}.md`, where `{NNN}` orders the epic's queue for hand-over; the directory takes the whole
name, so `{NNN}-{slug}.md` becomes `{NNN}-{slug}/plan.md`. Do not strip the prefix, and do not
renumber — a plan handed to a session is bound to its path, and both this run and the orchestrator's
collect step address it by that name. A plan authored before the scheme has no prefix; move it under
the name it has.

The resulting layout is the plan's whole workspace:

```text
doc/plans/{epic}/{NNN}-{plan-name}/
├── plan.md          # the plan, moved here in this step
└── report-NN.md     # one per run (§ Report)
```

A plan already in this shape is resumed, not re-established — skip to Step 4.

## Step 4 — Implement

Read [`standards/step-4-implement.md`](standards/step-4-implement.md) before the first edit: what to check before
committing, pushing after every commit, what to do when `git push` stops working, and push cadence versus review
integrity.

## Step 5 — Build gate (conditional)

Determine what changed from git, never from recollection:

```bash
git diff --name-only origin/main...HEAD
```

**This diff sees committed work only** — staged, unstaged, and untracked files are invisible to it.
An uncommitted new `.py` file would therefore skip the build *and* be invisible to the Step 6
sub-agent, which likewise sees only committed work — its `git diff` read and any beyond-diff bundle
sweep alike read committed HEAD content, never an uncommitted file. So re-assert the clean tree Step 2
required, and treat a dirty result as a defect in the run rather than working around it:

```bash
git status --porcelain
```

One gate, keyed on whether any Python changed:

| Changed | Run |
|---|---|
| Any `*.py` | `./pw verify` (quality gate **and** tests) |
| No `*.py` | Nothing locally — record "no buildable footprint, build skipped" |

> **Why the gate is `*.py`-only.** For this project the local build gate builds on buildable source —
> `*.py` — and nothing else. A docs-, skill-, or bundle-only change is **not** built locally, and not
> because it cannot be linted (plugin-doctor does lint `SKILL.md` frontmatter, workflow docs, and
> relative links) but because **the merge queue is the net.** `.github/workflows/python-verify.yml`
> opts into `skip-on-docs-only`, and its own comment records that *a `merge_group` run … still
> verif[ies]* — so a docs-only change is built by the queue before it lands, and the local gate does
> not duplicate that. Keep the gate keyed on `*.py`; the queue covers the rest.

**This gate is run again at the merge gate when `main` has moved under the branch** — § Step 8
condition 2, which re-runs it on the merged tree. The predicate and the commands are the ones stated
here; what changes is only the tree they are run against.

Run `./pw` from the repository root. `./pw verify` is this gate; `./pw quality-gate` is the per-commit
gate (§ Step 4):

```bash
./pw verify
```

```bash
./pw quality-gate
```

Narrower calls when you need them: `./pw module-tests` (tests only), `./pw compile`. Append a bundle
name to scope to one module, e.g. `./pw verify plan-marshall`.

**Running one test file.** `./pw module-tests` accepts a path relative to `test/`. Use it to watch a
new test fail before the fix exists, so a vacuous test cannot pass silently, and to re-check a file you
just edited:

```bash
./pw module-tests {bundle}/{skill}/test_file.py --no-parallel
```

This never substitutes for the Step 5 gate: the full `./pw verify` still runs before the PR.

**Gate on the full `./pw verify` — the narrower calls do not add up to it.** `./pw verify` is exactly
three sub-steps: **quality-gate** (`ruff`/`mypy` over `*.py` sources, SPDX, plugin-doctor),
**test-compile** (`mypy` over the whole `test/` tree), and **module-tests** (`pytest`). Only
`test-compile` type-checks the tests, and *neither* `quality-gate` *nor* `module-tests` runs it. So do
not substitute `./pw quality-gate` + a scoped `./pw module-tests` for the gate: that pair goes green
while a test-only type error slips straight through to CI, which runs the full `verify`. The classic
shape is a dynamically-loaded class (`load_script_module`) bound to a module-level name and then used
as a type annotation — legal at runtime, but `mypy` rejects a variable used as a type, so it is green
locally under the narrower calls and red on CI's `test-compile`. Run the full `./pw verify` (scope it
to a bundle if you must, but keep all three sub-steps).

Give every `./pw` call a Bash timeout of at least **600000 ms (10 minutes)**.

Also export **`UV_HTTP_TIMEOUT=600`** (or higher) on every `./pw` call in a cloud session. The wrapper
fetches its Python toolchain and dependencies through the direct PyPI path, and `uv`'s default per-request
HTTP timeout (30 s) is too short for the large wheels here — an observed run's first two build attempts
failed with `uv` HTTP timeouts until the value was raised. This is distinct from the Bash timeout above:
that one bounds the whole call, while `UV_HTTP_TIMEOUT` bounds each individual dependency fetch inside it.
A `uv` HTTP timeout is an environmental fetch failure, not a build failure — do not read it as the gate
failing.

**Read the output, not the exit code.** The build can report a green summary while failing. How you
read "clean" depends on the path: the **executor** path emits a TOON result — confirm the reported
`status` and open the `log_file` it names to confirm `total_issues: 0` **and an empty `errors[]`** (the
repository-wide rule names all three). The **direct `./pw verify`** path emits no such log — it streams
the tools' output, so confirm each is clean instead: the quality-gate lines (`ruff … All checks
passed!`, `mypy … Success: no issues found`, `SPDX-header check passed`) **and** a pytest summary
reporting `0 failed` / `0 errors`. A green summary line is not the same as a clean run; fix and re-run
until it is genuinely clean, since a build that is not clean blocks the PR.

**This build can leave lockfile churn.** Under a session interpreter below the project's floor, `./pw`
rewrites `uv.lock` as a side effect. Do not let it reach a commit: stage the deliverable paths
explicitly and never `git add -A` (§ Step 4, "Commit and push").

## Step 6 — Pre-PR verification sub-agent

Read [`standards/step-6-verification.md`](standards/step-6-verification.md) before opening the PR: the verification
sub-agent dispatch, § Sweep-and-count, the guard-derivation rule and § When the loop stops.

## GitHub access

Use whichever of these two paths is actually available in the running session, and say in the report
which one was used:

- **GitHub MCP server** — available in Claude web / cloud sessions. Its traffic routes through
  Anthropic's servers rather than the session's network, so it needs no domain allowlisting and no
  package install. This is the expected path for a cloud run.
- **`gh` CLI** — the expected path locally.

`AGENTS.md`'s "CI and PR operations through the abstraction" rule (not the MCP server) is superseded **inside this lane only**, for
this reason: the lane's whole purpose is to run in an environment where the plan-marshall CI
abstraction that rule protects does not exist. Everywhere else in the repository the rule stands.

Commands below are written in `gh` form because it is the precise, quotable spelling; when running
on MCP, use the equivalent call — the `gh`↔MCP mapping is in § Cloud session affordances. Never assume
a tool is present — check, and if neither path is available, stop at Step 7 and report the run
**blocked**. Do not attempt to install tooling into the session, and do not treat an unreachable
review surface as an empty one.

## Step 7 — Branch, PR, review-comment cycle

Read [`standards/step-7-review-cycle.md`](standards/step-7-review-cycle.md) before creating the PR: PR creation and
labels, how every reviewer surface is read and answered, per-reviewer participation and pushes during review.

## Step 8 — Merge gate

Read [`standards/step-8-merge-gate.md`](standards/step-8-merge-gate.md) before arming or performing a merge. It
holds the gate conditions; a PR merges only when they hold.

## Step 9 and the run report

Read [`standards/step-9-report.md`](standards/step-9-report.md) after the merge gate step: the final check that this
contract was followed, and the report template (§ Report).

## Rules that outrank convenience

- **A claim is not an outcome.** Merge state, check state, and review participation are read back
  from the actual source, never inferred from the command that was supposed to produce them.
- **A count derived by looking is a sample.** State how it was derived, and re-derive it at the
  moment of the claim.
- **A skipped step is reported as skipped.** Silent omission is the failure mode this lane exists to
  prevent.
- **A reachable operator may be asked; a headless run may not wait for one.** This lane is written for
  autonomous execution, but a run sometimes executes in an interactive main session with the operator
  reachable. When that is so, the run **MAY** escalate a decision via `AskUserQuestion`, recording both
  the question and its answer in the report — a conversation event is not a committed artifact, so the
  report is its only durable trace. Escalation is a permitted option in the reachable case, with the
  **one exception** below. A **headless** run, or a **dispatched leaf** that cannot reach the operator
  at all, never waits: it takes the plan's stated autonomous fallback where the plan states one, and
  this skill's own stated fallback otherwise — so the headless path always remains a complete,
  unblocked outcome.

  **The exception: the verification loop's round budget, where the ask is an obligation rather than an
  option** (§ Step 6, "When the loop stops"). A reachable operator IS asked when the budget runs out,
  because the alternative is a run silently deciding for itself how much verification is enough. This
  obligation does **not** depend on a plan offering a re-scope or naming a STOP CONDITION: the budget
  defaults to five whether or not a plan sets one, so the default case has no plan-stated fallback to
  key on. The headless half is unchanged and non-negotiable — no operator to reach means the fallback,
  never a wait.

  **Reachability is decided by whether `AskUserQuestion` can actually be issued and answered, not by
  how the run was launched.** A run that cannot issue it is headless. A run that can issue it but is
  unattended — nobody is watching the session — is reachable by the letter and useless by the fact, so
  the obligation carries a bound: **ask, and if no answer has arrived by the time the run would
  otherwise idle, take the fallback and record in the report both that the ask was issued and that it
  went unanswered.** An ask that blocks forever is strictly worse than stopping with survivors
  disclosed, which is the same reasoning the headless carve-out rests on.
- **Never write outside the repository** — this lane **writes** nothing in `.plan/` or `~/.claude/`.
  It is a rule about writing: reading git-tracked `.plan/` configuration is permitted and is scoped by
  § Scope and precedence.
