# Build Execution API

Specification for build command execution in domain extensions. This document covers the **execution contract** (input/output fields, lifecycle, format specs). For subcommand documentation and error categories, see `build-api-reference.md`. For timeouts and log handling standards, see `build-systems-common.md`.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Purpose

Domain bundles that provide build capabilities expose a **unified execution API** that:
- Captures all output to a log file (not stdout/stderr)
- Provides adaptive timeout learning
- Returns structured results for caller interpretation

Build commands return structured results that callers interpret uniformly. This spec defines the **core fields** all implementations must provide and **optional fields** for build-system-specific context.

## Execution Contract

### Input

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `--command-args` | string | Yes | Complete build arguments with all routing embedded |
| `--format` | string | No | Output format: `toon` (default) or `json` |
| `--mode` | string | No | Content mode: `actionable` (default), `structured`, or `errors` |
| `--timeout` | int | No | Explicit bound in seconds. Overrides the learned value for this run; when omitted the bound is twice the learned duration within the limits R3 states, or the tool default when nothing is learned |
| `--no-parallel` | flag | No | Run the build alone on the machine. What it guarantees: [`build-api-reference.md` § run](build-api-reference.md#run-primary-api) |

**Key principle**: The `--command-args` string is **complete and self-contained**. All build-specific options (modules, profiles, workspaces) are embedded in this string. No external composition needed at execution time.

**Build-system routing examples**:

| Build System | Example `--command-args` | Routing Mechanism |
|--------------|-------------------------|-------------------|
| Maven | `"verify -Ppre-commit -pl oauth-sheriff-core"` | `-pl module` flag |
| Gradle | `":api-genshin-impact:build"` | `:module:task` prefix |
| npm (workspace) | `"test --workspace=packages/app"` | `--workspace=path` flag |
| npm (prefix) | `"--prefix nifi-cuioss-ui test"` | `--prefix path` flag |

**Mode values**:
- `actionable` - Filter out accepted warnings, show only actionable items (default)
- `structured` - Keep all warnings, mark accepted ones with `[accepted]` flag
- `errors` - Only show errors, no warnings

### Output

Both formats return the same fields; only the serialization differs.

#### Core Fields (Required)

All build command invocations must return these fields.

| Field | Type | Description |
|-------|------|-------------|
| `status` | string | Execution outcome: `success`, `error`, `timeout`, `killed`, or `indeterminate` |
| `exit_code` | int | Process exit code (0=success, positive=error, -1=timeout/indeterminate or a launch fault that never spawned a child, negative `-N`=`killed`, signal N). A launch fault detected AFTER the child ran carries that child's observed code instead of `-1` |
| `duration_seconds` | int | Actual execution time in seconds |
| `log_file` | string | Path to captured output file |
| `command` | string | Full command that was executed |

**Status values**:

- `success` - Command completed with exit code 0
- `error` - Command **ran to completion and failed** (non-zero exit code), or execution failed
- `timeout` - Command exceeded **its own outer budget**, so this stack sent the kill
- `killed` - Command was stopped by a signal, **not by its own outer budget**
- `indeterminate` - The outcome **could not be established at all**

**Only `error` means the build failed.** The other three non-green values are
not that, and are not each other. `timeout` and `killed` are NON-FINISHES: each
reported nothing, so its log is a truncation rather than a verdict. Folding
either into `error` manufactures a failure the build never reported; folding
`killed` into `timeout` blames a bound that never fired.

`indeterminate` is the value for a case no branch resolves — a producer reported
something this layer cannot interpret, or a build server may have accepted the build
without the wrapper getting its answer
([`submit_not_confirmed`](../../build-server-client/SKILL.md#waiting-through-a-change-of-servers)).
It exists so that "I could not tell" has
somewhere to go **other than a neighbour**. Reaching for `error` there claims a
failure nobody observed; reaching for `success` claims a green nothing
substantiates.

Because none of the three is a failure, an implementation **must not** store its
partial log as findings and **must not** synthesise an `errors[]` row for any of
them — both are reserved for the `error` path, which asserts the build ran and
failed.

A `killed` result additionally carries a `message`: the no-blind-retry sentence
(`externally killed — not flaky, do not blind-retry`); for a build ended with
`build_server cancel` (`reason: cancelled`), that it was ended on request; or, for a build
that a new build server did not take over (`reason: not_taken_over`), that it never ran, with
the cause in `refusal`
([Upgrading a server that builds](../../manage-build-server/SKILL.md#upgrading-a-server-that-builds)).
On any of them, a consumer must not re-dispatch the identical command as a retry; a build
that was not taken over can run again once the cause in `refusal` is gone.

#### Error Context (Conditional)

Present when `status` is `error`, `timeout`, `killed`, or `indeterminate`.

| Field | Type | Description |
|-------|------|-------------|
| `error` | string | Error type identifier (e.g., `build_failed`, `timeout`, `killed`, `indeterminate`, `execution_failed`) |
| `message` | string | Operator-facing detail. On `killed` it is one of the messages § Status values names; on `indeterminate` it is the **only** actionable content the result has, naming why nothing could be concluded |
| `reason` | string | Why a launch fault could not run the build: the wrapper-not-found leg's `python wrapper not found: pwx`, or the `log_file_failed` leg's own reason (the tree that cannot hold the log, the directory that could not be created, the log that vanished). A routed result carries the daemon's stated reason on the same key. The launch-fault leg is keyed on the `error` CLASS (`LAUNCH_FAULT_ERRORS`), not on `exit_code == -1`, because a log fault detected after the child ran carries the child's observed code: such a result is still a launch fault, never a `build_failed`. The same key also appears on a `daemon_required` envelope, where it names why routing was unavailable — that is a routing refusal, not a launch fault |
| `project_dir` | string | On a wrapper-not-found fault: the absolute project directory the wrapper was looked for in. Paired with `wrapper` and `reason`, it is what separates a missing wrapper from a daemon fault. (Other error envelopes reuse the key for the caller's raw `--project-dir` value) |

#### Parsed Issues and Test Evidence

When a build fails, implementations **should** parse the log file and include structured issue data. The content varies based on `--mode` parameter.

`tests` is **not** failure-only: implementations also parse the log on both non-finishes, `timeout` and `killed`. A suite that finished green and then hung in teardown reports `status: timeout` carrying a zero-failure `tests` block, which is what makes the non-finish diagnosable instead of opaque. Only a **zero-failure** summary is attached — a summary carrying failures may be the partial output of a run the kill interrupted mid-flight, so it is not evidence the suite completed, and attaching it would let a non-finish present itself as a red test. A missing or unparseable log degrades to the bare result without `tests` — never to a crash.

`errors` and `warnings` stay **failure-only** for the same reason: they assert the build ran and reported something, which a non-finish did not.

| Field | Type | Present on | Description |
|-------|------|------------|-------------|
| `errors` | list | error | Compilation/build errors extracted from log |
| `warnings` | list | error | Build warnings (filtered by mode) |
| `tests` | object | error, timeout, killed | Test execution summary (zero-failure only on the two non-finishes) |

**Error entry structure**:
```text
{file, line, message, category}
```

**Warning entry structure** (mode-dependent):
```text
{file, line, message}           # actionable mode
{file, line, message, accepted} # structured mode
```

**Test summary structure**:
```text
{passed, failed, skipped}                    # tools that report no run duration
{passed, failed, skipped, duration_seconds}  # tools that report one (e.g. pytest)
```

Beyond the three counts, every field is optional and appears in both formats only when its condition holds; a summary that meets none of them renders as the three-count form above:

| Field | Type | Present when |
|-------|------|--------------|
| `duration_seconds` | float | The test tool reported its own run duration |
| `by_runner` | object | The parser attributed executed counts (passed + failed) to individual test runners — a runner-name → count map |
| `population` | string | The parser could not tell summary lines from other count lines; the value is then always `unmeasured` (a measured summary omits the field) |

`duration_seconds` inside `tests` is the **test tool's own** reported run duration, not wall clock. `by_runner` and `population` are currently set only by the Maven parser; their derivation rules are specified in [`build-maven/standards/maven-impl.md` § Test summary parsing](../../build-maven/standards/maven-impl.md#test-summary-parsing).

#### Output Modes

The `--mode` parameter controls what issues are included in the output.

| Mode | Default | Description |
|------|---------|-------------|
| `actionable` | Yes | Filter out accepted warnings, show only actionable items |
| `structured` | No | Keep all warnings, mark accepted ones with `[accepted]` flag |
| `errors` | No | Only show errors, no warnings |

**Accepted warnings**: Warnings matching patterns in `.plan/run-configuration.json` under `maven.acceptable_warnings` or equivalent.

#### Execution Metadata (Optional)

Build systems may include additional context for diagnostics.

| Field | Type | Scope | Description |
|-------|------|-------|-------------|
| `timeout_used_seconds` | int | All | The bound that was **applied** to the run — never the elapsed time. Omitted when the producer does not know the bound |
| `timeout_source` | string | `timeout`, `killed` | Which path produced `timeout_used_seconds` (see below). Omitted together with the bound |
| `command_key` | string | `timeout`, `killed` | The key a learned bound is stored under in `run-configuration.json` (see [R3](#r3-timeout-learning)) |
| `tool_duration_seconds` | float | Tools reporting a run duration | Test tool's own reported run duration, mirroring `tests.duration_seconds`. Distinct from the top-level `duration_seconds` (wall clock): this shows how long the suite itself took. |
| `wrapper` | string | Maven, Python | Wrapper path used (e.g., `./mvnw`, `./pw`); on a wrapper-not-found fault, the wrapper name tried |
| `command_type` | string | npm | Execution type: `npm` or `npx` |
| `no_parallel` | bool or string | All | Whether the build ran alone on the machine (`--no-parallel`); `unknown` when the build daemon predates the flag |
| `env_not_applied` | list of strings | Routed Maven, Gradle | Names — never values — of caller variables that steer the build tool and that the build server did not pass to the build: Maven `MAVEN_OPTS`, `MAVEN_ARGS` and every `QUARKUS_*`; Gradle `GRADLE_OPTS`, `JAVA_OPTS` and every `QUARKUS_*`. Absent when none is set to a non-empty value and on an in-process build |
| `env_not_applied_hint` | string | Routed Maven, Gradle beside `env_not_applied` | Text naming `--env` as the way to set the variables the server did not apply |

**`timeout_used_seconds` is the applied bound, not the elapsed time.** The two are different measurements: a job that ran 300 s under an 1800 s bound was measured against 1800. `duration_seconds` carries the elapsed time; a producer that does not know the bound omits `timeout_used_seconds` and `timeout_source` rather than substituting the duration.

**`timeout_source` values** — the origin of the bound a `timeout` or `killed` result was measured against:

| Value | The bound is |
|-------|--------------|
| `explicit` | A caller-supplied `--timeout`. On a daemon-routed build whose daemon bound fired: the daemon's supervisory bound, raised by the limit the submit stated — the caller's `--timeout`, or the limit the routing wrapper resolved for the build |
| `learned` | Twice the persisted duration for `command_key`, capped at the maximum and never below that duration scaled by the safety margin (R3) |
| `default` | The build tool's default, because nothing is persisted for `command_key` |
| `floor` | A minimum that raised the value one of the three paths above produced — the run-config minimum or the tool's own floor |
| `daemon_default` | The build daemon's own default supervisory bound; the submit stated none, or one too small to raise it |

The source tells the reader what would change the bound: one more measured run corrects a `learned` value, an explicit `--timeout` replaces a `default` or a `daemon_default`, and a `floor` moves with neither.

On a daemon-routed build the result names the bound that actually applied. When the daemon's own bound fired, that is the daemon's bound with `explicit` or `daemon_default`. When the build wrapper running inside the daemon job reported the non-finish itself, it is that inner wrapper's bound and source, read back from the job log. A daemon that predates these fields supplies no bound, and the result then carries neither `timeout_used_seconds` nor `timeout_source`.

**Not the `await_until` field of the same name.** The polling utility in [`tools-script-executor/standards/wait-pattern.md`](../../tools-script-executor/standards/wait-pattern.md) also emits a `timeout_source`, on a different surface and with a different vocabulary (`explicit` / `adaptive` / `default`, beside `timeout_used_sec`). That field describes a poll loop's budget; this one describes a build's bound. The two share a name only, and a consumer must not read one vocabulary into the other.

#### Dynamic Result Fields (Implementation Detail)

Build systems using the factory API can inject additional fields into results. See `_build_execute_factory.py::ExecuteConfig` for `extra_result_fields` and `extra_result_fn` parameters.

## Requirements

### R1: Log File Output

All build output **must** go to a log file, not stdout/stderr.

**Rationale**: Build tools produce verbose output that clutters conversation context. Log files allow:
- Full output available for error analysis
- Compact result returned to caller
- Persistent record for debugging

**Log file location**: `.plan/local/plans/{plan_id}/build-results/{scope}/{build-system}-{timestamp}.log`

| Component | Values | Example |
|-----------|--------|---------|
| `{plan_id}` | The plan that caused the build, or `NO_PLAN` | `my-feature-plan`, `NO_PLAN` |
| `{scope}` | `default` (root) or module name | `default`, `core-api` |
| `{build-system}` | `maven`, `gradle`, `npm`, `python`, and whatever a later-registered build skill reports. The set is OPEN — do not read this column as closed | `maven` |
| `{timestamp}` | `YYYY-MM-DD-HHMMSS` | `2026-01-03-141523` |

**Examples**:
- `.plan/local/plans/my-feature-plan/build-results/default/maven-2026-01-03-141523.log` - root Maven build
- `.plan/local/plans/my-feature-plan/build-results/core-api/maven-2026-01-03-141530.log` - module build
- `.plan/local/plans/NO_PLAN/build-results/default/npm-2026-01-03-141545.log` - plan-less npm build

Scoping the output to the resolving plan ensures:
- A build's output lives with the plan that caused it, so it is a durable, attributable artifact rather than shared scratch
- The results move with the plan directory into and out of its pinned worktree (ADR-002)
- Already gitignored, and aged by the `build_results_days` retention knob (`manage-run-config cleanup --target build-results`), which never touches a LIVE plan's results
- Module-scoped logs easy to find, build system clearly identified

`file_ops.get_build_results_dir(plan_id)` is the single owner of this path — no other module derives it. The `NO_PLAN` sentinel is its one branch: a plan-less build belongs to no worktree, so the sentinel resolves through the MAIN checkout rather than cwd-relatively, keeping plan-less results from scattering across every worktree that ran one.

### R2: Wrapper Preference

Extensions **must** prefer project-local wrappers over system installations. The shared factory's `_resolve_wrapper` resolves the project wrapper when present and falls back to the system binary when no checked-in wrapper exists.

| Build System | Wrapper Priority | Missing-wrapper behaviour |
|--------------|------------------|---------------------------|
| Maven | `./mvnw` → `mvn` | system `mvn` |
| Gradle | `./gradlew` → `gradle` | system `gradle` |
| pyproject | `./pw` → `pw.bat` | system `pwx` |
| npm | `npx` → `npm` | no wrapper concept |

**Rationale**: Project wrappers ensure consistent versions across environments, so they are preferred whenever a checked-in wrapper is present.

### R3: Timeout Learning

Extensions **must** integrate with `run_config` for adaptive timeouts.

**Storage**: `.plan/run-configuration.json`
```json
{
  "commands": {
    "maven:clean_verify": { "timeout_seconds": 180 },
    "npm:test": { "timeout_seconds": 45 }
  }
}
```

**Python API** (import from `plan-marshall:manage-run-config`):

```python
from run_config import timeout_get, timeout_set

# Before execution: get timeout to use
timeout = timeout_get(
    command_key='maven:clean_verify',  # Identifier for this command
    default=300,  # Default if no learned value
    project_dir='.',  # Project root
)
# Returns: default (first run) or learned * 1.25 (subsequent runs)

# After execution: record actual duration
timeout_set(
    command_key='maven:clean_verify',
    duration=165,  # Actual execution time
    project_dir='.',
)
# Updates learned value with weighted average (80% higher, 20% lower)
```

**Algorithm**:
- `timeout_get`: Returns `persisted * 1.25` (safety margin) or default if none
- `timeout_set`: Computes `0.80 * max(existing, new) + 0.20 * min(existing, new)`

**The limit a build is stopped at** is not `timeout_get`'s value. A machine that runs several builds makes each of them slower than the run its duration was learned from, so the build wrapper (`_build_execute.resolve_build_timeout`) leaves a build more room than the safety margin does:

| Case | Limit |
|------|-------|
| An explicit `--timeout` | Exactly that value |
| A persisted duration | `max(timeout_get, min(2 * persisted, 1800))` — twice the learned duration, at most the maximum, never less than `timeout_get` |
| Nothing persisted | The default, as `timeout_get` returns it |

The tool's own floor binds every case. `timeout_get` itself, the safety margin and the persisted duration are unchanged by this rule, and so is every other reader of `timeout_get`: the announced Bash timeout, the choice of where a build runs, and the CI waits.

**What counts against the limit.** The limit starts with the build tool's process. The time a build waits before that — for its directory, for a build that runs alone, for a slot, for memory — counts against no limit of the build.

**The build daemon's limit lies above the build's own.** A routed build states the limit it resolved to the daemon in its submit, also when the caller gave no `--timeout`. The daemon times a job from the start of its child, which includes the child's wait, so it ends a job only after the stated limit (or its default of 1800 s, whichever is larger) plus a margin of 30 s plus an allowance for the longest wait before a build (the directory wait bound plus the default slot wait). A build that hangs is therefore stopped and reported by the build wrapper itself, with the step that hung; the daemon's limit is the backstop for a wrapper that does not report. The allowance is sized for the default `build.queue.max_retries`; a repository that raises it lets a slot wait outlast the allowance.

**CLI** (via execute-script):
```bash
# Get timeout
python3 .plan/execute-script.py plan-marshall:manage-run-config:run_config \
  timeout get --command "maven:verify" --default 300

# Set timeout
python3 .plan/execute-script.py plan-marshall:manage-run-config:run_config \
  timeout set --command "maven:verify" --duration 165
```

**Keying caveat — the cache key is the full `--command-args`, so flag changes mint fresh no-history keys.**

The learned-duration history is keyed on the **complete `--command-args` string** (the value that flows into `command_key`), not on a stable command identity. Any change to that string — adding or removing a flag, scoping to a module, switching a profile — produces a **different key with no learned history**. Concretely, `quality-gate plan-marshall` and `quality-gate` are distinct keys: the module-scoped variant does not inherit the unscoped variant's learned duration. The first run after introducing a new variant therefore has no history and falls back to the **static default** (`timeout_get`'s `default`, e.g. 300s — a no-history fallback, not an upper bound) rather than a learned value.

This matters for **flag-parameterised commands**. When a caller introduces a new flag combination for an otherwise-familiar command — a new module scope, a new profile, a pytest option inside `--command-args` — the adaptive timeout starts cold for that exact combination. If the real run is a long whole-suite or whole-module build, the cold static default can be far too short, causing a spurious timeout on the *first* invocation of the new variant (which then also pollutes the learned history if recorded). The practical implication:

* Treat each distinct `--command-args` string as its own learning curve — adding a flag does **not** carry over the unflagged variant's learned duration.
* When introducing a new flag combination for a command known to run long, pass an explicit generous `--timeout` sized for the cold/un-learned case so the first run does not time out before any history exists.
* An explicit `--timeout` **overrides** the learned value for that run (`timeout_source: explicit`); only the minimum still binds it (`timeout_source: floor` when it raised the value).

### Timeout Enforcement and Signals

How a bound is enforced depends on the platform, and the difference decides what is left running afterwards.

**POSIX.** The build wrapper starts the build as the leader of its **own process group**. When the bound expires the wrapper sends `SIGTERM` to that group, waits a short grace period, then sends `SIGKILL` to the group and reaps the build. While the build runs, a `SIGTERM`, `SIGINT` or `SIGHUP` delivered to the wrapper is **forwarded** to the build group, which is then stopped the same way. A `SIGKILL` addressed to the wrapper's pid or to the wrapper's process group **does not reach the build group**: it cannot be caught and so cannot be forwarded, and the build runs in a different group. A caller that must stop a build therefore sends the wrapper a forwardable signal, never `SIGKILL`.

The build daemon applies the same rule one level out: it starts each job as the leader of its own session and, on its own timeout, signals the job's process group — `SIGTERM`, a grace period longer than the wrapper's, then `SIGKILL`.

**Windows.** There are no process groups to signal. The wrapper runs the build as a plain child and an expired bound kills **that one process**; the daemon likewise kills only the job's own child. Processes the build started are not stopped by the timeout.

On every platform the result of an expired bound is `status: timeout`.

## CLI Interface

Extensions expose a single `run` subcommand with format and mode selection:

```bash
python3 .plan/execute-script.py {bundle}:build-{tool}:{script} run \
  --command-args "verify -pl core-api" \
  --format toon \             # or --format json
  --mode actionable           # or --mode structured, --mode errors
```

### R4: Dual Format Support

Implementations **must** support both output formats via `--format` parameter:

| Format | Default | Use Case |
|--------|---------|----------|
| `toon` | Yes | Interactive agent builds, human-readable |
| `json` | No | Script integration, programmatic parsing |

**Testing requirement**: Each implementation must have tests verifying both formats produce equivalent data.

### R5: Content Mode Support

Implementations **must** support content filtering via `--mode` parameter:

| Mode | Default | Use Case |
|------|---------|----------|
| `actionable` | Yes | Focus on issues requiring action, filter accepted warnings |
| `structured` | No | Full diagnostics with acceptance status for analysis |
| `errors` | No | Errors only, minimal output for CI pipelines |

**Accepted warnings**: Patterns configured in `.plan/run-configuration.json` under `{build_system}.acceptable_warnings`.

## Invocation Patterns

### From Per-Module Architecture Cache

The orchestrator resolves commands per module from the architecture cache. The cache lives under `.plan/architecture/`: a top-level `_project.json` declares the canonical `modules[]` set, and each entry has its own subdirectory `<module>/` with `derived.json` (raw module facts, including the `commands` map) and, after enrichment, `enriched.json`. `_project.json["modules"]` is the source of truth — orphan subdirectories are ignored. Each command is **complete** with all routing embedded:

`.plan/architecture/_project.json`:
```json
{
  "modules": ["oauth-sheriff-core", "oauth-sheriff-api"]
}
```

`.plan/architecture/oauth-sheriff-core/derived.json`:
```json
{
  "commands": {
    "module-tests": "python3 .plan/execute-script.py plan-marshall:build-maven:maven run --command-args \"test -pl oauth-sheriff-core\"",
    "verify": "python3 .plan/execute-script.py plan-marshall:build-maven:maven run --command-args \"verify -pl oauth-sheriff-core\"",
    "quality-gate": "python3 .plan/execute-script.py plan-marshall:build-maven:maven run --command-args \"verify -Ppre-commit -pl oauth-sheriff-core\""
  }
}
```

### From discover_modules()

Extensions generate complete commands per module during discovery:

```python
def _build_commands(module_name: str, profiles: list) -> dict:
    base = 'python3 .plan/execute-script.py plan-marshall:build-maven:maven run --command-args'
    pl_arg = f' -pl {module_name}' if module_name != '.' else ''

    commands = {
        'clean': f'{base} "clean{pl_arg}"',
        'verify': f'{base} "verify{pl_arg}"',
        'module-tests': f'{base} "test{pl_arg}"',
    }

    # Add profile-based commands
    for profile in profiles:
        if profile['canonical'] == 'quality-gate':
            commands['quality-gate'] = f'{base} "verify -P{profile["id"]}{pl_arg}"'

    return commands
```

**Key principle**: Commands are generated **once** during discovery with all routing embedded. No placeholders, no runtime composition.

### Interactive (agents)

```bash
# Default TOON output for interactive use (actionable mode)
python3 .plan/execute-script.py plan-marshall:build-maven:maven run \
  --command-args "verify -Ppre-commit -pl core-api"

# JSON output for script integration
python3 .plan/execute-script.py plan-marshall:build-maven:maven run \
  --command-args "verify" --format json

# Structured mode for full diagnostics (shows all warnings with acceptance status)
python3 .plan/execute-script.py plan-marshall:build-maven:maven run \
  --command-args "verify" --mode structured

# Errors-only mode for CI pipelines
python3 .plan/execute-script.py plan-marshall:build-maven:maven run \
  --command-args "verify" --mode errors --format json

# Gradle example with module routing
python3 .plan/execute-script.py plan-marshall:build-gradle:gradle run \
  --command-args ":api-genshin-impact:build"

# npm example with workspace routing
python3 .plan/execute-script.py plan-marshall:build-npm:npm run \
  --command-args "test --workspace=packages/app"
```

## Direct Execution API

For module discovery and other non-interactive build operations, extensions use `execute_direct()` from their `{build_system}_execute.py` module.

### Python API

```python
from maven_execute import execute_direct  # or gradle_execute, npm_execute
from build_result import DirectCommandResult

result: DirectCommandResult = execute_direct(
    args='help:all-profiles dependency:tree -DoutputType=text',
    command_key='maven:discover-modules',
    default_timeout=120,
    project_dir='.',
    plan_id=plan_id,  # required keyword; NO_PLAN_SENTINEL when plan-less
)

if result['status'] == 'success':
    log_content = Path(result['log_file']).read_text()
    # Parse log content...
```

### Parameters

All `execute_direct()` implementations use this **minimal, unified signature**:

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `args` | string | Yes | - | Complete build arguments (all routing embedded) |
| `command_key` | string | Yes | - | Key for timeout learning (e.g., `"maven:verify"`) |
| `default_timeout` | int | No | per-tool | Default timeout in seconds |
| `project_dir` | string | No | `.` | Project root directory |
| `env_vars` | dict\[str, str\] \| None | No | `None` | Extra environment variables for the child process |
| `working_dir` | string \| None | No | `None` | Working directory override for the child process |
| `explicit_timeout` | int \| None | No | `None` | Caller-supplied bound that overrides the learned timeout |
| `plan_id` | string | **Yes** (keyword-only) | *none* | The plan the build belongs to; `NO_PLAN_SENTINEL` when genuinely plan-less |
| `canonical` | string \| None | No (keyword-only) | `None` | The canonical the CALLER dispatched, from the resolved canonical map; `None` when none was claimed. Metadata for the run-path truth guards — the build command itself never uses it |

**Key principle**: The `args` parameter contains **all** build-specific options. No separate parameters for modules, profiles, workspaces, or wrappers. Wrappers are auto-detected internally. `canonical` does not contradict this: it is not a build option but the IDENTITY of the canonical the arguments belong to, which the arguments cannot express (a reactor-root `module-tests` command and the plain `package` canonical are the same argv).

**`plan_id` has NO default, by design.** It is keyword-only and required, so every call site must state its choice in source rather than inheriting a silent fallback. A genuinely plan-less caller passes `NO_PLAN_SENTINEL` as a visible literal — the decision then appears in the diff at the call site instead of being inferred from a parameter default. The value determines where the build's log lands (see [R1: Log File Output](#r1-log-file-output)), so a dropped `plan_id` misattributes a real plan's build output rather than merely losing a label.

**Wrapper obligation**: a `wrap_execute_fn` wrapper that re-declares the full inner signature MUST forward `plan_id` AND `canonical` at EVERY inner call, including any post-recovery retry. Forwarding them on the first call only makes the parameters correct on the happy path and wrong exactly when a build has already gone wrong — and a dropped `canonical` silently disables the run-path guard that holds a test canonical to "something executed".

### Return Value: DirectCommandResult

All `execute_direct()` implementations return `DirectCommandResult` (TypedDict from `build_result.py`):

**Required fields** (always present):

| Field | Type | Description |
|-------|------|-------------|
| `status` | `Literal["success", "error", "timeout", "killed", "indeterminate"]` | Execution outcome |
| `exit_code` | int | Process exit code (-1 for timeout / indeterminate, and for a launch fault that never spawned a child; a launch fault detected after the child ran carries that child's code; the negative `-N` signal code for `killed`) |
| `duration_seconds` | int | Actual execution time. On `killed` this is a **truncation**, not a measurement of the command — which is why it is never fed to the adaptive-timeout learner |
| `log_file` | string | Path to captured output (R1 requirement) |
| `command` | string | Full command executed — the argv the **auto-detected project wrapper** produced (R2), never a literal this contract fixes. Its shape varies per build system, so read it as a record of what ran, not as the form a caller should reproduce; a caller that needs the command resolves it through `plan-marshall:manage-architecture:architecture resolve --command {canonical}` and runs the returned `executable`. Resolution is scoped: a canonical may be exposed only at MODULE scope, so a caller asks the default scope first and, on a `Command not found` answer there, re-resolves with `--module {module}` rather than concluding the command is unavailable. See [`manage-architecture/standards/resolve-command.md`](../../manage-architecture/standards/resolve-command.md) for the resolve contract and how a scope's command set is derived. |

**Optional fields** (present when applicable):

| Field | Type | Description |
|-------|------|-------------|
| `timeout_used_seconds` | int | The bound that was applied — never the elapsed time; omitted when unknown |
| `timeout_source` | string | Origin of that bound (on timeout/killed): `explicit`, `learned`, `default`, `floor` or `daemon_default` — see [Execution Metadata](#execution-metadata-optional) |
| `command_key` | string | Key the learned bound is stored under (on timeout/killed) |
| `error` | string | Error type identifier (on error/timeout/killed/indeterminate only) |
| `message` | string | Operator-facing detail (on `killed`: one of the messages § Status values names; on `indeterminate`: why nothing could be concluded) |

### Implementation

Each domain bundle provides its own `{build_system}_execute.py` module that:
- Detects and uses project wrappers (R2)
- Creates log files per R1
- Integrates with timeout learning (R3)
- Returns `DirectCommandResult` structure

Location: inside the `build-{tool}` skill directory, under a `scripts` subdirectory, as `_{build_system}_execute.py`.

| Build System | Module |
|--------------|--------|
| Maven | `maven_execute.py` |
| Gradle | `gradle_execute.py` |
| npm | `npm_execute.py` |

Import the TypedDict for type hints:
```python
from build_result import DirectCommandResult

def execute_direct(...) -> DirectCommandResult:
    ...
```

## Format Examples

The examples below deliberately vary the build system — a Maven wrapper in the success and error cases, a Python one in the timeout case — because `command` is the one field whose shape is decided by the project's own wrapper rather than by this contract. `log_file` is not: R1 fixes its path and names `file_ops.get_build_results_dir(plan_id)` as that path's single owner, so every part of a `log_file` literal that varies across the examples is a contract-declared component of that path — `{build-system}` and `{timestamp}`, both R1 rows. The variation is in the components, never in the path's shape. Read each literal as one build system's instance, not as the exemplar to copy: an implementor of `ext-point-build-verify-step` for Maven, Gradle or npm reproduces the *field set* and the *status semantics*, and lets its own wrapper detection decide what `command` says.

### TOON Format (Default)

```text
status	success
exit_code	0
duration_seconds	45
log_file	.plan/local/plans/my-feature-plan/build-results/default/maven-2026-01-03-141523.log
command	./mvnw -l .plan/local/plans/my-feature-plan/build-results/... clean verify
```

Error case with parsed issues (`--mode actionable`):
```text
status	error
exit_code	1
duration_seconds	23
log_file	.plan/local/plans/my-feature-plan/build-results/default/maven-2026-01-03-141530.log
command	./mvnw -l .plan/local/plans/my-feature-plan/build-results/... clean verify
error	build_failed

errors[2]{file,line,message,category}:
src/Main.java    15    cannot find symbol: class Foo    compilation
src/Test.java    42    test failed    test_failure

warnings[1]{file,line,message}:
pom.xml    -    deprecated dependency version    deprecation

tests:
  passed: 10
  failed: 2
  skipped: 1
```

Timeout case carrying the test evidence the run produced before the kill:
```text
status	timeout
exit_code	-1
duration_seconds	600
log_file	.plan/local/plans/my-feature-plan/build-results/default/python-2026-01-03-141540.log
command	./pw module-tests
error	timeout
timeout_used_seconds	600
timeout_source	learned
command_key	python:module_tests
tool_duration_seconds	412.87

tests:
  passed: 10308
  failed: 0
  skipped: 4
  duration_seconds: 412.87
```

The whole suite passed in 412.87 s and the process was then killed at the 600 s wall-clock bound — the hang is after the tests, not in them. Without the `tests` block the same result would be indistinguishable from a suite that never finished.

Error case with `--mode structured` (shows accepted flag):
```text
status	error
...
warnings[3]{file,line,message,accepted}:
pom.xml    -    deprecated dependency version
src/Util.java    10    unchecked cast    [accepted]
src/Helper.java    25    raw type usage    [accepted]
```

### JSON Format

```json
{
  "status": "success",
  "exit_code": 0,
  "duration_seconds": 45,
  "log_file": ".plan/local/plans/my-feature-plan/build-results/default/maven-2026-01-03-141523.log",
  "command": "./mvnw -l .plan/local/plans/my-feature-plan/build-results/... clean verify"
}
```

Error case with parsed issues:
```json
{
  "status": "error",
  "exit_code": 1,
  "duration_seconds": 23,
  "log_file": ".plan/local/plans/my-feature-plan/build-results/default/maven-2026-01-03-141530.log",
  "command": "./mvnw -l .plan/local/plans/my-feature-plan/build-results/... clean verify",
  "error": "build_failed",
  "errors": [
    {"file": "src/Main.java", "line": 15, "message": "cannot find symbol: class Foo", "category": "compilation"},
    {"file": "src/Test.java", "line": 42, "message": "test failed", "category": "test_failure"}
  ],
  "warnings": [
    {"file": "pom.xml", "line": null, "message": "deprecated dependency version"}
  ],
  "tests": {
    "passed": 10,
    "failed": 2,
    "skipped": 1
  }
}
```

Timeout case carrying the test evidence the run produced before the kill:
```json
{
  "status": "timeout",
  "exit_code": -1,
  "duration_seconds": 600,
  "log_file": ".plan/local/plans/my-feature-plan/build-results/default/python-2026-01-03-141540.log",
  "command": "./pw module-tests",
  "error": "timeout",
  "timeout_used_seconds": 600,
  "timeout_source": "learned",
  "command_key": "python:module_tests",
  "tool_duration_seconds": 412.87,
  "tests": {
    "passed": 10308,
    "failed": 0,
    "skipped": 4,
    "total": 10312,
    "duration_seconds": 412.87
  }
}
```

## Exit Code Semantics

| Exit Code | Status | Meaning |
|-----------|--------|---------|
| 0 | `success` | Build completed successfully |
| 1+ | `error` | Build failed (compilation error, test failure, etc.) |
| -1 | `error` | Execution failed before any child ran (wrapper not found, log creation failed), or the outcome is a launch fault with no observed child code |
| -1 | `timeout` | Build exceeded timeout |
| -1 | `indeterminate` | The outcome could not be established at all |
| `-N` | `killed` | Build stopped by POSIX signal N |

**Note**: A negative exit code indicates the build system never ran or was interrupted, so the code alone cannot say which. **Read `status`, never the exit code**, to separate execution failure from timeout from indeterminate from kill.

## Caller Interpretation

### Basic Success/Failure Check

```python
result = run_build(...)

if result['status'] == 'success':
    # Build passed
    pass
elif result['status'] == 'timeout':
    # NON-FINISH: our own bound fired. Not a failing build — no verdict exists.
    print(f'Timed out after {result.get("timeout_used_seconds", "unknown")}s')
elif result['status'] == 'killed':
    # NON-FINISH: stopped by a signal. Not a failing build, not a timeout.
    # Do NOT blind-retry — establish why it was killed first.
    print(result.get('message', 'externally killed'))
elif result['status'] == 'indeterminate':
    # Nothing could be concluded. The message says why; it is all there is.
    print(result.get('message', 'outcome could not be determined'))
elif result['status'] == 'error':
    # Build ran and FAILED - check log file for details
    print(f'See: {result["log_file"]}')
else:
    # A status this caller does not know: report it, never guess at it.
    print(f'Unrecognised build status {result["status"]!r}; see {result["log_file"]}')
```

**Branch on `error` explicitly; do not let it be the `else`.** Every non-green
status that falls into a catch-all labelled "the build failed" is reported as a
failure nobody observed — which is exactly the collapse the separate statuses
exist to prevent, reintroduced at the call site. Writing `error` as its own arm
means a status added later lands in the final `else` and is *reported as
unrecognised*, which is true, instead of silently reported as a red build, which
is not.

### Log File Analysis

On failure, callers should read `log_file` for detailed error analysis:

```python
if result['status'] == 'error':
    log_content = Path(result['log_file']).read_text()
    issues = parse_build_output(log_content)
```

## Execution Lifecycle Diagram

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                         BUILD EXECUTION LIFECYCLE                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  1. COMMAND RESOLUTION                                                       │
│     architecture.py resolve --command verify --module my-module              │
│     → Complete command string with all routing embedded                      │
│                              │                                               │
│                              ▼                                               │
│  2. EXECUTION (execute_direct)                                               │
│     a. create_log_file(build_system, scope, plan_id=plan_id)                │
│     b. timeout_resolve(command_key, default, project_dir)                   │
│     c. detect_wrapper(project_dir)                                          │
│     d. _run_bounded(cmd, timeout_seconds=timeout, cwd=project_dir)         │
│     e. timeout_set(command_key, actual_duration, project_dir)               │
│                              │                                               │
│              ┌───────────────┼───────────────┐                               │
│              ▼               ▼               ▼                               │
│        [exit_code=0]    [exit_code>0]    [TimeoutExpired]                   │
│                                                                              │
│  3. RESULT HANDLING                                                          │
│     success_result()    parse_log() →     timeout_result()                  │
│                         partition_issues()                                   │
│                         filter_warnings()                                   │
│                         error_result()                                      │
│                              │                                               │
│  4. OUTPUT FORMATTING                                                        │
│     format_toon(result)  or  format_json(result)                            │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Persistence Points

| File | Owner | Content |
|------|-------|---------|
| `.plan/architecture/_project.json` | manage-architecture | Project-wide facts and canonical `modules[]` (source of truth) |
| `.plan/architecture/<module>/derived.json` | manage-architecture | Raw discovered module facts including command strings |
| `.plan/architecture/<module>/enriched.json` | manage-architecture | LLM-enriched per-module view (post-enrichment) |
| `.plan/run-configuration.json` | run-config | Learned timeouts, acceptable warnings |
| `.plan/local/plans/{plan_id}/build-results/{scope}/{system}-{ts}.log` | build scripts | Raw build output (timestamped), scoped to the plan that caused the build; `NO_PLAN` for a plan-less build |

## Error Handling

See [Exit Code Semantics](#exit-code-semantics) above for the status/exit-code mapping.

## Compliance

Extensions providing build commands must:

- Capture output to log file (R1)
- Prefer project wrappers over system commands (R2)
- Integrate with timeout learning (R3)
- Support `--format toon` and `--format json` (R4)
- Support `--mode actionable`, `structured`, `errors` (R5)
- Return all 5 core fields on every invocation
- Return `log_file` path in all results
- Use `duration_seconds` (not milliseconds)
- Use `command` (not `command_executed`)
- Include `error` field when status is not `success`
- Use TOON tab-separated format: `key\tvalue` (not colon-separated)
- Parse and return structured `errors` and `warnings` on build failure, and `tests` on build failure **and on timeout** (a timeout-killed run reports its parsed zero-failure test evidence)
- Filter warnings based on mode and acceptable patterns
- Have tests for both output formats and all modes

## Related Specifications

- [extension-contract.md](extension-contract.md) - Extension API contract
- [canonical-commands.md](canonical-commands.md) - Command vocabulary
- [module-discovery.md](module-discovery.md) - Project structure discovery
