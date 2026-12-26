# Architecture Client API

Script API for consumers querying architectural data. Output in TOON format.

**For manage commands** (setup, read raw, enrich): See [manage-api.md](manage-api.md)

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Script Pattern

Following `{noun}.py {verb}` convention:

```text
architecture.py {verb} [options]
```

**Invocation**:
```text
python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture {verb} [options]
```

`{verb}` is a placeholder, so this block is fenced `text` rather than `bash`: a
`bash` fence declares a copyable invocation, and `documented-verb-set-drift`
reads every such fence as naming a real verb — a placeholder in one is reported
as a `phantom_documented_verb`, because no script registers a subcommand called
`{verb}`. The per-verb blocks below are the runnable ones.

**What this document's verb set is, and what it is not.** The verbs documented
here are the client contract this bundle publishes to consumers. That is a
**different set** from the `def cmd_*` handler population of
[`../scripts/_cmd_client_handlers.py`](../scripts/_cmd_client_handlers.py), and
the two are expected to differ: every documented verb is registered, but a
registered handler need not be a published client verb. A count taken on one
side is therefore no evidence about the other, and the two must never be
reconciled by editing either to match the other's cardinality.

Neither side is kept honest by a restatement. The handler file names no roster
at all — its `def cmd_*` definitions are its own population. This document's
side is checked mechanically by the plugin-doctor `documented-verb-set-drift`
rule, which derives the documented verbs from the `bash` fences below and
compares them against the LIVE registered argparse surface, so a verb documented
here that no script registers is reported at edit time rather than discovered by
a reader.

## Commands

### info

Get project summary with metadata, technologies, and module overview.

```bash
architecture.py info
```

**Output** (TOON):
```toon
project:
  name: oauth-sheriff
  description: JWT validation library for Quarkus
  root: /path/to/oauth-sheriff

technologies[1]:
  - maven

modules[4]{name,path,purpose,description,freshness}:
oauth-sheriff-parent,.,parent,Aggregator POM for the OAuth Sheriff modules,fresh
oauth-sheriff-core,oauth-sheriff-core,library,Core JWT validation logic,fresh
oauth-sheriff-quarkus,oauth-sheriff-quarkus,extension,Quarkus runtime integration,stale
oauth-sheriff-quarkus-deployment,oauth-sheriff-quarkus-deployment,deployment,Build-time processing,fresh
```

`description` comes from the `_project.json` `modules` index header — a
pre-flight surface, so a consumer filters which concept documents to open
without opening any concept body. A module with no concept document on disk
reports a blank `description`. `freshness` is derived from the **document's
own** `generation` header (not the index mirror), comparing its `tree_sha` to
the current working tree; a module with no document on disk reports
`freshness: unknown`. `freshness` is one of `fresh` / `stale` / `unknown`.

---

### modules

List available module names, optionally filtered by command availability.

```bash
architecture.py modules [--command COMMAND]
```

**Options**:
| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--command` | No | (none) | Filter to modules that provide this command |

**Output** (TOON, no filter):
```toon
modules[4]:
  - oauth-sheriff-parent
  - oauth-sheriff-core
  - oauth-sheriff-quarkus
  - oauth-sheriff-quarkus-deployment
```

**Output** (TOON, `--command verify`):
```toon
command: verify
modules[3]:
  - oauth-sheriff-core
  - oauth-sheriff-quarkus
  - oauth-sheriff-quarkus-deployment
```

**Use case**: Find which modules support a specific build command (e.g., `verify`, `module-tests`).

---

## Resolver provenance (the graph family)

The four graph-family verbs — [`graph`](#graph), [`path`](#path), [`neighbors`](#neighbors), and [`impact`](#impact) — all answer from the same derived edge set, and all four carry the same provenance pair so an empty answer is never vacuous. Module-edge derivation is an extension point (`DerivationResolverBase`, Axis-C): core owns the merge, the provenance, and the traversal, while each domain owns its own derivation. See [ext-point-derivation-resolver.md](../../extension-api/standards/ext-point-derivation-resolver.md) for the full contract.

**Provenance fields** (present on all four verbs' success payloads):

| Field | Type | Description |
|-------|------|-------------|
| `resolvers` | list | One `{id, edge_count, status, notes[]}` record per **discovered** derivation resolver. `status` is `ok`, `error`, or `not_dispatched`. An errored resolver contributes zero edges without aborting the others. A `not_dispatched` resolver was switched off by the machine-local `derivation_resolvers` binding: it is reported rather than dropped, so "switched off here" stays distinguishable from "never registered", but it did NOT run. `notes[]` reports every condition that **suppressed** an edge (an ambiguous identity key, an unresolvable reference, a `configuration:` opt-out) — a resolver that drops an edge silently violates the contract. |
| `resolver_count` | int | The number of resolvers that **ran** — every record whose `status` is not `not_dispatched`. This is NOT `len(resolvers)` once the machine-local binding is used. The discriminator below. |

**Resolver discovery is registry-wide, not project-scoped.** Every discovered resolver gets a row, whatever the project's technology, so most rows on any given project report `edge_count: 0` — a Maven reactor still carries an `npm` row, and an npm workspace still carries a `maven` one. `resolver_count` counts the resolvers that **ran**, never the ones that **contributed**; do not read a row's presence as evidence that its ecosystem is present, nor its `edge_count: 0` as a defect. Every discovered resolver runs *unless* the machine-local `derivation_resolvers` binding switched it off, in which case its row carries `status: not_dispatched` and is excluded from the count — see [Configuration › Which derivation resolvers run](../../../../../../doc/user/configuration.adoc#derivation-resolvers).

The live roster is whatever `discover_derivation_resolvers()` returns, enumerated once in [ext-point-derivation-resolver.md](../../extension-api/standards/ext-point-derivation-resolver.md) § Current implementations. The examples below deliberately write `resolvers[N]` and `resolver_count: N` with a couple of representative rows rather than transcribing the roster: a literal count here would silently go stale the moment a resolver is added, with no test to catch it — which is exactly what happened to these examples once already.

**Zero-edge disambiguation** — the reason the pair exists. An empty result MUST be readable without inspecting the edge list:

| Response | Meaning |
|----------|---------|
| `resolver_count: 0` + empty result | **No resolver ran.** The empty answer is an absence of capability, not a finding. |
| `resolver_count: N` + empty result | **N resolvers ran and found nothing.** The empty answer is a real, positive result. |
| `resolver_count: 0` + a **non-empty** `resolvers[]` | **Resolvers exist, but this machine switched them off.** Every record carries `status: not_dispatched`. Read the first row as "no resolver ran" only when `resolvers[]` is empty too. |

This is the same fail-closed reporting discipline [ADR-009](../../../../../../doc/adr/009-Status_reporting_fails_closed_with_an_explicit_unknown_state.adoc) establishes and that `find` / `which-module` already apply via their `truncated` / `elided` flags: a confident-looking answer must carry the evidence that makes it confident.

**Edge producers**: every edge the `graph` verb emits carries a non-empty `producers[]` naming what derived it — the contributing resolver ids, or one of two reserved ids: `declared` (the edge came from a curated `enriched.internal_dependencies` or a discovered `derived.internal_dependencies` list, which take precedence over derivation) and `sibling-cross-link` (the edge was added by core's symmetric virtual-sibling augmentation after resolution). No edge in any response is producer-less.

The rendered surfaces carry the same provenance as a one-line footer: [`overview`](#overview)'s Adjacency section and [`module --full --budget`](#module---full---budget)'s Internal Dependencies section each end with an `_Edge provenance: …_` line, which renders even when a module has no dependencies. The line names only the resolvers that **ran**: a resolver switched off by the machine-local binding is named separately as switched off, never credited with deriving, and the all-switched-off case has its own wording so it cannot be read as "no resolver is registered".

---

### graph

Get module dependency graph for ordering and parallelization.

```bash
architecture.py graph [--full]
```

**Parameters**:
- `--full`: Include aggregator modules (pom-only parents). By default, modules with no source paths are filtered out.

**Output**: See the "Module Graph Format" section in [architecture-persistence.md](architecture-persistence.md) for complete format specification.

Each entry of `edges[]` carries `{from, to, producers[]}`, and the result carries the `resolvers[]` / `resolver_count` provenance pair — see § [Resolver provenance](#resolver-provenance-the-graph-family) for the field contract and the zero-edge disambiguation rule. An `edge_count: 0` graph with `resolver_count: 0` means no resolver ran; with `resolver_count: N` it means N resolvers ran and found no edges.

**Single module output**:
```text
status: success

module: my-module
```

**Multi-module output** (dependency tree):
```text
status: success

oauth-sheriff-quarkus-integration-tests
  - oauth-sheriff-quarkus
    - oauth-sheriff-core
  - oauth-sheriff-quarkus-devui
    - oauth-sheriff-quarkus
```

Tree interpretation:
- Top-level nodes are **leaves** (nothing depends on them)
- Indented nodes are **dependencies** of the parent
- Deepest nodes are **roots** (depend on nothing internal)

**Use cases**:
- Order deliverables in multi-module tasks (execute deepest nodes first, work up to top-level)
- Identify modules that can run in parallel (same depth, no cross-dependencies)
- Detect circular dependencies (warning section if graph cannot be topologically sorted)

**Related**: For incremental graph queries that don't need the full topological dump, prefer `path`, `neighbors`, or `impact` (below). For a side-by-side comparison of two architecture snapshots, see [`diff-modules`](#diff-modules).

---

### path

BFS shortest path between two modules over the dependency graph.

```bash
architecture.py path SOURCE TARGET
```

**Arguments**:
| Argument | Required | Description |
|----------|----------|-------------|
| `SOURCE` | Yes | Starting module name |
| `TARGET` | Yes | Destination module name |

Edges are directed: there is an edge from `M` to `N` iff `N ∈ M.internal_dependencies`. The returned path therefore walks the "depends on" relation — each successor in the list is a direct dependency of its predecessor.

⚠ **This is the opposite orientation to the one [`graph`](#graph) emits**, and both are deliberate. `path` walks *dependent → dependency*, which is what "how does A reach B" means. `graph`'s `edges[]` entries are emitted *dependency → dependent* (`{'from': dependency, 'to': dependent}`) because that is the orientation Kahn's algorithm needs to assign topological layers. The underlying relation is the same one read in two directions; do not carry a `from`/`to` reading from one verb to the other. [architecture-persistence.md](architecture-persistence.md) § "Module Graph Format" states the `graph` orientation normatively.

**Output** (TOON):
```toon
status: success
source: oauth-sheriff-quarkus-integration-tests
target: oauth-sheriff-core
path[3]:
  - oauth-sheriff-quarkus-integration-tests
  - oauth-sheriff-quarkus
  - oauth-sheriff-core
resolvers[N]{id,edge_count,status,notes}:
  maven,7,ok,[]
  npm,0,ok,[]
  ... one row per DISCOVERED resolver, id-sorted (status: ok | error | not_dispatched)
resolver_count: N
```

When `SOURCE == TARGET`, the path is a singleton `[SOURCE]`.

When `TARGET` is unreachable from `SOURCE`, `path` is rendered as `null`:
```toon
status: success
source: lefty
target: righty
path: null
resolvers[N]{id,edge_count,status,notes}:
  maven,7,ok,[]
  npm,0,ok,[]
  ... one row per DISCOVERED resolver, id-sorted (status: ok | error | not_dispatched)
resolver_count: N
```

The `resolvers[]` / `resolver_count` pair disambiguates the `null` path — see § [Resolver provenance](#resolver-provenance-the-graph-family). With `resolver_count: 0` a `null` path means no resolver ran, so there were no edges to walk in the first place; with `resolver_count: N` it means N resolvers ran and no path exists.

When either module is unknown, the standard `Module not found` error envelope is returned.

**Use cases**:
- Justify why module A transitively depends on module B (audit trail)
- Identify the shortest refactor surface to break a dependency

---

### neighbors

N-hop neighborhood of a module over the dependency graph (forward edges).

```bash
architecture.py neighbors --module MODULE [--depth N]
```

**Options**:
| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--module` | Yes | - | Starting module name |
| `--depth` | No | 1 | Hop count. `0` returns just the module itself; values above the cap (8) are silently clamped. |

The closure walks the same "depends on" edges as `path`. The starting module is always included in the result; results are sorted alphabetically for determinism.

**Output** (TOON):
```toon
status: success
module: oauth-sheriff-quarkus-integration-tests
depth: 2
neighbors[4]:
  - oauth-sheriff-core
  - oauth-sheriff-quarkus
  - oauth-sheriff-quarkus-devui
  - oauth-sheriff-quarkus-integration-tests
resolvers[N]{id,edge_count,status,notes}:
  maven,7,ok,[]
  npm,0,ok,[]
  ... one row per DISCOVERED resolver, id-sorted (status: ok | error | not_dispatched)
resolver_count: N
```

The `depth` echoed in the response is the **clamped** value — useful when callers pass `--depth 999` and want to verify the actual horizon used.

The `resolvers[]` / `resolver_count` pair disambiguates a lone-module result — see § [Resolver provenance](#resolver-provenance-the-graph-family). A `neighbors` list containing only the starting module means "no resolver ran" under `resolver_count: 0`, and "N resolvers ran and this module has no neighbours within the requested depth" under `resolver_count: N`.

**Use cases**:
- Bound the working set when refactoring a module (depth 1 = direct deps; depth 2 = deps of deps)
- Generate context for an LLM consumer that needs only the local neighborhood

---

### impact

Transitive reverse-dependency closure for a module.

```bash
architecture.py impact --module MODULE
```

**Options**:
| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--module` | Yes | - | Module whose impact set should be computed |

Returns every module `Y` such that the requested module appears in the transitive closure of `Y.internal_dependencies`. The starting module is excluded from its own impact set. Results are sorted alphabetically.

**Output** (TOON):
```toon
status: success
module: oauth-sheriff-core
impact[3]:
  - oauth-sheriff-quarkus
  - oauth-sheriff-quarkus-devui
  - oauth-sheriff-quarkus-integration-tests
resolvers[N]{id,edge_count,status,notes}:
  maven,7,ok,[]
  npm,0,ok,[]
  ... one row per DISCOVERED resolver, id-sorted (status: ok | error | not_dispatched)
resolver_count: N
```

A leaf module (nothing depends on it) returns an empty `impact` list — and the `resolvers[]` / `resolver_count` pair is what makes that empty list readable (see § [Resolver provenance](#resolver-provenance-the-graph-family)). Under `resolver_count: 0` an empty `impact` means no resolver ran, so nothing *could* have been found to depend on the module; under `resolver_count: N` it means N resolvers ran and the module genuinely has no dependents.

**Use cases**:
- Estimate blast radius before changing a low-level module
- Identify which downstream modules need re-verification after a breaking change
- Pair with `neighbors` to bound both upstream and downstream working sets

---

## Commands (module, inventory and capability queries)

The remaining verbs, resumed from [§ Commands](#commands) above. The four
graph-family verbs keep their own H2 rather than moving here: that heading exists
to state the `resolvers[]` / `resolver_count` provenance contract *all four* of
them carry, and the zero-edge disambiguation rule is only readable next to the
verbs it governs. Moving them under this heading would replace that adjacency
with a cross-reference — the contract would still be stated once, but each verb
would no longer be read beside it, which is the property the grouping buys. The
verbs below carry no shared contract of that kind, so they group by catalogue
rather than by provenance.

### module

Get module information including description, paths, and commands.

```bash
architecture.py module [--module MODULE] [--full] [--budget N]
```

**Options**:
| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--module` | No | (root module) | Module name. Root module = module at project root (path "." or ""), or first module if no root exists. |
| `--full` | No | false | Include all fields (packages, dependencies, reasoning) |
| `--budget` | No | (none) | Render a markdown deep-dive bounded to this many lines. **Only honoured together with `--full`** — `--budget` without `--full` is a no-op (TOON output). |

**Output** (TOON, default):
```toon
module:
  name: oauth-sheriff-core
  type: module
  generation:
    by: architecture
    tree_sha: 9f2c…
  responsibility: Core JWT validation logic
  purpose: library
  path: oauth-sheriff-core

paths:
  sources[1]:
    - src/main/java
  tests[1]:
    - src/test/java
  descriptor: pom.xml

key_packages[1]{name,description}:
oauth-sheriff-core/src/main/java/de/cuioss/sheriff/oauth/core/pipeline,JWT validation pipeline

key_dependencies[2]:
  - io.quarkus:quarkus-core
  - org.eclipse.microprofile.jwt:microprofile-jwt-auth-api

internal_dependencies[0]:

skills_by_profile:
  implementation:
    defaults[1]{skill,description}:
      - pm-dev-java:java-core,"Core Java patterns including modern features and code quality"
    optionals[2]{skill,description}:
      - pm-dev-java:java-null-safety,"JSpecify null safety annotations with @NullMarked, @Nullable"
      - pm-dev-java:java-lombok,"Lombok patterns including @Delegate, @Builder, @Value"
  unit-testing:
    defaults[1]{skill,description}:
      - pm-dev-java:junit-core,"JUnit 5 testing patterns with AAA structure"
    optionals[0]{skill,description}:

commands[3]:
  - module-tests
  - verify
  - quality-gate
```

A `warnings` key is added to this payload only when the read-path
`skills_by_profile` staleness guard has something to report (a stale
notation, a missing block, or an unresolved profile) — it is **presence-gated**,
never rendered as an empty list, so its absence and a clean guard result are
not the same payload.

**Output** (TOON, `--full`):
```toon
module:
  name: oauth-sheriff-core
  type: module
  generation:
    by: architecture
    tree_sha: 9f2c…
  responsibility: Core JWT validation logic
  responsibility_reasoning: Derived from README overview
  purpose: library
  purpose_reasoning: packaging=jar, no runtime dependencies
  path: oauth-sheriff-core

paths:
  sources[1]:
    - src/main/java
  tests[1]:
    - src/test/java
  descriptor: pom.xml

key_packages[1]{name,description}:
oauth-sheriff-core/src/main/java/de/cuioss/sheriff/oauth/core/pipeline,JWT validation pipeline

packages[2]{name,path,has_package_info}:
de.cuioss.sheriff.oauth.core,oauth-sheriff-core/src/main/java/de/cuioss/sheriff/oauth/core,true
de.cuioss.sheriff.oauth.core.util,oauth-sheriff-core/src/main/java/de/cuioss/sheriff/oauth/core/util,false

key_dependencies[2]:
  - de.cuioss:cui-java-tools
  - org.jspecify:jspecify
key_dependencies_reasoning: Foundation utilities and null-safety annotations

dependencies[12]{artifact,scope}:
de.cuioss:cui-java-tools,compile
org.projectlombok:lombok,compile
...

internal_dependencies[0]:

skills_by_profile:
  implementation:
    defaults[1]{skill,description}:
      - pm-dev-java:java-core,"Core Java patterns including modern features"
    optionals[2]{skill,description}:
      - pm-dev-java:java-null-safety,"JSpecify null safety annotations"
      - pm-dev-java:java-lombok,"Lombok patterns for reducing boilerplate"
  unit-testing:
    defaults[1]{skill,description}:
      - pm-dev-java:junit-core,"JUnit 5 testing patterns"
    optionals[0]{skill,description}:
skills_by_profile_reasoning: Plain Java library, no CDI/Quarkus runtime

commands[3]:
  - module-tests
  - verify
  - quality-gate
```

#### module --full --budget

When `--full --budget N` is supplied, the command renders a **markdown** deep-dive (not TOON) bounded to roughly `N` lines. Sections in priority order: header (name, purpose, responsibility) > internal dependencies > key packages > skills_by_profile > tips/insights/best practices. When the rendered output exceeds `N` lines, trailing sections are dropped first and a marker is appended:

```text
... (truncated to fit budget=N; full output requires --budget {required})
```

The **Internal Dependencies** section ends with the same one-line `_Edge provenance: …_` footer the `overview` Adjacency section carries, using identical wording. The section — and its provenance line — renders even when the module has no internal dependencies, because that is precisely the case an unqualified empty list would misrepresent as a positive finding. See § [Resolver provenance](#resolver-provenance-the-graph-family).

The starting module is validated up-front: an unknown module raises the standard `Module not found` error envelope (TOON) instead of the markdown contract.

**Determinism**: two consecutive invocations with the same arguments produce byte-identical output.

**Use cases**:
- Generate a token-bounded module summary for an LLM consumer
- Quick CLI inspection of a module without parsing the full TOON dump

---

### overview

Render a deterministic markdown summary of the project architecture.

```bash
architecture.py overview [--budget N]
```

**Options**:
| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--budget` | No | 200 | Maximum line count for the rendered output |

**Output**: markdown text (not TOON) consisting of, in priority order:

1. **Project header** — name + description (from `_project.json`)
2. **Modules** — table of `Module | Purpose | Responsibility`
3. **Adjacency** — table of `Module | Internal Dependencies`, followed by a one-line `_Edge provenance: …_` footer naming the contributing resolver ids (or stating that no resolver is registered, or that every discovered resolver is switched off by the machine-local binding) — see § [Resolver provenance](#resolver-provenance-the-graph-family)
4. **Skills by Profile** — per-module skill counts (omitted if no module has `skills_by_profile`)

**Truncation rule**: when the rendered output would exceed `--budget` lines, trailing sections are dropped one at a time (Skills first, then Adjacency, etc.) until the output fits, leaving room for a single marker line:

```text
... (truncated to fit budget=N; full output requires --budget {required})
```

The Modules section has the highest priority and is preserved as long as any single section can fit.

**Determinism**: byte-identical on repeat invocations with the same arguments.

**No committed `OVERVIEW.md`**: by design, `overview` is render-on-demand. The output is **never** persisted into the working tree (no `OVERVIEW.md` artifact, no commit hook, no auto-write). Callers that need to inspect the overview redirect stdout themselves; the tool stays a pure read-only renderer.

**Use cases**:
- Provide an LLM consumer with a single-chunk architecture summary
- Smoke-test the architecture data after `architecture.py discover` / `enrich`
- Produce ad-hoc documentation snippets without committing duplicate files

---

### commands

Get available commands for a module.

```bash
architecture.py commands [--module MODULE]
```

**Options**:
| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--module` | No | (root module) | Module name |

**Output** (TOON):
```toon
module: oauth-sheriff-core

commands[5]{name,description}:
module-tests,Run unit tests for this module
verify,Full verification (compile + test + package)
quality-gate,Run static analysis and linting
clean,Clean build artifacts
install,Install to local repository
```

---

### resolve

Resolve a command to its executable form.

```bash
architecture.py resolve --command COMMAND [--module MODULE] [--narrow-unit NARROW_UNIT]
```

**Options**:
| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--command` | Yes | - | Command name to resolve |
| `--module` | No | (root module) | Module name |
| `--narrow-unit` | No | (whole module) | Narrow unit of the named module to resolve instead of the whole module: a test directory or test file relative to the test root, starting with the module's test target (e.g. `plan-marshall/build-server`). Accepted for `--command module-tests` only. See **Narrow unit** below. |

**Output** (TOON):
```toon
module: oauth-sheriff-core
command: module-tests
executable: python3 .plan/execute-script.py plan-marshall:build-maven:maven run --command-args "test -pl oauth-sheriff-core -am"
```

**Reactor test-artifact consumer example** — a Maven module whose own POM depends on a reactor sibling's `test-jar` or classified artifact resolves `module-tests` to the `package` phase (see build-maven [`maven-impl.md`](../../build-maven/standards/maven-impl.md) § "Test ladder for reactor test artifacts"):
```toon
module: token-sheriff-client
command: module-tests
executable: python3 .plan/execute-script.py plan-marshall:build-maven:maven run --command-args "package -pl token-sheriff-client -am"
```

**Optional field**:

| Field | Type | Description |
|-------|------|-------------|
| `mutating` | bool | Present (and `true`) only when the resolved command was derived from a profile the operator authored as source-mutating (`build.maven.profiles.mutating`). Absence means "not authored as mutating" — unknown, not safe. See [resolve-command.md](resolve-command.md) § "Authored `mutating` signal" for the authoring source and the gate-context behavioural contract. |

**Hybrid module example** (both Maven and npm):
```toon
module: nifi-cuioss-ui
command: module-tests

executables[2]{build_system,command}:
maven,python3 .plan/execute-script.py plan-marshall:build-maven:maven run --command-args "test -pl nifi-cuioss-ui -am"
npm,python3 .plan/execute-script.py plan-marshall:build-npm:npm run --command-args "--prefix nifi-cuioss-ui test"
```

**Narrow unit** (`--narrow-unit`):

The returned `executable` runs `module-tests {narrow unit}` instead of the module-wide command, and the tier fields (`bash_timeout_seconds`, `exceeds_bash_ceiling`, `execution_tier`, `hint`) are computed for that narrow command. A narrow unit that has never run is bounded from what is known rather than failed closed to the orchestrator tier, and one further field names where the bound came from. Without `--narrow-unit` the result carries no `bound_source` and is otherwise unchanged.

| `bound_source` | Meaning |
|----------------|---------|
| `measured` | The narrow unit's own run has been measured; the fields are derived from that measurement. |
| `module_bound` | The narrow unit is unmeasured, the module's own `module-tests` command is measured and its stamp is within the foreground window. The unit takes the module's stamp. |
| `narrow_default` | The narrow unit is unmeasured and the module's stamp is unusable (unmeasured, or beyond the foreground window). The unit takes the build tool's own outer floor plus the outer buffer. |

`module_bound` and `narrow_default` are bounds, not measurements of the unit. The value set is distinct from the `timeout_source` a build run reports.

A narrow unit `resolve` cannot honour is refused with `status: error`, the `error` code below, the rejected `narrow_unit`, and a `message`:

| `error` | Cause | Additional fields |
|---------|-------|-------------------|
| `empty_narrow_unit` | `--narrow-unit` was supplied with a blank or whitespace-only value. A blank unit is refused rather than answered with the module-wide run; a caller with no unit to narrow to omits the flag. | — |
| `narrow_unit_unsupported_command` | The resolved command is not `module-tests`, or its executable is not a build executable carrying a module test target of its own. | `command`, `module` |
| `invalid_narrow_unit` | The unit is not a plain `/`-separated path of at least two segments built from letters, digits, `_`, `.` and `-`, or one of its segments is exactly `.` or `..`. A segment that merely contains a dot (`test_x.py`, `a.b`) is accepted. | — |
| `narrow_unit_outside_module` | The unit does not start with the named module's test target followed by `/`. | `module`, `test_target` |

---

### files

List a module's categorised file inventory. Backed by the `files:` block
in `derived.json` — see
[architecture-persistence.md](architecture-persistence.md) for the
classification rules, walk policy, and per-category cap.

```bash
architecture.py files --module MODULE [--category CATEGORY]
```

**Options**:

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--module` | Yes | — | Module name from `_project.json` |
| `--category` | No | (all) | Restrict to one category. The vocabulary is exactly `agent`, `build_file`, `command`, `doc`, `script`, `skill`, `skill_doc`, `source`, `standard`, `template`, `test` — declared once as `FILE_CATEGORIES` in `scripts/_architecture_core.py`. An unrecognised name is an error, not an empty list (see **Edge cases** below). |

**Output** (TOON, no filter):

```toon
status: success
module: pm-dev-java
files:
  agent[1]:
    - marketplace/bundles/pm-dev-java/agents/reviewer.md
  build_file[1]:
    - marketplace/bundles/pm-dev-java/plugin.json
  skill[2]:
    - marketplace/bundles/pm-dev-java/skills/junit-core/SKILL.md
    - marketplace/bundles/pm-dev-java/skills/lombok/SKILL.md
```

**Output** (TOON, `--category skill`):

```toon
status: success
module: pm-dev-java
category: skill
files[2]:
  - marketplace/bundles/pm-dev-java/skills/junit-core/SKILL.md
  - marketplace/bundles/pm-dev-java/skills/lombok/SKILL.md
```

**Output** (elision passthrough — bucket capped at 2000):

```toon
status: success
module: big
category: source
files:
  elided: 3456
  sample[100]:
    - src/aardvark.py
    - src/middle.py
    - src/zebra.py
    ...
```

The `sample` is a distributed stride over the sorted list (a representative
sample spanning the full range), not a contiguous prefix — see
[architecture-persistence.md](architecture-persistence.md) § "Per-category cap".

**Edge cases**:

- Unrecognised category (not a member of `FILE_CATEGORIES`): returns
  `status: error`, `error: unknown_category`, and a `valid_categories`
  list carrying the sorted vocabulary. The check is pure argument
  validation and applies regardless of module.
- Recognised category that this module does not populate: returns
  `status: success` with `files: []`. A real category that happens to be
  empty here is a legitimate empty answer — this is why the discriminator
  is vocabulary membership and NOT membership in the module's `files`
  block, whose keys only ever exist for categories that have files.
- Unknown module: returns `error: Module not found` plus an `available`
  list of module names from `_project.json`.

**Output** (TOON, unrecognised `--category`):

```toon
status: error
error: unknown_category
category: bogus-category
valid_categories[11]:
  - agent
  - build_file
  - command
  - doc
  - script
  - skill
  - skill_doc
  - source
  - standard
  - template
  - test
```

> **Elision passthrough is `files`-only.** This verb intentionally returns the
> raw `{elided, sample}` shape verbatim — a reader consuming `files` must treat
> the `sample` as a sample, never the whole list. The `find` and `which-module`
> verbs do NOT inherit this caveat: they self-scan an in-scope elided category
> uncapped and report `truncated: true` when they cannot, so their negatives are
> trustworthy.

---

### which-module

Reverse-lookup: given a path, return the module that owns it. Iterates
every module's `files:` inventory and returns the single best match.

```bash
architecture.py which-module --path P
```

**Options**:

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--path` | Yes | — | Project-relative path to look up |

**Resolution order** — a four-rung ladder, evaluated in order, first hit wins:

1. **Exact-inventory match more specific than the root** — the path appears
   verbatim in a module's crawled `files:` inventory and that module's
   `paths.module` prefix is longer than 0. When more than one module lists the
   path, the longest `paths.module` prefix wins, so a path under
   `marketplace/bundles/pm-dev-java/...` resolves to `pm-dev-java`, not the
   project-root `default` module that nominally covers `.`.
2. **Longest `paths.sources ∪ paths.tests` containment prefix** — covers paths
   the inventory does not surface as an exact match. The union with
   `paths.tests` is what lets a `test/**` path resolve to its owning module
   instead of falling through to the project root.
3. **Path-attribution seam (Axis-D)** — the merged set of bundle-contributed
   `(path_prefix, module)` claims, resolved by longest containing prefix. This
   covers trees that sit outside every module's declared paths and are never
   inventoried at all, such as `.claude/skills/**` and `.plan/**`. Bundles own
   the claims; core owns the merge and the resolution order. The merge
   semantics — corroboration collapse, ambiguous-ownership abstention, and why
   longest-prefix-wins is resolution order rather than a collision tie-break —
   are contracted in
   [ext-point-path-attribution.md](../../extension-api/standards/ext-point-path-attribution.md).
4. **Root-inventory match** — the length-0 `default` module, when present.

**Truthful truncation**: the exact-inventory step reads through the self-scan
seam, so an in-scope elided category is walked uncapped rather than trusting
its sample. The result always carries `truncated` (bool) and `elided`
(list of `{module, category, elided_count, sample_size}`, empty when clean),
so a truthful `truncated: true` can accompany a resolved module as well as a
`module: null` — see the `find` verb for the shared self-scan contract.

**Attribution provenance**: the result likewise always carries `attributors`
(the sorted ids of the Axis-D attributors that ran), `attributor_count` (int),
and `attributor_notes` (list of `{attributor, note}`, empty when clean). All
three are present on every response shape — resolved, null, and truncated
alike — so no caller branches on a missing key.

**Output** (TOON, match found):

```toon
status: success
path: marketplace/bundles/pm-dev-java/skills/junit-core/SKILL.md
module: pm-dev-java
attributors[1]:
  - plan-marshall
attributor_count: 1
attributor_notes[0]:
truncated: false
elided[0]:
```

**Output** (TOON, no match):

```toon
status: success
path: nope/missing.md
module: null
attributors[1]:
  - plan-marshall
attributor_count: 1
attributor_notes[0]:
truncated: false
elided[0]:
```

**Edge cases**:

- Path past an elided bucket's sample horizon: the reader self-scans the
  module's real worktree uncapped and reports `truncated: true` when it
  cannot, so a real file resolves to its owning module instead of a false
  `module: null` — this verb no longer inherits the sample-only passthrough
  caveat that still governs `files`.
- Path matches no module: `module: null` with `status: success` — and, when no
  in-scope category was elided, `truncated: false`, so the negative is
  trustworthy rather than a bare unqualified miss.
- **Unclaimed attribution residue**: a path is *claimed* when some Axis-D
  attributor named an owning module for it — the resolved case above; it is
  *unclaimed* when none did. `attributor_count` separates the two states a bare
  `module: null` collapses. The two MUST be distinguishable without
  inspecting `module` or the claim list — the same fail-closed discipline the
  `graph` family applies via `resolver_count`:

  | Response | Meaning |
  |----------|---------|
  | `attributor_count: 0`, `module: null` | **No attributor ran.** The unattributed path is an absence of capability, not a finding. |
  | `attributor_count: N`, `module: null` | **N attributors ran and none claimed this path.** A real, positive answer. |

- Path whose claim was suppressed by an ownership collision: `module: null`
  accompanied by the reporting note in `attributor_notes`, never a bare
  confident null.

---

### find

Cross-module glob pattern search across the inventory.

```bash
architecture.py find --pattern P [--category CATEGORY]
```

**Options**:

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--pattern` | Yes | — | Glob pattern (`fnmatch` syntax, case-sensitive, anchored to the full path) |
| `--category` | No | (all) | Restrict search to one category. Same vocabulary and same unrecognised-name error as the [`files`](#files) verb's `--category` option. |

**Pattern semantics**: `*` matches any sequence of non-`/` characters, `?`
matches one non-`/` character, `[seq]` matches one character from the
sequence. Patterns are matched against the full inventory path with
`fnmatch.fnmatchcase`, not the basename.

> **`find` matches path NAMES, not file CONTENT.** A pattern that looks like a
> token you expect to find *inside* a file (an enum value, a config key, a
> renamed identifier) only matches when that literal string also appears in
> the file's PATH — `find` never opens a file and scans its body. This is the
> verb behaving exactly as designed, not a defect. A `count: 0` result
> therefore proves only that no path matched the pattern; it is NOT evidence
> that no file in the tree contains that string. When the actual goal is a
> content search, use [`search --content`](#search) — the sibling reader that
> answers "which file *contains* X" over the same inventory. Returning the
> coverage gap to the caller remains the residual fallback, but only for trees
> the inventory does not cover (see `search`'s inventory-scope boundary); it is
> no longer the first resort, and a zero-result `find` must still never be read
> as a clean population.

**Truthful truncation**: an in-scope elided category is self-scanned uncapped
against the module's real worktree rather than contributing only its sample.
When the self-scan is impossible (a disk-derived / fixture module with no
worktree directory) the result reports `truncated: true` with the elided
category names and true counts. Both `truncated` (bool) and `elided`
(list of `{module, category, elided_count, sample_size}`, empty when clean)
are ALWAYS present, so callers branch without a `KeyError` (ADR-009 fail-closed
reporting).

**`count` and `file_count` name two different populations.** One physical file
can be inventoried by more than one module, so a row is not a file:

| Field | Population |
|-------|------------|
| `count` | Result **ROWS** — one per `(module, category, path)` hit. A file two modules inventory contributes two rows. |
| `file_count` | **DISTINCT paths** in `results`. That same file counts once. |

A caller asking *"how many files match this glob?"* reads `file_count`; a caller
ranking module-attributed hits reads the `results` rows. Neither is wrong — they
answer different questions, and both are named so the population is never left
implicit. Publishing `count` alone left it hybrid: after the ownership collapse
below it is neither a stable row count nor a file count.

**An Axis-D ownership claim outranks the root crawl.** When several modules
inventory one path, the reader collapses those duplicate rows onto the single row
of the module that OWNS the path through an Axis-D claim — the root module's
whole-tree crawl yields to the explicit claim. Three boundaries make the rule
total:

- A **claimed** path's duplicate rows collapse to the owner's row.
- An **unclaimed** duplicate is left untouched — both rows survive, and `count`
  exceeds `file_count` by the duplication. The collapse fixes exactly the corpus a
  bundle has claimed and nothing else.
- A path with a **single row is never dropped**, claimed or not. A claimed file
  the owner does not itself inventory (a repo-root prose doc the documentation
  module claims but does not walk) keeps its lone crawled row.

The consequence a caller must not misread: **`module` names the INVENTORYING
module, not the owner.** The collapse picks the owner's row only when the owner
inventoried the path; where it did not, the surviving row still names whichever
module crawled the file, and that row's `module` is never rewritten to the owner.
`README.md` is the worked example — the `documentation` module claims it but does
not walk it, so `find` reports it under the module whose crawl saw it.
[`which-module`](#which-module) is the authoritative ownership answer; a caller
that needs the owner asks that verb rather than reading `module` off a `find` row.
The merge semantics behind the claim are contracted in
[ext-point-path-attribution.md](../../extension-api/standards/ext-point-path-attribution.md)
and are not restated here.

**Output** (TOON, self-scanned / clean):

```toon
status: success
pattern: "*SKILL.md"
category: null
count: 3
file_count: 3
results[3]{module,category,path}:
  pm-dev-java,skill,marketplace/bundles/pm-dev-java/skills/junit-core/SKILL.md
  pm-dev-java,skill,marketplace/bundles/pm-dev-java/skills/lombok/SKILL.md
  plan-marshall,skill,marketplace/bundles/plan-marshall/skills/manage-architecture/SKILL.md
truncated: false
elided[0]:
```

Here `count` and `file_count` coincide because each hit is a different file. They
**diverge** on an unclaimed cross-module duplicate: one file inventoried by two
modules is two rows and one path, so `count: 2` rides with `file_count: 1`.

**Output** (TOON, truthful truncation — self-scan impossible):

```toon
status: success
pattern: "test/plan-marshall/manage-status/*"
category: null
count: 0
file_count: 0
results[0]:
truncated: true
elided[1]{module,category,elided_count,sample_size}:
  plan-marshall,test,1234,100
```

**Edge cases**:

- Path past an elided bucket's sample horizon: the reader self-scans the
  module's real worktree uncapped, so a real hit is returned with
  `truncated: false` — `find` no longer inherits the sample-only passthrough
  caveat that still governs `files`. When the self-scan is impossible the
  result carries `truncated: true` with the elided category names and their
  true counts instead of a bare `count: 0`.
- No matches: `count: 0`, `file_count: 0`, `results: []`, `status: success`, and
  — when no in-scope category was elided — `truncated: false`, so the negative is
  trustworthy.
- Unrecognised category (not a member of `FILE_CATEGORIES`): returns
  `status: error`, `error: unknown_category`, and the sorted
  `valid_categories` vocabulary — never a confident `count: 0`. The payload
  is identical to the `files` verb's, shown above.
- Recognised category that no module populates: returns `status: success`
  with `count: 0`. The discriminator is vocabulary membership, not whether
  any module's `files` block carries the key.

---

### search

Cross-module **content** search across the inventory — the sibling of
[`find`](#find). `find` answers *which PATH matches*; `search --content`
answers *which file CONTAINS*. Both read the same module-attributed inventory
through the same seam, so hits carry identical `module` / `category`
attribution and the same ADR-009 truncation reporting; only the per-file
predicate differs.

This is the sanctioned content-search path for a dispatched leaf whose `Grep` /
`Glob` tools are unavailable and whose Bash file-search commands are refused by
the PreToolUse enforcement hook (see `platform-runtime/standards/pretooluse-enforcement.md`).

```bash
architecture.py search --content --pattern P [--category CATEGORY] [--literal] [--ignore-case]
```

**Options**:

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--content` | Yes | — | Mode selector. Argparse-**required**, so a bare `search --pattern X` is rejected at parse time rather than silently defaulting to a mode. |
| `--pattern` | Yes | — | Pattern matched against each file's body. A Python regex by default; a fixed string under `--literal`. |
| `--category` | No | (all) | Restrict search to one category. Same vocabulary and same unrecognised-name error as the [`files`](#files) verb's `--category` option. |
| `--literal` | No | `false` | Match `--pattern` verbatim (`re.escape`) instead of compiling it as a regex. |
| `--ignore-case` | No | `false` | Case-insensitive matching (`re.IGNORECASE`). **Composes with `--literal`** — see "Case-insensitivity" below. |

**Case-insensitivity — the one combination `--literal` could not express.** In regex
mode an inline `(?i)` marker already case-folds a pattern, and it keeps working. But
under `--literal` the pattern is run through `re.escape` before compiling, which turns
an inline `(?i)` into the six *literal* characters `(?i)` — so a verbatim,
metacharacter-bearing pattern had no way to also be matched case-insensitively. The
`--ignore-case` flag adds `re.IGNORECASE` on an axis orthogonal to `--literal`: one
flag escapes the pattern, the other case-folds the match, so the two **compose**. A
pattern such as `$(ID); RM -RF` can now be matched verbatim (metacharacters as data)
AND case-insensitively against a body containing `$(id); rm -rf`. Both the regex-mode
`(?i)` path and the `--ignore-case` flag are valid; `--ignore-case` is simply the only
one that also works under `--literal`. The echoed `ignore_case` boolean names which
population the match set was computed over, exactly as `literal` does.

**Pattern semantics**: the pattern is compiled with `re.compile`, so regex
metacharacters are active by default. `--literal` escapes the pattern first,
which is what makes a string full of shell metacharacters (`$(…)`, `;`, backticks)
match exactly and safely. No caller input ever reaches a shell — the search is a
Python-side walk over the inventory, never a subprocess.

**Anchors are per line.** The compile carries `re.MULTILINE`, so `^` matches at
the start of every line and `$` at the end of every line — the same semantics
`grep`, `ripgrep` and the harness `Grep` tool give them. An anchored sweep such
as `--pattern '^Skill: plan-marshall:manage-files'` therefore finds a directive
on any line of a file, not only one starting at byte 0. The engine is Python
`re`, not POSIX: write `\s` for whitespace, never a POSIX bracket class like
`[[:space:]]` — Python parses that as a nested set (emitting a `FutureWarning`)
and it will not mean what it looks like it means.

**Payload boundary — no line bodies.** A hit reports only *where* it is
(`module`, `category`, `path`) and *how strongly* (`match_count`, the number of
non-overlapping matches in that file). The response deliberately carries **no
matching line text and no line numbers**. Returning line bodies would make the
response size a function of the corpus's match density rather than of its file
count, so one broad sweep could emit an unbounded payload into the caller's
context. `match_count` is what replaces the lines: rank the hit list by it and
spend a `Read` only on the few files that matter.

**Inventory-scope boundary.** The search covers the crawled file inventory, so
it excludes — by construction, not by omission — always-ignored directories
(`.git`, `node_modules`, `target`, caches), dotfile trees outside the
`.gitignore` / `.editorconfig` allowlist (so `.claude/**` and `.github/**` are
NOT searched), and anything a `.gitignore` rule excludes. A zero result means
*"not in any inventoried file"*, which is not the same claim as *"not in the
tree"*. Untracked-but-not-ignored files ARE searched: the walk is
gitignore-aware, not `git ls-files`-backed, so the verb also works outside a git
worktree.

**Anti-vacuity fields.** `count: 0` is never confident on its own. Every
successful response also carries:

| Field | Why it is required |
|-------|--------------------|
| `files_scanned` (int) | Counts the files actually OPENED AND SCANNED. A file that could not be read is recorded in `unreadable` and does NOT increment this counter, so `files_scanned: 0` alongside a non-empty `unreadable` means *files were attempted and none could be read* — a coverage failure, not an empty population. Only `files_scanned: 0` with `unreadable: []` means *nothing was searched*. |
| `unreadable` (list of `{path, reason}`, empty when clean) | A file skipped for a decode error (`reason: decode_error`, e.g. a binary file) or an OS error (`reason: os_error`, e.g. an inventoried path no longer on disk) is REPORTED, never silently dropped. Each entry is a file that MIGHT contain a match nobody saw. |
| `truncated` / `elided` | The same fail-closed pair `find` and `which-module` carry (ADR-009). Non-clean means inventory entries were never handed to the scanner at all. |

**Complete-coverage rule — what makes a negative trustworthy.** `files_scanned
> 0` proves that *some* files were opened. It does NOT prove the inventory was
searched. A `count: 0` is a trustworthy negative only when all four coverage
conditions hold together:

```text
count: 0  AND  files_scanned > 0  AND  unreadable == []  AND  truncated == false  AND  elided == []
```

When any coverage field is non-clean, the correct disposition is **coverage
gap**, not "absent". Report the gap — naming the unreadable paths and the
elided categories — rather than recording the sweep as a clean negative. A
caller that gates a decision on a zero result (an audit that must find no
residue, a deletion that must be contained, a consumer sweep that must be
exhaustive) MUST apply the full conjunction; checking `files_scanned` alone
converts an incomplete search into a confident all-clear. This rule is the
single source of truth — consumers cross-reference it rather than restating the
field list.

Note that even a fully clean sweep is bounded by the **inventory-scope
boundary** above: the trustworthy claim is *"not in any inventoried file"*,
never *"not in the tree"*.

**Output** (TOON, clean):

```toon
status: success
pattern: HARNESS_BASH_CEILING
literal: false
ignore_case: false
category: null
count: 2
file_count: 2
results[2]{module,category,path,match_count}:
  plan-marshall,script,marketplace/bundles/plan-marshall/skills/manage-architecture/scripts/_cmd_client.py,1
  plan-marshall,script,marketplace/bundles/plan-marshall/skills/manage-architecture/scripts/_cmd_client_build.py,3
files_scanned: 4215
unreadable[0]:
truncated: false
elided[0]:
```

Here `count` (rows) and `file_count` (distinct paths) coincide because each hit
is a different file. They **diverge** when one physical file is inventoried by
more than one module and no Axis-D claim owns it — an *unclaimed* cross-module
duplicate, which `search` leaves intact: that file is one row per attributing
module, so `count` exceeds `file_count`. A *claimed* duplicate is the other case:
an Axis-D ownership claim outranks the root crawl, so its duplicate rows collapse
onto the owning module's single row, while a single-rowed claimed path is never
dropped. `search` applies exactly the precedence [`find`](#find) documents — see
§ find for the three boundaries, for why `module` names the **inventorying**
module rather than the owner, and for `which-module` being the authoritative
ownership answer. A caller asking "how many files contain this?" reads
`file_count`; a caller ranking module-attributed hits reads the `results` rows.
Both populations are named so neither is left implicit.

Ownership is resolved **before** the body scan, not after it, so a claimed path is
opened and matched once rather than once per attributing module. That is what
makes `files_scanned` a count of files OPENED rather than of inventory rows
walked, and it is why a multiply-inventoried unreadable file yields exactly one
`unreadable` entry instead of one per module — repeats collapse, a path is never
dropped.

**Output** (TOON, genuinely-absent token — a trustworthy negative):

```toon
status: success
pattern: NO_SUCH_TOKEN
literal: false
ignore_case: false
category: null
count: 0
file_count: 0
results[0]:
files_scanned: 4215
unreadable[0]:
truncated: false
elided[0]:
```

`files_scanned: 4215` is what makes this negative meaningful: 4215 files really
were opened and none contained the token.

**Output** (TOON, a file could not be read):

```toon
status: success
pattern: TOKEN
literal: true
ignore_case: false
category: source
count: 1
file_count: 1
results[1]{module,category,path,match_count}:
  pkg,source,pkg/good.py,1
files_scanned: 1
unreadable[1]{path,reason}:
  pkg/blob.bin,decode_error
truncated: false
elided[0]:
```

**Output** (TOON, invalid pattern):

```toon
status: error
error: invalid_pattern
pattern: "[unclosed"
literal: false
ignore_case: false
message: "unterminated character set at position 0"
```

**Edge cases**:

- Invalid regex: `status: error, error: invalid_pattern` carrying the compile
  `message` — never a confident `count: 0`. The same pattern under `--literal`
  is a legitimate query, because the escape happens before the compile.
- Unrecognised category (not a member of `FILE_CATEGORIES`): `status: error`,
  `error: unknown_category`, plus the sorted `valid_categories` vocabulary —
  identical to the `files` and `find` payload.
- Recognised category that no module populates: `status: success` with
  `count: 0`. `--category` also narrows what is READ, so `files_scanned` shrinks
  with it.
- `--content` omitted: argparse rejects the call (exit 2) before any handler
  runs. The mode stays explicit at every call site, which is what lets a future
  `--symbol` / `--path` mode land without minting a sibling verb or rewriting
  shipped calls.
- Binary or undecodable file: skipped and reported in `unreadable[]`, not
  counted in `files_scanned`.
- No `mode` field is echoed in the response: `--content` is the only mode today,
  so a `mode: content` key would be constant-valued and therefore vacuous.
- `--ignore-case`: adds `re.IGNORECASE` and **composes with `--literal`**, so a
  metacharacter-bearing pattern can be matched verbatim AND case-insensitively at
  once — the one combination the inline `(?i)` regex marker cannot express under
  `--literal` (`re.escape` neutralises it). Regex-mode `(?i)` still works; it is
  the only case-fold available in regex mode *without* the flag. The echoed
  `ignore_case` boolean names which population the match set was computed over.
- `count` versus `file_count`: `count` is result ROWS (one per
  `module`/`category`/`path` hit), `file_count` is DISTINCT paths. They diverge
  only for an unclaimed cross-module duplicate (one file inventoried by two
  modules → two rows, one file). Read `file_count` for "how many files contain
  this?".
- Anchored pattern (`^` / `$`): matches per LINE, not per file — the compile
  carries `re.MULTILINE`. A pattern anchored with `^` finds hits on any line, and
  `match_count` counts every such line rather than stopping at the first.
- POSIX bracket class (`[[:space:]]`, `[[:alpha:]]`, …): NOT supported — the
  engine is Python `re`. Such a pattern still **compiles**, so there is no
  `invalid_pattern` error to catch it: Python reads `[[:space:]]` as the
  character class `{[ : s p a c e}` followed by a literal `]`, which
  **over-matches** rather than matching whitespace. The failure signature is
  therefore spurious HITS over a fully-scanned corpus — a non-zero `count` and
  an inflated `match_count` that look exactly like a working pattern — plus a
  `FutureWarning: Possible nested set` on stderr, which is the only in-band
  signal. Never read a non-zero count as evidence the class was understood. Use
  the Python escapes (`\s`, `\w`, `\d`) instead.
- Backtick in the pattern: write it as the regex escape `\x60` (regex mode, NOT
  `--literal`, which would escape the backslash). A literal backtick anywhere in
  the command string is denied by the project's PreToolUse enforcement hook (see
  `platform-runtime/standards/pretooluse-enforcement.md`) — it
  matches its R1 shell-construct rule by plain substring, so quoting does not
  help — which would otherwise make a fenced-code-block sweep
  (`^\x60\x60\x60json`) unrunnable from inside a plan worktree.

---

### diff-modules

Compare baseline `derived.json` shas against the live on-demand crawl
of the current project's modules and classify every module into one of
four buckets. Used by callers that need to know which modules' derived
structure shifted between two points in time (for example, before/after
a refactor or between two branches).

```bash
architecture.py diff-modules --pre PATH
architecture.py diff-modules --pre-ref REF
```

**Options** — exactly one of the two is required (an argparse mutually
exclusive group, shared with [`descriptor-regression-check`](#descriptor-regression-check)):

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--pre` | One of | — | Path to an on-disk baseline tree. Either a snapshot root containing `_project.json` directly, or a project root whose `.plan/project-architecture/` subtree holds the snapshot. The first shape that points at an existing `_project.json` wins. Nothing is created or removed. |
| `--pre-ref` | One of | — | Git ref (for example `origin/main` or `HEAD`) whose committed `.plan/project-architecture/` tree is the baseline. See "Baseline materialization" below. |

**Baseline materialization** (`--pre-ref`): the verb runs
`git -C {project_dir} archive --format=tar REF -- .plan/project-architecture`
as an argv list — no shell — and extracts the archive into a temporary
directory that exists only while the verb runs and is removed before it
returns, so a caller performs no extraction and cleans nothing up. The
extraction admits regular files and directories only: an absolute member, a
member with a `..` component, a link, or any member that would land outside
the temporary directory fails the whole read as `snapshot_not_found`, because
a baseline read through a filtered archive is not the baseline the caller
named. A ref starting with `-` is refused as `invalid_ref` before git runs, so
it can never be read as an option. The same materialization backs both
snapshot verbs.

**Comparison surface**: the baseline side reads `derived.json` shas from
the baseline tree (a captured artifact). The current side hashes the
canonical JSON of a fresh `crawl_module_derived` call against the live
worktree filesystem — nothing reads `derived.json` from the current
project's `project-architecture/` directory. Differences confined to
`enriched.json` (LLM-curated fields) never produce a `changed`
classification — enrichment drift is expected and is not a structural
change. See [architecture-persistence.md](architecture-persistence.md)
for the per-module file layout.

**Classification rules**:

- `added` — module exists in the current project but not in the snapshot
- `removed` — module exists in the snapshot but not in the current project
- `changed` — module exists in both, but the shas differ. A pair is also
  classified as `changed` when the snapshot `derived.json` is missing on
  disk, or when the live crawl no longer surfaces the module — the sha
  surface cannot certify equality, so the safe default is `changed`.
- `unchanged` — module exists in both and the shas match

The four buckets are disjoint and their union equals the union of the
snapshot and current module name sets. Each bucket is sorted
alphabetically.

**Derived-less git baselines** (`--pre-ref`, or `--pre` pointing at a tree
extracted from a git ref): the baseline side certifies module equality by
reading each module's `derived.json` sha from disk, but `derived.json` is
ephemeral — it is regenerated by `discover` and is typically NOT committed to
git (only `_project.json` and per-module `enriched.json` are tracked). Against
a baseline read from a ref such as `origin/main`, the per-module
`derived.json` files are therefore absent, so the baseline sha is `None` for
every module and EVERY module present in both the baseline and the current
project lands in the `changed` bucket — the sha surface cannot certify
equality, so `changed` is the safe default. Against a derived-less git
baseline the `changed` bucket consequently carries no intra-module signal.
Consumers diffing against such a baseline MUST rely on the index-derived
`added` / `removed` buckets — computed from the committed `_project.json`
module set, which is git-tracked — and treat `changed` as noise.

**Output** (TOON, success):

```toon
status: success
added[1]:
  - oauth-sheriff-quarkus-devui
removed[1]:
  - legacy-module
changed[1]:
  - oauth-sheriff-core
unchanged[2]:
  - oauth-sheriff-parent
  - oauth-sheriff-quarkus
```

**Output** (TOON, no changes):

```toon
status: success
added[0]:
removed[0]:
changed[0]:
unchanged[3]:
  - oauth-sheriff-parent
  - oauth-sheriff-core
  - oauth-sheriff-quarkus
```

**Error contract**:

| `error` | When | Carries |
|---------|------|---------|
| `snapshot_not_found` | The baseline's `_project.json` did not materialize: the `--pre` tree has none, `git archive` failed (unknown ref, a ref lacking the tree, not a git repository), the archive carried a refused member, or the file does not parse as a JSON object. | `path` (the `--pre` argument) or `ref` (the `--pre-ref` argument), plus `detail` with the underlying message when there is one. |
| `invalid_ref` | The `--pre-ref` value is empty or starts with `-`. | `ref`, `message`. |

```toon
status: error
error: snapshot_not_found
ref: origin/main
detail: "fatal: pathspec '.plan/project-architecture' did not match any files"
```

**Worked example — diffing a branch against `origin/main`**:

```bash
# The committed tree at origin/main is the baseline; nothing is copied or cleaned up.
architecture.py diff-modules --pre-ref origin/main
```

**Worked example — diffing against an on-disk checkout**:

```bash
# A project root that owns a .plan/project-architecture/ tree, or that tree itself.
architecture.py diff-modules --pre /path/to/old-checkout
```

**Worked example — error path**:

```bash
architecture.py diff-modules --pre /does/not/exist
```

Output:

```toon
status: error
error: snapshot_not_found
path: /does/not/exist
```

**Use cases** — each one names the baseline form it holds under, because the
`changed` / `unchanged` split carries signal under only one of the two. The
divider is whether the baseline carries per-module `derived.json` on disk; see
**Derived-less git baselines** above.

Against a **derived-bearing baseline** (`--pre` pointing at a real checkout or
snapshot tree whose modules have their `derived.json`):

- Detect which modules need re-verification after a refactor (run
  module-tests only on `added` ∪ `changed`)
- Confirm that a documentation-only change left every module
  `unchanged`
- Drive deliverable scoping: a change touching `derived.json` in N
  modules implies N module-scoped tasks

Against a **derived-less git baseline** (`--pre-ref`, or `--pre` pointing at a
tree extracted from a ref) none of the three holds: every common module lands in
`changed`, so `added` ∪ `changed` degrades to "every module", `unchanged` is
always empty, and the `derived.json` count is not readable from the baseline. The
one use case that survives is the structural one the MUST above prescribes:

- Detect which modules were added or removed relative to the ref, from the
  index-derived `added` / `removed` buckets alone

---

### descriptor-regression-check

Classify the delta between a baseline descriptor tree and the current
(regenerated) tree as **regressive** or **benign**, over project identity and
module enrichment. The commit-gate backstop for `discover --force`: the
`architecture-refresh` finalize step calls this verb before committing a
regenerated descriptor and refuses to commit when the delta is regressive
(see [`phase-6-finalize/standards/architecture-refresh.md`](../../phase-6-finalize/standards/architecture-refresh.md)
§ 3c.5).

```bash
python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture descriptor-regression-check \
  --pre-ref REF
```

**Options** — exactly one of the two is required; both are materialized
exactly as [`diff-modules`](#diff-modules) describes (same two-shape `--pre`
rule, same `git archive` read and member filtering for `--pre-ref`, same
temporary directory removed before the verb returns):

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--pre` | One of | — | Path to an on-disk baseline tree. Either a snapshot root containing `_project.json` directly, or a project root whose `.plan/project-architecture/` subtree holds the baseline. |
| `--pre-ref` | One of | — | Git ref whose committed `.plan/project-architecture/` tree is the baseline (`origin/main` at the finalize commit gate, `HEAD` after a steward migration). |

**Comparison surface**: the baseline side reads the baseline tree; the
current side reads the live project's `.plan/project-architecture/`. Two
scopes are compared:

- **Project identity** — `name`, `description` and `description_reasoning`
  of `_project.json`.
- **Module enrichment** — for every module present in BOTH `modules`
  indexes whose `enriched.json` is readable on both sides: the module's
  `responsibility` and its `key_packages` map. A module added or removed is
  not a regression here; it is surfaced by `diff-modules`.

The fields the verdict is computed over are published on every successful
response as `examined_fields`, emitted from one module-level constant
(`DESCRIPTOR_REGRESSION_EXAMINED_FIELDS` in
`scripts/_cmd_client_handlers.py`). A field absent from that list is one the
verdict says nothing about.

**Regressive predicates** (each contributes one `violations[]` entry whose
`field` is a member of `examined_fields`):

- `name` — the baseline carried a curated name AND the regenerated name
  differs from it. A regenerated name equal to the project-dir basename
  (the canonical worktree/plan-id corruption) is reported with that
  signature; any other divergence from the curated baseline name is also
  regressive. A baseline with an empty `name` never produces a violation.
- `description` — transitioned from non-empty to empty (curated text wiped).
- `description_reasoning` — transitioned from non-empty to empty.
- `enriched.responsibility` — a module's curated `responsibility`
  transitioned from non-empty to empty.
- `enriched.key_packages` — a baseline entry has neither the same key nor a
  re-keyed counterpart whose value is byte-identical (the re-key matcher
  `discover` itself uses, see [manage-api.md](manage-api.md) § discover), or
  an entry that kept its key had its description blanked.

`regressive` is `true` iff `violations` is non-empty.

**Coverage and migration fields** (present on every successful response):

| Field | Meaning |
|-------|---------|
| `examined_fields` | The descriptor fields the predicates above were computed over. |
| `modules_examined` | Modules whose documents were compared on both sides. A green verdict over `modules_examined: 0` covered project identity only, and is distinguishable from one over N modules. |
| `modules_unreadable[]{module,reason}` | Modules present in both indexes whose document could not be read on one side or both. `reason` names each failing side: `baseline_absent`, `current_invalid_json`, and so on (`absent`, `decode_error`, `invalid_json`, `os_error`, `not_an_object`), comma-joined when both sides fail. An unreadable module was not examined, never passed. |
| `migrations[]{module,from_key,to_key}` | Byte-identical `key_packages` re-keys. A migration, never a violation. |
| `unresolved_keys[]{module,key}` | Keys the current `key_packages` map still holds that do not resolve to a repo-relative path — the dotted keys the migration could not bridge. Resolved through `architecture enrich package`, never a violation. |

**Output** (TOON, regressive):

```toon
status: success
regressive: true
violations[1]{field,reason}:
  name,"name overwritten with the project-dir basename \"my-worktree\" (curated name was \"plan-marshall\")"
examined_fields[5]:
  - name
  - description
  - description_reasoning
  - enriched.responsibility
  - enriched.key_packages
modules_examined: 4
modules_unreadable[0]:
migrations[0]:
unresolved_keys[0]:
```

**Output** (TOON, benign — a migration-only delta checked against `HEAD`):

```toon
status: success
regressive: false
violations[0]:
examined_fields[5]:
  - name
  - description
  - description_reasoning
  - enriched.responsibility
  - enriched.key_packages
modules_examined: 3
modules_unreadable[0]:
migrations[1]{module,from_key,to_key}:
  core,com.example.core.pipeline,core/src/main/java/com/example/core/pipeline
unresolved_keys[1]{module,key}:
  core,com.example.core
```

**Error contract**: `invalid_ref` and `snapshot_not_found` exactly as
[`diff-modules`](#diff-modules) documents them (carrying `ref` or `path`); plus
one case of its own, named by its `error` value like the other two, because a
consumer branches on that value and can never match a helper name:

| `error` | When | Carries |
|---------|------|---------|
| `data_not_found` | The CURRENT project has no `_project.json` — there is no regenerated tree to compare the baseline against. Distinct from `snapshot_not_found`, which reports the missing file on the BASELINE side. | `expected_file` (the absolute `_project.json` path that was looked for) and `resolution` (`Run 'architecture.py discover' first`). No `message` field. |

```toon
status: error
error: data_not_found
expected_file: /path/to/project/.plan/project-architecture/_project.json
resolution: "Run 'architecture.py discover' first"
```

**Use cases**:

- Gate an automated `discover --force` commit so a regressive descriptor
  delta (name overwritten with the worktree basename, a curated description,
  responsibility or package entry wiped) is never auto-committed onto a
  plan's PR
- Confirm a steward descriptor migration lost nothing, and name the keys it
  could not bridge, before it is landed
- Defense-in-depth backstop independent of the `api_discover` source fix:
  even a future source regression is refused at the commit boundary

---

### capabilities

Report which query capabilities the substrate can answer **right now, in the
envelope this call is executing in** — closing the *cannot-derive versus
derived-nothing* ambiguity for the query surface as a whole, the same way
`resolver_count` closes it per-verb for the graph family and `attributor_count`
for `which-module`.

```bash
architecture.py capabilities
```

Three binding properties, each from a recorded failure:

- **Actual grant, not the declaration.** Every `status` is read from a producer
  that RAN and REPORTED — a discovered derivation resolver that returned an edge
  set (or errored), a discovered path attributor that returned claims, a crawl
  that yielded an inventory. A registered-but-unrun producer never promises a
  capability here.
- **Recomputed per call; no memo survives into the answer.** The answer is
  derived fresh on every invocation from the executing `--project-dir`, and the
  process-lifetime path-attribution memo is dropped on entry, so a second call
  in one process re-runs attributor discovery instead of replaying the
  population the first call happened to see. A capability present on one
  dispatch is therefore never assumed present on the next. "Probe once then
  branch" is exactly the unsound fallback this refuses to enable.
- **Envelope-scoped.** The answer is for the executing envelope only. Run in the
  orchestrator and run in a dispatched leaf, it answers for each independently.

**One status vocabulary across all three entries.** Every entry emits exactly
`derivable` or `not_derivable`. There is no per-entry exception and no second
spelling: a consumer branches on those two values for every entry it reads.

`not_derivable` means *no producer of this capability ran at all* — an absence of
capability, not an empty finding. `derivable` with `derived_count: 0` means
*producers ran and found nothing*, which is a real, positive answer.

**Entry shape.** Each entry carries exactly the fields its row names below, and
nothing else:

| Entry | Fields | What decides `status` |
|-------|--------|-----------------------|
| `module_edges` | `capability`, `verbs`, `status`, `producers`, `producer_count`, `edge_producers`, `derived_count` | The **full** producer population that reached this response: the dispatched resolvers PLUS the reserved non-resolver producers stamped on the returned edges. |
| `path_attribution` | `capability`, `verbs`, `status`, `producers`, `producer_count`, `derived_count` | Whether at least one attributor ran. |
| `content_search` | `capability`, `verbs`, `status`, `modules_inventoried`, `modules_total` | Whether at least one module descriptor could be READ. |

Per-field meaning, where the name alone does not carry it:

| Field | Population it counts |
|-------|----------------------|
| `producer_count` | **Resolvers/attributors only.** For `module_edges` this is `resolver_count` — it deliberately excludes the reserved `declared` and `sibling-cross-link` producers, so `derivable` with `producer_count: 0` is a REAL state: no resolver ran, yet declared edges still reached the graph. ⛔ Never derive the verdict from this field alone — it under-counts the producers that can put an edge in the graph, and pairs `not_derivable` with a non-zero `derived_count`. |
| `edge_producers` | Every producer id stamped on the returned edges, reserved ids included. This is the evidence `module_edges.status` was computed from, published so the verdict is checkable against the payload rather than asserted. |
| `derived_count` (`module_edges`) | Edges in the graph. |
| `derived_count` (`path_attribution`) | **Claims reported, not paths attributed** — the sum of every attributor report's `claim_count`. Two attributors corroborating one prefix contribute 2, because each of them reported that claim. |
| `modules_inventoried` | Modules whose descriptor was read AND carried a non-empty file inventory. |
| `modules_total` | The population `modules_inventoried` is counted over: every module the crawl surfaced. |

**Output** (TOON, a project with a Maven resolver and an inventory):

```toon
status: success
project_dir: .
capabilities[3]{capability,status,producer_count,derived_count,modules_inventoried,modules_total}:
  module_edges,derivable,1,7,,
  path_attribution,derivable,1,3,,
  content_search,derivable,,,42,44
```

**Output** (TOON, every resolver switched off, but a declared edge in the graph):

```toon
status: success
project_dir: .
capabilities[3]{capability,status,producer_count,derived_count,modules_inventoried,modules_total}:
  module_edges,derivable,0,1,,
  path_attribution,derivable,1,3,,
  content_search,derivable,,,42,44
```

Both halves of that row are accurate together: `producer_count: 0` because no
resolver ran, and `derivable` because the `declared` producer put an edge in the
graph. `edge_producers` (elided from the flat table, see below) carries
`['declared']`, which is the evidence for both. Read the pair this way rather
than treating `producer_count: 0` as a synonym for `not_derivable`.

**Output** (TOON, a greenfield envelope — nothing answerable, truthfully):

```toon
status: success
project_dir: .
capabilities[3]{capability,status,producer_count,derived_count,modules_inventoried,modules_total}:
  module_edges,not_derivable,0,0,,
  path_attribution,not_derivable,0,0,,
  content_search,not_derivable,,,0,0
```

**`content_search` distinguishes never-crawled from crawled-and-file-less.** The
greenfield row above reads `not_derivable` because no descriptor could be read.
A project whose modules WERE crawled but carry no inventoried files answers
`derivable` with `modules_inventoried: 0` and `modules_total: N` — a positive
"searched, found nothing". `status` is the discriminator between the two;
`modules_inventoried: 0` alone does not tell them apart.

Each entry also carries a `verbs` list naming the verbs it governs
(`module_edges` → `graph` / `path` / `neighbors` / `impact`; `path_attribution`
→ `which-module`; `content_search` → `files` / `find` / `search`); the two
derivation entries additionally carry `producers`, and `module_edges` carries
`edge_producers`. Those per-entry **list** fields are elided from the flat
tabular examples above (a row-per-entry TOON table cannot nest a list inside a
cell); the real payload carries them on every entry the table names.

**Why the leaf answer is not a weaker answer.** *Envelope-scoped* is easy to read
as an admission that a dispatched leaf gets a degraded report, because a leaf's
harness tool grant IS narrower than the orchestrator's. It does not, and the
question was settled by taking the reading rather than by arguing from the
design: invoked inside a dispatched `execution-context` leaf, `capabilities`
returns the same fully-populated three-entry report — `module_edges` and
`path_attribution` both `derivable` off producers that ran in that envelope, and
`content_search` `derivable` off the leaf's own crawl.

The reasoning is what generalises that single reading. Every `status` here is a
function of exactly two inputs: the executing `--project-dir`, and which
producers ran against it. Both are properties of the PROCESS this verb starts,
not of the tools granted to the agent that invoked it. A narrowed grant removes
`Grep` / `Glob` from the CALLER; it does not unregister a derivation resolver,
retract a path attributor's claims, or stop the crawl yielding an inventory. The
constraint is therefore closed from both ends — the leaf reading confirms it,
and the purity argument says why no envelope can silently answer weaker.

⛔ What this closes is *"is the report correct in a leaf?"* — **not** *"is the
report identical in every envelope?"*. A leaf whose `--project-dir` resolves to a
different tree legitimately answers differently, which is exactly what
**Envelope-scoped** says above. Read this as a guarantee about the report's
derivation, never as licence to reuse another envelope's answer.

No concrete producer ids or counts from that reading are transcribed here. They
move with the resolver registry and with the corpus, and a literal pinned into
this document would go stale with no test to catch it — the same failure already
recorded against the `resolvers[N]` examples in § [Resolver
provenance](#resolver-provenance-the-graph-family). Run the verb in the envelope
you are asking about; that is the whole point of it being uncached.

**Use cases**:

- A dispatched leaf asking "can I answer graph / path-ownership / content
  questions in *this* envelope?" before it relies on one — the report is
  correct in a leaf, not only in the orchestrator (see "Why the leaf answer is
  not a weaker answer" above, which records the leaf-taken reading that
  established this rather than leaving it as a design claim).
- The refine feasibility check reading `module_edges.status` to avoid treating an
  empty graph as a clean dependency-direction pass (see
  [`phase-2-refine:refine-workflow-detail.md`](../../phase-2-refine/standards/refine-workflow-detail.md)
  § "Feasibility Check").

---

## Command Summary

| Command | Purpose | Output |
|---------|---------|--------|
| `info` | Project overview | Project metadata + module list |
| `modules` | List modules | Module names, optionally filtered by `--command` |
| `graph` | Module dependency graph | Dependency tree for ordering |
| `path` | Shortest dependency path between two modules | TOON path list (or `null`) |
| `neighbors` | N-hop neighborhood of a module | TOON sorted module list |
| `impact` | Reverse-dependency closure | TOON sorted module list |
| `module` | Module details | Condensed (default), full (`--full`), or markdown (`--full --budget N`) |
| `overview` | Project architecture summary | Deterministic markdown |
| `commands` | Module commands | Command names with descriptions |
| `resolve` | Executable command | Full python3 invocation |
| `files` | Module file inventory | Categorised paths, optionally filtered by `--category` |
| `which-module` | Reverse path lookup | Owning module for a given path |
| `find` | Glob inventory search (PATH) | Cross-module path matches |
| `search` | Content inventory search (BODY) | Cross-module file hits with `match_count` and `file_count`, plus `files_scanned` / `unreadable[]`; `--ignore-case` composes with `--literal` |
| `capabilities` | Envelope capability report | Per-capability `derivable`/`not_derivable` (module edges, path attribution, content search) |
| `diff-modules` | Snapshot diff against `--pre PATH` or `--pre-ref REF` | `added`/`removed`/`changed`/`unchanged` module buckets |
| `descriptor-regression-check` | Commit-gate regression predicate against `--pre PATH` or `--pre-ref REF` | `regressive` (bool) + `violations`, with `examined_fields` / `modules_examined` / `modules_unreadable` coverage and `migrations` / `unresolved_keys` |

**Default vs Full**:
- Default: Key packages, key dependencies, proposed skill domains (no reasoning)
- `--full`: All packages, all dependencies, all reasoning fields

---

## Error Handling

**Module not found**:
```toon
error: Module not found
module: unknown-module
available[4]:
  - oauth-sheriff-parent
  - oauth-sheriff-core
  - oauth-sheriff-quarkus
  - oauth-sheriff-quarkus-deployment
```

**Command not found**:
```toon
error: Command not found
module: oauth-sheriff-core
command: unknown-command
available[5]:
  - module-tests
  - verify
  - quality-gate
  - clean
  - install
```

---

## Consumer View

The primary consumer is **solution-outline** during task planning.

| Question | Answer Source |
|----------|---------------|
| "Which module handles X?" | `responsibility`, `purpose` |
| "Where does new code go?" | `key_packages` descriptions + skill domains |
| "What depends on what?" | `internal_dependencies`, `key_dependencies` |
| "Which skills apply?" | `skills_by_profile` |

## Data Source

**Location**: `.plan/project-architecture/`

```text
.plan/project-architecture/
├── _project.json                   # Top-level project metadata + module index
├── {module}/
│   ├── derived.json                # Extension API output for one module
│   └── enriched.json               # LLM-enriched fields for one module
└── ...
```

Module discovery crawls the live worktree filesystem (`iter_modules`); the
`_project.json` `modules` field is **not** the discovery gatekeeper — a module
on disk but absent from the index is still discovered. The index is instead a
read-side pre-flight surface: each entry mirrors the module's concept-document
`description` and `generation` header so a consumer can decide which per-module
`enriched.json` documents to open (and whether each is stale) from
`_project.json` alone.

See [architecture-persistence.md](architecture-persistence.md) for complete
schema, including the atomic tmp+swap protocol used by `discover --force`.

> **Persistence details**: See `standards/architecture-persistence.md` for
> the underlying storage schema.

Commands merge `{module}/derived.json` and `{module}/enriched.json` for
output. If `_project.json` does not exist, commands return an error with
instructions to run discovery first.
