---
name: plan-marshall-manage-change-ledger
description: The single append-only change-ledger — one worktree_sha-stamped substrate for kind=build, kind=change, and kind=job entries — plus the first-class worktree-sha freshness API
mode: script-executor
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: plan-marshall
  skill: manage-change-ledger
---

# Manage Change-Ledger Skill

The single home for the unified, append-only **change-ledger** in plan-marshall
and the **first-class `worktree_sha` freshness API** over it. The skill is
`script-deterministic` — pure record-keeping and a git-native currency hash, no
LLM judgement. It is modeled on `manage-locks`: a tracked-config-dir primitive
that is NOT plan-scoped, so it serves plan-less orchestrator builds as well as
plan-scoped task builds.

There is exactly ONE ledger file, ONE `worktree_sha` primitive (a single shared
implementation), and ONE write path: every row — appended directly or appended
by the rewrite-remap — goes through `append_entry`. Entries are **pure-append** —
no find-and-update, no in-place mutation. There is no separate registry file
anywhere.

## The `worktree_sha` primitive — working-tree currency, not HEAD currency

`compute_worktree_sha(worktree_root)` lives ONCE in
`script-shared/scripts/worktree_sha.py` and is the **sole** implementation
imported by the `worktree-sha` verb, the executor `kind=build` writer, and the
`pre-commit-verify-freshness` gate. The writer/gate symmetry is
correctness-critical — a divergent hash silently breaks every freshness match —
so the helper is imported, never re-implemented.

The primitive is the **working-tree** currency hash: the committed base
(`git rev-parse HEAD`) + the full tracked diff against it (`git diff HEAD`,
staged AND unstaged) + the sorted content of untracked-not-ignored files
(`git ls-files --others --exclude-standard`), hashed with `sha256`. It captures
the **uncommitted** plan edits, NOT the committed HEAD sha. This is mandatory
because the freshness gate is a *pre-commit* gate: a `git rev-parse HEAD`
primitive would match trivially (the pre-plan commit sha is the same at build
time and at gate time regardless of working-tree changes), producing a
false-positive `fresh`. On a clean tree the digest reduces to a stable function
of HEAD alone (the clean-tree HEAD-tree fallback). The helper NEVER mutates the
working tree, index, or refs (no `git stash`, no `git write-tree`, no `git add`).

## Enforcement

> **Base contract**: See [manage-contract.md](../ref-workflow-architecture/standards/manage-contract.md) for shared enforcement rules, TOON output format, and error-response patterns.

**Execution mode**: Run scripts via the executor; parse TOON output for `status` and route accordingly.

**Prohibited actions:**
- Do not read, write, or mutate the ledger file (`change-ledger.jsonl`) directly — every write goes through the `append` verb / the `append_entry` core so the pure-append, one-line-per-record invariant holds.
- Do not invent script arguments not listed in the **Canonical invocations** section below.
- Do not re-implement the `worktree_sha` hash or the JSONL read in a consumer — import `compute_worktree_sha` from `worktree_sha` and `read_entries`/`resolve_ledger_path` from `_ledger_core`, so there is one byte-identical implementation, not parallel copies.
- Do not self-compute or snapshot a `kind=change` entry's `changed_paths` from a deliverable's declared `affected_files` — the paths MUST be git-sourced by the caller, and git must be the one to WRITE them: `git diff-tree --no-commit-id --name-only -r --root -z --output={file} {commit_sha}` for an ordinary commit, and its FIRST-PARENT diff (`git diff --no-renames --name-only -r -z --output={file} {commit_sha}^1 {commit_sha}`) for a merge commit, because `diff-tree` over a merge enumerates nothing. Hand the result to the verb as `--changed-paths-file {file}`. Keep the `-z`: with git's default `core.quotePath` a non-ASCII path comes back quoted on a line-oriented read, and the ledger stores what it is given verbatim. `--output={file}` is what makes the documented procedure followable through a Bash tool that renders a NUL byte as a space — git writes the NUL-separated list straight into the file and the verb reads it, so no reader has to recover a NUL from the shell and re-join a list it cannot see. `git` does not create the directory `{file}` names, so create it first (`mkdir -p` is idempotent; a fresh worktree carries `.plan/local` only). `--no-renames` is what keeps the merge row complete: `git diff` follows rename detection by default, so without it a rename is reported at its destination only and the removed path is lost. `--root` is what makes a repository's FIRST commit enumerate like any other instead of yielding an empty list. The verb stores the supplied list verbatim. The comma-separated `--changed-paths` form remains for a caller whose paths hold neither a comma nor a leading/trailing space; it is LOSSY for those, and supplying both forms is refused.

**Constraints:**
- Strictly comply with all rules from persona-plan-marshall-agent, especially tool usage and workflow step discipline.
- All script output uses TOON format (see `plan-marshall:ref-toon-format` for the full specification).
- The entry-point script (`manage-change-ledger.py`) is invoked only through `python3 .plan/execute-script.py` with the 3-part notation; `_ledger_core.py` is an importable module (underscore-prefixed), consumed via PYTHONPATH, never invoked directly. `compute_worktree_sha` lives in `script-shared` and is imported, not duplicated.

## Storage Location

One ledger file, resolved via `get_tracked_config_dir()` (NOT plan-scoped), so
every writer (including a plan-less orchestrator build) appends to the same file:

```text
<tracked-config-dir>/work/change-ledger.jsonl
```

## Entry Shapes

Every entry carries a `kind` discriminator, a `worktree_sha`, and a
`timestamp_iso` (UTC ISO-8601). Three kinds:

- **`kind=build`** — written by the executor dispatch boundary after every
  build-**executing** invocation that runs to completion. The stamp predicate is
  a **three-way conjunction**, and all three conjuncts must hold: the notation
  must sit under a `build-*` skill, **AND** the dispatched subcommand must be
  the build-executing verb (`run`), **AND** no help spelling may appear anywhere
  in argv. Each conjunct suppresses a different dispatch, so the no-row set is
  the union of three cases: a query subcommand under a `build-*` skill —
  `parse`, `discover`, `coverage-report`, `check-warnings`, `run-config-key`,
  `rewrite-log`, `find-project`, `resolve-test-scope`, `analyze` — writes **no
  row**; neither does a bare `--help` dispatch that carries no subcommand at
  all; and neither does a help probe that *does* carry the `run` verb —
  `run --help` and `run -h` both satisfy the first two conjuncts and are
  suppressed by the third alone. This is load-bearing for the freshness gate
  below: a query and a help probe each exit 0 without building anything, so a
  row stamped for either would read as proof that the current working tree was
  built.

  ⚠ `_is_build_class_notation` implements only **two** of the three conjuncts
  (the `build-*` skill and the `run` verb); the third is `_mentions_help`, a
  separate predicate ANDed with it at the boundary. Reading
  `_is_build_class_notation` alone as "the stamp predicate" therefore states the
  rule one conjunct short and admits `run --help` as a build — see
  [`../extension-api/standards/build-systems-common.md`](../extension-api/standards/build-systems-common.md)
  § "The `kind=build` change-ledger row is the substitute oracle", which states
  the same three-way conjunction, and the discriminator test
  `test/plan-marshall/tools-script-executor/test_build_class_stamp_discriminator.py`
  that pins it.
  Fields: `kind: "build"`,
  `notation`, `plan_id` (str, **never null** — a build dispatched outside any
  plan, including an orchestrator global-tier build, is recorded under the
  `NO_PLAN` sentinel, so every build is attributable to the plan that caused it
  or explicitly to none), `args`, `command_args`, `command`, `duration_seconds`,
  `outcome` (the wrapped-payload fields plus the executor's own
  `--command-args` VALUE — see **`args` vs `command`** below),
  `exit_code` (int, recorded even when non-zero — orthogonal
  diagnostic detail), `status` (the truthful build outcome of record —
  `success` | `error` | `timeout` | `killed` | `unknown` — derived at the
  boundary from the returncode and the wrapper's stdout TOON; a timed-out build
  stamps `status: timeout` despite its exit code 0, a child killed by a POSIX
  signal stamps `status: killed`, and an exit-0 dispatch whose payload carries
  no wrapper-claimable status stamps `status: unknown` rather than a `success`
  nothing substantiates. `killed` arrives by **either** route and both are
  first-hand: the boundary derives it from a negative returncode when the
  dispatched script itself was signalled (the outer kill, where nothing was
  reported), and the wrapper claims it in its own stdout TOON when it reaped a
  signalled build child and survived to say so (the inner kill) — exactly as it
  claims `timeout`. Only `unknown` is **derived-only**: it records the absence
  of the very evidence a claim would be, so a wrapper printing it is not
  believed. Every member other than `success` fails the freshness gate closed),
  `worktree_sha`, `worktree_root` / `worktree_sha_at_dispatch` (a PAIR, present
  only when the writer recorded the tree — see below), `log_file`,
  `timestamp_iso`. `worktree_root` names the tree `worktree_sha` was computed
  against — the one the wrapped build ran in — and `worktree_sha_at_dispatch` is
  that same tree hashed BEFORE the build ran, so a build that rewrote the tree
  under itself carries two differing hashes instead of one green. The pair is
  read by **presence**: a writer that recorded nothing about the tree omits BOTH
  keys (the legacy shape, matched on the completion hash), while a writer that
  tried and could not establish the fact carries the key with `null` (a failed
  capture, refused by the gate). The executor dispatch boundary, which does
  capture the tree, always passes both values explicitly; the `append` verb,
  which never saw a build run, passes neither. A build is NOT a commit, so a
  `kind=build` entry DOES NOT
  carry `commit_sha` or `changed_paths`. The stamp is **tier-agnostic** —
  written at the executor dispatch boundary, it fires identically for an
  inline `per_task` build and for an `orchestrator`-tier build detached via
  the `await-long-running` seam — but ONLY for jobs whose executor process
  survives to the boundary. A job whose whole process tree is killed dies
  BEFORE the boundary runs and stamps nothing at all: **a missing row is
  itself a signal** (no row + zero output bytes is the whole-tree-kill
  signature). On the route that reads this ledger at all, the freshness gate
  matches on `worktree_sha` + `status == success` + the recorded tree identity
  (the root the row names, and its dispatch/completion hash pair), and never
  inspects the tier, the background flag, or the exit code. That route is not the gate's only
  one — a footprint the build/no-build authority rules needs no build is exempted
  before any row is read, and the gate says so with its own status member. The
  contract lives in
  [`../manage-tasks/SKILL.md`](../manage-tasks/SKILL.md) § "Pre-Commit Verify
  Freshness" and is deliberately not restated here.
- **`kind=change`** — written by the commit owners, one row per commit.
  The phase-5 execute loop's Step 10a chain-tail writes a deliverable commit's
  row, the boundary settlement writes one per attributed group, and the
  gate-bearing `workflow-integration-git` `commit` verb writes the row of a
  commit no settlement owns: a `6-finalize` commit unconditionally (only in that
  phase), and a phase-5 hand-back commit when the caller marks it with
  `--record-change` — either way one row, so no commit gets two. Fields:
  `kind: "change"`, `deliverable_id` (or `task_id`; a commit that names no
  manifest step carries the constant `finalize-commit` in `6-finalize` and
  `handback-commit` outside it), `commit_sha`,
  `changed_paths` (the **git-sourced** list, stored verbatim), `worktree_sha`
  (post-commit), `timestamp_iso`.
- **`kind=job`** — written by the `build-server-client` skill's `submit` verb at
  submit time. Fields: `kind: "job"`, `job_id` (the daemon-assigned id),
  `plan_id` (str, **never null** — on the same contract as `kind=build`: a
  plan-less submission carries the `NO_PLAN` sentinel, and the re-attach lookup
  matches on that same value), `fingerprint` (the idempotent-submit digest the daemon
  scheduler keys on), `notation` (the executor notation dispatched),
  `worktree_sha`, `exec_path` / `project_path` (the tree the job builds, so a
  later `wait` — a separate process with no argv of its own — can NAME the tree
  it reports a result for), `timestamp_iso`. Unlike `kind=build` (a completed build
  outcome) this is a **submission** record — the job may still be running — so it
  carries no `exit_code` or `status`. Its purpose is **re-attach**: a rebuilt or
  harness-reaped session reads the most recent `kind=job` row for its plan and
  re-issues `wait` against the recorded `job_id`, recovering the in-flight build
  from plan state alone rather than losing it.

The freshness gate consumes only `kind=build` entries; `kind=change` and
`kind=job` entries make the ledger a complete, reusable record of working-tree
transitions and in-flight build submissions.

### `args` vs `command` — two layers, not one

A `kind=build` row records the invocation at **two distinct layers**, and
neither substitutes for the other:

| Field | Layer | Example |
|-------|-------|---------|
| `args` | The **executor argv** — what the caller handed to `.plan/execute-script.py`, with every `--env` value masked as `NAME=***`. | `run --command-args "verify my-module"` |
| `command` | The **wrapper-resolved command** — what the build wrapper turned that argv into and actually ran. | whatever the project's own wrapper detection produced from that argv: a Maven project records `./mvnw -pl my-module verify`, an npm one `npm run verify --workspace my-module` |

The mapping between them belongs to the wrapper: a build-tool switch or a
routing decision changes `command` while `args` stays byte-identical. That is
why the `command` column above is deliberately not a single literal — pinning
one build tool's form there would illustrate the opposite of what this row
records. A reader asking *"what did the caller request?"* reads `args`; one
asking *"what actually ran?"* reads `command`. Recording only one of the two
makes the other unrecoverable.

`command`, `duration_seconds` (the wrapper's measured build duration) and
`outcome` (the wrapper's whole stdout TOON as a dict, so a reader gets the log
path and per-error rows without re-opening the build log) are all sourced from
that **single stdout parse** at the dispatch boundary. In `outcome` and
`command` the value of every `--env` option is masked as `NAME=***`, and
everything else is as the wrapper reported it. All three are therefore
**optional** and are `null` when the payload was absent or unparseable — a
killed or crashed build still writes its row, with the exit-code-derived
`status` and these three absent. A row appended manually through the `append`
verb likewise carries none of the three: the CLI is the second writer and has
no wrapper payload to report.

## Canonical invocations

The canonical argparse surface for the entry-point script this skill registers:
`manage-change-ledger.py`. The plugin-doctor `missing-canonical-block` rule checks that this section is PRESENT,
matching its heading only — the body is never read; `manage-invocation-invalid` derives
its accept-set from a live `--help` walk rather than from this section. Consuming docs
xref this section by name instead of restating the command inline. See
[`pm-plugin-development:plugin-script-architecture` cross-skill-integration.md](../../../pm-plugin-development/skills/plugin-script-architecture/standards/cross-skill-integration.md) § "Script invocation in documentation".

### manage-change-ledger — worktree-sha

```bash
python3 .plan/execute-script.py plan-marshall:manage-change-ledger:manage-change-ledger worktree-sha \
  [--worktree-root WORKTREE_ROOT]
```

### manage-change-ledger — append (kind=build)

```bash
python3 .plan/execute-script.py plan-marshall:manage-change-ledger:manage-change-ledger append \
  --kind build --notation NOTATION --exit-code EXIT_CODE --status {error|killed|success|timeout|unknown} \
  [--plan-id PLAN_ID] [--args ARGS] [--log-file LOG_FILE] \
  [--worktree-root WORKTREE_ROOT] [--worktree-sha WORKTREE_SHA]
```

### manage-change-ledger — append (kind=change)

```bash
python3 .plan/execute-script.py plan-marshall:manage-change-ledger:manage-change-ledger append \
  --kind change --deliverable-id DELIVERABLE_ID --commit-sha COMMIT_SHA \
  [--changed-paths CHANGED_PATHS] [--changed-paths-file CHANGED_PATHS_FILE] \
  [--task-id TASK_ID] [--worktree-root WORKTREE_ROOT] [--worktree-sha WORKTREE_SHA]
```

`--changed-paths-file` is the lossless form: a file of NUL-separated paths, exactly what `git diff-tree … -z --output={file} {commit_sha}` writes. Use it for anything that must survive a comma, a space, a leading or trailing space, or a non-ASCII byte. `--changed-paths` splits on commas and trims each segment, so it stays for a caller whose paths hold none of those. Supplying both is refused (`invalid_input`), and an unreadable file is refused with `changed_paths_file_unreadable`. **`--changed-paths-file` is a new flag on this verb's argument surface**, so a consumer project must regenerate its executor to dispatch it: the generated `.plan/execute-script.py` validates a dispatch against the argparse surface embedded at generation time and refuses an unknown flag with `invalid_invocation` / `unknown_flag` (see [`extension-api/standards/build-api-reference.md`](../extension-api/standards/build-api-reference.md) § run — the same obligation that standard states for `--canonical`).

### manage-change-ledger — append (kind=job)

```bash
python3 .plan/execute-script.py plan-marshall:manage-change-ledger:manage-change-ledger append \
  --kind job --job-id JOB_ID \
  [--plan-id PLAN_ID] [--fingerprint FINGERPRINT] [--notation NOTATION] \
  [--worktree-root WORKTREE_ROOT] [--worktree-sha WORKTREE_SHA]
```

Persists a daemon-assigned `job_id` at submit time so a rebuilt session can
re-attach to the in-flight build. Written by the `build-server-client` skill's
`submit` verb (which imports `job_record` + `append_entry` from `_ledger_core`
directly); this verb is the equivalent executor surface for tests and manual use.

### manage-change-ledger — query

```bash
python3 .plan/execute-script.py plan-marshall:manage-change-ledger:manage-change-ledger query \
  [--kind build|change|job] [--exit-code EXIT_CODE]
```

### manage-change-ledger — remap

```bash
python3 .plan/execute-script.py plan-marshall:manage-change-ledger:manage-change-ledger remap \
  [--worktree-root WORKTREE_ROOT] [--old-head SHA] \
  [--map OLD:NEW,...] [--map-file PATH] [--emit-map PATH] [--dry-run] \
  [--worktree-sha WORKTREE_SHA]
```

Maps the `kind=change` rows of rewritten commits onto their rewritten
counterparts and **appends** the mapped rows; the original rows are never
edited or removed. A history rewrite (the `sync-baseline` rebase, an amend, a
cherry-pick) gives every replayed commit a new SHA, so every earlier row stops
matching the branch and the 5-execute end-marker guard reports the whole branch
unrecorded. The remap is the repair, and it costs one append per row.

The old-to-new map has two sources:

- **Explicit** — `--map` (`old:new` pairs, comma-separated) or `--map-file`
  (the JSON `--emit-map` writes, or lines of `old new` / `old:new` / `old=new`).
  A rewriting step that knows what it did emits this map.
- **Derived** — with no explicit map, the verb resolves each recorded
  `commit_sha`, keeps the rows whose commit is no longer an ancestor of `HEAD`,
  and matches them to the commits they became by **stable `git patch-id`**.
  Patch-id hashes the patch, not the message, so a rebased commit and a
  message-only amend both match. `--old-head` narrows the candidate window to
  commits reachable from HEAD but not from the pre-rewrite head, and drops stale
  rows outside that head (reported in `unmapped`) so a foreign history is never
  offered a counterpart. It does not identify which of the window's commits the
  rewrite replayed, and the window still includes any upstream commits fetched
  with the rebase. A patch-id carried by two candidates is ambiguous and left
  unmapped rather than guessed.

An old commit whose patch changed (a conflict resolved during the rebase) has no
patch-id counterpart: it is reported in `unmapped` rather than guessed at, and
needs the explicit append path. A SHA that does not resolve in the repository is
reported in `unresolved` for the same reason, and an explicit-map key that names
no recorded row is reported in `unmapped` — a typo'd map is never a silent
success. A line of a hand-written map that does not name two SHAs is refused,
not dropped. A source row that already has a mapped row — same `remapped_from`,
`deliverable_id`, sorted `changed_paths` and target commit — is skipped, so
re-running the verb after an interruption appends nothing twice; two rows that
share one old commit (even one deliverable) are distinct records and each maps
once. `--dry-run` reports the map without appending; `--emit-map PATH` writes
the applied map as JSON.

The mapped row preserves the source row's recorded facts (`deliverable_id`,
`changed_paths`, …) and adds `remapped_from` — the row's original `commit_sha` —
so the pair is recoverable from one row.

### manage-change-ledger — classify-outcome

```bash
python3 .plan/execute-script.py plan-marshall:manage-change-ledger:manage-change-ledger classify-outcome \
  --job-status {completed|killed} --output-bytes OUTPUT_BYTES \
  --worktree-sha WORKTREE_SHA
```

The deterministic killed-job classifier — a pure function of three observable
inputs (the harness-reported job status, the byte count of the job's captured
output, and the presence of a matching `kind=build` ledger row, most-recent
first and scoped to the required `--worktree-sha`) returning a fixed
`verdict`. `--worktree-sha` is required: an unscoped cross-check can match a
stale row stamped against a different worktree state and misclassify a killed
job as `success`. Every call site already holds the sha at call time (the
`await-long-running` seam computes it before dispatch).

- `externally_killed` — the job reported `killed`, OR no matching ledger row
  exists AND `--output-bytes 0`, OR the matching row itself carries
  `status: killed`. The no-row case is the **whole-tree-kill signature**:
  the executor died before the dispatch boundary could stamp a row, so the
  missing row plus the 0-byte output IS the kill evidence. The killed-row
  case is the **child-kill signature**, and a row reaches it by either of two
  routes: the executor survived and stamped `killed` from the negative
  returncode of a signalled build **script**, or the build script survived a
  signalled build **child** and claimed `status: killed` in its own stdout TOON,
  which the boundary carries through. Both are first-hand observations of a
  reaped child, so both land on the same verdict. The returned TOON's
  `display_detail`/`message` render "externally killed — not flaky, do not
  blind-retry" — the call site MUST NOT re-dispatch the identical command as
  a retry.
- `timeout` — a matching row carries `status: timeout` (a clean timeout is
  never classified as a kill).
- `error` — a matching row carries `status: error`: the build **ran to
  completion and reported failures**. It is a verdict, not a non-finish, and it
  is deliberately kept apart from `undecidable`: the remedy is to read the
  reported failures, never to re-dispatch. The `message` names the row's
  `notation` and `exit_code` always, and its `log_file` **only when the row
  recorded one** — `--log-file` is optional on `append --kind build`, so a
  `status: error` row carrying no log is legitimate, and a message asserting
  "the reported failures are in that log" on such a row would name a log that
  was never written. The no-log form says no `log_file` was recorded and directs
  the caller to re-run the named notation instead. `display_detail` carries the
  bounded one-line summary and is chosen alongside the message, so the two
  cannot disagree about whether a log exists.
- `success` — a matching row carries `status: success`.
- `undecidable` — anything else, which includes a matching row carrying
  `status: unknown`. That row records an outcome the dispatch boundary could
  not determine, so it supports no verdict of its own and must not be read as
  either a kill or a success. `undecidable` means **no decisive signal was
  found** — it never means "a failure was reported". A reported failure has its
  own `error` arm above; folding it in here would present a verdict that WAS
  read as one nobody could read, which is the same absence-as-measurement
  confusion the `unknown` status exists to prevent.

The classifier reads the ledger through `_ledger_core.read_entries` — never a
re-implemented JSONL read.

## Shared Core (`scripts/_ledger_core.py`)

The deterministic core exposes the single read/write/construct surface every
consumer imports via PYTHONPATH:

```python
from _ledger_core import (
    resolve_ledger_path,
    append_entry,
    read_entries,
    build_record,
    change_record,
    job_record,
    commit_ancestry,
    parse_sha_map_text,
    remap_change_rows,
    remap_record,
    resolve_commit,
)
```

- `resolve_ledger_path()` — `get_tracked_config_dir() / 'work' / 'change-ledger.jsonl'` (NOT plan-scoped).
- `append_entry(record)` — append exactly one `json.dumps(record) + '\n'` line. Pure-append; no read-modify-write.
- `read_entries()` — parse the JSONL line-by-line, skip malformed lines, return `[]` when absent. The library reader the gate imports directly.
- `read_entries_strict()` — the reader whose answer rests on one row among many (a build verdict, a freshness check): skip blank lines only, and raise `LedgerReadError` on a malformed line, a non-object line, an `OSError` or a non-UTF-8 byte. An absent ledger is still `[]`.
- `read_entries_recovering()` — the reader for a caller that recovers the NEWEST row (the build client's re-attach path): a malformed INTERIOR line is skipped because a valid row after it is necessarily newer, while a malformed or torn FINAL line still raises `LedgerReadError` because it may BE the newest row. A torn tail is never answered as a prefix.
- `build_record(...)` / `change_record(...)` / `job_record(...)` — constructors that stamp `kind`, `worktree_sha`, `timestamp_iso` and the kind-specific fields, so every writer and the CLI produce identically-shaped entries. `build_record` keeps the invocation layers apart (`args` = executor argv, `command_args` = the single `--command-args` element, `command` = wrapper-resolved command) and carries the wrapper-reported `duration_seconds` / `outcome`; those optional fields are keyword-only with a `None` default, so a writer with no wrapper payload states nothing about them. It also carries the tree identity the freshness gate matches on — `worktree_root` and `worktree_sha_at_dispatch` — whose keywords default to a sentinel that OMITS the key: a writer that recorded nothing about the tree emits neither key (the legacy shape), and only a writer that passes an explicit `None` records the failed capture the gate refuses. `change_record` stores the caller-supplied `changed_paths` verbatim — it does NOT compute changed paths. `job_record` persists a submit-time `job_id` (+ `fingerprint` / `notation` / `exec_path` / `project_path`) for build re-attach and for naming the tree a `wait` reports on.
- `remap_change_rows(...)` — the rewrite-remap: derive or consume an old-to-new map, then append one `remap_record` per affected row. Returns `remap_count`, `mappings`, `unmapped` / `unresolved` and the ledger path. Idempotent at the `(remapped_from, commit_sha)` pair level, so a repeated run appends nothing.
- `remap_record(...)` — the mapped-row constructor: copies the source row's recorded facts and stamps `commit_sha` / `worktree_sha` / `timestamp_iso` / `remapped_from`.
- `parse_sha_map_text(...)` — parse the map from JSON (`--emit-map` output) or lines of `old new` / `old:new` / `old=new`; a line that does not name two SHAs is refused rather than dropped, so a typo cannot read as a clean no-op.
- `commit_ancestry(...)` / `resolve_commit(...)` — the git primitives the derivation and the 5-execute guard share, so no consumer re-implements the ancestry or rev-parse check. `commit_ancestry` is tri-state: `True`/`False` are git's answers, `None` means git could not answer and must never be read as proof that a commit is stale.


## Integration

| Producer / Consumer | Direction | Notation |
|---------------------|-----------|----------|
| `tools-script-executor` dispatch boundary | produces | imports `build_record` + `append_entry`; writes the `kind=build` row after every build-executing dispatch |
| `phase-5-execute` Step 10a chain-tail | produces | `append --kind change` after each per-deliverable commit |
| `workflow-integration-git` `commit` verb | produces | appends the `kind=change` row of a commit no settlement owns — a `6-finalize` commit always, a phase-5 hand-back commit when marked with `--record-change` — with its `changed_paths` from `git diff-tree` against that commit (a merge commit's from its first-parent diff) and its `deliverable_id` from `--step`, the constant `finalize-commit`, or the constant `handback-commit` |
| `phase-6-finalize` `sync-baseline` | produces | `remap` after a rebase rewrote the branch's SHAs (emit the map, then consume it) |
| `manage-status` 5-execute boundary | reports (never writes) | carries one ready-to-run per-SHA `append` invocation for every unrecorded commit, and the `remap` invocation beside it when the ledger shows a rewrite, in its `execute_commits_unrecorded` refusal; appends nothing itself |
| `build-server-client` `submit` verb | produces | imports `job_record` + `append_entry`; writes `kind=job` at submit time for re-attach |
| `build-server-client` `wait` re-attach | consumes | imports `read_entries_recovering`; reads the latest `kind=job` for the plan to recover `job_id`, skipping a malformed interior line but refusing a torn tail |
| `manage-tasks:pre-commit-verify-freshness` gate | consumes | imports `read_entries` + `compute_worktree_sha`; scans `kind=build` by `status == success` + `worktree_sha`, splits the matches on the row's recorded tree identity (`worktree_root`, and `worktree_sha_at_dispatch` against `worktree_sha`), then cross-checks each surviving row's `notation` against the project's architecture-resolved build notations. This is the gate's ledger-reading route only — an exempted footprint returns before the scan and consumes no entry at all |
| `plan-retrospective:analyze-logs` `summarize_build_ledger` | consumes | imports `read_entries`; keeps `kind=build` rows for one `plan_id` and partitions their `status` into `pass`/`error`/`timeout`/`killed`/`status_unknown` alongside the `duration_seconds` sum |

The two `kind=build` consuming rows have a completeness FLOOR that can be
re-derived rather than trusted — the derivation command and the three spellings
it must cover are stated in
[`../extension-api/standards/build-systems-common.md`](../extension-api/standards/build-systems-common.md)
§ "Re-derive the ledger-reading rows". That derivation intersects a
`read_entries` sweep with a build-kind filter, so it is a floor for those two
rows and never a replacement for this table.

## Related

- `plan-marshall:script-shared` — home of `worktree_sha.compute_worktree_sha` (the single shared freshness primitive) and `triage_helpers` (CLI/error helpers).
- `plan-marshall:manage-locks` — the sibling tracked-config-dir coordination primitive this skill's shape is modeled on.
- `plan-marshall:manage-tasks` — owner of the `pre-commit-verify-freshness` gate that consumes the ledger.
- `plan-marshall:ref-code-quality` — the TOCTOU / check-then-act mitigation menu the pure-append shape deliberately avoids.
