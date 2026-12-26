# Findings JSONL Format

Storage format specifications for plan-level findings, phase-scoped Q-Gate findings, and assessments.

## Storage Layout

All finding-related JSONL files live under a single subdirectory:

```text
.plan/local/plans/{plan_id}/artifacts/findings/
├── {type}.jsonl             # one file per finding type (bug, improvement, sonar-issue, …)
├── qgate-{phase}.jsonl      # per-phase Q-Gate findings
├── assessments.jsonl        # component assessments
└── sonar-scan-summary.jsonl # producer-written verified-scan attestation (NOT a finding store)
```

| File | Scope | Purpose |
|------|-------|---------|
| `findings/{type}.jsonl` | Plan | Per-type plan findings — one file per value of the `type` field |
| `findings/qgate-{phase}.jsonl` | Phase | Per-phase verification findings, not promotable |
| `findings/assessments.jsonl` | Plan | Component assessments (certainty/confidence) |
| `findings/sonar-scan-summary.jsonl` | Plan | Producer-written verified-scan attestation rows — NOT managed by the `manage-findings` add/resolve verbs (see [Producer-Written Attestation Files](#producer-written-attestation-files)) |
| `findings/.{store}.jsonl.lock` | Store | Advisory lock sidecar beside every store file (dot-prefixed, holds no data): each append and rewrite holds it, so a reader that rewrites cannot truncate a row another process appended between its read and its write. A rewrite publishes through a sibling temp file and an atomic replace, so a concurrent reader sees the old file or the new one — never a truncated middle. The enumerated store file sets never read either dot-file |

### Per-Type Splitting

Plan-scoped findings are stored split per type rather than in a single combined file. Each finding type listed in the type taxonomy below has its own JSONL file in the `findings/` subdirectory:

- `findings/bug.jsonl`
- `findings/improvement.jsonl`
- `findings/anti-pattern.jsonl`
- `findings/triage.jsonl`
- `findings/tip.jsonl`
- `findings/insight.jsonl`
- `findings/best-practice.jsonl`
- `findings/build-error.jsonl`
- `findings/test-failure.jsonl`
- `findings/lint-issue.jsonl`
- `findings/sonar-issue.jsonl`
- `findings/arch-constraint.jsonl`
- `findings/pr-comment.jsonl`
- `findings/pr-comment-overflow.jsonl`

Files are created lazily — a per-type file only exists once a finding of that type has been added.

The `query` command merges across all per-type files in canonical type order before applying filters. The `get`, `resolve`, and `promote` commands locate the owning per-type file by scanning the directory for the requested `hash_id`.

## Plan Finding Record

Each line in a `findings/{type}.jsonl` file is a JSON object:

```json
{
  "hash_id": "a3f2c1",
  "timestamp": "2026-03-27T10:00:00Z",
  "type": "bug",
  "title": "Null check missing in validation",
  "detail": "The validate() method does not check for null input",
  "severity": "warning",
  "resolution": "pending",
  "file_path": "src/main/java/Validator.java",
  "line": 42,
  "component": "jwt-validator",
  "module": "cui-jwt",
  "rule": "NP_NULL_ON_SOME_PATH",
  "promoted": false,
  "promoted_to": null
}
```

### Required Fields

| Field | Type | Description |
|-------|------|-------------|
| `hash_id` | string | 6-character hex hash (auto-generated, see Hash ID Generation) |
| `timestamp` | string | ISO 8601 UTC (auto-generated on add) |
| `type` | string | One of: `bug`, `improvement`, `anti-pattern`, `triage`, `tip`, `insight`, `best-practice`, `build-error`, `test-failure`, `lint-issue`, `sonar-issue`, `arch-constraint`, `pr-comment`, `pr-comment-overflow`. Types mapping to lesson categories: `bug`, `improvement`, `anti-pattern` (direct promotion); `arch-constraint` (reinforce-on-recurrence lifecycle, not direct promotion) — see `manage-lessons/standards/file-format.md` |
| `title` | string | Short description of the finding |
| `detail` | string | Full description with context |
| `severity` | string | `error`, `warning`, or `info` (default: `warning`) |
| `resolution` | string | `pending`, `fixed`, `suppressed`, `accepted`, `taken_into_account`, or `rejected` |

### Optional Fields

| Field | Type | Description |
|-------|------|-------------|
| `file_path` | string | Relative path to affected file |
| `line` | int | Line number in affected file |
| `component` | string | Component identifier |
| `module` | string | Module name |
| `rule` | string | Rule identifier (e.g., linter rule, Sonar rule) |
| `author` | string | Reviewer/comment-author login (e.g. coderabbitai, sourcery-ai) — indexed/queryable; primary attribution field for pr-comment findings |
| `kind` | string | pr-comment structure discriminator: inline / review_body / issue_comment — indexed/queryable; drives the actionable-vs-meta classification in the review retrospective |
| `reviewed_commit_sha` | string | PR HEAD SHA at the time the comment was ingested — the commit the reviewer bot saw; indexed/queryable, used to detect when HEAD has advanced past the last reviewed commit and a re-review is owed |
| `bot_kind` | string | Reviewer-bot identity derived from `author`, checked at write time against the registry-derived `BOT_KINDS` set (one entry per `automatic-review/standards/{bot_kind}.md`) — indexed/queryable; distinct from `kind` (which describes comment structure), this identifies WHICH bot reviewed and keys the re-review strategy registry. See **The write-time `bot_kind` guard** below for what that check rejects and what it admits |

| `fix_task_number` | int | Number of the fix task that owns the fix of a `fixed` finding. Written by `resolve --resolution fixed --task-number N`. Absent (or `null`) on a `fixed` finding whose fix was applied inline, and on every finding that is not `fixed` |
| `fix_commit_sha` | string | The commit the fix of a `fixed` finding landed in, lower-cased, 7 to 40 hexadecimal characters. Written by `stamp-fix-commit`. Absent (or `null`) until it is stamped. See **The fix stamp** below |
| `occurrence_count` | int | How many identical detections ONE finding represents. Written by a producer that groups identical issues (the shared build auto-store) as the group's size — at least 1. A `deduplicate` fold-in adds the re-detected group's size onto the existing record's count, so the figure is the total across runs. Distinct from `reobserved_count`, which counts cross-call re-detections of an unchanged record |
| `suppressed_count` | int | How many issues a producer's own bound did NOT store one-for-one. Written on the ONE summary finding a capped build auto-store files (rule `findings-cap`), so a suppressed issue is never silent |
| `suppressed_types` | array of string | The finding types the `suppressed_count` figure covers. The cap summary's own `type` is a single inherited component; this is what the reconciler reads to clear the summary only when a run was entitled to clear EVERY component |
| `dedup_key` | string | A producer's full, un-truncated identity for the record. When present it is the `deduplicate` fold identity; the displayed `title` is truncated and two distinct failures can collide inside it |

For `pr-comment` findings, the queryable `author`, `kind`, `reviewed_commit_sha`, and `bot_kind` fields are the source of truth for reviewer identity, comment structure, and re-review matching; the author/kind lines written into the `detail` blob are retained for human readability only. `bot_kind` (the reviewer's identity) is distinct from `kind` (the comment's structure), and `reviewed_commit_sha` together with `bot_kind` are indexed/queryable so the re-review mechanism can match a reviewer to the commit it last saw.

#### The write-time `bot_kind` guard

`add_finding`'s check has two halves, and stating only the first reads as "always validated":

- It **REJECTS** a value that is present but not in the recognized set — a misspelled or de-registered identity never enters the store through the `add` verb.
- It **ADMITS** an absent value. That is deliberate, not a gap left to close later: an absent `bot_kind` is the correct recorded state both for an unattributed human comment and for the pipeline's own posted comments, and both must stay ingestible as findings. Rejecting them at write time would discard legitimate `pr-comment` records outright.

Both halves describe the **record**, not the `add` call — and the guard and the writer share one truthiness predicate to keep the two scopes from diverging: the value is validated `if bot_kind`, and stored `if bot_kind`. An empty value is therefore neither validated nor written, and lands in the ADMITS half by producing exactly the absent-`bot_kind` record that half describes as correct. Read at CALL level a third case appears to go unaccounted for — an empty `--bot-kind` argument is supplied, is not a recognized identity, and draws no error. Read at record level, which is the scope that governs what the store holds and what every reader downstream sees, there is no such case: no reachable state puts an unrecognized `bot_kind` on a record unvalidated.

**Admissibility for preference learning is decided at aggregation, not here.** Whether a finding may seed a durable preference is a separate question with a separate answer, and this guard neither asks nor settles it — the two must not be read as one check. The rule, and why it is shaped the way it is, live in [`../../phase-6-finalize/standards/disposition-to-hint-routing.md`](../../phase-6-finalize/standards/disposition-to-hint-routing.md) § "(e) Authorship admissibility"; the argument is not restated here.

### `raw_input` quarantine namespace + ingestion promotion

Every producer that files untrusted external free-text (a PR-comment body, a Sonar issue message, a build/lint diagnostic) writes that free-text into a quarantined **`raw_input.{field}`** sub-object rather than directly into the clean top-level fields:

```json
{
  "hash_id": "a3f2c1",
  "type": "pr-comment",
  "title": "Review comment on Validator.java",
  "resolution": "pending",
  "raw_input": {
    "body": "…untrusted reviewer comment text (capped; head and tail kept, middle elided)…"
  }
}
```

- **Per-field byte cap.** Each `raw_input.{field}` value is UTF-8 capped at `plan.finding_raw_input_max_bytes` (default 64 KiB — see [`manage-config/standards/data-model.md`](../../manage-config/standards/data-model.md)). An overflowing value keeps its HEAD and its TAIL and its middle is replaced by an elision marker naming how many characters were removed, so a long review body keeps its conclusion; a cap too small for a head+tail pair keeps the head plus a `[truncated]` marker. The cap is threaded in via `manage-findings ... --raw-input-max-bytes`.
- **Ingestion promotion → top-level.** A single batched `manage-findings ingest` pass runs the deterministic `validate_struct` validator over every pending finding's `raw_input.{field}` values and promotes only the `status: success` clamped output into the clean top-level field of the same name (`title` / `detail` / `message` / `body`). A validator rejection resolves the finding instead of promoting. The `raw_input.*` sub-object is left in place, un-ingested, for audit.
- **A promoted value that was cut says so on its own record.** The validator keeps the head and the tail of an over-cap string and marks the removed middle in the value itself (see [`untrusted-ingestion` output-schema rules](../../untrusted-ingestion/standards/output-schema-rules.md)). Ingest copies that fact onto the finding as trusted, producer-computed fields: `truncated: true`, `original_length` (the longest cut field's pre-clamp length), and `truncated_fields` (each cut field's original length). A finding that has never been cut carries none of the three keys. When a stored cut is replaced by text that fits, the keys remain in a CLEARED state (`truncated: false`, `original_length: 0`, `truncated_fields: {}`): the store merges and never deletes, so key PRESENCE alone is never a cut claim — read `truncated`. Each promotion rebuilds the map per field: a field it cuts gets its length, a field it replaces with a fitting value loses its entry, and a field it does not mention keeps its entry, so a pass that cuts `summary` while a cut `body` remains reports both. The pass summary's `clamped[]` names the finding's `hash_id` beside each clamp, so a reader can find WHICH finding was cut rather than only that something was.
- **Containment invariant.** `raw_input.*` = un-ingested untrusted quarantine; top-level = clean-by-construction. Triage reads the promoted **top-level** fields only, never `raw_input.*` — reading the quarantine re-opens the prompt-injection surface the ingestion boundary closes. The invariant is statically enforced by the plugin-doctor `triage-reads-top-level-only` rule. See [`untrusted-ingestion/SKILL.md`](../../untrusted-ingestion/SKILL.md) and [`findings-pipeline.md`](../../ref-workflow-architecture/standards/findings-pipeline.md).

### Resolution semantics

The `resolution` field carries six values. `pending` is the initial state; the other five represent ways a finding has been *addressed*. Only `pending` contributes to the `pending_findings_blocking_count` invariant that gates phase boundaries (see [`findings-pipeline.md`](../../ref-workflow-architecture/standards/findings-pipeline.md) § Per-phase blocking partition) — every non-`pending` value, including `rejected`, is excluded from the blocking count.

| Resolution | Meaning | Effect on source tree | Recorded detail |
|------------|---------|------------------------|------------------|
| `pending` | The finding has been added but not yet triaged. Blocks the next guarded phase boundary. | None | Auto-populated on `add`. |
| `fixed` | A fix-task was created (or the change was applied inline) and the next verification cycle will re-evaluate the finding. The underlying problem is being removed. | Source change (in this run or a follow-up) | `resolution_detail` names the fix-task id or the inline change. `fix_task_number` and `fix_commit_sha` record the owning task and the commit — see **The fix stamp** below. |
| `suppressed` | An inline annotation has been added at the finding's location with a documented rationale. The underlying behaviour stays; the linter/Sonar/reviewer is told to stop flagging it for the stated reason. | Inline annotation (`// NOSONAR …`, `# noqa: …`, language-specific) plus rationale comment | `resolution_detail` carries the rationale text. |
| `accepted` | The finding is acknowledged and the disposition is to leave the code as-is. No annotation; no source change. The rationale lives only in the finding record. | None | `resolution_detail` carries the rationale text. |
| `taken_into_account` | The finding informed a higher-order change rather than producing a direct fix or suppression — typically a Q-Gate finding that drove an outline restructure, a phasing-rationale block, or a scope adjustment. Closest in spirit to "noted and absorbed." | Indirect — the higher-order change is the response | `resolution_detail` names the higher-order change (e.g. the section added to `solution_outline.md`). |
| `rejected` | The validity-verification ([ext-point-verify](../../extension-api/standards/ext-point-verify.md)) stage refuted the finding as invalid / a false positive. No source change; the finding is terminal and non-blocking (does not contribute to `pending_findings_blocking_count`) and never reaches triage. | None | `resolution_detail` carries the refutation rationale. |

The five addressed values are not interchangeable. `fixed` removes the problem; `suppressed` and `accepted` document a decision to keep it; `taken_into_account` records that the feedback shaped something other than a direct fix; `rejected` records that the finding was never a real defect (set by the verify stage, distinct from `accepted`, which keeps a real finding as-is). The triage workflow ([`plan-marshall/workflow/triage.md`](../../plan-marshall/workflow/triage.md)) and the per-domain `ext-triage-{domain}` standards (under each domain bundle) decide which value applies in each case; `rejected` is set earlier, by the verify pre-stage, before triage runs.

### The fix stamp

A `fixed` resolution is recorded when the fix is decided, which is before the fix exists as a commit. Two optional fields say how far the fix has come:

```json
{
  "hash_id": "a3f2c1",
  "type": "pr-comment",
  "resolution": "fixed",
  "resolution_detail": "Tracked by fix task TASK-7.",
  "fix_task_number": 7,
  "fix_commit_sha": "4d6738e2d96150706cda6b682109336c5c0c383b"
}
```

- `fix_task_number` is set by `resolve` when the fix is a task. A `fixed` finding without it is an inline fix.
- `fix_commit_sha` is set by `stamp-fix-commit`, by fix task or by finding. The store does not check that the commit is on the pull request; the reader does.
- A changed resolution clears `fix_commit_sha`, and clears `fix_task_number` too — except on a reopen: the plan-scoped store's `deduplicate` opt-in returns a re-detected failure's `fixed` record to `pending` carrying its owning `fix_task_number` forward, so a pending recurrence still reads as owned. A re-resolve to `fixed` under a different fix task stores the new task number.
- A re-resolve of a `fixed` finding to `fixed` that names no task changes neither field: a task-owned fix keeps its `fix_task_number` and its `fix_commit_sha`.
- Stamping again replaces `fix_commit_sha`.

The `resolution_detail` of a `fixed` finding is written before the commit exists, so it must be a statement that is true at that time. A reader that transmits the reply adds the commit id itself.

### Promotion Fields

| Field | Type | Description |
|-------|------|-------------|
| `promoted` | bool | Whether this finding has been promoted (default: `false`) |
| `promoted_to` | string/null | Target identifier: `architecture` or lesson hash_id |

### Promotion Mapping

Finding types promote to specific targets:

| Finding Type | Promotion Target | Lesson Category |
|-------------|-----------------|-----------------|
| `bug` | manage-lessons | `bug` |
| `improvement` | manage-lessons | `improvement` |
| `anti-pattern` | manage-lessons | `anti-pattern` |
| `triage` | manage-lessons | `bug` (triaged) |
| `tip` | manage-architecture (enrich) | N/A |
| `insight` | manage-architecture (enrich) | N/A |
| `best-practice` | manage-architecture (enrich) | N/A |
| `build-error` | Not promotable | N/A |
| `test-failure` | Not promotable | N/A |
| `lint-issue` | Not promotable | N/A |
| `sonar-issue` | Not promotable | N/A |
| `arch-constraint` | Not promotable (recurring violations feed lessons; see below) | N/A |
| `pr-comment` | Not promotable | N/A |
| `pr-comment-overflow` | Not promotable | N/A |

### `pr-comment-overflow`

`pr-comment-overflow` is the bookkeeping type that carries unprocessed `pr-comment` IDs from a budget-exhausted `automated-review` iteration to the next one. It is filed by `automated-review` (see [`automatic-review`](../../automatic-review/SKILL.md) § Overflow handling) when the per-iteration triage budget is nearly exhausted before all `pr-comment` findings have been processed.

| Field | Expected shape |
|-------|----------------|
| `title` | `Triage budget exhausted: {N} pr-comment finding(s) deferred` |
| `severity` | `warning` (overflow does not block the boundary; it defers work to the next iteration) |
| `detail` | Comma-separated list of `pr-comment` `hash_id` values that were enqueued but not resolved this iteration. The list is machine-readable; the next iteration's overflow consumer parses it to know which comments to prioritise. |
| `resolution` | `pending` until every comment named in `detail` has been individually resolved (FIX / SUPPRESS / ACCEPT) in a subsequent `automated-review` iteration; then `fixed`. |

**Resolution semantics**: an overflow finding resolves once the next `automated-review` iteration has processed every comment listed in its `detail` (each individual comment goes through the standard FIX / SUPPRESS / ACCEPT path; the overflow finding itself is the umbrella). If a subsequent iteration cannot finish the deferred queue either, a fresh `pr-comment-overflow` finding is filed for the still-unprocessed remainder — the original overflow finding is `resolved` with `--resolution fixed` once its specific comments are processed; the new overflow is a separate record.

The type is non-promotable: it is operational bookkeeping, not a long-lived knowledge artefact. The blocking partition (see [`findings-pipeline.md`](../../ref-workflow-architecture/standards/findings-pipeline.md) § Per-phase blocking partition) does NOT include `pr-comment-overflow` — the overflow finding deliberately does not block the `6-finalize` boundary because the deferred work is handled by the dispatcher's `loop_back` re-entry rather than by gating the phase boundary.

### `arch-constraint`

`arch-constraint` is the finding type emitted by the `default:verify:arch-gate` verify-step (see [`extension-api/standards/ext-point-build-verify-step.md`](../../extension-api/standards/ext-point-build-verify-step.md) § Domain-Appended Verify Steps). The arch-gate producer runs a domain's native architectural-constraint tool (ArchUnit / import-linter / dependency-cruiser) as a read-only structural-boundary gate and parses each structural-boundary violation into an `arch-constraint` finding, which flows to the domain's `ext-triage-{domain}` skill through the same producer → store → triage pattern as `lint-issue` / `sonar-issue`.

| Field | Expected shape |
|-------|----------------|
| `title` | The violated rule's human-readable summary (e.g. `Layer 'service' must not depend on 'web'`). |
| `severity` | `error` for a hard boundary violation; `warning` for an advisory contract. |
| `file_path` / `line` | The offending source location reported by the native tool, when available. |
| `rule` | The rule identity (the tool's rule name / contract id). This is the dedup key the lessons machinery uses to reinforce one recurring-violation lesson rather than allocate one per instance. |

The type is **not promotable** through the finding-promotion path. Recurring arch-constraint violations feed the `arch-constraint` lesson type (rule-identity dedup, retire-on-quiet / reinforce-on-recurrence lifecycle) via the lessons housekeeping machinery — see `manage-lessons/standards/file-format.md` — which is a separate channel from finding promotion. The per-finding triage disposition (FIX / SUPPRESS / ACCEPT) is decided by the owning `ext-triage-{domain}` skill.

## Q-Gate Finding Record

Each line in `findings/qgate-{phase}.jsonl` is a JSON object:

```json
{
  "hash_id": "b4e3d2",
  "timestamp": "2026-03-27T10:05:00Z",
  "type": "build-error",
  "title": "Compilation failure in module cui-jwt",
  "detail": "Cannot find symbol: class JwtValidator",
  "severity": "error",
  "resolution": "pending",
  "source": "qgate",
  "iteration": 1,
  "file_path": "src/main/java/JwtService.java",
  "component": "cui-jwt"
}
```

### Additional Q-Gate Fields

| Field | Type | Description |
|-------|------|-------------|
| `source` | string | `qgate` (automated verification) or `user_review` (user feedback) |
| `iteration` | int | Verification cycle number (1 = first build attempt, 2 = after fixes) |
| `content_discriminator` | string | 6-char stable hash over (`detail`, `file_path`, `rule`) folded into the dedup key (see [Deduplication](#deduplication)) |
| `history` | array | Prior resolution snapshots, appended by the fixed-only `--reopen` opt-in AND by an observation that re-arms a loop-back round's rule-keyed `taken_into_account` record — each entry carries the overridden `resolution`, `resolution_detail`, `resolution_timestamp` and `timestamp` |
| `reobserved_count` | int | How many times an unchanged re-emission re-detected this record while its resolution was kept |
| `resolution_source` | string \| null | Absent or `null` on an operator decision; `rule` on a loop-back round's rule-keyed `taken_into_account` resolution. Only a `taken_into_account` record carrying `rule` is re-armed by an observation; a pre-marker record (no field) and an operator Hold are `kept` |

Neither `history` nor `reobserved_count` is Q-Gate-only: a plan-scoped record gets both from `add`'s `deduplicate` opt-in (see [Deduplication](#deduplication)), whose `history` entries carry `resolution`, `resolution_detail` and `timestamp` — a plan-scoped record has no `resolution_timestamp`.

Q-Gate findings do NOT have `promoted`/`promoted_to` fields — they are not promotable.

## Producer-Written Attestation Files

Some files under `artifacts/findings/` are **producer-written attestation files**, not finding stores. They share the directory (so they survive `manage-status archive` exactly like the per-type finding files) but are append-only artifacts a producer script writes directly — they are NOT created, mutated, or resolved through the `manage-findings` `add` / `resolve` / `promote` verbs, carry no `hash_id` / `resolution` / `promoted` fields, and do not participate in the per-phase blocking partition.

| File | Producer | Write contract |
|------|----------|----------------|
| `findings/sonar-scan-summary.jsonl` | `workflow-integration-sonar:sonar fetch_findings` (`sonar.py:_write_scan_summary`) | One attestation row appended per `fetch_findings` run — written **unconditionally**, including when `new_code_issue_count == 0` and on `count_status == undecidable`, so an absent file unambiguously means "not checked" and a `confirmed` zero is a positive on-disk fact. Read at the success gate of [`phase-6-finalize/workflow/sonar-roundtrip.md`](../../phase-6-finalize/workflow/sonar-roundtrip.md). |

### `sonar-scan-summary.jsonl` row schema

Each line is a JSON object written by `sonar.py:_write_scan_summary`. This is a **distinct artifact kind** from `findings/sonar-issue.jsonl` (the latter is a `manage-findings`-managed per-type finding store; this is a producer-written attestation file). The full producer contract — CE-readiness wait, the verified-count + undecidable discriminator, and the consumer success gate — lives in [`workflow-integration-sonar/SKILL.md`](../../workflow-integration-sonar/SKILL.md) § "Scan-Summary Marker (sonar-scan-summary.jsonl)"; do NOT restate it here.

| Field | Type | Always present | Description |
|-------|------|:--------------:|-------------|
| `count_status` | string | yes | `confirmed` (CE settled — and, on a PR-scoped fetch, the analysis is of the counted revision) or `undecidable` (CE timeout, REST/auth failure, a stale analysis, or no reported revision) |
| `new_code_issue_count` | int \| null | yes | Verified PR-scoped new-code total on `confirmed`; `null` on `undecidable` |
| `count_status_reason` | string | no | Human-readable reason; emitted **only** on `undecidable`. Revision reasons are `analysis_revision_unavailable`, `head_revision_unavailable` and `stale_analysis: analysed {sha} != head {sha}`; CE and REST/auth failures carry their own text |
| `pr` | string \| null | yes | PR number the fetch was scoped to (`null` for a non-PR / branch fetch) |
| `project` | string | yes | Sonar project key the fetch enumerated |
| `scanned_sha` | string | yes | Worktree HEAD SHA the scan attests to; `""` when the SHA cannot be resolved |
| `analysis_revision` | string | yes | The SCM revision Sonar reports for the pull request's analysis; `""` when the provider reports none, when the revision read failed, on a CE timeout, and on a non-PR fetch |
| `head_revision` | string | yes | The commit the analysis revision was compared against; `""` when it could not be resolved, before a comparison was reached, and on a non-PR fetch |
| `ts` | string | yes | ISO-8601 UTC timestamp of the fetch |

## Hash ID Generation

Hash IDs are 6-character hex strings generated using `SHA-256(timestamp + random_bytes)[:6]`.

- Algorithm: `hashlib.sha256(f'{utc_iso}{secrets.token_hex(8)}'.encode()).hexdigest()[:6]`
- IDs are unique per record, NOT deterministic from content
- Q-Gate deduplication uses the `(title, content_discriminator)` pair (see below), not the random `hash_id`

## Deduplication

One key per store, each folding an unchanged re-emission into the record it repeats instead of appending a copy.

**Q-Gate store.** When adding a Q-Gate finding, the system dedups on the **`(title, content_discriminator)` pair** — never the title alone. The `content_discriminator` is a stable 6-char hash over (`detail`, `file_path`, `rule`); folding it into the dedup key means a bare `defect_class` title collision alone can NEVER reopen an unrelated already-resolved finding of the same class, while the intended same-defect merge across iterations (same title AND same discriminator) still collapses:

| Existing State | Action | Returned Status |
|----------------|--------|-----------------|
| No record matching BOTH title AND content_discriminator | Create new record | `success` |
| Match (title AND discriminator) with `pending` resolution | No change | `deduplicated` |
| Match (title AND discriminator) with non-pending resolution | Keep resolution, detail and timestamp exactly; record the re-observation as a counter | `kept` |
| Match with `fixed` resolution AND the `--reopen` opt-in | Return to `pending`; move the prior resolution, detail and timestamp into `history` | `reopened` |
| Match with `taken_into_account` carrying `resolution_source: rule` (an observation alone, no flag needed) | Return to `pending`; move the prior resolution, detail and timestamp into `history` | `reopened` |

A `taken_into_account` record an operator Hold wrote, and a pre-marker record with no `resolution_source` at all, are `kept`: the two are indistinguishable by data, which is the fail-closed direction. An operator who needs to re-arm a pre-marker record resolves it `pending` explicitly and files it again.

A same-title finding whose `content_discriminator` differs (a different subject / file / rule) is a DISTINCT record — it never reopens the resolved one. Q-Gate dedup tests must use unique `plan_id`s per test (test-isolation constraint) so stale cross-test data cannot perturb the `(title, discriminator)` match.

**Plan-scoped store.** A plan-scoped `add` folds a re-detected finding into its own record only under the caller's `deduplicate` opt-in (the build auto-store sets it; a plain `add` still appends). The key is `(type, title, file_path)` — the type selects the per-type store file, so the match is scoped to that type. The outcomes mirror the Q-Gate five above: no match appends (`success`); a match still `pending` stands (`deduplicated`); a match resolved under another disposition stands with the re-observation counted (`kept`); a match `fixed` is returned to `pending`, carrying its `fix_task_number` forward and clearing its `fix_commit_sha` (`reopened`), so a recurrence of an owned failure reads as still owned.

## Valid Phases

> Phase names follow the standard 6-phase model. See [manage-contract.md](../../ref-workflow-architecture/standards/manage-contract.md) § Phase Names for the canonical definition.

Q-Gate files are created per phase: `2-refine`, `3-outline`, `4-plan`, `5-execute`, `6-finalize`. Phase `1-init` is excluded — it creates plan infrastructure and has no verification step.
