# Handle-Open Verb Workflow

Workflow doc for the `handle-open` verb: walk every open defect, watch and question the epic carries, decide the items the orchestrator is confident about, and put the rest to the operator one item per turn in plain text. The binding contract — the closed subject set, the confidence cap, the threshold semantics, the bounded decision acts and their prohibitions, the plain-text presentation and the reporting rule — is owned by [`persona-plan-orchestrator/standards/orchestration-model.md` § Handle-Open Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#handle-open-contract); this doc implements it and xrefs those statements rather than restating them. When this doc and the standard disagree, the standard wins.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Inputs

| Parameter | Required | Description |
|-----------|:--------:|-------------|
| `slug` | Yes | Epic slug of an existing epic. |
| `threshold` | No | Integer `0` to `100`, overriding `orchestrator.decision_confidence_threshold` for THIS run. |

## Dispatch

Per the [Dispatch Decision Rule](../../persona-plan-orchestrator/standards/orchestration-model.md#dispatch-decision-rule), this verb names which sub-steps are dispatchable and which are not; it does not restate the three tests, the safety constraints, or the fall-back clause.

- **Dispatchable** — the per-item analysis of Step 4, and it is ONE envelope that iterates internally over the whole inventory, never one envelope per item. The vehicle is `execution-context-{level}` under the S1 read-only instruction, and the dispatch level is config-resolved via `manage-config effort resolve-target --role orchestrator.analyze --plan-id none --caller plan-marshall:persona-plan-orchestrator --workflow plan-marshall:plan-orchestrator/standards/handle-open-leaf.md` (the four facts are not optional decoration: `--workflow` is what makes the resolve seam emit the `[DISPATCH]` line and its paired decision-log record). The leaf loads [`../standards/handle-open-leaf.md`](../standards/handle-open-leaf.md), which carries the analysis method, the absolute read-only limits and the shape its rows take; that document is the leaf's ONLY instruction document, because this verb document also serves the operator-facing walk and would hand a leaf write steps it must never run. Return shape: `proposals[N]{number,kind,source,recommendation,alternatives,evidence,unchecked}` — one row per inventoried item, where `alternatives` is the numbered proposal list, `evidence` is the `file:line` material the leaf actually read, and `unchecked` names every claim the leaf did NOT verify. The orchestrator consumes the return as data: the confidence, the decision, every ledger write and every operator turn stay inline.
- **Inline-only** — Steps 1-3, Step 5's confidence assignment, Step 6's decisions and every write they make, Step 7's operator turns, and Step 8's log, anchor write, view regeneration and ledger commit at `{store_checkout}`.

## Workflow

### Step 1: Push the terminal title and resolve the epic tree

Per the [Terminal-Title Repaint Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#terminal-title-repaint-contract), push the `Orchestrator-{SlugName}` title through the platform-runtime seam before the verb's first read:

```bash
python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime session push-title-token \
  --store orchestrator --slug {slug}
```

**Resolve the epic tree.** Ask the store seam where this epic lives and which checkout holds the store, and keep `epic_dir` and `store_checkout` from the payload for every later step — every direct file-tool call on a ledger document addresses `{epic_dir}/…` and every ledger `git add` / `git commit` runs as `git -C {store_checkout}` (see the [direct-file-write carve-out](../../persona-plan-orchestrator/standards/orchestration-model.md#direct-file-write-carve-out)):

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator resolve-path \
  --slug {slug}
```

An epic whose tree does not resolve is an error, not an empty inventory: report it and stop.

### Step 2: Resolve the effective threshold

Take the per-run `threshold` argument when it was supplied, else read the knob:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config orchestrator get \
  --field decision_confidence_threshold
```

Carry the source of the resolved value — `argument`, `knob`, `unset default`, or `fail_closed` when the fail-closed reading below applied — into the report, so a reader sees where the number came from. Apply the contract's fail-closed reading: a threshold that cannot be read, or an argument that is not an integer `0` to `100`, resolves to `100` for the run and the report says so. This doc states no threshold value of its own and no default for the knob — the seeded default lives in `DEFAULT_ORCHESTRATOR` and is not restated here.

### Step 3: Inventory the four sources and number the items

Read the ledger documents directly — the [direct-file-write carve-out](../../persona-plan-orchestrator/standards/orchestration-model.md#carve-outs) permits the reads — and enumerate the closed subject set the contract defines: the `## Open Defects` entries, the `## Watches` entries, the open operator questions, and the unowned residue carried by those entries. The residue source is counted from the inventory entries that carry it, never by reading a landings directory of its own. Number every item in one run sequence and record, per item, its kind, its source and the pointer the rest of the run re-finds it by.

Publish each source's population, and each kind's, before analysing anything. A source that holds nothing reports zero with its population; a source that could not be read is NAMED and its counts are `unknown`, never `0` — the two are different lines, and a report that collapses them is the failure the contract's Reporting rule exists for.

### Step 4: Analyse every item

Dispatch the single analysis envelope named under [Dispatch](#dispatch), or, for a small inventory, analyse inline. It loads [`../standards/handle-open-leaf.md`](../standards/handle-open-leaf.md) — the leaf's read-only analysis document, kept apart from this verb document so a leaf is never handed this verb's write steps and operator walk. Per item, the analysis returns a recommendation, the numbered alternatives, the evidence it read, and the claims it did NOT check.

The envelope iterates over the whole inventory. A second envelope for the same run is not this verb's shape; when the return is empty, incomplete, or missing an item, analyse that item inline rather than re-dispatching.

### Step 5: Verify inline and assign the confidence

Re-read every load-bearing point of the analysis at `file:line` in this run, and run the existing check before saying a fix is possible. Then assign the item's confidence under the [§ Handle-Open Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#handle-open-contract)'s confidence cap; that rule is stated there and nowhere here. A leaf's number is never copied as the confidence.

### Step 6: Decide every item above the threshold

For each item the contract's threshold rule decides, apply one of the contract's bounded decision acts and record it: log the decision through `manage-logging --store orchestrator`, write the `## Decisions` entry, and mark the item in place with a pointer to that record. An item whose analysis is changed by another item's decision is re-analysed — and its confidence reassigned — before it is either decided or presented: a decision here can leave a below-threshold item's recommendation stale for Step 7, and re-analysis before the DECISION alone would not catch that. Decisions are applied in item-number order. A decision that invalidates one recorded before it does not reopen that one: the item stays decided and is never re-decided in the same run, and the invalidation is recorded as a Watch naming both items — the four-act contract has no reopen act.

The eight prohibitions hold here and need no restatement to bind, but this step names them so the checklist is complete: this verb NEVER **stages a plan**, NEVER **emits a command**, NEVER **transitions a queue row**, NEVER **edits the spec of a running row**, NEVER **relocates settled narrative**, NEVER **lands**, NEVER **retires an item without a positive account** of what closed it, and NEVER **records a plan-consequence decision without naming the follow-up**. A decision whose consequence is a plan is recorded as decided with that follow-up named, and the staging stays an act the operator words.

### Step 7: Present the remaining items one per turn

Present every item at or below the threshold in plain text, one item per turn, most consequential first: the analysis, the numbered proposals, the one marked recommended with its confidence and the reason, and a final "leave it open" proposal. Wait for the operator's answer before the next item. This verb never surfaces an item through the question tool — the plain-text, one-per-turn shape is the contract's, and a tool card cannot carry the analysis.

**Record the answer, and record it as the answer it was.** A chosen proposal is decided: log it, write the `## Decisions` entry, and mark the item in place exactly as Step 6 records a decision. "Leave it open", "stop" and "skip" are NOT decisions — record the outcome without the decided marker and without retiring the item, so it stays open and is eligible for the next run's inventory; the report names it as presented-and-open.

**An answer can invalidate the analysis of items not yet presented.** When the operator's answer changes another item's premise — a fact, a constraint, a priority — re-analyse that item before presenting it, by the same rule Step 6 applies to an autonomous decision. Presenting a recommendation the answer just invalidated is the failure this sentence exists to prevent.

### Step 8: Log, rewrite the anchor, regenerate the view, commit the ledger

**A row this run's decision retired ends with the archive call.** The verb never transitions a queue row itself — the retirement's staging and transition stay acts the operator words — but once that transition is recorded, the pair is archived so the live surface stays current:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator archive-plan \
  --slug {slug} --plan-id {plan_id}
```

Read its report and name the move in the decision line. A refusal (`live_row`, `shipped_unstamped`, `landing_message_pending`, `half_archived`, `ambiguous_spec`, `archive_unlistable`, `archive_conflict`, `move_failed`, `row_unreadable`, `inbox_unreadable`) is recorded with its reason and never worked around by hand. A `--restore` additionally reports `already_live` for a pair already back in the live queue.

Log the run's summary and write the resume anchor:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging decision \
  --plan-id {slug} --level INFO --message "{handle-open: {D} decided, {P} presented, {U} unreadable sources}" --store orchestrator
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status update-field \
  --plan-id {slug} --field resume_anchor --value "{next action}" --store orchestrator
```

The anchor write REPLACES the whole value, and the anchor is one of this verb's own inventory sources — an unanswered `OPERATOR DECISIONS` question lives there. So BUILD the replacement FROM the current anchor: read it first, carry every unresolved question and every other clause that still holds into the new value, and change only what this run settled. Never hand the seam a bare "{next action}" over an anchor that still carries open questions: the write cannot tell a settled question from a lost one.

After writing it, check the written value with a word-diff against the value that was there BEFORE the write — an unresolved question or a standing clause that disappeared is visible in that diff and nowhere else, and a loss found there is restored before the view is regenerated. Then regenerate the view:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator regenerate-view \
  --slug {slug}
```

Commit the ledger paths as `git -C {store_checkout}`. This is never a land: the verb opens no pull request and pushes no ledger branch.

### Step 9: Report

Emit the report described under [Output](#output). The contract's Reporting rule is the authority for what every count and every decided item must carry; this step adds only the emission instruction. Every declined or unanswered item is named rather than dropped.

## Idempotence

**Each DECISION is keyed by the item and its in-place decided marker.** An item already marked decided, with its `## Decisions` entry on record, is not decided again and is not presented again: a second run over an unchanged ledger decides nothing new, presents no already-decided item, and reports the same item as `already_decided`. An item whose marker is missing is treated as open — the marker, not the memory of a previous run, is the record. **An item the operator left open, skipped or stopped carries no decided marker**, so the next run re-presents it rather than reporting it as settled; presenting an item is not deciding it, and the marker is where the two are told apart.

## Output

```toon
status: success | error
display_detail: "handle-open {slug}: {D} decided, {P} presented, {U} unreadable"
slug: {slug}
threshold: {N}
threshold_source: argument | knob | unset default | fail_closed
sources[S]{source,state,population,items}:
  open_defects,read,2,2
  watches,read,2,2
  operator_questions,unreadable,unknown,unknown
  landing_residue,read,1,1
kinds[K]{kind,state,population,items}:
  defect,read,2,2
  watch,read,2,2
  question,unreadable,unknown,unknown
  candidate,read,1,1
decided[D]{number,kind,source,confidence,threshold,decided_by,decision,evidence}:
  2,defect,open_defects,96,{threshold},orchestrator,"retired on positive account: {commit}","{file}:{line}"
presented[P]{number,kind,source,confidence,proposal_count,recommended,answer,decided_by}:
  3,watch,watches,72,3,"proposal 2","leave it open",operator
  4,watch,watches,61,2,"proposal 1","proposal 1",operator
  5,candidate,landing_residue,55,2,"proposal 1","stop",operator
already_decided[A]{number,kind,source,marker}:
  1,defect,open_defects,"## Decisions entry"
unreadable[U]{source,reason}:
  operator_questions,"the OPERATOR DECISIONS block in resume_anchor.md could not be read"
resume_anchor: "{next action}"
```

`display_detail` is ≤80 chars, ASCII, no trailing period.

`sources[]` and `kinds[]` are the two populations every later count is computed over, and both carry the SAME `state` vocabulary: a row that holds nothing is `read` with population `0`, and a row whose source could not be read is `unreadable` with `unknown` counts — never `0`, because a count nobody measured is not a measured zero. Every unreadable SOURCE is named in `unreadable[]` with its reason, and a kind whose source is unreadable carries that same `state`. The example therefore shows a `question` kind as `unreadable/unknown` while its source is unreadable, and a `candidate` row as `read` from the residue the inventory entries carry. `decided_by` is `orchestrator` for a decision the verb made and `operator` for one the operator's answer settled, so the two are never conflated. `decided[]` names, per item, the confidence it earned, the threshold it was decided against, the act performed and the evidence the verification read. `presented[]` names the operator's answer per item, including `leave it open` and `stop`/`skip`. `already_decided[]` and `unreadable[]` are **required fields, never omitted**: a run that decided nothing new and read every source emits them empty rather than dropping them, because an absent key is indistinguishable from a check that never ran.
