# Large-File Task Split

**Purpose**: Codify the phase-4-plan rule that splits a task whose edit target is a very large file into method (code) or region (documentation / configuration) batches, and name the execute-phase failure that results when that split is missing. The rule exists because a single envelope cannot hold a whole-file edit over a file large enough to exceed the context budget: an observed task over a file of about 10,000 lines exhausted two envelopes and closed no task, and the failure surfaced as an opaque budget error rather than a named cause.

This standard is the **single source of truth for the threshold**: the other documents that apply the rule — [`cost-sizing.md`](cost-sizing.md) and [`../../phase-5-execute/standards/recovery.md`](../../phase-5-execute/standards/recovery.md) — cross-reference the threshold section below and never repeat the number.

## The rule

Phase-4-plan applies the split at task-creation time, for every task that **writes** a target file larger than the threshold. A *write target* is a file a task step names with a content-writing intent (`write-new` or `write-replace`); a file the task only reads is a reference, and a `delete` target is removed whole so it cannot be region-batched — neither is split by this rule.

When a task's write target is a large file, the planner MUST NOT persist the task as one whole-file edit. It MUST partition the task's edits into **batches by method** (source code) or **by region** (documentation, configuration and any file without method structure), and create each batch as a task of its own:

1. **Disjoint regions.** Every batch declares the region it owns, and no two batches of the same file declare overlapping regions. The union of the batches' regions MUST cover every region the unsplit task would have edited — a batch set that misses a region is an incomplete split, not a smaller task.
2. **One task per batch.** Each batch is persisted as its own task with the profile and skill set the unsplit task would have carried, and with its `steps[]` naming the write targets it covers and the intent the unsplit task declared.
3. **Same-file batches are ordered.** Batches of one file mutate a single shared file, and a batch that lands shifts the line ranges after it, so each batch after the first declares `depends_on` on the batch before it. Only batches of different files carry no such edge and may be scheduled and executed in parallel. A batch may also wait on a change in another file when each side builds on its own; a change whose correctness spans files (a rename and its callers in other files) is not a dependency between batches — it is ONE batch naming every file it must change together.
4. **Each batch closes something.** A batch boundary is valid only when the repository is green on its own after that batch: every batch's verification is scoped to the build of the files it names (compile, test, lint, or the documentation check the project runs), so a completed batch leaves a verified, committable state and an envelope always closes at least one task. A change that cannot pass verification on its own — a rename and its call sites, a definition and the sections that immediately use it — belongs to ONE batch, across files when the change spans files; splitting it would produce a commit that does not build. Two stated exceptions keep this rule from over-merging or from rejecting planned work:
   - **Planned-failure implementation batch.** An implementation batch whose verification fails exactly in the way a downstream `module_testing` task is scoped to fix satisfies this rule through the planned-failure exception of [`breaking-refactor-task-split.md`](breaking-refactor-task-split.md) § (c) when that exception's three boundary conditions hold; the batch is green for this rule and the test-contract task carries the fix.
   - **Oversized single method.** When one method's own edit exceeds what one envelope can hold, split it at statement-block boundaries inside the method; the batch that completes the method carries the verification, because a half-edited method cannot compile, and the intermediate batches are not independently green.
5. **The split is recorded, not inferred.** The region partition lives in each batch's task `description` (see the declaration shape below), never only in the planner's reasoning, so an executor or reviewer can check coverage against the union without re-measuring the file.

A task whose unsplit edit would touch exactly one method or region still declares that region: its batch set has one member and it remains a single task, but the declared region makes the size visible. The split changes task granularity only; it adds no runtime check to the phase-5 task runner.

### When the rule does not fire

- **Read-only targets.** A file the task only reads does not trigger the split — reading a large file does not produce a large diff.
- **New files.** A `write-new` target that does not yet exist has no line count to measure; it is split only if the file being written is itself expected to exceed the threshold, in which case the planner declares the planned regions in advance.
- **A file at or below the threshold.** No split is required; the ordinary 1:N task creation flow applies.

## Threshold

A write target is **large** when its current content exceeds **2,000 lines** at planning time. This section is the single source of the number: no other document repeats it.

The value is calibrated on two facts. First, the observed failure: a task over a file of about 10,000 lines exhausted two envelopes and closed no task, so the threshold must sit well below the failure size. Second, the repository's own largest files: its biggest script is roughly 11,900 lines (`marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`) — itself close to the observed failure size — followed by roughly 5,400 (`marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`), 5,000 (`marketplace/bundles/plan-marshall/skills/manage-metrics/scripts/manage-metrics.py`), 4,600 (`marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/git-workflow.py`) and 4,400 (`marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/manage-execution-manifest.py`), with its largest skill document roughly 2,600 (`marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md`). A 2,000-line threshold sits below that top cluster and far below the largest script, so it flags the files whose whole-file edit genuinely cannot fit one envelope while leaving ordinary component files on the normal flow.

If a later observation refutes the value — a split file still exhausting an envelope, or the threshold flagging ordinary work — the number is re-settled here, in this section only, and every cross-reference picks up the new value without an edit.

## How the planner measures the file

At task-creation time, before composing the task record, the planner counts the write target's current lines. The architecture inventory is path-only and carries no line counts ([`../../manage-architecture/standards/architecture-persistence.md`](../../manage-architecture/standards/architecture-persistence.md)), so the count comes from the file itself:

```bash
wc -l {target_path}
```

`wc -l` is a count-only call: it loads no line of the file into context, and it is not one of the content-reading commands the project's shell rule names. It counts newline-terminated lines, so a file whose last line carries no trailing newline reports one fewer than its visible line numbers. The comparison uses the `wc -l` convention: when the read fallback reports a final unterminated line, subtract that line before comparing, so both methods agree at the threshold. Where a count-only shell call is unavailable in the reading agent's tool policy, read the file through to its end and take the last line number the read reports; that loads the file's content, so use it only when the shell call is not an option. The measured count is compared with the threshold above; a `write-new` target with no file on disk is measured against its planned content, and its planned regions are declared as described in the next section.

## Region declaration shape

Every batch carries one region line per target in its task `description`, in this exact shape:

```text
region: {path} lines {start}-{end} — {members}; batch {k}/{n}
```

- `{path}` is the write target, exactly as it appears in the batch's `steps[]`.
- `lines {start}-{end}` is the batch's inclusive line range in the file as measured at planning time; it is coverage metadata, because an ordered batch edits the file and shifts the ranges after it. For a `write-new` target, it is the planned range in the file being written.
- `{members}` names what the range owns — and is the execution anchor, because it survives the edits that move the line numbers: the method signatures for source code (`applyDiscount(), refundOrder()`), or the section headings for documentation and configuration (`"## Threshold", "## Region declaration shape"`).
- `batch {k}/{n}` states the batch's position and the total batch count for the split it belongs to, so completeness and disjointness are checkable from the descriptions alone.

Example for a source file split into three ordered batches:

```text
region: src/main/java/com/example/Engine.java lines 120-260 — applyDiscount(), refundOrder(); batch 1/3
region: src/main/java/com/example/Engine.java lines 261-410 — recalculateTotals(); batch 2/3
region: src/main/java/com/example/Engine.java lines 411-540 — renderSummary(), exportReport(); batch 3/3
```

Batches 2 and 3 declare `depends_on` on the batch before them (same-file order); where the later methods also reuse a helper the preceding batch introduces, that order is mandatory rather than incidental. Example for a documentation file split into two batches:

```text
region: standards/recovery.md lines 1-120 — "Symptom: ...", "Solution: ..."; batch 1/2
region: standards/recovery.md lines 121-260 — "When this works", "Why prefer this ..."; batch 2/2
```

## Cross-references

- [`../SKILL.md`](../SKILL.md) Step 6 — the task-creation step that applies this rule and links this document.
- [`cost-sizing.md`](cost-sizing.md) § "Consultation contract" — the cost rubric treats a large-file task by this split rule first; the mechanical size score is not the only signal for such a task.
- [`../../phase-5-execute/standards/recovery.md`](../../phase-5-execute/standards/recovery.md) § "Symptom: a task over a large file exhausts its envelope (`partial_envelope`)" — the execute-phase recovery that classifies the failure as `partial_envelope` and applies the batch remedy.
- [`breaking-refactor-task-split.md`](breaking-refactor-task-split.md) — the sibling split standard for breaking refactors; it partitions a deliverable by implementation / test-contract role, a different axis from this file-size partition, and the two compose (a batch of a breaking refactor still follows that standard's task pair).
