# Condense Verb Workflow

Workflow doc for the `condense` verb: keep `epic.md` forward-facing by preserving the full narrative
verbatim as `history.md` and writing a digest of what is still live. It is a rare, judgement-led pass;
it also runs the archive sweep and the compaction check. The ledger-compaction contract this verb's
Phase C calls is owned by
[`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger-Compaction Stage](../../persona-plan-orchestrator/standards/orchestration-model.md#ledger-compaction-stage);
the settled-relocation judgement and its discriminator are owned by
[§ Cleanup Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#cleanup-contract)
and implemented by [`cleanup.md`](cleanup.md) Phase B. This doc implements the verb and xrefs those
statements rather than restating them. When this doc and the standard disagree, the standard wins.

**This is its own verb, not a `cleanup` Phase B mode — and the reason is the operator's question,
answered.** `cleanup` REVIEWS the corpus and applies corrections in place; `condense` MOVES the
narrative out of `epic.md` and writes a new one from digests. A review that silently replaced its
subject would be unreviewable, so `condense` is a router entry of its own and `cleanup` points at it
for a section too large to retype.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY
notation, not only `manage-*` — is stated once in
[`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md);
it is not restated here.

## Inputs

| Parameter | Required | Description |
|-----------|:--------:|-------------|
| `slug` | Yes | Epic slug of an existing epic. |

## Dispatch

Per the [Dispatch Decision Rule](../../persona-plan-orchestrator/standards/orchestration-model.md#dispatch-decision-rule),
this verb names which sub-steps are dispatchable and which are not; it does not restate the three
tests, the safety constraints, or the fall-back clause.

- **Dispatchable** — Phase A's section classification and digest draft: ONE read-only envelope that
  iterates internally over the four narrative sections (`## Queue annotations`, `## Decisions`,
  `## Open Defects`, `## Watches`), never one envelope per section. The vehicle is
  `execution-context-{level}` under the S1 read-only instruction, and the dispatch level is
  config-resolved via `manage-config effort resolve-target --role orchestrator.analyze --plan-id none --caller plan-marshall:persona-plan-orchestrator --workflow plan-marshall:plan-orchestrator/standards/condense-leaf.md`
  (the four facts are not optional decoration: `--workflow` is what makes the resolve seam emit the
  `[DISPATCH]` line and its paired decision-log record). The leaf loads
  [`../standards/condense-leaf.md`](../standards/condense-leaf.md), which carries the classification
  method, the absolute read-only limits and the shape its rows take; that document is the leaf's ONLY
  instruction document, because this verb document also owns the verb's own file moves and ledger
  mutations, and would otherwise hand a read-only leaf steps it must never run. Return shape:
  `sections[N]{heading,entry_count,live_count,closed_count,unclassified_count,unreadable,digest}` — one
  row per section, where `digest` is the drafted forward-facing summary, each of its entries names the
  `history.md` line range it stands in for, `unclassified_count` carries the entries whose state the
  leaf could not establish, and `unreadable` marks a section the leaf could not read at all. The
  orchestrator holds a section with `unreadable: true` or a partition that does not close (it writes
  nothing over it) and performs every other write itself: the leaf writes nothing and never moves,
  appends or edits a file. The orchestrator performs every resulting write itself: the classification
  and the digest are a PROPOSAL, and the leaf has no write path. `## Decisions` is one of the four
  sections the leaf classifies, and its
  `digest` is deliberately NOT written — that section is preserved verbatim (see Step 3 item 5).
- **Inline-only** — the `git mv` snapshot, the `history.md` header write, the digest spot check, the
  new `epic.md` write, Phase B, and Phase C. Each fails **write-freedom** (they write the ledger) or
  **fork-freedom** (the digest's "still live" call is the judgement this verb exists to make).

## Workflow

### Step 1: Push the orchestrator terminal title

Per the [Terminal-Title Repaint Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#terminal-title-repaint-contract),
push the `Orchestrator-{SlugName}` title through the platform-runtime seam before the verb's first
read:

```bash
python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime session push-title-token \
  --store orchestrator --slug {slug}
```

**Resolve the epic tree.** Ask the store seam where this epic lives and which checkout holds the
store, and keep `epic_dir` and `store_checkout` from the payload for every later step — every direct
file-tool call on a ledger document addresses `{epic_dir}/…` and every ledger `git add` / `git commit`
runs as `git -C {store_checkout}` (see the
[direct-file-write carve-out](../../persona-plan-orchestrator/standards/orchestration-model.md#direct-file-write-carve-out)):

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator resolve-path \
  --slug {slug}
```

### Step 2: Preconditions — a condense that would lose unreconciled work is refused

Read the epic's header and queue:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read \
  --plan-id {slug} --store orchestrator
```

Two preconditions bind, and neither is negotiable:

1. **The epic phase is `orchestrating`.** A `closed` epic is the frozen audit record: `close` already
   wrote `history.md` from the terminal ledger, and a condense over it would rewrite a freeze as a
   digest. Report `refused_closed` and stop. An unreadable phase is `indeterminate`, never "not
   closed".
2. **Every shipped row carries `pr` and `landing`.** A `shipped`/`landed` row missing either is an
   unreconciled landing, and a digest of its section would preserve an unfinished account as if it
   were settled. Name every such row and stop.

A row that closed without shipping (`superseded`, `transferred`, `retired`, `resolved`) owes no
result links — it never had a PR or a landing record — so it is not a precondition failure.

### Step 3 (Phase A): Snapshot `epic.md` into `history.md`

1. **Move the file, not its bytes.** `git -C {store_checkout} mv {epic_dir}/epic.md {epic_dir}/history.md` where
   `history.md` does not exist. When it already exists (an epic that closed once and was reopened, or
   one that ran `cleanup` Phase B), APPEND instead: `condense` never overwrites a verbatim record.
   The move stages as a rename, so the full narrative reaches the index as a relocation rather than
   as a deletion beside an addition. Either arm opens a GENERATION block (item 3's recovery rules use
   its two markers), so an interrupted snapshot is repairable by the next run.
   ⛔ **A second condense must not append a digest to the verbatim record.** Before this step, test
   `{epic_dir}/epic.md` for the marker written by item 5 (`<!-- condensed: history.md -->`). The
   marker's presence means Phase A already ran for this narrative: report `snapshot: none`, skip
   Step 3's writes entirely, and continue at Phase B. The marker is what makes the verb idempotent —
   without it, a rerun appends the digest-form `epic.md` to `history.md`, which is the one thing the
   snapshot exists to prevent.
   **A partially completed snapshot is recoverable, and the completion signal lives in `history.md`, not in `epic.md`'s absence.** Every snapshot is written as a GENERATION block: the first line appended is `<!-- condense-generation: {N} -->` (N = one more than the highest generation marker present) and the last is `<!-- end-condense-generation: {N} -->`. **Close the block in the SAME write as the snapshot**: the end marker is the last line of item 1's append, not a later step's, so item 2's header step always runs over a CLOSED generation and the two orderings cannot contradict. A rerun reads `history.md` and acts on what it finds:
   - **a generation whose end marker is missing** — the append was interrupted: truncate `history.md` at that generation's start marker (the torn FINAL block is discarded, nothing before it is touched) and snapshot again as the same N. This is the ONLY truncation the verb performs and the only exception to `history.md`'s append-only rule: nothing preceded by a cited line range is removed, so every cited range keeps its position;
   - **a generation whose end marker is missing AND `epic.md` absent** — the MOVE path's `git mv` already renamed the source, and the interrupted append is the tail of the moved narrative itself. Do NOT truncate and do not attempt a snapshot: there is no source left to snapshot from. Report the state (`snapshot: interrupted-move`) with the generation number and the last `history.md` line written, and stop. The operator has exactly two acts, and a restore MUST reconcile the moved copy first or the next run duplicates the narrative: (a) complete the end marker by hand over the moved block and continue at item 2 — the move already delivered the narrative; or (b) to restore instead, truncate `history.md` at this generation's START marker FIRST (removing the partly-moved copy), then `git -C {store_checkout} restore {epic_dir}/epic.md`; the next run then snapshots the restored file once;
   - **every generation closed and `epic.md` carrying the snapshot marker** — Phase A is complete: report `snapshot: none` and continue at Phase B;
   - **every generation closed and `epic.md` present WITHOUT the snapshot marker** — item 5 was interrupted: the snapshot IS complete, so do not append again; apply item 2's header if the file's first line is still the epic title, then continue at item 3 with the digest write;
   - **every generation closed, `epic.md` absent** — the MOVE path's `git mv` landed and item 5 has not run: the snapshot is complete; apply the header to `history.md`, then continue at item 3.
   Never move or append `epic.md` a second time on the strength of its mere presence.
   **The reset is an explicit operator act, and it is deliberately not automatic.** An epic that keeps
   growing after a condense needs a second pass: the operator removes the marker line from
   `{epic_dir}/epic.md` first, and the next run snapshots the current file as a NEW generation appended
   below the previous one. The verb cannot decide that itself, because nothing in the tree distinguishes
   "narrative that accrued after the snapshot" from "the digest this verb wrote" — and guessing wrong
   re-pollutes the record it exists to keep clean. Report `snapshot: none` with the reset named when the
   marker is present, so the operator is never left guessing why nothing moved.
2. **Replace line 1 with a one-line header, and only line 1 — after the generation is closed.** `{epic_dir}/epic.md`'s first line is the epic
   title; `{epic_dir}/history.md` carries a line that says what the file is (the verbatim record of the epic's
   narrative, kept append-only, cited by `history.md:START-END`) while occupying the SAME line
   position. On the MOVE path that is `history.md`'s line 1; on the APPEND path the appended generation
   carries its own title line where the snapshot begins, and the previous generation's header stays
   where it is — the new generation is never inserted above it. No cited line moves, so a digest's
   `history.md:{start}-{end}` cited before the snapshot still names the same text; the one exception is
   the recovery rule above, which discards a torn FINAL generation block and leaves every line before it,
   cited or not, in place. ⛔ **This step runs in the recovery path too** — an interrupted item 5 leaves `epic.md` absent and `history.md`'s first line still the epic title, so the header is applied before classification resumes.
3. **Classify and digest.** Dispatch the Phase A envelope (see [Dispatch](#dispatch)) or, for a small
   `epic.md`, classify inline. For each of the four narrative sections it returns a digest plus, per
   entry, the line range in `history.md` the digest stands in for; the `## Decisions` draft is
   discarded by item 5's preserve-verbatim rule. An entry is **live** when its
   subject is open — a running or staged plan's residue, a defect with no positive account of what
   closed it, a watch still armed — and **closed** otherwise. The judgement is conservative in one
   direction only: an entry whose subject you cannot establish as closed is LIVE, because a digest
   that drops live work is the failure this verb exists to avoid.
4. **Spot-check at least three digests against `{epic_dir}/history.md`.** Open the claimed line range and read
   it. A digest whose range does not hold what the digest says is corrected before it is written;
   a spot check you skipped is reported as skipped, never as passed.
5. **Write the new `{epic_dir}/epic.md`.** Keep the title line and `## Vision`; for each section write its
   digest, and cite the source range for each entry as `history.md:{start}-{end}`. `## Decisions` is
   preserved verbatim — it is curated judgement with no derivable source — so it moves through the
   snapshot and is NOT re-digested: its digest is discarded and the original section text is carried
   over unchanged. The annotation zone (`## Queue annotations`) is a working
   surface, not narrative: its LIVE entries stay in `{epic_dir}/epic.md`, and only the closed ones are digested.
   **A section the leaf marks `unreadable: true`, and any section whose partition does not close
   (`entry_count != live_count + closed_count + unclassified_count`), is HELD, never written.** Its
   original text is carried over verbatim and the run reports the held section; writing the leaf's
   zero-count error note over the section would replace narrative nobody read with a sentence about
   the failure.
   **Every other `##` heading is carried too.** The four classified sections are the ones the digest
   covers, not the whole population: enumerate the ACTUAL `##` headings of the snapshot (an
   epic-specific `## Lesson Sweeps` is an ordinary case) and carry each unclassified section VERBATIM
   into the new `epic.md`, citing its `history.md` range. A section outside the four is never dropped —
   the snapshot is the permanent record, but the forward-facing file still has to hold the section a
   reader works from.
   **The generation was closed at the END of item 1's append**, so this step does NOT append the end
   marker — the block is the snapshot and the close travelled with it. Verify the end marker is present
   (an open generation here means the item-1 append was torn: take that branch's recovery rule, never
   append a second marker over narrative the close already holds), then write `{epic_dir}/epic.md`.
   The order is what makes an interruption decidable — an unclosed generation means "the snapshot
   append was interrupted", a closed one with no `epic.md` marker means "item 5 was interrupted", and a
   rerun can tell them apart.
   Finish the digest file with the snapshot marker line `<!-- condensed: history.md -->`, which is what a rerun checks before it touches `history.md` again.

### Step 4 (Phase B): Sweep the terminal plans no landing reached

The per-landing archive step is `analyze`'s last reconciliation act, so a healthy ledger carries
nothing to sweep. This phase is the catch-up for a backlog, and it is a DRY RUN first:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator archive-plan \
  --slug {slug} --sweep
```

Read the report. It names what it WOULD move, every plan it refuses BY NAME with its reason
(`shipped_unstamped`, `landing_message_pending`, `half_archived`, `ambiguous_spec`,
`archive_unlistable`, `archive_conflict`, `move_failed`, `row_unreadable`, `inbox_unreadable`), and
every row that stays live. Present the refusals to the operator — a
`shipped_unstamped` row is an unreconciled landing, and a `landing_message_pending` row is a message
still waiting for its drain — and only then apply:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator archive-plan \
  --slug {slug} --sweep --apply
```

The apply is the same decision over the same inputs, so its moved set reconciles with the dry run's.
A sweep over a long backlog moves many paths at once; review the resulting land before it is landed.

### Step 5 (Phase C): Compact, log, anchor, regenerate

1. Run the ledger-compaction stage — the SAME stage `cleanup` Phase B calls, never a second
   implementation:

   ```bash
   python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator compact \
     --slug {slug}
   ```

   A `violated` invariant is acted on here (a `relocated_pointer_reachable: violated` means a pointer
   names a heading `history.md` or `settled.md` does not carry — fix the pointer or the heading and
   re-run); an `indeterminate` one is unobservable, never a failure.
2. **Record the decision.** One `manage-logging decision --store orchestrator` line naming what
   Phase A digested (per section: entries, live, closed), the spot check, and what Phase B moved and
   refused.
3. **Write the resume anchor** through `manage-status update-field --field resume_anchor`, then
   regenerate the view. START HERE renders the anchor, so the anchor file and `queue-view.md` are
   committed together as `git -C {store_checkout}`.

## Idempotence

A second `condense` immediately after the first is a no-op, and the mechanism is the snapshot marker:
`epic.md` carries `<!-- condensed: history.md -->`, so Phase A sees it, reports `snapshot: none` and
writes nothing — in particular it never appends the digest-form `epic.md` to `history.md`. A LATER
condense (after the epic has grown again) is licensed by removing that marker line, which is the
operator's act; the new run appends the current `epic.md` below the previous generation. Phase B's
sweep finds no terminal row, and Phase C's compact writes nothing (`view_written: false`). The verb
never deletes narrative: every line of the old `epic.md` is in `history.md` — on the MOVE path except
its FIRST line, which the snapshot replaces in place with the one-line header; on the APPEND path that
line is carried as the generation's own title — and every digest cites the range it stands in for.

## Output

```toon
status: success | error
display_detail: "condense {slug}: {L} live entries kept, {C} closed digested, {M} plans archived"
slug: {slug}
phase_before: {phase}
snapshot: moved | appended | none
history_lines_added: {N}
sections[S]{heading,entry_count,live_count,closed_count,cited_range}:
  Decisions,12,3,9,preserved_verbatim
  Open Defects,60,4,56,history.md:120-188
spot_check: {checked count} checked, {failed count} corrected, {skipped count} skipped
sweep_dry_run: {M} would move, {K} refused
sweep_applied: {M} moved, {K} refused
compaction_view_written: true | false
compaction_invariants[I]{invariant,verdict,evidence,population}:
  relocated_pointer_reachable,ok,"every relocation pointer resolves to a heading of the file it names","3 relocation pointer(s) in epic.md across 1 target file(s)"
resume_anchor: "{next action}"
```

`display_detail` is ≤80 chars, ASCII, no trailing period. Each digest's `cited_range` is the range the
new `epic.md` names, and the `## Decisions` row carries `preserved_verbatim` there because that
section is carried over unchanged rather than digested — so a reader can follow any other entry back
to the verbatim text and knows where `## Decisions` went (nowhere: it stayed).
