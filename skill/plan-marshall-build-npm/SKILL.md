---
name: plan-marshall-build-npm
description: npm/npx build operations — TypeScript, Jest, ESLint, TAP parsing with workspace discovery, per-file JS coverage analysis, and automatic npm/npx routing
mode: script-executor
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: plan-marshall
  skill: build-npm
  implements: plan-marshall:extension-api/standards/ext-point-build
---

# Build npm

npm/npx build execution with multi-parser output analysis and JavaScript coverage reporting.

## Enforcement

See `build-api-reference.md` § Enforcement for shared rules.
All commands use `python3 .plan/execute-script.py plan-marshall:build-npm:npm {command} {args}`.
npm vs npx routing is automatic; do not force one over the other.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Scripts

| Script | Purpose |
|--------|---------|
| `npm.py` | CLI dispatcher |
| `js_coverage.py` | Deep per-file coverage analysis (standalone CLI) |
| `_npm_execute.py` | Execution config with npm/npx auto-detection (uses shared `default_command_key_fn`) |
| `_npm_cmd_parse.py` | Single-match parser registry dispatcher |
| `_npm_cmd_discover.py` | Module discovery via package.json workspaces |
| `_npm_parse_typescript.py` | TypeScript error parsing |
| `_npm_parse_jest.py` | Jest/Vitest test output parsing |
| `_npm_parse_eslint.py` | ESLint output parsing |
| `_npm_parse_tap.py` | TAP format test output parsing |
| `_npm_parse_errors.py` | Generic npm error parsing |

## Subcommands

Supports: **run**, **parse**, **coverage-report**, **check-warnings**, **discover**.
See `build-api-reference.md` for the full subcommand API and availability matrix.

### npm-Specific Behavior

- **run**: Additional `--working-dir` (monorepo nested frontends) parameter; the shared `--env` option sets environment variables for every build tool (see [`build-api-reference.md`](../extension-api/standards/build-api-reference.md) § run). Result includes `command_type` field (`npm`/`npx`)
- **coverage-report**: Searches `coverage/coverage-summary.json` (Jest/Istanbul), `coverage/lcov.info` (LCOV), `dist/coverage/coverage-summary.json`. Reports `function`/`statement` metrics instead of JaCoCo's `instruction`/`method`
- **check-warnings**: Additional `--warning-baseline BASELINE` parameter (npm-only; Maven/Gradle do not register this flag). When omitted, behavior is unchanged (no gate). When set, the result gains a `gate` block (`baseline`, `actual`, `status: pass|fail`) computed from `actual = fixable + unknown`, and the gate is authoritative for the exit code — 0 when `actual` is at or under `baseline`, 1 when `actual` exceeds `baseline` — overriding the base fixable/unknown exit rule
- **discover**: Detects workspaces from `package.json` `workspaces` field (npm/yarn) and `pnpm-workspace.yaml` `packages` field (pnpm). Commands are conditional on available scripts

### Producer-Side Finding Storage (`run --plan-id`)

When `run` is invoked with `--plan-id <P>`, every parsed issue from a failed build is auto-stored via the producer path (always-on). The shared store path collapses identical issues and caps the distinct findings one run files per producer and command — see [`build-pyproject/SKILL.md`](../build-pyproject/SKILL.md) § "Producer-Side Finding Storage" for the bound and for querying it. Without `--plan-id`, the build parses and formats only (no finding storage). The npm-specific issue→finding-type routing is:

| Parsed `category` (Issue) | Finding type |
|---------------------------|--------------|
| `test_failure`, `test_*` (Jest, Vitest, TAP) | `test-failure` |
| ESLint, `lint_*`, `style_*` | `lint-issue` |
| everything else (TypeScript errors, npm execution failures) | `build-error` |

The finding's `module` carries `npm`, `rule` carries the parser category.

> For the producer→store→consumer→gate flow including the producer-mismatch fidelity contract, see [`ref-workflow-architecture/standards/findings-pipeline.md`](../ref-workflow-architecture/standards/findings-pipeline.md). This SKILL.md owns the per-tool issue→finding-type routing only.

### js_coverage.py — Deep Coverage Analysis

Per-file coverage breakdown with CRITICAL/WARNING/OK classification, separate from the summary-level `coverage-report` subcommand:

```bash
python3 .plan/execute-script.py plan-marshall:build-npm:js_coverage analyze \
    --report <path> --format json|lcov --threshold <percent>
```

## Parser Architecture

Uses a single-match parser registry: log content is analyzed to detect the tool type (TypeScript, Jest, ESLint, TAP, or npm errors), then routed to the matching parser. This differs from Python's multi-parser combination which runs all matching parsers.

## Module Discovery

Reads `package.json` to detect workspaces and available scripts.

## Module-edge derivation (Axis-C derivation resolver)

`extension.py`'s `BuildExtension` subclasses **both** `BuildExtensionBase` (Axis-B, the file-to-build map) and `DerivationResolverBase` (Axis-C, module-edge derivation), so this skill also answers *which modules depend on which* for the `graph` / `path` / `neighbors` / `impact` query family.

The resolver id is `npm`. Its derivation is the **package-name join**: an npm package publishes no `groupId:artifactId` coordinate, so the Maven join can never match one — what it publishes is its `package.json` `name`, carried on `metadata.name`. An edge exists wherever one module's dependency **name** — the first segment of the `name:scope` string discovery records, `:scope` being an internal marker and not npm syntax — names another module's published package, compared case-folded (which admits the legacy mixed-case names predating npm's lower-case rule without merging names npm considers distinct). Scoped names (`@scope/pkg`) join unchanged, since the scope is part of the name rather than a separate coordinate segment. Both `dependencies` and `devDependencies` contribute.

**Workspace members need no special case.** `discover_npm_modules` already resolves the `workspaces` globs (the array form, the `{"packages": [...]}` form, and pnpm's `pnpm-workspace.yaml`) into one module per member, so every member is a key of the map the resolver is handed; the `workspace:*` protocol never reaches the join because only the dependency's name is read.

Three behaviours are contract obligations rather than implementation detail:

- **The join is scoped to modules this build system discovered.** Unlike a coordinate, a bare package name is a key shape every ecosystem uses, so an unscoped join would claim provenance for another ecosystem's edges and could fabricate an edge between an npm package and a same-named distribution elsewhere.
- **There is no fallback to the module's own name.** A package declaring no `name` is unpublishable, so nothing can depend on it; it stays a valid edge *source* but is never a *target*.
- **An ambiguous package name yields no edge and a reported collision**, and the enriched overlay is not consulted — the declaration-wins ruling is core's, applied ahead of the resolver call.

**Two of npm's four dependency kinds reach the join.** Discovery records `dependencies` and `devDependencies`; `peerDependencies` and `optionalDependencies` are not read, so a module naming a sibling *only* under one of those contributes **no edge** and the join sees nothing to match. This matters most for `peerDependencies`, which is how a plugin package idiomatically declares its dependency on a workspace's core package — exactly the intra-workspace relationship the resolver exists to find. The limit is stated here, and in [`doc/user/dependency-intelligence.adoc`](../../../../../doc/user/dependency-intelligence.adoc) § npm specifics, because the alternative is an operator reading a genuinely-empty edge set as "these packages do not depend on each other" when the declaration is simply in a kind nothing reads.

The contract itself — the four faces, the N-resolver union semantics, the anti-vacuity provenance property, and the generic ambiguous-identity-key obligation — is owned by [`../extension-api/standards/ext-point-derivation-resolver.md`](../extension-api/standards/ext-point-derivation-resolver.md) and is deliberately not restated here.

## Canonical invocations

The canonical argparse surface for `npm.py`. The plugin-doctor `missing-canonical-block` rule checks that this section is PRESENT, matching its heading only — the body is never read; `manage-invocation-invalid` derives its accept-set from a live `--help` walk rather than from this section. Consuming docs xref this section by name instead of restating the command inline. See [`pm-plugin-development:plugin-script-architecture` cross-skill-integration.md](../../../pm-plugin-development/skills/plugin-script-architecture/standards/cross-skill-integration.md) § "Script invocation in documentation".

### run

```bash
python3 .plan/execute-script.py plan-marshall:build-npm:npm run \
  --command-args COMMAND_ARGS \
  [--timeout SECONDS] [--mode {actionable,structured,errors}] [--format {toon,json}] \
  [--working-dir WORKING_DIR] [--env ENV] [--no-parallel] \
  (--project-dir PROJECT_DIR | --plan-id PLAN_ID)
```

`--project-dir` and `--plan-id` are mutually exclusive.

### parse

```bash
python3 .plan/execute-script.py plan-marshall:build-npm:npm parse \
  --log LOG \
  [--mode {default,errors,structured}] [--format {toon,json}] \
  (--project-dir PROJECT_DIR | --plan-id PLAN_ID)
```

### coverage-report

```bash
python3 .plan/execute-script.py plan-marshall:build-npm:npm coverage-report \
  [--project-path PROJECT_PATH] [--report-path REPORT_PATH] [--threshold PERCENT] \
  (--project-dir PROJECT_DIR | --plan-id PLAN_ID)
```

### check-warnings

```bash
python3 .plan/execute-script.py plan-marshall:build-npm:npm check-warnings \
  [--warnings WARNINGS] [--acceptable-warnings ACCEPTABLE_WARNINGS] \
  [--warning-baseline BASELINE] \
  (--project-dir PROJECT_DIR | --plan-id PLAN_ID)
```

`--warning-baseline` (npm-only) gates the command: when set, it is authoritative for the exit code — 0 if `fixable + unknown` warning count is at or under `BASELINE`, 1 if it exceeds `BASELINE`. Without the flag, any actionable warning still exits 1.

### discover

```bash
python3 .plan/execute-script.py plan-marshall:build-npm:npm discover \
  [--root ROOT] [--format {toon,json}]
```

### run-config-key

```bash
python3 .plan/execute-script.py plan-marshall:build-npm:npm run-config-key \
  --command-args COMMAND_ARGS [--format {toon,json}]
```

## References

- `build-api-reference.md` — Shared subcommand API, error categories, issue routing, wrapper detection
- `build-execution.md` — Execution contract and lifecycle
- `standards/npm-impl.md` — npm-specific execution details
