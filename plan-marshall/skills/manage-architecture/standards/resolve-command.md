# `architecture resolve` — Augmented TOON Contract

`architecture resolve --command COMMAND [--module MODULE] [--narrow-unit UNIT]` returns the executable form of a project-architecture command. For Bucket B build notations (Maven / Gradle / npm / pyprojectx builds invoked via `python3 .plan/execute-script.py plan-marshall:build-{tool}:{tool} run --command-args "<args>"`), the resolve TOON is augmented with four additional fields so the calling LLM can apply the correct Bash-tool timeout and routing without re-implementing the lookup. A resolve carrying `--narrow-unit` adds a fifth, `bound_source` — see [Narrow-Unit Resolve](#narrow-unit-resolve).

This document is the authoritative source for the augmented fields. The base resolve invocation, options, error contract, and the un-augmented TOON shape are documented in [`client-api.md`](client-api.md) § `resolve`.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Augmented Fields

When the resolved `executable` matches the Bucket B build shape, the result carries these four fields in addition to the base `status`, `module`, `command`, `executable`, `resolution_level`, and (when authored) `mutating` (see [Authored `mutating` signal](#authored-mutating-signal)):

| Field | Type | Description |
|-------|------|-------------|
| `bash_timeout_seconds` | int | Recommended Bash-tool timeout in seconds. Computed as `max(timeout_get(command_key, DEFAULT_BUILD_TIMEOUT), config.min_timeout) + OUTER_TIMEOUT_BUFFER` — identical arithmetic to `cmd_run`, **including the engine's declared floor**. `config.min_timeout` is the floor the engine declares on its own `ExecuteConfig`: `MAVEN_OUTER_FLOOR_SECONDS` / `GRADLE_OUTER_FLOOR_SECONDS` / `NPM_OUTER_FLOOR_SECONDS` = `300`, `PYTEST_OUTER_FLOOR_SECONDS` = `330`. The clamp is what makes the stamp truthful: without it the stamp can report a bound strictly below what the run will consume. Every engine floor is chosen so the buffered stamp stays at or below the harness ceiling, i.e. the stamped bound is always passable on a Bash call. |
| `exceeds_bash_ceiling` | bool | `measured AND bash_timeout_seconds > HARNESS_BASH_CEILING_SECONDS` (600 on the Claude target). That ceiling is resolved per active target through the platform-runtime `harness bash-timeout-ceiling` seam — never re-declared in `tools-file-ops/scripts/constants.py`; the Bash tool's `timeout` parameter is capped by the host platform at the resolved value, and stamps above the ceiling cannot be invoked synchronously from a sub-agent. The flag states a MEASURED stamp's relation to the ceiling and nothing more: an unmeasured command carries `false` whatever its floor-derived stamp says, because a declared floor is not an observation of this command. That is why it is coupled to `execution_tier` on every branch **except** the unmeasured fail-closed branch, where the tier is `orchestrator` while this flag is `false`. The decoupling is deliberate and documented, not an inconsistency. |
| `execution_tier` | enum | `"per_task"` **only when the command key has actually been measured AND the stamp is at or under the foreground window** the seam states (`foreground_window_seconds` beside the ceiling — 180 s on the Claude target), and the window could be established at all; `"orchestrator"` otherwise. A stamp above the window is orchestrator-tier from the start even below the ceiling, where `exceeds_bash_ceiling` stays `false`. Drives the manifest composer's per-command routing decision (per-task verification vs `phase_5.verification_steps`) and the caller's run-inline-vs-hand-back decision. **The tier follows the MEASUREMENT, never the floor** — the floor bounds the stamp, it does not decide the tier. An UNMEASURED command fails closed to `orchestrator` uniformly across all four engines, so a slow first run is never made runnable in-leaf before any measurement of it exists; an unestablished window fails closed the same way, never assumed equal to the ceiling. **One exception, and it is bounded:** an unmeasured *narrow unit* (a resolve carrying `--narrow-unit`) does not fail closed on measured-ness — it is a strict subset of a module run, so it takes a bound that is already established and resolves `per_task` when that bound is within the window. See [Narrow-Unit Resolve](#narrow-unit-resolve). |
| `hint` | string | Short pinned recognition phrase, selected per reachable state (see [Hint Strings](#hint-strings)). |

The four fields are emitted **as a unit** — either all four are present (Bucket B build executable, resolvable timeout) or all four are omitted (non-build executable, or the build skill could not be loaded). Consumers detect their absence and fall back to today's behaviour. A narrow-unit resolve emits the unit as **five** fields — the four above plus `bound_source` — under the same all-or-none rule; a resolve without `--narrow-unit` never carries `bound_source`.

**All four fields are point-in-time measurements, not durable facts.** `bash_timeout_seconds` reads the adaptive learned duration (see [Threshold Rationale](#threshold-rationale-window-and-ceiling)), which every run of the command updates, so `exceeds_bash_ceiling` / `execution_tier` / `hint` all move with it — a window-adjacent command's tier flips in ordinary operation. A consumer that must ROUTE on the tier MUST resolve it at the moment it acts, never from a value persisted earlier. This is why `manage-execution-manifest`'s `phase_5.step_execution_tier` stamp is advisory and `phase-5-execute` re-resolves the tier live before running each verification step.

## Hint Strings

The `hint` field is a recognition token for the LLM, not human prose. There are **five** pinned public tokens, and consumers match on them exactly. The token is selected per reachable state — not from `exceeds_bash_ceiling` or `execution_tier` alone, because the unmeasured and window-overflow branches decouple the two and selecting on either component by itself would leave those states carrying a string that contradicts their own tier:

| `exceeds_bash_ceiling` | measured? | window | `execution_tier` | `hint` value |
|---|---|---|---|---|
| `true` | yes | any | `orchestrator` | `"Exceeds Bash ceiling; orchestrator-tier only"` |
| `false` | yes | stamp above it | `orchestrator` | `"Exceeds foreground window; orchestrator-tier only"` |
| `false` | yes | stamp at/under it | `per_task` | `"Bash timeout=<bash_timeout_seconds × 1000>ms"` |
| `false` | no | any | `orchestrator` | `"Unmeasured; orchestrator-tier until first measurement"` |
| `false` | yes | unknown | `orchestrator` | `"Foreground window unknown; orchestrator-tier until established"` |

Example for a measured build above the window — a **measured** Maven module-tests at the 330 s floor stamp: below the 600 s ceiling, above the 180 s Claude window, so it hands off rather than gambling on staying foreground:

```toon
status: success
module: my-service
command: module-tests
executable: python3 .plan/execute-script.py plan-marshall:build-maven:maven run --command-args "test -pl my-service"
resolution_level: module
bash_timeout_seconds: 330
exceeds_bash_ceiling: false
execution_tier: orchestrator
hint: Exceeds foreground window; orchestrator-tier only
```

Example for an orchestrator-tier build (`python:coverage` measured at 1897s):

```toon
status: success
module: plan-marshall
command: coverage
executable: python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --command-args "coverage plan-marshall"
resolution_level: module
bash_timeout_seconds: 1927
exceeds_bash_ceiling: true
execution_tier: orchestrator
hint: Exceeds Bash ceiling; orchestrator-tier only
```

Example for the unmeasured fail-closed branch — the stamp is comfortably passable, but the command has never been observed, so it hands off rather than gambling a first run in-leaf:

```toon
status: success
module: plan-marshall
command: compile
executable: python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --command-args "compile plan-marshall"
resolution_level: module
bash_timeout_seconds: 360
exceeds_bash_ceiling: false
execution_tier: orchestrator
hint: Unmeasured; orchestrator-tier until first measurement
```

## Narrow-Unit Resolve

`resolve --command module-tests --module MODULE --narrow-unit UNIT` resolves a `module-tests` target narrower than its module — one test directory, or one test file — and returns the module's executable with `UNIT` in place of the module scope. The invocation, its refusals (`empty_narrow_unit` for a `--narrow-unit` supplied with a blank value, `narrow_unit_unsupported_command` for a command other than `module-tests` or a module with no test target of its own, `invalid_narrow_unit` for a unit that is not a plain path below a test target, `narrow_unit_outside_module` for a unit that is not part of the named module) and the un-augmented shape are documented in [`client-api.md`](client-api.md) § `resolve`. This section owns the tier derivation.

**A blank `--narrow-unit` is refused, never read as absent.** The flag absent and the flag supplied blank are two different calls: an absent flag resolves the module-wide run, while `--narrow-unit ""` (or a whitespace-only value) returns `status: error` with `error: empty_narrow_unit` and no `executable`. Answering the blank form with the module-wide run would hand the caller a run it did not ask for while reporting no narrowing failure. A caller with no unit to narrow to omits the flag.

A narrow unit's run-config key is its own, so a unit that has never run is unmeasured, and the ordinary derivation would hand it to the orchestrator. That is the wrong answer for a strict subset of a module run: its duration is bounded by what is already known about the module, and where nothing is known, by the engine's own floor — the timeout the run executes under anyway. The narrow branch therefore applies **only to an unmeasured key**, and a fifth field names where the bound came from:

| `bound_source` | When | `bash_timeout_seconds` | `execution_tier` |
|---|---|---|---|
| `measured` | The narrow unit's own key is measured | The unit's own stamp — the ordinary derivation, unchanged | `per_task` within the foreground window, `orchestrator` beyond it |
| `module_bound` | The unit is unmeasured; the module's own `module-tests` command is measured and its stamp is within the foreground window | The module's stamp — a subset cannot outlast the whole | `per_task` |
| `narrow_default` | The unit is unmeasured and the module's stamp is unusable (unmeasured, or beyond the window) | The stated default: the engine's outer floor (`config.min_timeout`) plus `OUTER_TIMEOUT_BUFFER` — `330 + 30 = 360` for pyproject | `per_task` when that default is within the window, `orchestrator` beyond it (the pyproject default stamp is `orchestrator` on the Claude target) |

A measured bound is never replaced: the module and the default are consulted only when the unit itself has no measurement. `bound_source` is what keeps a borrowed bound from posing as a measurement of the unit, and its vocabulary is **not** the run result's `timeout_source` vocabulary (`explicit` / `learned` / `default` / `floor`) — that one describes the timeout a build executed under, this one how a stamp was bounded before the build ran. A narrow run that outlives its bound returns `status: timeout` and records a learned value for its key, so the next resolve of that unit reports `measured`.

```toon
status: success
module: plan-marshall
command: module-tests
executable: python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --command-args "module-tests plan-marshall/build-server"
resolution_level: module
bash_timeout_seconds: 360
exceeds_bash_ceiling: false
execution_tier: orchestrator
hint: Unmeasured; orchestrator-tier until first measurement
bound_source: narrow_default
```

## Threshold Rationale: window and ceiling

Two thresholds, resolved per target through the platform-runtime `harness bash-timeout-ceiling` seam: `HARNESS_BASH_CEILING_SECONDS` (600 s on the Claude target) bounds `exceeds_bash_ceiling`, and `HARNESS_FOREGROUND_WINDOW_SECONDS` beside it (180 s on Claude; a target with no foreground-backgrounding move reports its ceiling as the window) bounds the tier. The window is the operative one for routing: a recommended Bash timeout above the window cannot stay on a per-task sub-agent's synchronous Bash call — the host moves it to the background, which produces ≈ 600K tokens of re-dispatch overhead per 12-task plan — even when the ceiling would still accept the timeout value.

Both thresholds apply to a value computed from real measurements via the adaptive-timeout infrastructure, floored by the engine's own declaration — nothing hard-codes a list of "long-running" commands:

1. First run of any UNMEASURED command — Maven, Gradle, npm, or pyproject alike — resolves `orchestrator` tier by the fail-closed rule, regardless of where the floored stamp lands relative to window or ceiling. No module- or whole-tree-scoped command is made runnable in-leaf before it has ever been observed; the one bounded exception is a narrow unit (see [Narrow-Unit Resolve](#narrow-unit-resolve)). The stamp itself is still truthful and passable against the ceiling (`max(DEFAULT_BUILD_TIMEOUT, 300) + 30 = 330` for Maven / Gradle / npm; `max(300, 330) + 30 = 360` for pyproject).
2. The first run persists a real duration via `timeout_set` (compute_weighted_timeout favours the higher value), so the key becomes measured.
3. From the next composition on, the tier follows that measurement without any catalogue maintenance: a measured command whose buffered bound stays at or under the foreground window routes `per_task`, and one that crosses the window routes `orchestrator` (crossing the ceiling additionally sets `exceeds_bash_ceiling`).

The system self-corrects in at most two runs, and it errs toward the orchestrator while it is uninformed: a command that will measure past the window is never mis-tiered as `per_task` merely because no measurement exists yet.

## Detection Rules

A resolved `executable` is classified as a Bucket B build notation when **all** of the following hold:

1. The argv contains a token ending in `.plan/execute-script.py` (or `execute-script.py`).
2. The token immediately following the script path is one of the four recognised build notations:
   - `plan-marshall:build-maven:maven`
   - `plan-marshall:build-gradle:gradle`
   - `plan-marshall:build-npm:npm`
   - `plan-marshall:build-pyproject:pyproject_build`
3. The subcommand following the notation is exactly `run`.
4. The argv carries a `--command-args VALUE` (or `--command-args=VALUE`) pair after the subcommand.

Any other shape — Bucket A `manage-*` notations, raw `./pw` calls, `grep` invocations from the `verification` profile, executables that omit `run`, or executables missing `--command-args` — bypass augmentation and return the base TOON unchanged.

## Lookup Path

For a classified executable, the recommended Bash timeout is derived through the same primitives `cmd_run` uses at execute time:

```text
command_key   = compute_command_key(build_skill_CONFIG, command_args)
                # e.g. "python:verify_plan_marshall"
measured      = timeout_measured(command_key, project_dir) is not None
                # the RAW persisted value, unscaled and unfloored — the only
                # signal that distinguishes "never observed" from "observed".
                # timeout_get cannot express it: it returns an int either way.
inner_timeout = timeout_get(command_key, DEFAULT_BUILD_TIMEOUT, project_dir)
                # persisted_value * 1.25 safety margin, or DEFAULT_BUILD_TIMEOUT when unmeasured
inner_timeout = max(inner_timeout, config.min_timeout)
                # the engine's OWN declared floor — maven / gradle / npm: 300,
                # pyproject: 330. Same clamp execute_direct_base applies at
                # build time, so the stamp cannot under-report the real bound.
bash_timeout  = get_bash_timeout(inner_timeout)
                # inner_timeout + 30s OUTER_TIMEOUT_BUFFER
tier          = 'per_task' if (measured and window is not None
                              and bash_timeout <= window
                              and bash_timeout <= ceiling) else 'orchestrator'
                # window = seam foreground_window_seconds (180 on Claude);
                # an unestablished window fails closed to orchestrator.
```

`timeout_measured` is owned by `manage-run-config`, which owns the store — see that skill's Canonical invocations → `timeout measured`. The measured-ness lookup reuses the SAME `command_key` computed above; there is no second config load and no duplicated key derivation.

The round-trip property holds: the key produced here exactly matches the key persisted by `timeout_set` after a real run, because both paths route through the shared `compute_command_key` helper. The floor clamp preserves that property rather than breaking it — `execute_direct_base` applies the identical `max(..., min_timeout)` at execute time, so the stamped bound and the enforced bound are computed from one value and can never disagree.

## Behavioural Contract

LLMs that read this TOON MUST follow the rule documented in `persona-plan-marshall-agent`:

- `execution_tier=per_task` → pass `timeout=<bash_timeout_seconds × 1000>` on the Bash call.
- `execution_tier=orchestrator` → do NOT invoke the command via Bash from a sub-agent; return control to the orchestrator per the surrounding workflow.

The `hint` field is a recognition token, not optional prose — its presence in the TOON is the structural signal that the contract applies.

## Plan attribution of the resolved build

A caller that resolves a build and then runs the returned `executable` verbatim attributes that build to its plan by passing the notation's top-level `--plan-id`, written **before** the verb:

```bash
python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture \
  --plan-id {plan_id} resolve --command {canonical} [--module {module}] --audit-plan-id {plan_id}
```

When the plan id names a real plan and the resolved `executable` is a Bucket B build notation (see [Detection Rules](#detection-rules)), the returned `executable` carries `--plan-id {plan_id}` immediately after `run`:

```toon
executable: python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --plan-id my-plan --command-args "quality-gate plan-marshall"
```

The rest of the string is exactly what the architecture resolves. Running it records the build — its log file and its change-ledger row — under that plan instead of under the `NO_PLAN` sentinel.

**One flag, one meaning.** `resolve` declares no attribution flag of its own; its leaf flags are `--command`, `--module` and `--narrow-unit`, and none of the three attributes a build. The top-level `--plan-id` is the single flag: it selects the working tree the architecture is read from, and it is the plan a resolved build is attributed to. The two cannot name different plans, because there is one value.

| Call shape | Returned build `executable` |
|------------|-----------------------------|
| No `--plan-id` | As resolved — carries no `--plan-id`; the build records `NO_PLAN` |
| `--plan-id NO_PLAN` | As resolved — the sentinel is not a plan, so nothing is inserted |
| `--plan-id {plan_id}` (a real plan) | Carries `--plan-id {plan_id}` after `run` |
| `--plan-id {plan_id}`, non-build `executable` | As resolved — only build notations are attributed |
| `--plan-id {plan_id}`, `executable` already carrying `--plan-id` or `--project-dir` | As resolved — an existing routing flag is never doubled or overridden |

**`--audit-plan-id` alone never attributes the build.** It is consumed by the executor to scope the *resolve call's own* script-execution log entry and is stripped before `architecture` parses its arguments, so the handler never sees it. A resolve call carrying only `--audit-plan-id` returns an unattributed `executable`.

**Interaction with `--project-dir` is unchanged.** The top-level `--plan-id` and `--project-dir` stay mutually exclusive, with the `NO_PLAN` sentinel exempt from that check, exactly as [`resolve_project_dir`](../../script-shared/scripts/resolve_project_dir.py) defines for every Bucket B script. A caller that routes by `--project-dir` gets an unattributed `executable`.

## Authored `mutating` signal

A resolved command MAY carry an optional `mutating: true` field. The field is **authored, never inferred**: the operator lists source-mutating profile ids in the `build.maven.profiles.mutating` ext-defaults key (CSV, symmetric with `build.maven.profiles.skip` / `build.maven.profiles.map.canonical`), build-maven's command-map builder stamps `mutating: true` onto every command-map entry derived from a listed profile, and `resolve` surfaces the field additively from the resolved entry. Absence of the field means "not authored as mutating" — unknown, not safe; there is no inferred `mutating: false`.

The canonical trigger is an OpenRewrite-bearing profile: a `quality-gate` that resolves `verify -Ppre-commit` rewrites tracked sources in place.

**Gate-context behavioural contract**: a worktree gate context (per-task verification, per-deliverable focused build, end-of-phase sweep, pre-push gate) runs the resolved command as resolved — including a `mutating: true` one — with **no operator confirmation and no preference for a different candidate**. Authoring a profile id into `build.maven.profiles.mutating` is a deliberate statement that this profile IS the gate; auto-fix is the gate's normal behaviour, not a hazard to be confirmed around. The signal rides through `derive-verification`'s command rows unchanged (the deriver copies the resolved dict), so a derived gate command carries the same field.

What the field is FOR is the settle-stage commit contract, not a prompt: the pre-push gate step declares `mutates_source: true`, so after it runs, the phase-6-finalize dispatcher's item-5f instrumentation checks `git status --porcelain` and commits whatever the gate rewrote onto the feature branch, which the order-11 push barrier then ships. See [`phase-6-finalize/SKILL.md`](../../phase-6-finalize/SKILL.md) § Step 3 item 5f. Removing the confirmation therefore removes a prompt, not a safeguard — the rewritten sources are committed and pushed rather than stranded.

**There is no competing candidate to prefer, and that is a structural property rather than a convention.** `_build_commands` (build-maven) builds its command map as one entry per canonical: it seeds `quality-gate` with the plain `verify` form and then **overwrites** that entry with `verify -P{profile}` when a profile maps to the canonical — the two never coexist, and only the first matching profile wins. `resolve` performs a single lookup on that one entry. A "prefer the non-mutating candidate" rule would therefore have had nothing to select among; stating it invited a reader to build the silent substitution it described, which is why it is stated as absent here rather than left unsaid. (The `verify` canonical keeps its own non-mutating entry, but it is a different canonical and is not a candidate for `quality-gate`.)

Example:

```toon
status: success
module: my-service
command: quality-gate
executable: python3 .plan/execute-script.py plan-marshall:build-maven:maven run --command-args "verify -Ppre-commit"
resolution_level: module
mutating: true
bash_timeout_seconds: 600
exceeds_bash_ceiling: false
execution_tier: orchestrator
hint: Exceeds foreground window; orchestrator-tier only
```

The example carries the four-field execution-tier augmentation (`bash_timeout_seconds` / `exceeds_bash_ceiling` / `execution_tier` / `hint`) because its `executable` is a Bucket B build notation — the `mutating` stamp composes with that augmentation, it does not replace it.

## Build-class → verification command

`architecture derive-verification --changed-artifacts PATH1,PATH2,...` is the single deterministic consumer of the `build_map` file-to-build contract. It classifies each changed-artifact path to a `build_class` via the merged `build_map` (seed ∪ user overrides, longest-glob-wins), groups by `build_class`, and emits the architecture-resolved verification command set per the closed mapping below. This table is the **single source of truth** for the build_class → command mapping — `manage-execution-manifest` and `phase-4-plan` consume the deriver, they do not re-derive the table.

The `build_class` value **names the canonical command directly** — there is no indirection map between the `build_class` and the command it resolves. The deriver resolves `build_class` as the canonical command itself (via `resolve --command {build_class}`), handling `none` as the only non-`resolve` case. The same word — `compile`, `module-tests`, `verify` — spans `build_map`, this deriver, `architecture resolve`, and the `per_deliverable_build` list of `default:verify:{canonical}` step IDs.

| `build_class` | role it attaches to | derived verification command(s) |
|---|---|---|
| `compile` | production | `architecture resolve --command compile --module {M}` |
| `module-tests` | test | `architecture resolve --command test-compile --module {M}` **+** `architecture resolve --command module-tests --module {M}` |
| `verify` | config | `architecture resolve --command verify --module {M}` (full reactor for the affected module) |
| `none` | any | (no command — a changed set whose only role yields `none` derives no build) |

**Maven IT-signature routing note**: Maven test paths matching the Failsafe naming signature (`*IT.java` / `IT*.java` / `*ITCase.java` under `src/test`) route to the `verify` build_class — the Failsafe-bound full-module gate — rather than `module-tests`, because Surefire's default include patterns exclude them and the plain `test` goal would execute zero of the changed tests. The routing lives in the build-maven extension's `classify_build_class` override; the enum itself is unchanged.

`{M}` is the module resolved per changed path by longest `paths.module` prefix (the finest granularity the architecture API resolves). Derived commands are de-duplicated by their resolved `executable`, so N changed production files in one module derive **one** `compile`, not N. A changed set whose only classification is `none` derives **zero** Python builds — this is the structural property that ends the docs-only build recurrence.

Each architecture-resolved command in the output carries the same four-field execution-tier augmentation documented above (`bash_timeout_seconds` / `exceeds_bash_ceiling` / `execution_tier` / `hint`) when its `executable` is a Bucket B build notation, so the per-task timeout routing applies to derived commands exactly as it does to a direct `resolve`.

### Output

```toon
status: success
changed_count: 3
classified_count: 3
command_count: 2
unclaimed[0]:
commands[2]{build_class,path,module,command,executable,resolution_level,bash_timeout_seconds,exceeds_bash_ceiling,execution_tier,hint}:
  compile,marketplace/bundles/plan-marshall/skills/manage-architecture/scripts/architecture.py,plan-marshall,compile,"python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --command-args ""compile plan-marshall""",module,360,false,orchestrator,"Exceeds foreground window; orchestrator-tier only"
  module-tests,test/plan-marshall/manage-architecture/test_derive_verification.py,plan-marshall,module-tests,"python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --command-args ""module-tests plan-marshall""",module,360,false,orchestrator,"Exceeds foreground window; orchestrator-tier only"
```

Both rows resolve `orchestrator` on the Claude target because both keys are MEASURED but their buffered bounds (360 s) stay under the 600 s ceiling yet above the 180 s foreground window. Both also land on the same `360`, because the `max(inner_timeout, config.min_timeout)` floor clamp dominates each one's learned value: `compile` at 120 s and `module-tests` at 203 s (`203 × 1.25 = 254`) are both below the 330 s pyproject floor, so both clamp to 330 and buffer to `360`. A learned value only binds the bound once it exceeds the floor — `coverage` at 1897 s is the canonical that does, and it buffers to `1927`, above the ceiling, so it resolves `orchestrator`. The same two rows would resolve `orchestrator` while either key is still unmeasured — see the `execution_tier` row in [Augmented Fields](#augmented-fields).

The `unclaimed` array lists changed paths that no `build_map` glob matched (they derive no build).

## Cross-References

- The Bash-timeout-from-architecture-resolve failure mode that motivated this surface — see `persona-plan-marshall-agent` § "Bash: Timeout from architecture-resolved canonical command" for the behavioural rule.
- [`manage-config`](../../manage-config/standards/data-model.md) § build_map — the file-to-build contract schema the deriver consumes.
- [`client-api.md`](client-api.md) § `resolve` — base resolve invocation and options.
- [`manage-execution-manifest`](../../manage-execution-manifest/standards/decision-rules.md) — manifest composer's `execution_tier` routing rule.
- `persona-plan-marshall-agent` — the agent-side behavioural rule that consumes these fields.
