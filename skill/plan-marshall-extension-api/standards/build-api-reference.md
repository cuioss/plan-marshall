# Build API Reference

Shared subcommand documentation for all build skills. Each build skill (Maven, Gradle, npm, Python) implements these subcommands through the unified build framework. Tool-specific deviations are documented in each skill's SKILL.md.

For execution contract details (input/output fields, lifecycle, format specs), see `build-execution.md`.
For common standards (timeouts, log handling, acceptable warnings), see `build-systems-common.md`.

---

## Enforcement (All Build Skills)

**Execution mode**: Run scripts exactly as documented; parse TOON output for status and route accordingly.

**Prohibited actions:**
- Do not invoke build tools directly; all builds go through the script API
- Do not invent script arguments not listed in the subcommand documentation
- Do not bypass wrapper detection logic

**Constraints:**
- All commands use `python3 .plan/execute-script.py {bundle}:{skill}:{script} {subcommand} {args}`
- Output format defaults to TOON; use `--format json` only when explicitly required (e.g., programmatic parsing by scripts, CI pipeline integration)
- Always analyze the result TOON: read `status`, and review `errors` only on `error`. **`status` has five values and they are not interchangeable** — `success`, `error` (the build ran and failed), `timeout` (it exceeded its own bound), `killed` (it was stopped by a signal) and `indeterminate` (the outcome could not be read at all). The last three are **not** failing builds: they carry no `errors`, and treating them as red manufactures a failure the build never reported. On `killed`, the result's `message` says *externally killed — not flaky, do not blind-retry*, that the build was cancelled, or that a new build server did not take it over; honour it rather than re-running the same command. See [`build-execution.md`](build-execution.md) § Status values.

---

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Subcommands

All build skills share these subcommands. The table enumerates every subcommand each of the four `build_main`-routed wrappers registers, tool-exclusive ones included. It does NOT cover build-class scripts that declare their own `ArgumentParser` instead of routing through `build_main` (`build-npm/scripts/js_coverage.py`), which the executor still treats as build-class:

| Subcommand | Maven | Gradle | npm | Python | Purpose |
|------------|-------|--------|-----|--------|---------|
| `run` | Yes | Yes | Yes | Yes | Execute build and auto-parse on failure (primary API) |
| `parse` | Yes | Yes | Yes | Yes | Parse build output from log file |
| `coverage-report` | Yes | Yes | Yes | Yes | Parse coverage report |
| `check-warnings` | Yes | Yes | Yes | Yes | Categorize build warnings against acceptable patterns |
| `discover` | Yes | Yes | Yes | Yes | Discover modules with metadata |
| `run-config-key` | Yes | Yes | Yes | Yes | Compute the canonical run-config key for a command-args string |
| `find-project` | No | Yes | No | No | Find Gradle subproject path from name |
| `rewrite-log` | Yes | No | No | No | Consume the OpenRewrite log-parse signal from a captured build log (fail-closed) |
| `resolve-test-scope` | Yes | No | No | Yes | Resolve the scoped module set and scoped-vs-whole-tree divergence risk (`build-pyproject` and `build-maven`) |

**Every row declares the `--plan-id` / `--project-dir` routing pair.** The pair is universal across the build-class surface, not per-subcommand: it is registered on every subcommand of every wrapper, so no row needs — or gets — an exception column. See [`run`](#run-primary-api) below for the pair's two-state semantics; the same semantics apply verbatim on every other subcommand.

---

### run (Primary API)

Execute a build command and auto-parse the log on failure to extract structured errors.

```bash
python3 .plan/execute-script.py {notation} run \
    --command-args "<args>" \
    [--canonical <name>] \
    [--timeout <seconds>] \
    [--mode <mode>] \
    [--format <toon|json>] \
    [--env <NAME=VALUE>] \
    [--no-parallel] \
    [--plan-id <id>] \
    [--project-dir <path>]
```

**Parameters**:
- `--command-args` — Complete build command arguments with all routing embedded (required). Examples:
  - Maven: `"verify -Ppre-commit -pl my-module"`
  - Gradle: `":module:build"` or `"build"`
  - npm: `"run test"` or `"run test --workspace=pkg"`
  - Python: `"verify"` or `"module-tests core"`
- `--canonical` — The canonical this invocation dispatches, when the caller took the string from a resolved canonical map (`build_canonical_commands` emits it). It names the build's PURPOSE, which `--command-args` cannot: a reactor-root `module-tests` command and the plain `package` canonical are the same arguments, and the run-path truth guards (Maven's zero-test guard) read this identity. Omit it for an ad-hoc invocation that dispatches no named canonical, which is what every caller outside a canonical map does.
  ⚠ **Adding a flag to the run surface obliges an executor regeneration.** The generated `.plan/execute-script.py` validates a dispatch against the argparse surface embedded when it was generated, so an executor generated BEFORE `--canonical` existed refuses a canonical string with `invalid_invocation` / `unknown_flag` (exit 2). Regenerate the executor (the project's steward step) as part of upgrading to a bundle whose canonical strings carry it; the refusal's `accepted` list shows the surface the stale file still has.
- `--timeout` — Timeout in seconds for this run, overriding the adaptive value (when omitted: adaptive via run-config, default 300)
- `--mode` — Output mode: `actionable` (default), `structured`, `errors`
- `--format` — Output format: `toon` (default), `json`
- `--env` — Environment variable for the build tool, in addition to the caller environment. Give `NAME=VALUE`; a value containing spaces is quoted inside the option as in a shell, for example `--env "MAVEN_OPTS='-Xmx1g -Xss4m' CI=true"`, and the flag may be repeated (every occurrence counts, the later value of a name wins). The value is read as a shell reads it, so a backslash escapes the next character: quote a value that contains a backslash, such as a Windows path, inside the option. The executor does not record the value in its argument records: each variable appears as `NAME=***`. (A build can still print an environment value into its own output and log.) An occurrence that holds no pair — empty or only spaces — counts as not given: the build is routed and described as without `--env`; an occurrence with a pair beside an empty one still counts. A part that is no `NAME=VALUE` pair, an empty name and an unclosed quote refuse the call before any build starts, in every execution mode, with the error `invalid_env`; the message names the defect and how to quote a value without showing a value. A build carrying a `--env` that holds a pair is never routed to the build server: under `--execution-mode auto` it runs in process with the reason `env_or_working_dir_set`, and under `--execution-mode daemon` it is refused with that reason. For a heavy build pass `--no-parallel`, pass `--timeout` when the command has no learned duration, and expect `run_alone_wait_expired` after 30 minutes of waiting. Adding `--env` to an executor generated before it needs a regenerated executor — see the `--canonical` note above. A routed Maven or Gradle build whose caller sets a variable that steers the build tool (`MAVEN_OPTS` / `MAVEN_ARGS` / `QUARKUS_*` for Maven, `GRADLE_OPTS` / `JAVA_OPTS` / `QUARKUS_*` for Gradle) reports its name — never its value — in `env_not_applied`, with `env_not_applied_hint` beside it naming `--env`.
- `--no-parallel` — Run this build **alone on the machine** (see [Running alone](#running-alone---no-parallel)). Pass it for a build that needs most of the memory, a native-image build above all.
- `--plan-id` — Plan identifier. **Always resolved, never null**: when supplied it auto-resolves the worktree path via `manage-status get-worktree-path`; when omitted it resolves to the `NO_PLAN` sentinel, NOT to "no plan". Omitting the flag is therefore an attribution decision, not an absence — the build's log lands under the sentinel's build-results tree and its `kind=build` ledger row is stamped `NO_PLAN`. Pass the real plan id whenever the build belongs to one. Mutually exclusive with `--project-dir`.
- `--project-dir` — Project root directory (default: `.`). Escape hatch / explicit override for callers outside a plan-bound context; mutually exclusive with `--plan-id`.
- `--resolved-project-dir` — **INTERNAL, not part of the caller-facing contract.** The already-resolved working tree a ROUTED dispatch hands its daemon child, so the child never re-resolves `--plan-id` from a tree the plan directory may have left (the finalize move-back window). A routed dispatch appends it **unless the plan record under the tree the child will start in resolves back to that same tree** — in the window the record has moved back to main and the flag is required, a tree carrying no `.plan/local` of its own and a record naming a *different* tree both get it too, because a child resolving to another tree would build there while the caller attributes the result here. It is honoured only inside a marshalld job child and is refused with `carried_tree_outside_daemon_job` anywhere else. It replaces neither routing flag: `--plan-id` and `--project-dir` stay mutually exclusive, and a carry beside an explicit `--project-dir` is refused.

**Additional parameter (npm and Python)**:
- `--working-dir` — Working directory for command execution (for nested frontend projects)

A build carrying a pair-bearing `--env` or `--working-dir` is never daemon-routable: the daemon runs its child under a clean server-side baseline environment that cannot honour a client-supplied env or working-directory override. Such a build falls back in-process under `--execution-mode auto` and fails loud under `--execution-mode daemon`.

#### Running alone (`--no-parallel`)

A build with `--no-parallel` starts only when no other build runs, and no other build starts while it runs. That holds over all repositories, all build tools and both routes, through the build server and in process. **Call every native-image build with it**: two heavy builds at once can exhaust the memory of the machine, and only the caller knows that a build is heavy.

- **The flag belongs to the one call.** No project setting stands behind it, nothing is learned from it, and no build is recognised as heavy by its command. The same command with and without the flag is two different jobs.
- **It cannot be overtaken for ever.** Builds that came earlier go first and the running ones finish; a build that came later waits, even when a slot is free.
- **While it waits it holds nothing**, neither a slot nor its directory.
- **Waiting does not count against `--timeout`**, for the flagged build and for the builds that wait for it. The build server's own bound on a job is separate, and longer than a `--timeout` that is passed. It runs from the admission, so a wait that still follows the admission counts there. An in-process build waits for at most 30 minutes. It then does not run and reports the error `run_alone_wait_expired`, which names the build it waited for.
- **A process that is gone blocks nobody.** Its record no longer counts.

The result carries `no_parallel` (`true` or `false`), so the caller sees that the flag was applied; `unknown` means that the build server did not report it. Which build waits for which, and until when, is shown by [the queue view](../../build-server-client/SKILL.md#the-queue-view--who-builds-who-is-ahead-and-until-when).

⚠ **The guarantee covers builds started through this call.** A build tool that is started directly, by hand, by an IDE or by a script, takes no part in it: it neither waits for a flagged build nor holds one back.

`--no-parallel` is a flag of `run`. The `--no-parallel` that `module-tests` accepts inside `--command-args` for Python is a different one: it only makes pytest run without parallel workers.

**Output Format (TOON)**:

Success:
```text
status	success
exit_code	0
duration_seconds	45
log_file	.plan/local/plans/{plan_id}/build-results/default/{tool}-{timestamp}.log
command	{wrapper} {args}
analyses_examined	compile, lint, test
tests_population	measured
tests_run	40
```

Three fields publish **what the run actually examined** — the population the
green-build finding reconciliation is decided on. They exist because a green exit
code proves nothing on its own: it does not say that anything was examined, and it
does not say that what was examined could reach the finding being cleared.

- `analyses_examined` — the analysis kinds this invocation performs, derived from
  its canonical command: `compile`, `lint`, `test`, or the literal `unknown` when
  the invocation is not one the canonical vocabulary describes.
- `tests_population` — `measured` or `unmeasured`, the discriminator for the field
  below.
- `tests_run` — the executed-test count: `passed + failed`, deliberately
  EXCLUDING skipped tests, so it is not the collected total. A run reporting
  `2 passed, 9 skipped` publishes `tests_run: 2`, and a run that skipped every
  test it collected publishes `0`. **Present only when
  `tests_population: measured`.** A run that was supposed to execute tests but
  produced no parseable summary omits the key entirely rather than publishing a
  `0`, so a consumer can never read an unmeasured run as one that tested nothing.

The skip exclusion is load-bearing rather than pedantic: publishing the collected
total would let a skips-only run clear a stale `test-failure` finding on the
strength of a run that executed nothing. On the daemon-routed arm the value
published is the ROUTED JOB's count, propagated from the routed result rather than
re-derived by the outer wrapper from its own log.

**Reconciliation contract.** A green build clears a pending finding of type `T`
only when the analyses it performed intersect the analyses that can EXERCISE `T`
(`build-error` ← `compile`, `lint-issue` ← `lint`, `test-failure` ← `test`), and
`test-failure` additionally requires a measured `tests_run > 0`. A `compile` run
therefore clears no `lint-issue`: it cannot evaluate that dimension at any scope,
so its green is an un-asked question rather than a clean answer. An `unknown`
population clears nothing at all. The rule and its tables live in
`script-shared/scripts/build/_build_examined.py`, which is the single source of
truth for both maps.

Build Failure:
```text
status	error
exit_code	1
duration_seconds	23
log_file	.plan/local/plans/{plan_id}/build-results/default/{tool}-{timestamp}.log
command	{wrapper} {args}
error	build_failed

errors[N]{file,line,message,category}:
src/main/java/Foo.java    42    cannot find symbol    compile
src/main/java/Bar.java    15    test assertion failed    test_failure

tests:
  passed: 40
  failed: 2
  skipped: 1
```

**Tool-specific output fields**:
- npm: includes `command_type` field (`npm` or `npx`) indicating which executable was used
- Python: includes `wrapper` field showing resolved pyprojectx executable path

---

### parse

Parse a previously captured build log file and extract structured issues.

```bash
python3 .plan/execute-script.py {notation} parse \
    --log <path> [--mode <mode>]
```

**Parameters**:
- `--log` — Path to build log file (required)
- `--mode` — Output mode (default: `structured`):
  - `default` — All issues, unfiltered
  - `errors` — Only error-severity issues
  - `structured` — All issues with structured summary
  - `no-openrewrite` — Exclude OpenRewrite informational messages (Maven and Gradle only)

---

### coverage-report

Parse a coverage report and check against a threshold.

```bash
python3 .plan/execute-script.py {notation} coverage-report \
    [--project-path <path>] \
    [--report-path <path>] \
    [--threshold <percent>]
```

**Parameters**:
- `--project-path` — Module/project directory path (for auto-detection of report files)
- `--report-path` — Override report path (default: auto-detect in build output directories)
- `--threshold` — Coverage threshold percent (default: 80)

**Supported report formats by tool**:
- Maven/Gradle: JaCoCo XML (`jacoco.xml`)
- npm: Jest/Istanbul JSON (`coverage-summary.json`) or LCOV (`.info`)
- Python: coverage.py Cobertura XML (`coverage.xml`)

**Output Format (TOON)**:
```text
status	success
passed	true
threshold	80
message	"Coverage meets threshold: 85.2% line, 78.3% branch"

overall:
  line	85.2
  branch	78.3

low_coverage[N]{class,line_pct,missed_methods}:
  com.example.UserService,66.67,deleteUser
```

**Note**: The `overall` metrics vary by tool — JaCoCo provides `instruction` and `method` metrics; coverage.py and Jest do not.

---

### check-warnings

Categorize build warnings against acceptable patterns from run-configuration.

```bash
python3 .plan/execute-script.py {notation} check-warnings \
    --warnings <json> [--acceptable-warnings <json>]
```

**Parameters**:
- `--warnings` — JSON array of warning objects
- `--acceptable-warnings` — JSON object with acceptable patterns (substring or regex)

**Matcher type by tool**:
| Tool | Matcher | Severity Filter |
|------|---------|----------------|
| Maven | `substring` | WARNING only |
| Gradle | `wildcard` | None (all severities) |
| npm | `substring` | None |
| Python | `substring` | None |

---

### discover

Discover project modules with metadata, source layout, and canonical build commands.

```bash
python3 .plan/execute-script.py {notation} discover \
    [--root <path>] [--format <toon|json>]
```

**Parameters**:
- `--root` — Project root directory (default: `.`)
- `--format` — Output format: `toon` (default), `json`

**Output Format (TOON)**:
```text
status	success
count	3

modules[N]{name,build_systems,paths,metadata,packages,stats,commands}:
  my-module	["maven"]	{module: "my-module", descriptor: "my-module/pom.xml", ...}	{...}	{...}	{source_files: 12, test_files: 5}	{...}
```

Each module includes:
- `name` — Module identifier
- `build_systems` — Array of detected build systems
- `paths` — `module`, `descriptor`, `sources`, `tests`, `readme`
- `metadata` — Tool-specific (artifact_id/group_id for Maven, group/name for Gradle, version/scripts for npm, name/version/requires_python for Python)
- `packages` / `test_packages` — Discovered package structure
- `stats` — `source_files`, `test_files`
- `commands` — Canonical build commands (see below)

**Discovery mechanism by tool**:
- Maven: reads `pom.xml` `<modules>` declarations; shells out for profiles and dependencies (slower but richer metadata)
- Gradle: reads `settings.gradle(.kts)` `include()` declarations
- npm: reads `package.json` `workspaces` field or `pnpm-workspace.yaml`
- Python: detects directories containing `test/` or `tests/` subdirectories

**Canonical commands generated per module**:

| Canonical | Maven | Gradle | npm | Python |
|-----------|-------|--------|-----|--------|
| `verify` | `verify -pl {m}` | `:{m}:build` | `run build && run test` | `verify {m}` |
| `quality-gate` | `verify -pl {m}` ¹ | `:{m}:check` | `run lint` | `quality-gate {m}` |
| `compile` | `compile -pl {m}` | `:{m}:compileJava` | `run build` | `compile {m}` |
| `module-tests` | `test -pl {m}` | `:{m}:test` | `run test` | `module-tests {m}` |
| `coverage` | `-Pcoverage verify -pl {m}` | `:{m}:test :{m}:jacocoTestReport` | `run test:coverage` | `coverage {m}` |
| `clean` | `clean` | `clean` | `run clean` | `clean` |
| `install` | — | — | `install` | — |

¹ Maven quality-gate defaults to `verify`. When a profile mapping (e.g., `pre-commit:quality-gate`) is configured via extension defaults, it becomes `-P{profile} verify -pl {m}`.

npm commands are conditional on scripts present in `package.json`.

---

### OpenRewrite marker detection (not a build-tool verb)

Marker detection is **not** a build-tool subcommand. It is a domain-owned executable verb: the `marker-detect` verb, resolved null-on-absent from the active domain's `workflow_skill_extensions` and dispatched through its notation (`pm-dev-java-cui:search-markers` for the java-cui domain). See [`ext-point-domain-verb.md`](ext-point-domain-verb.md) for the declaration / discovery / dispatch / resolution contract, and the owning skill's SKILL.md for its argument surface and exit-code gate contract.

The `parse --mode no-openrewrite` filter and Maven's `rewrite-log` subcommand remain build-tool concerns; both appear in the availability table above.

---

### find-project (Gradle only)

Find a Gradle subproject by name or validate a project path. Useful when error output contains a module name but you need the Gradle notation (`:services:auth`) to construct a build command.

```bash
python3 .plan/execute-script.py plan-marshall:build-gradle:gradle find-project \
    --project-name <name> | --project-path <path>
```

**Parameters** (mutually exclusive):
- `--project-name` — Project name to search for
- `--project-path` — Explicit project path to validate (Gradle notation or file path)
- `--root` — Project root directory (default: `.`)

---

## Error Categories

### Shared categories (Maven, Gradle)

These JVM-oriented categories are identical across Maven and Gradle:

| Category | Description |
|----------|-------------|
| `compilation_error` | Compile-time Java errors. Gradle additionally detects Kotlin-specific patterns: `Unresolved reference`, `Type mismatch`, `Smart cast` failures |
| `test_failure` | Test assertion failures |
| `dependency_error` | Dependency resolution issues |
| `javadoc_warning` | JavaDoc documentation issues |
| `deprecation_warning` | Deprecated API usage |
| `unchecked_warning` | Unchecked type conversions |
| `openrewrite_info` | OpenRewrite plugin output |

**Matching strategy**: Maven uses substring matching (case-insensitive). Gradle uses regex patterns for task-specific markers (e.g., `Execution failed for task ':.*:compileJava'`). The shared `categorize_issue()` function auto-detects regex metacharacters and switches matching mode.

**Deduplication**: All tools use the shared `make_dedup_key()` format: `{category}:{file}:{line}:{message[:100]}`.

### npm categories

| Category | Description | Parser |
|----------|-------------|--------|
| `compilation_error` | TypeScript errors (TS2xxx codes) | `_npm_parse_typescript.py` |
| `test_failure` | Jest/Vitest/TAP test failures | `_npm_parse_jest.py`, `_npm_parse_tap.py` |
| `lint_error` | ESLint violations | `_npm_parse_eslint.py` |
| `npm_dependency` | ERESOLVE peer dependency conflicts | `_npm_parse_errors.py` |
| `npm_error` | E404 and other npm command errors | `_npm_parse_errors.py` |

**Parser routing**: npm uses a multi-parser registry that detects the tool type from log content and routes to the appropriate parser. When tool type cannot be determined, parsers are tried in sequence.

### Python categories

| Category | Description |
|----------|-------------|
| `type_error` | mypy type errors |
| `lint_error` | ruff violations |
| `test_failure` | pytest test failures (with line numbers from tracebacks) |
| `import_error` | Module import errors |

**Multi-parser combination**: Unlike Maven/Gradle/npm which route to a single parser, Python's `parse_log()` runs all matching parsers and combines results. This handles pyprojectx `verify` which runs mypy + ruff + pytest in sequence, producing mixed output in a single log file.

---

## Issue Routing

Build errors are routed to domain-specific skills for resolution guidance:

### Maven / Gradle → pm-dev-java

| Category | Target Skill |
|----------|-------------|
| `compilation_error` | `pm-dev-java:java-core` |
| `test_failure` | `pm-dev-java:junit-core` |
| `javadoc_warning` | `pm-dev-java:javadoc` |

### npm → pm-dev-frontend

| Category | Target Skill |
|----------|-------------|
| `compilation_error` | `pm-dev-frontend:javascript` |
| `test_failure` | `pm-dev-frontend:jest-testing` |
| `lint_error` | `pm-dev-frontend:lint-config` |

### Python → pm-dev-python

| Category | Target Skill |
|----------|-------------|
| `type_error` | `pm-dev-python:python-core` |
| `lint_error` | `pm-dev-python:python-core` |
| `test_failure` | `pm-dev-python:pytest-testing` |

---

## Wrapper Detection

See [build-execution.md](build-execution.md) § R2 for wrapper preference requirements.

| Build System | Detection Order | Fallback |
|-------------|----------------|----------|
| Maven | `./mvnw` → `mvn` | system `mvn` when no project wrapper is present |
| Gradle | `./gradlew` → `gradle` | system `gradle` when no project wrapper is present |
| npm | System `npm` | No wrapper concept; `npx` for direct tool invocations |
| Python | `./pw` → `pw.bat` | system `pwx` when no project wrapper is present |

Wrapper resolution is performed once in the shared factory's `_resolve_wrapper` (`script-shared/scripts/build/_build_execute_factory.py`): the project wrapper is preferred when present, and the system binary is used as the fallback when no checked-in wrapper exists.

**npm/npx routing**: Script invocations (`run test`, `run build`) use `npm`; direct tool invocations (eslint, jest, tsc, prettier, etc.) use `npx`.

---

## Timeout Learning

All build skills integrate with adaptive timeout learning via `run-config`. The timeout for a command is adjusted based on historical execution times:
- On timeout failure: timeout is doubled for the next run (capped at 1800s)
- Maximum cap: 1800 seconds (prevents exponential growth from successive timeouts)
- Storage: `.plan/run-configuration.json` with command keys like `maven:verify`, `gradle:build`

See `build-execution.md` § R3 for the full algorithm and Python API.

---

## References

- `build-execution.md` — Full execution contract (input/output fields, lifecycle, format specs)
- `build-systems-common.md` — Timeouts, log handling, status determination, acceptable warnings
- `canonical-commands.md` — Command vocabulary specification
- `module-discovery.md` — Module discovery contract
