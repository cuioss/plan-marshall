# Plan Marshall standing rules (OpenCode bridge bridge-version: 1)

source: CLAUDE.md
source-sha256: 6a973548d62c369ce4ed125f1c7bdf66e37a507663813020ed682e30469752d2

<!-- Generated from CLAUDE.md; edit the baseline, not this file. -->

# CLAUDE.md

# AGENTS.md

plan-marshall is a marketplace of skills, agents and commands, bundled under `marketplace/bundles/` and registered in
`marketplace/.claude-plugin/marketplace.json`. The bundle source is in Claude Code's native format and is the source of
truth; every other target is generated from it (`marketplace/targets/`). Only Claude Code is tested as a runtime.

## Scripts and builds

Marketplace scripts run through the generated executor, never by direct path:

```bash
python3 .plan/execute-script.py {bundle}:{skill}:{script} [subcommand] [args...]
```

Regenerate the executor after bundle changes with `/marshall-steward`. Script standards:
`pm-plugin-development:plugin-script-architecture`.

The build runs on the Pyprojectx wrapper (`./pw`); the host needs only Python 3. Invoke it through the executor:

```bash
python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --command-args "verify"        # mypy + ruff + pytest
python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --command-args "compile"       # mypy
python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --command-args "module-tests"  # pytest
python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --command-args "quality-gate"  # ruff + mypy + plugin-doctor
python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --command-args "coverage"      # branch coverage, 80% gate
```

- Append a bundle name inside `--command-args` (`"verify plan-marshall"`) to scope to one bundle.
- Give a build call a shell timeout of at least 10 minutes (600000 ms). When the architecture-resolved envelope carries
  `bash_timeout_seconds` / `execution_tier`, follow `plan-marshall:persona-plan-marshall-agent` § "Bash: Timeout from
  architecture-resolved canonical command".
- The wrapper exits 0 even on failure: read `status` and `errors[]` in the result TOON.
- Build details, including what CI skips on a docs-only change: `doc/developer/build.adoc`.

## Hard rules

These bind all work here: ad-hoc tasks, plan execution and agent work. The one exception is a plan run from
`doc/plans/` (§ Standalone plan lane).

- **`.plan/` access through scripts.** Use the `manage-*` scripts via the executor. Do not Read, Write or Edit `.plan/`
  files directly unless a loaded skill's workflow documents it.
- **One command per shell call.** No `&&`, `;`, `&` or newlines, and no loops, `$()`, subshells or heredocs. Use
  dedicated tools or several calls.
- **No shell file operations.** To read and search files use Glob, Read, Grep (or your harness's equivalents), and its
  edit tools to change them; never `cat`, `head`, `tail`, `find`, `ls`, `grep` or git's `grep` subcommand in the shell.
- **Structured queries first.** For navigation try `architecture files --module X`,
  `architecture which-module --path P`, `architecture find --pattern P` (path glob) or
  `architecture search --content --pattern P` (file content) before Glob/Grep.
- **`search --content` covers the inventory, not the tree.** `.git`, `node_modules`, `target`, caches, gitignored paths
  (including `.plan/`) and dotfile trees outside the allowlist (`.claude/**`, `.github/**`) are not searched. A zero
  result means "not in any inventoried file". For a path outside the inventory, use Glob/Grep/Read scoped to it, or
  report the coverage gap. A `count: 0` counts only over clean coverage: see
  `marketplace/bundles/plan-marshall/skills/manage-architecture/standards/client-api.md` § search →
  "Complete-coverage rule".
- **Follow workflows exactly.** In a skill or workflow, run only the documented commands: no added discovery steps,
  invented arguments or skipped steps.
- **CI and PR operations through the abstraction.** Use `plan-marshall:tools-integration-ci:ci` for PRs, issues, CI
  status and reviews, never `gh`, `glab` or the GitHub MCP server.
- **Builds resolve through architecture.** Never hard-code `./pw`, `mvn`, `npm` or `gradle`: resolve with
  `plan-marshall:manage-architecture:architecture resolve` and run the returned `executable`. The one direct wrapper
  call allowed is `./pw generate` (§ Harness sync and targets).
- **`quality-gate` rewrites files.** It runs `ruff check --fix` and `ruff format` over `marketplace/bundles/`,
  `marketplace/targets/`, `test/` and `.claude/`. Commit in-flight edits first. Never `git restore`,
  `git checkout --` or `git stash` a file that was already dirty to undo its churn: that discards your unstaged changes.
  Restore such a file only from a snapshot you took yourself.
- **Triage through findings.** Decisions on Sonar, PR review, build, lint and test findings go through
  `manage-findings` and `ext-triage-{domain}`; ask the operator about ambiguous cases.
- **Temporary and generated files go under `.plan/temp/`.**

## Git

Working branches use one of three prefixes, a closed set: `feature/` (new capabilities; plan branches are
`feature/{plan_id}`), `fix/`, and `chore/` (maintenance, refactoring, documentation only). CI builds a working branch
through its pull request, not on push; the required check is `verify / conclusion`.

An assistant's commit ends with exactly this trailer and no other attribution:

```text
Co-Authored-By: plan-marshall <noreply@cuioss.de>
```

It names the system that produced the commit, never the assistant or vendor, on every target. No `Generated with …`
footer and no marketing claims; PR bodies carry no attribution at all. `format-commit` does not append the trailer, so
add it at `git commit` time. A checkout can override it with `manage-run-config:run_config commit-trailer get|set`
(stored in the git-ignored `.plan/local/run-configuration.json`).

## Merge authorization (standing)

Merging a pull request is part of the process, not a separate decision that needs fresh operator permission. A plan
(`/plan-marshall`, phase-6-finalize) and a runbook lane (`plan-marshall:runbook-lane`, `doc/plans/`) merge their own PR
once the merge gate passes (required checks green, required reviewers handled, no open blocking findings) and never
stop to ask the operator whether to merge; the request to run the plan or the lane is the authorization. This holds for
every merge verb of the CI abstraction (`ci pr merge`, `safe-merge`, `auto-merge`, `merge-queue`).

It does not waive the merge gate (a failing or unread gate blocks the merge and is reported), the merge mutex, or the
need for a separate instruction for unrelated outward-facing actions: force-push, deleting a branch the plan did not
create, closing someone else's PR.

## Standalone plan lane (`doc/plans/`)

Plans under `doc/plans/` run outside the plan-marshall lifecycle, because `.plan/local/` (executor, plan state,
ledgers, locks) is git-ignored and absent from a fresh clone. Load the `cloud-plan-lane` skill
(`.claude/skills/cloud-plan-lane/SKILL.md`) as the first action of every run; it is the lane's complete contract.

Within a lane run only, the rules that depend on the executor are superseded, and so are the shell rules where no guard
is installed; § "Scope and precedence" of that skill is the exact list. The run pushes its branch on creation and after
every commit, and neither performs nor owes a harness sync. All other work follows the hard rules unchanged.

## Documentation standards

- No version history: no changelogs, "RECENT CHANGES" or dated update sections.
- No timestamps: no dates or version numbers in document content.
- Current state only: present requirements, not transitions.
- No duplication: cross-reference instead.
- AsciiDoc: a blank line before lists; `xref:` for cross-references.

A lane run report (`doc/plans/{epic}/{plan-name}/report-NN.md`) records one execution, so it carries a date and an
ordinal. No other file is exempt.

## Harness sync and targets

Edits under `marketplace/bundles/` take effect only after a sync. `/sync-harnesses` syncs Claude Code, OpenCode and
Antigravity through `marketplace/targets/sync.py` (`--target NAME` narrows it). `/apply-changes` is the one-command
path: it also regenerates the executor, repins the registry and names the restart it cannot perform. Both are for this
repository only. Details: `doc/developer/marketplace-build.adoc`, `doc/developer/manual-sync-recovery.adoc`.

`./pw generate --target {name} --output {dir}` emits a per-target tree (`all` for every registered target;
`./pw generate --help` lists them, from `TARGET_REGISTRY` in `marketplace/targets/__init__.py`). Use the wrapper: `uv`
lives in `.pyprojectx/` and is not on `PATH`.

## Claude Code

- The PreToolUse hook that enforces the hard rules is installed per machine in `.claude/settings.local.json`; a fresh
  clone has none.
- A cloud session is bound to its pre-assigned `claude/{slug}-{hash}` branch: keep it instead of creating a prefixed
  one, or a replacement VM cannot find the work.
- Ask the operator about ambiguous triage cases with `AskUserQuestion`.
- Writes under `.plan/temp/` are covered by the `Edit(.plan/**)` permission.
- IDE diagnostics come from the IntelliJ MCP; the file must be active in the editor.
