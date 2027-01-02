---
name: plan-marshall-manage-solution-outline
description: Manage solution outline documents - standards, examples, validation, and deliverable extraction
mode: script-executor
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: plan-marshall
  skill: manage-solution-outline
---

# Manage Solution Outline Skill

This skill provides structure guidelines, examples, and operations for `solution_outline.md` documents. Load this skill when creating or modifying solution outlines.

## Enforcement

> **Base contract**: See [manage-contract.md](../ref-workflow-architecture/standards/manage-contract.md) for shared enforcement rules, TOON output format, and error response patterns.

**Skill-specific constraints:**
- Use Write tool for document content, then validate via script (not the script API write path)
- Do not skip validation after writing or updating solution content
- Document creation follows the resolve-path, Write, validate pattern
- Deliverable numbering must be sequential starting from 1

## Document Structure

Required sections: **Solution Metadata** (top-level `## Solution Metadata` block with `scope_estimate`), **Summary** (2-3 sentences), **Overview** (ASCII diagram), **Deliverables** (numbered `###` sections). Optional: Approach, Dependencies, Risks and Mitigations, Lessons Consulted.

See [standards/solution-outline-standard.md](standards/solution-outline-standard.md) for the complete section specification, content guidelines, and validation rules.

### Solution Metadata Field: scope_estimate

`scope_estimate` is a solution-level field (not per-deliverable) that classifies the change footprint. It powers downstream Q-Gate bypass and execution-manifest decisions.

| Value | Meaning |
|-------|---------|
| `none` | Pure analysis — no affected files |
| `surgical` | ≤3 files in a single module, no public API surface |
| `single_module` | ≤10 files in one module |
| `multi_module` | Touches more than one module |
| `broad` | Codebase-wide / glob-only changes |

The script `read` and `get-field` APIs expose the persisted value. `write`/`update` reject the document if `scope_estimate` is missing or not in the enum above.

---

## Deliverables Format

Deliverables use numbered `###` headings:

```markdown
## Deliverables

### 1. Create JwtValidationService class

Description of what this deliverable produces.

**Location**: `src/main/java/de/cuioss/auth/jwt/JwtValidationService.java`

**Responsibilities**:
- Validate JWT signature
- Check token expiration

### 2. Add configuration support

Description...
```

**Key Rules**:
- Numbers must be sequential starting from 1
- Titles should be concrete work items (not abstract goals)
- Each deliverable should be independently achievable
- Include location, responsibilities, or success criteria

See [standards/solution-outline-standard.md](standards/solution-outline-standard.md) for reference format.

---

## Overview Diagrams

The Overview section contains ASCII diagrams showing component relationships. Different task types use different diagram patterns:

| Task Type | Diagram Style |
|-----------|---------------|
| Feature | Component/class relationships with dependencies |
| Refactoring | BEFORE → AFTER transformation comparison |
| Bugfix | Problem sequence + Solution architecture |
| Documentation | File structure with cross-references |
| Plugin | Integration flow with build phases |

See [standards/solution-outline-standard.md](standards/solution-outline-standard.md) for patterns and examples.

---

## Examples by Task Type

Examples provide starting points for different task categories:

| Example | Use When |
|---------|----------|
| [examples/java-feature.md](examples/java-feature.md) | Java feature implementation |
| [examples/javascript-feature.md](examples/javascript-feature.md) | JavaScript/frontend feature |
| [examples/plugin-feature.md](examples/plugin-feature.md) | Marketplace plugin development |
| [examples/refactoring.md](examples/refactoring.md) | Code refactoring tasks |
| [examples/bugfix.md](examples/bugfix.md) | Bug fix with root cause analysis |
| [examples/documentation-task.md](examples/documentation-task.md) | Documentation creation/updates |

---

## Authoring Workflow

See [standards/authoring-guide.md](standards/authoring-guide.md) for the step-by-step workflow for writing a solution document (load architecture, analyze request, design, create diagram, write and validate).

---

## Deliverable References

When tasks reference deliverables, use the full reference format:

```toon
deliverable: "1. Create JwtValidationService class"
```

**Reference Format Rules**:
- Include number and full title
- Format: `N. Title` (number, dot, space, title)
- Title must match exactly what's in solution document

**Validation**:
```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline \
  list-deliverables \
  --plan-id {plan_id}
```

---

## Canonical invocations

The canonical argparse surface for `manage-solution-outline.py`. The plugin-doctor `missing-canonical-block` rule checks that this section is PRESENT,
matching its heading only — the body is never read; `manage-invocation-invalid` derives
its accept-set from a live `--help` walk rather than from this section. Consuming skills xref this
section by name (e.g., "see `manage-solution-outline` Canonical invocations →
`resolve-path`") instead of restating the command inline.

### validate

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline validate \
  --plan-id PLAN_ID
```

### list-deliverables

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline list-deliverables \
  --plan-id PLAN_ID
```

### read

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline read \
  --plan-id PLAN_ID [--raw] \
  [--deliverable-number N | --section SECTION]
```

`--deliverable-number` and `--section` are mutually exclusive.

### get-deliverable

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline get-deliverable \
  --plan-id PLAN_ID --deliverable-number N
```

Equivalent to the `read --deliverable-number N` read-verb form: both funnel through the same shared lookup and return byte-identical output. `get-deliverable` shares the `deliverable_not_found` / `document_not_found` error contract with `read --deliverable-number` (no new error code is introduced).

### exists

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline exists \
  --plan-id PLAN_ID
```

### get-field

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline get-field \
  --plan-id PLAN_ID --field FIELD
```

Supported `--field` values: `scope_estimate`.

### resolve-path

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline resolve-path \
  --plan-id PLAN_ID
```

### write

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline write \
  --plan-id PLAN_ID [--force]
```

### update

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline update \
  --plan-id PLAN_ID
```

### get-module-context

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline get-module-context \
  [--project-dir DIR | --plan-id PLAN_ID]
```

`--project-dir` (default `.`) and `--plan-id` are mutually exclusive routing flags.

### criteria-authorize

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline criteria-authorize \
  --plan-id PLAN_ID --deliverable-number N --criterion TEXT --decision TEXT \
  [--decision-type {rewrite,retirement}] [--phase PHASE] [--check JSON]
```

`--check` is the optional recorded check the reversal check reads, as a JSON object carrying `kind`, `path` and (for a line kind) `value`; a malformed check is refused as `check_invalid` and nothing is written.

### criteria-state

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline criteria-state \
  --plan-id PLAN_ID
```

Reports the snapshot `state` (`frozen`, `present`, `tampered`, `deleted`, `none`) and the SHA-256 digest comparison on the exact snapshot bytes. A snapshot that cannot be parsed is `status: error` with `snapshot_unreadable`, never the legacy shape.

### criteria-decisions

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline criteria-decisions \
  --plan-id PLAN_ID
```

Returns the snapshot's `authorized_changes` entries as decision records (`decisions[]`, one per entry, carrying its recorded `check` or `null` when none was recorded so the unrecorded decision is visible as `not_checkable`) for the leaf to write into the reversal-check decisions document. A frozen snapshot whose state is `tampered` or `deleted` is refused (`frozen_snapshot_tampered` / `frozen_snapshot_deleted`); an unparseable snapshot is `snapshot_unreadable`, never absence.

### deliverable-hashes

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline deliverable-hashes \
  --plan-id PLAN_ID [--phase PHASE] [--write [--partial] | --check]
```

Deterministic per-deliverable content hashes reusing `_plan_parsing` (no new
heading scan): `hashes[]{deliverable,hash}` holds the SHA-256 of each
deliverable's canonical block bytes, and `whole_outline_hash` fingerprints the
full document. An outline that exists but cannot be decoded as UTF-8 returns
`status: error` with `document_unreadable` instead of raising.

`--write` merges the current fingerprints into the plan-scoped
`work/deliverable-hashes.toon` artifact: rows keyed `{phase}:{N}` per
deliverable plus the `__whole_outline__:{phase}` aggregate, and the phase's
hashed validator-input snapshots. The merge replaces this phase's rows and
snapshot entries, and preserves every other phase's verbatim. `--write
--partial` records a pass that failed the full-pass gate (some validator
reported not run): the rows and snapshots are recorded, the aggregate row is
not — and the phase's aggregate row recorded by a previous full pass is
removed, so no later check treats the partial pass as a completed full pass.

`--check` reads the artifact back and returns this phase's skip decision:
`deliverables[]{deliverable,decision,note}` with `skip` or `run` per
deliverable — `skip` iff the stored `{phase}:{N}` hash matches, the phase's
aggregate row exists, and the validator inputs are unchanged —
`whole_outline_decision` (`skip` additionally requires the stored aggregate
hash to match), and `validator_inputs_unchanged`. A skip note reads
`not run (cached from phase {phase})`. An artifact that cannot be parsed
returns `artifact_unreadable`: the verb never reads it as absent and never
overwrites it. `--partial` requires `--write` (`invalid_arguments` otherwise).

**Output** (TOON):

```toon
status: success
project_dir: /path/to/checkout
worktree_fallback: false
module_count: 2
modules[2]{name,path,purpose,responsibility}:
  default,.,Root project module,Project-wide responsibilities
  plan-marshall,marketplace/bundles/plan-marshall,Workflow orchestration,Plan lifecycle
```

Each `modules[]` entry additionally carries `key_packages`, `tips`, `insights`, `best_practices`, and `skills_by_profile` when the module's enriched architecture store populates them. The hint fields (`tips`, `insights`, `best_practices`) are **presence-gated** — each is emitted only when the corresponding `enriched.json` array is non-empty, and omitted entirely otherwise. Consumers (e.g. `phase-3-outline` rendering the `## Architecture Hints` section) read these fields directly off each module entry.

**Read provenance** — `project_dir` and `worktree_fallback` ride on every payload returned after project-directory routing has resolved (`success`, `not_found`, and handler-level `error` alike), so the reported context always names the checkout it came from. The one payload that carries neither is the `mutually_exclusive_args` routing error: it is emitted *before* a project directory has been resolved, so there is no checkout for it to name.

| Field | Meaning |
|-------|---------|
| `project_dir` | The directory the architecture data was actually read from. |
| `worktree_fallback` | `true` only when `--plan-id` named a plan whose worktree could not be resolved and the read degraded to the cwd-relative checkout root. |
| `worktree_fallback_reason` | Emitted only when `worktree_fallback` is `true`; names the resolution failure verbatim. |

The fallback exists because a plan declaring `use_worktree=true` has no materialized worktree until phase-5-execute, while `phase-3-outline` — the phase that consumes this verb — runs before that. `get-module-context` is a read-only reader, so it degrades to the checkout root and reports the degradation rather than failing; the shared `--plan-id` resolver keeps its fatal contract for every write-side caller.

---

## Error Responses

> See [manage-contract.md](../ref-workflow-architecture/standards/manage-contract.md) for the standard error response format.

| Error Code | Cause |
|------------|-------|
| `file_not_found` | solution_outline.md doesn't exist |
| `document_not_found` | Same as file_not_found (used by `update` command) |
| `parse_error` | Failed to parse document structure |
| `validation_failed` | Missing required sections (Solution Metadata, Summary, Overview, or Deliverables), missing `scope_estimate`, invalid `scope_estimate` enum value, deliverable numbering not sequential, or a bullet of a deliverable's metadata, profiles or file list that cannot be read |
| `field_not_found` | `get-field` requested a field that is not persisted (e.g., `scope_estimate` absent) |
| `unknown_field` | `get-field` requested an unsupported field name |
| `deliverable_not_found` | Requested deliverable number doesn't exist (read with `--deliverable-number`) |
| `section_not_found` | Requested section doesn't exist (read with `--section`) |
| `artifact_unreadable` | `deliverable-hashes --write`/`--check`: `work/deliverable-hashes.toon` exists but cannot be read or parsed; the verb refuses rather than treating it as absent or overwriting it |
| `invalid_arguments` | `deliverable-hashes` was called with `--partial` but without `--write` |

See also [standards/solution-outline-standard.md](standards/solution-outline-standard.md) for deliverable validation criteria used during task planning.

## Integration

**Loaded by**:
- `plan-marshall:phase-3-outline` skill (loads domain skills from references.json)
- Domain skills: `pm-plugin-development:ext-outline-workflow`, etc.

**Data Sources** (via skills):
- `plan-marshall:manage-architecture` - Project architecture knowledge (modules, responsibilities, packages)
- `marshal.json` - Module domains for skill routing
- Request document - What is being requested

**Scripts Used**:

**Script**: `plan-marshall:manage-solution-outline:manage-solution-outline`

| Command | Parameters | Description |
|---------|------------|-------------|
| `resolve-path` | `--plan-id` | Get target file path (returns `path: .plan/local/plans/{plan_id}/solution_outline.md`) |
| `write` | `--plan-id` | Validate newly created solution on disk; sets `action: created`. Returns `file_exists` error if file was already validated via `write` before — use `update` instead. |
| `update` | `--plan-id` | Validate updated solution on disk; sets `action: updated`. Returns `document_not_found` if file doesn't exist — use `write` for initial creation. |
| `validate` | `--plan-id` | Validate structure |
| `read` | `--plan-id [--raw] [--deliverable-number N \| --section NAME]` | Read solution, specific deliverable, or a single top-level section |
| `get-deliverable` | `--plan-id --deliverable-number N` | Read a single deliverable by number (equivalent to `read --deliverable-number`) |
| `get-field` | `--plan-id --field NAME` | Read a single solution-level metadata field. Currently supported: `scope_estimate`. Returns `field_not_found` when absent. |
| `list-deliverables` | `--plan-id` | Extract deliverables list |
| `deliverable-hashes` | `--plan-id [--phase] [--write [--partial] \| --check]` | Deterministic per-deliverable + whole-outline hashes; `--write` persists the phase-keyed artifact, `--check` returns per-row skip/run decisions (q-gate Step 3.5 source) |
| `exists` | `--plan-id` | Check if solution exists |

**Related Skills**:
- `plan-marshall:manage-architecture` - Project architecture knowledge (load in Step 0)
- `plan-marshall:manage-tasks` - Task creation with deliverable references
- `plan-marshall:manage-plan-documents` - Request document operations

---

## Script Output Examples

### write

**Output** (TOON):
```toon
status: success
plan_id: my-feature
file: solution_outline.md
action: created
validation:
  deliverable_count: 3
  sections_found: solution_metadata,summary,overview,deliverables
  compatibility: breaking — Clean-slate approach, no deprecation nor transitionary comments
  scope_estimate: surgical
```

### update

**Output** (TOON) — same as `write` but `action` is always `updated`:
```toon
status: success
plan_id: my-feature
file: solution_outline.md
action: updated
validation:
  deliverable_count: 3
  sections_found: solution_metadata,summary,overview,deliverables
  scope_estimate: surgical
```

Returns error `document_not_found` if solution outline does not exist (use `write` to create first).

### validate

**Output** (TOON):
```toon
status: success
plan_id: my-feature
file: solution_outline.md
validation:
  sections_found: solution_metadata,summary,overview,deliverables
  deliverable_count: 3
  deliverables:
    - 1. Create JwtValidationService class
    - 2. Add configuration support
    - 3. Create unit tests
  compatibility: breaking — Clean-slate approach, no deprecation nor transitionary comments
  scope_estimate: surgical
```

### list-deliverables

**Output** (TOON):
```toon
status: success
plan_id: my-feature
deliverable_count: 3
deliverables:
  - number: 1
    title: Create JwtValidationService class
    reference: 1. Create JwtValidationService class
  - number: 2
    title: Add configuration support
    reference: 2. Add configuration support
```

### read

**Output** (TOON):
```toon
status: success
plan_id: my-feature
file: solution_outline.md
content:
  _header: # Solution: JWT Validation...
  solution_metadata: scope_estimate: surgical
  summary: Implement JWT validation service...
  overview: Component architecture diagram...
  deliverables: ### 1. Create JwtValidationService...
scope_estimate: surgical
```

With `--raw`: Returns raw markdown content.

With `--deliverable-number N`: Returns a specific deliverable by number.

**Example**: Read deliverable 3:
```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline read \
  --plan-id {plan_id} \
  --deliverable-number 3
```

**Output** (TOON):
```toon
status: success
plan_id: my-feature
deliverable:
  number: 3
  title: Implement unit tests
  reference: 3. Implement unit tests
  metadata:
    change_type: feature
    execution_mode: automated
    domain: java
    module: jwt-service
    depends: 1
  profiles:
    - testing
  affected_files:
    - src/test/java/de/cuioss/jwt/JwtValidationServiceTest.java
  survey_scope: []
  mutation_scope: []
  unparsed_bullets: []
```

**How the bullet lists are read.** The `**Metadata:**`, `**Profiles:**`,
`**Affected files:**`, `**Files to survey:**`, `**Files expected to mutate:**` and
`**Verification:**` lists each run from their label to the next label, heading or
paragraph. A blank line between two bullets does not end a list, and an indented
line belongs to the bullet above it: it completes a wrapped metadata or
verification value, and is commentary under a file bullet. `unparsed_bullets` is
present on EVERY record and names each bullet of the metadata, profiles and file
lists that could not be read, as `{field, text}` — a file bullet carrying anything
beyond its path and `(intent)` marker, a metadata bullet that is not
`field: value`, a profile bullet that does not open with the profile name, or an
item written with a `*` or `+` marker. Such a bullet is in no parsed list, and
`validate` / `write` / `update` refuse the outline with a `validation_failed`
issue quoting it.

`survey_scope` and `mutation_scope` are present on EVERY record, empty for a
deliverable using the flat `**Affected files:**` form. They carry the
`**Files to survey:**` / `**Files expected to mutate:**` pair a survey-scope
deliverable declares instead — see
[`phase-3-outline/standards/outline-workflow-detail.md`](../phase-3-outline/standards/outline-workflow-detail.md#survey-scope-vs-mutation-scope-declaration).
A survey-scope deliverable therefore shows an empty `affected_files` and a
populated pair; its write-set is the union of `affected_files` writes and
`mutation_scope`, so a consumer reading `affected_files` alone sees a
deliverable that appears to touch nothing.

If deliverable not found, returns error with available numbers:
```toon
status: error
error: deliverable_not_found
plan_id: my-feature
number: 999
available:
  - 1
  - 2
  - 3
```

With `--section NAME`: Returns a single top-level `## Section` body. The name is case-insensitive; spaces are normalized to underscores (so `--section "Risks and Mitigations"` matches `## Risks and Mitigations`). Mutually exclusive with `--deliverable-number`. Compatible with `--raw` — when combined, prints just the section body to stdout.

**Example**: Read the Summary section:
```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline read \
  --plan-id {plan_id} \
  --section summary
```

**Output** (TOON):
```toon
status: success
plan_id: my-feature
file: solution_outline.md
section: summary
requested_section: summary
content: Implement JWT validation service for the authentication module...
```

If the section does not exist, returns:
```toon
status: error
error: section_not_found
plan_id: my-feature
requested_section: nonexistent
message: "Section 'nonexistent' not found in solution_outline.md"
```

### get-field

**Output** (TOON) — example for `scope_estimate`:
```toon
status: success
plan_id: my-feature
file: solution_outline.md
field: scope_estimate
value: surgical
```

If the field is absent from the document:
```toon
status: error
error: field_not_found
plan_id: my-feature
field: scope_estimate
```

If the field name is not supported:
```toon
status: error
error: unknown_field
plan_id: my-feature
field: foo
```

### exists

**Output** (TOON):
```toon
status: success
plan_id: my-feature
file: solution_outline.md
exists: true
```

Returns exit code 0 if exists, 1 if not.

---

## Related

- `manage-tasks` — Consumes deliverables from solution outline for task creation
- `manage-architecture` — Provides module placement data used during outline creation
- `manage-references` — Tracks affected_files identified during outline phase
- `manage-plan-documents` — Stores the request document that drives the outline
