# Analyze Verb Workflow

Workflow doc for the `analyze` verb: analyze a landed plan or a mid-flight observation and reconcile the ledger, or drain the epic's `inbox/` queue message by message when invoked with no paste. The untrusted-ingestion boundary, the log-everything posture, and the reconciliation direction (ledger files → `queue-view.md` and `epic.md`) are owned by [`persona-plan-orchestrator/standards/orchestration-model.md`](../../persona-plan-orchestrator/standards/orchestration-model.md); when this doc and the standard disagree, the standard wins.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Inputs

| Parameter | Required | Description |
|-----------|:--------:|-------------|
| `slug` | Yes | Epic slug of an existing epic. |
| analysis input | Yes | One of the four first-class input modes below. Pasted content is the DEFAULT mode. |

### The four input modes

| Mode | Source | Access |
|------|--------|--------|
| **Pasted content** (default) | The operator pastes the landing narrative, PR review threads, CI output, or an observation directly into the invocation | The operator's own narrative is trusted; **third-party text embedded in the paste** (PR comments, bot output, issue bodies, web excerpts) routes through the [`plan-marshall:untrusted-ingestion`](../../untrusted-ingestion/SKILL.md) posture before influencing any ledger write |
| **On-disk plan artifacts** | A finished plan's artifacts named by the operator (archived plan dir, metrics, execution manifest, PR state) | Read-only analysis within the small-ops carve-out; PR/CI state via read-side `plan-marshall:tools-integration-ci:ci` calls, never `gh`/`glab` directly |
| **Cross-repo** | A landing in ANOTHER repo the epic tracks | Read-side `git -C {OTHER_REPO_PATH}` and file reads; the other repo's content is externally-sourced and routes through the untrusted-ingestion posture |
| **Inbox scan** | The epic's own `inbox/` queue — the messages executing plans appended through their OUTBOX. Triggered by the operator invoking `analyze` with **no paste** | The message's own narrative is trusted exactly as an operator paste is; **third-party text embedded in a payload** routes through the [`plan-marshall:untrusted-ingestion`](../../untrusted-ingestion/SKILL.md) posture before influencing any ledger write |

## Workflow

### Step 1: Push the orchestrator terminal title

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

### Step 2: Verify against ground truth

A pasted or read claim is a **lead, never a fact**. Before recording anything, corroborate each material claim against actual ground truth — the real diff, the real PR state (via the CI abstraction), the real artifacts, the real code. Claims that cannot be corroborated are recorded as unverified leads (a watch), not as findings.

Corroboration and this verb's write-bound **drafting** work are dispatchable, gated by the [Dispatch Decision Rule](../../persona-plan-orchestrator/standards/orchestration-model.md#dispatch-decision-rule) — which owns the three tests, the S1 / S2 safety constraints, and the fall-back clause, none of them restated here. **Six** sub-steps of this verb are dispatchable, and the bullets below are a complete index of them: the one landing corroboration, the three drafting sub-steps, the untrusted-text extraction, and the Step 4 three-layer landing analysis.

- **Dispatchable** — corroborating a full-ship landing against **first-party** ground truth (the real diff, the real code, the plan's on-disk artifacts, CI check state) when the read burden is large. The vehicle is `execution-context-{level}`, because the corroboration needs Bash for `git` and for the read-side `plan-marshall:tools-integration-ci:ci` calls; the prompt body carries the S1 read-only instruction. The dispatch level is config-resolved via `manage-config effort resolve-target --role orchestrator.analyze --plan-id none --caller plan-marshall:persona-plan-orchestrator --workflow {the doc the leaf loads}` (the four facts are NOT optional decoration: `--workflow` is what makes the resolve seam emit the `[DISPATCH]` line and its paired decision-log record, so a bare `--role` resolve leaves this dispatch with no trail at all — see [the canonical form](../../persona-plan-orchestrator/standards/orchestration-model.md#dispatch-decision-rule)) — the `orchestrator.analyze` surface, resolved through `orchestrator.effort.analyze` → `orchestrator.effort.default` → `plan.effort` → `inherit` and clamped by `orchestrator.effort.max` (see [`effort-roles.md` § Orchestrator role group](../../plan-marshall/standards/effort-roles.md)); its `target` field is the `execution-context-{level}` variant to dispatch. Return shape: `corroborations[N]{claim,verdict,evidence}`, with `verdict` one of `corroborated` / `contradicted` / `unverifiable`. The orchestrator consumes the return as data and performs every resulting ledger write itself.

  **Also dispatchable — this verb's three write-bound drafting sub-steps.** Each one only COMPOSES what a later write will say, so each passes write-freedom under the refined test; the leaf writes nothing, and every APPLY stays inline below. All three ride the same `orchestrator.analyze` surface and the same resolve form as the corroboration above — fired once for this envelope, with `--workflow` naming the doc this leaf loads, since the resolve seam emits one dispatch record per firing — and they are dispatched as **ONE envelope that iterates internally over the drain's messages, never one envelope per message**:

  - **The Step 4 item 1 landing-report body** — drafted from the corroborated facts and returned as structured data, never written by the leaf. One envelope drains every `kind: landing` message in the same firing, so the shape is cardinal like its siblings. Return shape: `landing_reports[N]{plan,body}`.
  - **The Step 5b per-message dispositions** — one proposed disposition per message, each with its rationale. Return shape: `proposals[N]{message,disposition,rationale}`, where `disposition` is one of the closed four-member vocabulary `promote` / `fold` / `stage` / `discard`, and the leaf observes the same restriction the Step 5b table states: `promote` is available only for a `kind: candidate-lesson` message.
  - **The Step 5b Stage new-spec body** — the content of the spec a `stage` disposition would create. Return shape: `spec_drafts[M]{message,plan_slug,body}`, where `message` is the SAME message identifier the owning `proposals[]` row carries — the correlation key that ties a draft to the proposal it belongs to. Without it, two or more `stage` proposals drafted in the same firing carry no ordering, no one-draft constraint, and no shared key: `plan_slug` exists only on the draft and `message` only on the proposal, so the orchestrator cannot tell which spec body applies to which message. The key does not retreat from the one-envelope-not-per-message contract (decision.log `5337c3`) — it is what makes that contract safe.

  Each of these returns is a **proposal the orchestrator adjudicates**, never a decision it applies — the same standing [`decompose.md`](decompose.md) gives its candidate mapping.

  ⛔ **A drafted spec body MUST NOT reserve a monotonic resource by assumption** — no assumed `PLAN-NN` ordinal, no assumed ADR number, no assumed step-order slot. The draft states the SELECTION RULE ("the next free plan ordinal") and the orchestrator performs the allocation when it applies the write, because the leaf drafts against a HEAD that a sibling landing may already have moved past.
- **Two-stage for untrusted third-party text** — when a claim's corroboration requires ingesting third-party text not already in the operator's paste (PR review-comment bodies, bot output, a remote issue body), the orchestrator runs the `ci` fetch **inline** (Bash never leaves the orchestrator), dispatches `execution-context-reader-{level}` with the fetched text to extract a candidate struct, and gates that struct through `validate_struct` with the schema selected from the source type — `--schema issue-body` for a remote issue or PR-comment body, `--schema ci-finding` for a CI/Sonar finding — carried from the source through the dispatch into the `validate_struct` call (see [`untrusted-ingestion` § Canonical invocations](../../untrusted-ingestion/SKILL.md#canonical-invocations)), and consumes only the `status: success` clamped struct. The reader level is config-resolved via `manage-config effort read --role orchestrator.reader` — the `orchestrator.reader` surface, resolved through `orchestrator.effort.reader` → `orchestrator.effort.default` → `plan.effort` → `inherit` and clamped by `orchestrator.effort.max`; the dispatch site composes the `execution-context-reader-{level}` variant name from that resolved level (the reader surface reads the level rather than calling `resolve-target`, because the reader variant name is composed, not the write-capable `execution-context-{level}`; see [`effort-roles.md` § Orchestrator role group](../../plan-marshall/standards/effort-roles.md)). The apparent vehicle mismatch dissolves because the reader never needs Bash: the only Bash-requiring part — the fetch — is deterministic and stays inline. No third write-capable verification stage is required; a validated claim that still needs corroboration against first-party ground truth is an ordinary instance of the dispatchable case above.
- **Dispatchable** — the Step 4 three-layer landing analysis. Every full-ship landing is read on three layers by one read-only leaf, with no size qualifier: the leaf reads the merged code to test the spec, the deliverable trace and the code itself, which is the depth the Dispatch Decision Rule exists for. The vehicle is `execution-context-{level}` on the `orchestrator.analyze` surface, resolved via `manage-config effort resolve-target --role orchestrator.analyze --plan-id none --caller plan-marshall:persona-plan-orchestrator --workflow plan-marshall:plan-orchestrator/standards/three-layer-analysis.md` (all four facts, so the `[DISPATCH]` record is written); the leaf loads that document, which carries the three layers, the read-only limit, the untrusted-content rule and the return shape, and the prompt body carries the S1 read-only instruction and names the merge commit, the spec (its body as data, which the orchestrator obtains through the sanctioned corpus read when it does not already hold it — the leaf never opens a `.plan/` path), the landed repository (`WORKTREE` for an in-repo landing, or the other repository's absolute path in `OTHER_REPO_PATH`), the three layers (specified, implemented, correct), the project's code rules and the limits of a reading. Return shape: `findings[N]{layer,severity,file,line,claim,verdict,polarity}` — `verdict` one of `checked` / `not_shown_by_reading`, `polarity` one of `confirms` / `refutes` / `none` (`none` exactly when `not_shown_by_reading`), `severity` one of `blocker` / `major` / `minor` / `info` — plus `conformance[M]{rule_source,rule,verdict,evidence}` for the project's own rules, with `verdict` one of `conforms` / `deviates` / `not_shown_by_reading`.

  **One leaf per landing.** When an inbox scan holds several landings, the rule that one envelope iterates over all the drain's messages for the drafting sub-steps does not apply here: reading merged code is the depth the dispatch rule exists for, and one landing's read must not share context with another's, so each landing gets its own leaf and its own reason recorded in the landing report. **The orchestrator re-reads every `checked` point at its `file:line` before it records one**, and records which points it re-read; a point it cannot re-read is recorded as an unverified lead, exactly as Step 2 requires for any claim. **The leaf writes nothing**: no `Write` or `Edit` inside the epic tree, no `manage-status`, `manage-logging --store orchestrator`, `orchestrator queue` or `corpus set-verdict` call. The draft crosses the dispatch edge as data, which is the write-freedom test the Dispatch Decision Rule states.
- **Inline-only**, each entry naming the test it fails — parsing the operator's own paste, the rule's already-in-context clause (**depth**); Step 3 granularity classification and the inbox-scan drain loop, whose enumeration and archival are deterministic script calls (**depth**); every fork-prone judgement, namely Step 5's absorb-versus-escalate classification, which is small besides, and the Step 4 item 7 / Step 5 item 4 proactive emit, which the rule reserves outright because `next` is never dispatched (**fork-freedom**); and every **APPLY** (**write-freedom**) — the Step 2b and Step 4 `corpus set-verdict` calls, the Step 3 item 3 `{epic_dir}/epic.md` Open Defect entry for an invalid message, the Step 3 item 4a `{epic_dir}/epic.md` Open Defect entry for a failed archival, the Step 4 item 1 `Write` of `{epic_dir}/landings/PLAN-NN.md`, the Step 4 `complete: false` branch's `{epic_dir}/epic.md` Open Defect entry for an incomplete landing, the item 2 `queue --transition` and the three item 3 `queue --set-row` stamps, the item 4 `{epic_dir}/epic.md` narrative reconciliation, the item 6 `regenerate-view` call, the Step 5 absorb-arm Watch / Open Defect entries, the Step 5b corpus, spec and queue writes, and the two-sided decision-log record every disposition owes, including Step 6's logging, the resume-anchor write, and its `regenerate-view` call. The drafting sub-steps above supply the CONTENT of several of these writes; performing them stays here.

#### Step 2b: Persist each corroboration onto its spec

`analyze` is the **second producer** of the re-grounding verdict field; [`cleanup.md`](cleanup.md) Step 3 is the first. After the corroboration returns `corroborations[N]{claim,verdict,evidence}`, persist each verdict whose corroborated claim belongs to a staged spec in this epic's corpus — one `corpus set-verdict` call per claim, with the producer recorded as `{slug}/analyze`. See [`plan-orchestrator/SKILL.md`](../SKILL.md) § Canonical invocations → `corpus set-verdict` for the argument surface.

**Zero-claim branch.** A claim section the parser cannot read yields no parsed claims, so a `corpus set-verdict --claim-index N` call above is refused with `error: claim_index_out_of_range`. That refusal is this branch's trigger — it is what this step observes, and it carries what to do next: `claims_total: 0`, the observed `claim_section_state`, and a `recovery` field naming the alternative address. When `claim_section_state` is `unreadable`, re-issue the call once with `--section-scope` instead, settling the section as a whole with the same producer. This is an addressing change only: the claim prose is not re-authored. A section whose state is `absent` or `empty` needs no call at all — it admits already. This branch is identical at both producers; [`cleanup.md`](cleanup.md) Step 3 carries the same one, because leaving it at one caller would fix the recovery path at only half of the write side.

The field's grammar is defined once at [orchestration-model.md § Re-Grounding Verdict Field](../../persona-plan-orchestrator/standards/orchestration-model.md#re-grounding-verdict-field) and is restated nowhere here; `corpus set-verdict` is its only sanctioned emitter, so this step never hand-writes the line. Without this persistence, `analyze`'s contradictions stay prose-only and the consumer — [`orchestrate.md`](orchestrate.md) Step 4's prep-ready admission test — parses a half-populated field, which is the partial-coverage failure both producers exist to close. A corroboration whose claim belongs to no staged spec in this epic (a landing narrative's own assertion, a cross-repo claim) is recorded in the landing report as before and persists no verdict.

### Step 3: Classify the granularity

Decide which output contract applies:

- **Full ship** — a tracked plan landed (merged PR, closed lifecycle). Follow Step 4.
- **Mid-flight observation** — a signal about in-flight or adjacent work with NO ship semantics. Follow Step 5.

For the three single-item modes (paste / on-disk / cross-repo) the classification is made once, over the one item the operator supplied, and the verb follows the single branch it selects. Under **inbox scan** the classification is made **per message** by the drain loop below.

#### Step 3 (inbox scan): drain the queue message by message

The drain semantics — enumeration order, the report-never-skip rule for a malformed message, archival as the consume marker, and the unbroken append-only invariant — are owned by [`standards/inbox-envelope.md`](../standards/inbox-envelope.md) § Drain semantics. Do NOT inline-copy them here.

1. **Enumerate once**, at the top of the drain:

   ```bash
   python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator inbox list \
     --slug {slug}
   ```

   The returned `messages[]` table is the drain's work list. An empty queue is a legitimate outcome: record the empty scan as a Step 6 decision — reading `live_count`, `closed_senders` and `invalid_count` to say WHICH kind of zero it was, per the table there — and return with `messages_scanned: 0`.

2. **For each message the enumeration reported `valid`, read its `lifecycle` BEFORE its `kind`.** (A row whose `valid` is false is item 3's, and neither table here applies to it — its header was not validated, so its `lifecycle` is not a fact the drain may act on.) The row's `lifecycle` says whether the message is still a live claim at all, and `kind` says only what a live claim would be routed as — so a row whose lifecycle is terminal is dispositioned here and its `kind` branch is **not** run. Two rules, applied in this order, before the routing table below:

   | `lifecycle` | Disposition | Why the `kind` branch must not run |
   |---|---|---|
   | `superseded` | Record as **retired by successor** (naming the row's `superseded_by`), archive, and stop. Disposition token: `retired_by_successor` | The envelope records this message as retired in favour of a named successor. Routing it on `kind` would drive a full ship reconciliation for a landing its own envelope retired — a `landings/` write and a `queue --transition … --status shipped` for a claim that has been withdrawn. The successor carries the live claim and is enumerated in its own right. |
   | `stream-end` | Record as **the sender's stream closure** (naming the `sender_id`), archive, and stop. Disposition token: `stream_end_noted` | A `stream-end` marker carries `kind: finding` **by design** — the envelope schema has no control-record kind — so the table below would absorb a control record as a substantive observation, manufacturing a Watch or Open Defect out of "this sender is done". |

   A `live` lifecycle falls through to the routing table. Both rules above still **archive**, so both dispositions count inside `messages_archived` and the closure equation in § Output holds unchanged.

   **A `stream-end` closure unblocks the archive the sender's own queue deferred.** When a plan's landing was refused as `landing_message_pending` on the strength of a message still queued from that sender, consuming the sender's `stream-end` marker here is the event that clears it. Retry `archive-plan --slug {slug} --plan-id {plan_id}` for every reconciled plan whose earlier attempt carried that refusal from this sender, then regenerate the view; report an Open Defect only if the refusal survives the retry, and never leave the plan's pair live merely because the first attempt was refused.

   Then, for each remaining (`lifecycle: live`) message **in the returned order**, map its `kind` to a branch. The three `kind` values are exhaustively routed — no kind is left unhandled:

   | `kind` | Branch |
   |--------|--------|
   | `landing` | Step 4 (full ship — landing report + full reconciliation) |
   | `finding` | Step 5 (mid-flight observation — minimal reconciliation) |
   | `candidate-lesson` | Step 5b (per-item disposition) |

3. **A message the enumeration reported as invalid is NOT processed.** Record it as an Open Defect in `{epic_dir}/epic.md` naming the validator error code the row carried, and **leave it in `inbox/` un-archived** so it stays visible to the next drain. An invalid message never routes to a branch and never counts as consumed. **Apply the same dedup discipline Step 5b carries**: because the message deliberately survives the drain, every subsequent scan re-enumerates it — a message already tracked by an existing Open Defect FOLDS into that entry (record the recurrence on it) and never becomes a second one.

4. **Archive on consume.** Archive every message immediately after its disposition is **persisted** — a Step 4 landing reconciliation, a Step 5b disposition, or a Step 5 absorption into a Watch or Open Defect (the `observed` disposition). This covers every consuming disposition `drained[]` enumerates (`reconciled`, `observed`, the four Step 5b outcomes, and the two Step 3 item 2 lifecycle dispositions `retired_by_successor` and `stream_end_noted` — both archive on consume exactly as the others do, which is why the closure equation in § Output needs no fourth term). TWO dispositions are excluded, for distinct reasons: `invalid` — item 3 leaves it un-archived by design and never routes it to a branch — and `archive_failed` — its disposition WAS persisted, but the archival that would have consumed it was refused, so sub-item 4a records it as an Open Defect and sub-item 4b forbids re-applying the disposition. Retire the message:

   ```bash
   python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator inbox archive \
     --slug {slug} --message {name}
   ```

   The order is **persist-then-archive, never the reverse**. An interrupted drain therefore re-processes at most the one in-flight message, and a completed drain is a no-op on re-scan. For a `kind: landing` message with a `reconciled` disposition, the reconciliation's LAST act — the `archive-plan` call in [Step 4 item 8](#step-4-full-ship--landing-report--full-reconciliation) — runs immediately AFTER this successful archival, because a mutation of an archived row is refused and the row must stay live until its message is consumed.

   4a. **Read the returned TOON `status`. On `status: error` the message is NOT counted as archived.** Record it as an Open Defect in `{epic_dir}/epic.md` naming the message filename and the returned `error` code (one of `archive_conflict`, `archive_dir_unavailable`, `file_not_found`, `invalid_message_name`), and log the disposition through the same `manage-logging decision --store orchestrator` line Step 5b uses, naming the filename and the `archive_failed` disposition. **Apply the same dedup discipline items 3 and 5b carry**: a message already tracked by an existing Open Defect FOLDS into that entry as a recurrence rather than becoming a second one.

   4b. **A message whose archival failed retains its already-persisted disposition, and that disposition MUST NOT be re-applied on a later drain.** The Open Defect is the record that the message is awaiting operator recovery — `inbox archive --as-name` retires it under a non-colliding, sender-preserving archived name — not a signal to re-consume it. Without this rule the message stays schema-valid in `inbox/`, item 3's leave-un-archived path does not catch it, and every subsequent drain re-runs its full branch. ⛔ **The Open Defect names the PLAN ID and the archive step it deferred.** Item 8 had not run when the archival failed, so the recovery record carries the plan id and instructs the operator to run `archive-plan --slug {slug} --plan-id {plan_id}` after `inbox archive --as-name` succeeds — once the message is gone, no later drain can see it and re-invoke item 8, so the record is the only path that finishes the pair move. The landing writes are never replayed for it.

### Step 4: Full ship — landing report + full reconciliation

**Under inbox scan the landing narrative comes from the message payload rather than from an operator paste — and that changes the SOURCE, never the obligation.** The Step 2 verify-against-ground-truth contract applies unchanged and undiluted: the message is a **lead, not a fact**. The PR number, the merge state, and the deliverable set are corroborated against git and the read-side `plan-marshall:tools-integration-ci:ci` abstraction BEFORE `{epic_dir}/landings/PLAN-NN.md` is written, BEFORE the `queue --transition ... --status shipped` call at item 2, and BEFORE the three `queue --set-row` stamps at item 3. A claim the corroboration contradicts or cannot settle is recorded as an unverified lead (a watch), exactly as for a paste.

**A landing from a RUNBOOK-lane row has no plan directory — its evidence set stands in its place.** Match the message to its row first: a sender `rb-{plan}` matches the row whose derived lane name `{plan}` it carries, and a sender equal to a row's stamped `plan_marshall_plan_id` matches that row. Corroborate the landing against the runbook lane's own evidence set rather than against `plans/PLAN-NN/`:

- the **progress file** (`.plan/temp/rb-{plan}/progress.md`) — the lane's own step-by-step record, including the per-deliverable shas and gate results it recorded;
- **`.plan/temp/guard.log`** — the tool-call guard's own log for the run's sessions;
- the **PR** — the merge state, the checks, and the review history, read through the `ci` abstraction exactly as for any other landing;
- the **harness session store, READ ONLY** — the transcript the run left behind, consulted to corroborate a claim the progress file states thinly.

A runbook landing's `total_tokens` is `unknown` when the harness measured none: the runbook lane writes `unknown` rather than a guess, and `analyze` records it as an unobserved fact instead of treating it as a zero. A runbook landing's `model` fact names the model — or models — the run used; see the landing-payload contract for the multi-model form.

**Under inbox scan, run the drain-completeness check on the landing message FIRST** — this is the check that lets the orchestrator establish, after a zero-drain, that every REQUIRED fact drained (narrower than "nothing is outstanding" — see the `complete: true` bullet below):

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator inbox landing-check \
  --slug {slug} --message {name}
```

Read `complete` and `missing_keys` from the TOON. A `landing` message carries a machine-readable `landing-facts` block specified by [`../standards/landing-payload-spec.md`](../standards/landing-payload-spec.md); the check reports whether that block is present and carries every required fact key.

- **`complete: true`** — the landing supplied every REQUIRED fact key, each with a real value rather than a degraded one. Two degraded classes are rejected on different terms: `n/a` asserts a real end state, so it reads as missing only at the keys that must exist (`plan_id`, `deliverables_total`, `deliverables_done`, `total_tokens`, `steps`, `unresolved_review_threads`, `review_body_findings_total`, `review_body_findings_handled`) and stays a legal answer at `pr`, `merge_state`, `cleanup_owed` and `sonar_open_new_issues`; `unknown` asserts only that nothing was observed, so it reads as missing at EVERY key, `pr`, `merge_state`, `cleanup_owed` and `sonar_open_new_issues` included. A `merge_state=unknown` landing is therefore INCOMPLETE — the drain records the failed read rather than reconciling against it as a settled merge fact. Reconcile normally (items 1–7). This is the whole of what the check establishes, and it is narrower than "the whole mechanisable delta drained": several mechanisable facts — the per-step typed facts, the wall-clock, the repository end-state — ride OPTIONAL keys the check does not require, so a complete landing may still be carrying none of them. So what a subsequent operator paste from that plan cannot surface is a **required** fact; it may still surface an optional one the producer never emitted. See [`../standards/landing-payload-spec.md`](../standards/landing-payload-spec.md) § "The report↔inbox delta" for which rows ride optional keys.
- **`complete: false`** — the landing carried only narrative, or a stale/partial facts block (a PRE-FIX landing has no block at all, so `missing_keys` names the whole required set). Record it as an Open Defect in `{epic_dir}/epic.md` naming `{name}` and the `missing_keys`, and log the disposition through the same `manage-logging decision --store orchestrator` line Step 5b uses, so the incompleteness is VISIBLE rather than reconciled-as-if-complete. The landing is STILL reconciled below — an incomplete landing is drained and its facts used as far as they go; the defect records that a manual paste from that plan may still surface something the inbox did not.

`complete: false` is a VERDICT, never a fault: the verb stays `status: success` and never aborts the drain. This check is what turns "the queue is empty" into "every required fact drained" — the two are the same only when every drained landing was complete. It does not reach the optional keys, so it never establishes that nothing whatsoever is outstanding.

**The four review-and-Sonar numbers are re-read from the provider, and a difference is classified by the time of the record that explains it.** `unresolved_review_threads` and `review_body_findings_total` are re-read by running `runbook_lane review-gate --pr-number {N}` — the one parser that produces them from the provider's own single in-process read — and `sonar_open_new_issues` with the Sonar read when the landing's value is a number. `review-gate` reads the pull request's CURRENT state and takes no head, sha or time, so the comparison is classified by [`../standards/landing-payload-spec.md`](../standards/landing-payload-spec.md) § "Re-reading a landing's review numbers", which OWNS the classification: record the time of the re-read, and read the answer there rather than restating it here. The records that carry the times are the provider's own: read the pull request's comment listing through the CI abstraction's `ci pr` read for `--pr-number {N}` — each record's `created_at` (and `updated_at`) is what the classification reads; `review-gate`'s verdict supplies the counts only. `review_body_findings_handled` is the one number the provider alone cannot reproduce: it counts findings that carry a disposition, and the producer's disposition record is the input. A lifecycle landing's dispositions are the plan's `pr-comment` findings store, which `runbook_lane review-gate --pr-number {N} --plan-id {plan_id}` maps to the parsed findings; a runbook-lane landing's dispositions are the progress file's `finding:` lines. Re-read against whichever record the producer held (the findings store with `--plan-id`, or the progress file) when it is still readable, and where neither is readable record the number as **not re-verified** — never as a difference, because a missing disposition record is not evidence that the landing lied. `review-gate` also reports `review_body_findings_handled_complete`; a landing writes `unknown` for the handled count when it is false. `n/a` and `unknown` are not re-read either: `n/a` is an answered absence (a project without Sonar) and `unknown` already says nothing was observed, so each is compared as the claim it is.

**Parse the `steps` fact before reading any per-step outcome from it — split each element on its LAST colon.** The `landing-facts` block supplies `steps` as a comma-joined list of `{step}:{outcome}` elements, and a step id may itself be namespaced, so the pair is recovered by a last-colon split (`rsplit(':', 1)`) and NEVER by a first-colon one. This step is where the rule [`../standards/landing-payload-spec.md`](../standards/landing-payload-spec.md) § "Required machine-readable fact keys" states is APPLIED — there is no earlier parse, so a drain that reads the raw element list has silently skipped it:

| Element | LAST-colon split (correct) | first-colon split (wrong) |
|---|---|---|
| `push:done` | `push` / `done` | `push` / `done` |
| `project:finalize-step-plugin-doctor:done` | `project:finalize-step-plugin-doctor` / `done` | `project` / `finalize-step-plugin-doctor:done` |
| `plan-marshall:plan-retrospective:loop_back` | `plan-marshall:plan-retrospective` / `loop_back` | `plan-marshall` / `plan-retrospective:loop_back` |

⛔ A bare `push:done` element splits identically under BOTH directions, so getting it right is no evidence the rule was followed — the namespaced rows are the ones that discriminate, and `project:` and `plan-marshall:` step ids are ordinary entries in a composed finalize order. Apply the split to every element before item 1 authors the landing report and before item 3 stamps the queue; a first-colon split reports the bare namespace as the step name, which reconciles a real step's outcome onto a step that does not exist.

#### The three-layer analysis — every full ship, before item 1

The corroboration above establishes what the lane reported and what git and CI show. Before item 1 writes the report, read the landing on **three layers**, because a landing whose lane report passed the fidelity check can still rest on a wrong spec premise, carry a file no deliverable explains, or carry a defect in the merged code — and none of those is visible without reading it. The analysis applies to a full ship only; a mid-flight observation (Step 5) is unchanged.

- **Layer 1 — specified.** The spec is sound: its premises and its Done-when conditions are consistent with each other and with `main`.
- **Layer 2 — implemented.** Each deliverable traces to code and to a test that can fail. A file the diff touched that no deliverable explains is named, and so is a claim of the lane's report that the diff does not bear out.
- **Layer 3 — correct.** The merged code is read for defects: invariants, boundaries, error paths, concurrency, resource handling and the project's code rules. Each defect is given with the line, the triggering input and the effect.

The limit is absolute: **by reading, no build, no test run, no write.** What only a run could show is reported as `not shown by reading`, never as clean.

**Dispatch it to one read-only leaf per landing, every time, with no size qualifier.** Reading merged code is the depth the Dispatch Decision Rule exists for, and one landing's read must not share context with another's, so each landing gets its own leaf and its own reason recorded in the landing report. The vehicle is `execution-context-{level}` on the `orchestrator.analyze` surface, and the leaf loads [`standards/three-layer-analysis.md`](../standards/three-layer-analysis.md), which carries the three layer definitions, the limit, the untrusted-content rule and the return shape; the Step 2 index's `three-layer landing analysis` bullet carries the resolve form. The prompt body carries the S1 read-only instruction and names the merge commit, the spec (its body as data, which the orchestrator obtains through the sanctioned corpus read when it does not already hold it — the leaf never opens a `.plan/` path), the landed repository (`WORKTREE` for an in-repo landing, or the other repository's absolute path in `OTHER_REPO_PATH` when the landing is cross-repo), the three layers, the project's code rules and the limits of a reading. The return is `findings[N]{layer,severity,file,line,claim,verdict,polarity}` — `verdict` one of `checked` / `not_shown_by_reading`, `polarity` one of `confirms` / `refutes` / `none` (`none` exactly when `not_shown_by_reading`), `severity` one of `blocker` / `major` / `minor` / `info` — plus `conformance[M]{rule_source,rule,verdict,evidence}` for the project's own rules, with `verdict` one of `conforms` / `deviates` / `not_shown_by_reading`. **The leaf writes nothing**: no `Write` or `Edit` inside the epic tree, no `manage-status`, `manage-logging --store orchestrator`, `orchestrator queue` or `corpus set-verdict` call. The orchestrator re-reads every `checked` point at its `file:line` before recording it and records which points it re-read; a point it cannot re-read is an unverified lead. The analysis block returns its result as data for item 1's single `Write` of the landing report — one block per layer, the conformance list, and one verdict per layer. The `## Three-Layer Analysis` section is therefore written once, by item 1, from the template's section and this result; the analysis block writes nothing itself and names no write of its own.

**Halt answers are flagged, never assumed to be operator consent.** When reconciliation finds a step whose halt carries a recorded `answer`, read its `answered_by` value. A `leaf` value is refused by the resolution gate and is recorded as a defect; an `unknown` value — the platform-runtime seam's declared value while it cannot distinguish a dispatched leaf from the main context, or an answer recorded before the field existed — is flagged in the landing report as an answer source the halt gate cannot enforce, never credited as authenticated operator consent. A recorded answer whose context is unreadable is likewise flagged.

#### Routing what the three-layer analysis finds

Nothing the analysis finds in the merged code is fixed inline. **Which finding becomes a deliverable, which stays in the landing record, and what the record says about it is the epic's plan-profile's decision, not this document's.** Resolve the profile — `orchestrator profile get --slug {slug}` reports the epic's `plan_profile` pointer and the document it names, and an absent pointer is the default — then apply that document's **Handling leftovers** section for the severity routing and its **Creating plans** section for where the residue goes (appended to an open staged plan, or a new one). Both live under [`standards/plan-profiles/`](../standards/plan-profiles/). This doc states none of those rules; it carries only the ledger mechanics below, which hold whatever profile the epic chose.

Two mechanics survive every profile:

- **Name the target of a correction.** When a finding names a staged spec in this epic's corpus, the correction follows the same-act rule the [Step 5b **Fold** disposition](#a-fold-that-adds-scope-updates-the-declared-surface-in-the-same-act) carries.
- **Persist the layer-1 verdict.** A **layer-1** claim this layer settles is persisted by `corpus set-verdict` under Step 2b's contract, applied here with the same producer: Step 4 runs after Step 2b, so that call is made at this point. The persisted value is the **corpus** vocabulary — `corroborated` / `contradicted` / `unverifiable` — which `corpus set-verdict` accepts; the analysis's own `checked` / `not_shown_by_reading` vocabulary is never passed to that call, which would refuse it as `invalid_verdict`. Every leaf finding carries a `polarity` — `confirms` when the reading settled the point in the premise's favour, `refutes` when it settled it against the premise, `none` exactly when `not_shown_by_reading` — so a `checked` finding that confirms a premise is distinguishable from one that contradicts it, and no finding is left without a row. The mapping is total over the leaf's `verdict` values and fixed, so two orchestrator runs persist the same value for the same finding:

  | Leaf `verdict` | Leaf `polarity` | Layer | Persisted corpus verdict |
  |----------------|-----------------|-------|--------------------------|
  | `checked` | `refutes` | 1 | `contradicted` |
  | `checked` | `confirms` | 1 | `corroborated` |
  | `checked` | `confirms` / `refutes` | 2 or 3 | none |
  | `not_shown_by_reading` | `none` | 1 | `unverifiable`, and only when the claim carries no settled verdict |
  | `not_shown_by_reading` | `none` | 2 or 3 | none |

  One rule states which verdicts a layer persists: **a layer-1 finding persists the corpus verdict its row names, and a layer-2 or layer-3 finding persists none** — a layer-2 finding is a trace problem, a deliverable with no test that can fail or a file no deliverable explains, not a claim about a spec premise, and a layer-3 defect is never persisted by this run at all. **Never downgrade a settled verdict:** when the claim already carries a settled verdict — `contradicted`, `corroborated` or `unverifiable` — with its evidence, a `not_shown_by_reading` finding on it persists nothing, so a `not_shown_by_reading` finding never overwrites a claim that Step 2b settled as `contradicted`; the settled verdict and its evidence stand, and the landing records the reading's limit in its own layer-1 row instead. **Precedence between two findings on one claim:** `contradicted` outranks `corroborated`, which outranks `unverifiable`, so a weaker finding never replaces a stronger one and the stronger verdict is the one that stands; two equal-strength findings on one claim persist the first recorded and the landing names the second as a duplicate settlement. **The call addresses the claim the finding names, by its claim text:** the matching corpus claim's index is passed as `--claim-index`, and a section the parser could not read is settled with `--section-scope` under Step 2b's zero-claim branch; a finding that names no corpus claim of a staged spec in this epic persists nothing, so the target claim is fixed alongside the value.

The report's `## Three-Layer Analysis` verdict line names every layer that carried a finding, so a layer-3 defect is visible without reading the section.

1. Write the landing report to `{epic_dir}/landings/PLAN-NN.md`, instantiated from [`templates/landing-analysis.md`](../templates/landing-analysis.md) via the Write tool: deliverable fidelity vs spec, three-layer analysis, metrics/anomalies, routing/merge behavior, reconciliation actions.
2. Mark the plan shipped in its queue row, `queue/PLAN-NN.json`:

   ```bash
   python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator queue \
     --slug {slug} --transition PLAN-NN --status shipped
   ```

3. Stamp the plan's three result fields, one `--set-row` call per field, so the landing is reconciled COMPLETELY by sanctioned calls. A `shipped`/`landed` row missing `pr` or `landing` renders the `(!) missing: ...` gap marker in the START-HERE block of `queue-view.md`, regenerated at item 6, so an unstamped row is visible rather than silent:

   ```bash
   python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator queue \
     --slug {slug} --set-row PLAN-NN --field pr --value "{pr_number}"
   ```

   ```bash
   python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator queue \
     --slug {slug} --set-row PLAN-NN --field landing --value "landings/PLAN-NN.md"
   ```

   ```bash
   python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator queue \
     --slug {slug} --set-row PLAN-NN --field plan_marshall_plan_id --value "{plan_marshall_plan_id}"
   ```

   `queue --set-row` is THE stamping mechanism, and it is one of the two sanctioned queue write forms — single append via `queue --add-row` (which is also how `decompose` seeds a queue), and single mutate via `queue --transition` / `queue --set-row`. The boundary is stated once at [`orchestration-model.md` § The queue-write boundary](../../persona-plan-orchestrator/standards/orchestration-model.md#the-queue-write-boundary); what it means here is that each stamp read-modify-writes ONLY the located row file, `queue/PLAN-NN.json`, inside that file's own critical section, so stamping one landing never touches another plan's row and a concurrent session acting on a different plan writes a different file. There is no whole-queue write form to stamp with. Editing a ledger file by direct file access is prohibited outright (see the skill's Enforcement block).

   **For a runbook-lane landing the plan-marshall plan id comes from the sender rather than from a human.** The sender `rb-{plan}` already carries the lane's derived name as data, so stamp `plan_marshall_plan_id` with exactly the `{plan}` the matched sender carries — never a value typed by hand, and never a re-derivation through the spec filename, which would re-read an id through the plan-id grammar and could absorb two rows onto one. The stamp is what makes the NEXT landing from that row match on the plan id as well as on the lane sender.

4. Reconcile the hand-written narrative in `{epic_dir}/epic.md` against the ledger: START HERE and the Ordered Queue table are GENERATED into `queue-view.md` at item 6 (⛔ **never hand-edit `queue-view.md`, and never paste either block into `epic.md`**), so here you move only the *narrative* sections the generator does not own — retire queue items the landing folded in (with a decision naming what absorbed them), move resolved Open Defects out, retire satisfied Watches, add new defects/watches the landing surfaced, and record any per-row sequencing caveat in the `## Queue annotations` zone, keyed by plan id. A landing whose `cleanup_owed` fact is `true` surfaced branch cleanup nothing re-entering will discharge: add a Watch naming the plan, its `merge_state`, and the owed cleanup, and retire it only once that cleanup is confirmed done — `complete: true` establishes that the fact was carried, and this is where it is acted on.
5. Check parallelization consequences: when the landing revealed that two supposedly disjoint plans collided (rebase conflicts, re-verify signals), record the overlap so the next `next`-verb pairing decision uses it. ⛔ **A collision the gate did not predict is evidence a DECLARED surface was wrong**, not merely a pairing to remember: correct the under-declaring spec's `## Expected Surface` at `{epic_dir}/plans/…` under the same same-act rule the Step 5b **Fold** disposition carries (see [§ A fold that adds scope updates the declared surface in the same act](#a-fold-that-adds-scope-updates-the-declared-surface-in-the-same-act)). Recording the overlap while leaving the declaration wrong leaves the gate to mis-predict the same pair again.
6. Regenerate the generated view — START HERE and the Ordered Queue — from the ledger files:

   ```bash
   python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator regenerate-view \
     --slug {slug}
   ```

   The regenerated `queue-view.md` is committed together with the queue change it renders, as `git -C {store_checkout}`. A `row_unreadable` or `ledger_unreadable` refusal writes nothing: resolve the named source file first, then regenerate.

7. **Conclude with the proactive emit.** Run the [`orchestrate.md` `next` selection](orchestrate.md) — its `parallelization_scope` read, `N − R` slot count, admission tests and overlap prompt govern; do not restate them — and emit the resulting queue-filling copy-paste block. An overlap prompt asked during this emit is recorded exactly as [`orchestrate.md`](orchestrate.md) Step 4 § The overlap prompt requires: each answer rides this verb's Step 6 log line and the `overlap_prompts[]` rows of its Output. When nothing qualifies, state "nothing emittable, blocked on {X}" instead, enumerating each unemittable candidate and its blocking reason. The emit-only rule holds: the block is handed to the operator, never launched. The [`orchestrate.md` Step 5 `auto_emit` gate](orchestrate.md) applies unchanged: under `orchestrator.auto_emit == true` the emitted block's `launched` transitions are auto-recorded; under `false` (default) they stay operator-confirmed — and under **both** values the started/`running` transition remains operator-owned (emit≠running).

8. **Archive the reconciled plan — the LAST step of the reconciliation.** The row is terminal and stamped, the landing file is written and the plan's inbox message has been consumed, so the pair is moved out of the live surface now:

   ```bash
   python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator archive-plan \
     --slug {slug} --plan-id PLAN-NN
   ```

   It moves `queue/PLAN-NN.json` and the matching `plans/PLAN-NN-*.md` into `queue/archive/` and `plans/archive/` as ONE unit, and moves the workstream charter once the workstream has no live row left. Read its report; a refusal (`live_row`, `shipped_unstamped`, `landing_message_pending`, `half_archived`, `ambiguous_spec`, `archive_unlistable`, `archive_conflict`, `move_failed`, `row_unreadable`, `inbox_unreadable`) is SURFACED as an Open Defect and never worked around by hand. A `--restore` additionally reports `already_live` for a pair already back in the live queue. **Regenerate the view after a successful move** — `archive-plan` does it itself, through the same writer `regenerate-view` uses, and reports `view_written`. That is a render PER MOVE, and the Step 4 item 6 call is a no-op (`written: false`) over a current view; a drain therefore renders once per archived plan, not once per drain, and a batch form is not claimed. A `view_refusal` (an unreadable ledger) is surfaced as an Open Defect, and a repeat call after the repair regenerates — the verb's `already_archived` branch retries the writer, so a stale view is never left behind by a repaired refusal. ⛔ **The ordering is load-bearing, and under inbox scan this call is deferred to Step 3 item 4.** A mutation of an archived row is refused, so the archive must follow BOTH the item 1–3 writes and the message's archival: when the drain loop consumes this landing's message, it runs this call immediately AFTER `inbox archive` and before moving to the next message. In the three single-item modes there is no inbox message, so item 8 runs here, last.

#### The relocation-candidate read — the last act of Step 4

A landing is where an epic's `epic.md` grows: retired queue items, folded decisions and new defects all land in this reconciliation, and nothing measures whether the next `cleanup` moves the settled ones out. Close Step 4 with the ledger stage's own read:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator compact \
  --slug {slug}
```

Report its `epic_md_bytes`, `relocation_candidate_count`, `relocation_unclassified_count`, `relocation_archive_state`, `relocation_archive_unreadable_count` and `relocation_population[]` in this verb's output, and name `cleanup` as the remedy when either count is non-zero — an `unclassified` entry is a record to repair, so a scan whose only rows are unclassified must not read as a clean zero, while a `no_row` that names another repository's plan is a cross-project CITATION and is left in place ([`cleanup.md`](cleanup.md) § Step 8 states that caveat), and an archive state of `unlistable` (or a non-zero unreadable count) qualifies the zero because an archived plan id may exist that the read could not resolve — an id left unplaced by such an archive reads `archive_unlisted`, not `no_row`; an `absent` archive holds no row and leaves the count complete. ⛔ **`analyze` relocates nothing** — relocation stays `cleanup`'s act, and this is the stage's READ-ONLY half: the one thing the call writes is `queue-view.md`, through the same deterministic renderer item 6 already ran, so over a current view it writes nothing at all. A `relocation_scan` of `not_examined` means the read did not happen — the stage refused — and then `relocation_scan_reason` carries the refusal code: report that state, never a zero candidate count nobody measured. The size flag itself is `resume-summary`'s (`epic_md_compaction_flag`), not this read's; a Step 4 that finds no candidate still leaves a raised flag to the queue read that reports it.

### Step 5: Mid-flight observation — minimal reconciliation

1. **Classify before writing anything.** Decide whether the observation is answered in full by a ledger entry (**absorb**) or warrants new work (**escalate**) — the branch is chosen before any write.
2. **Act on exactly one arm.** **Absorb** → record the observation as a Watch or Open Defect entry in `{epic_dir}/epic.md` — NO ship semantics, no landing report, no queue-status transition for the observed plan — and stop there: its `drained[]` disposition is `observed`, and it does NOT reach Step 5b. The absorb arm owes the SAME two-sided auditable record Step 5b requires (see § Step 5b): the `epic.md` entry plus a `manage-logging decision --store orchestrator` line naming the message filename and the `observed` disposition. An absorbed message is archived on consume like any other, so without that line it would leave the drain with no disposition record. **Escalate** → record nothing here; the observation goes to Step 5b and takes exactly one of the four dispositions there (a **fold** into an existing staged `{epic_dir}/plans/PLAN-NN-{plan_slug}.md` spec is `folded`, a **spawn** of a new spec plus its queue entry via `queue --add-row` is `staged`). Anything larger than the small-ops carve-out becomes a plan, never inline work.
3. Regenerate `queue-view.md` when the queue was touched — the Step 4 item 6 `regenerate-view` invocation — and commit it with the queue change, as `git -C {store_checkout}`.
4. **Conclude with the proactive emit** — the same standing output as Step 4 item 7, under the same `orchestrate.md` selection rules AND the same [`auto_emit` gate](orchestrate.md): emit the queue-filling block, or the explicit "nothing emittable, blocked on {X}" statement with a reason per unemittable candidate. `auto_emit == true` auto-records the emitted block's `launched` transitions; `auto_emit == false` (default) leaves them operator-confirmed; neither records started/`running` (emit≠running).

### Step 5b: Candidate-lesson message — per-item disposition

Applies to each `lifecycle: live` `kind: candidate-lesson` message, and to each `lifecycle: live` `kind: finding` message Step 5 did not absorb into a Watch or Open Defect. A `stream-end` marker is NOT in scope however this reads: it carries `kind: finding` by design but is dispositioned at Step 3 item 2 and never reaches Step 5, so it is not a `finding` "Step 5 did not absorb" — it is a control record Step 5 was never offered.

⛔ **A finding's eligibility for a plan is the epic's plan-profile's decision, not this table's.** Before a `kind: finding` message is given the Fold or Stage disposition, resolve the profile with `orchestrator profile get --slug {slug}` and apply that document's **Handling leftovers** and **Creating plans** sections: a finding the profile keeps in the landing record takes Step 5's absorb arm as a Watch or Open Defect entry instead, and one it admits is appended to an open staged plan or staged as a new one per the same sections. `Promote` on a `candidate-lesson` message is unaffected — the lessons corpus is not a plan.

Exactly one of the four dispositions below is applied per message — **`Promote` is restricted to `kind: candidate-lesson`**; a `kind: finding` message carries no corpus body shape and may take only Fold, Stage, or Discard.

| Disposition | Action |
|-------------|--------|
| **Promote** (`candidate-lesson` only) | Lift the payload into the global lessons corpus via the path-allocate flow — `manage-lessons add` to allocate, then `manage-lessons set-body` with the body staged to a file by the Write tool (see `manage-lessons` Canonical invocations → `add` and → `set-body`). The `candidate-lesson` payload already carries the corpus body shape, so no transcoding is needed. A `kind: finding` payload does NOT carry that shape, so `Promote` is never a valid disposition for it. |
| **Fold** | Fold the signal into an existing staged `{epic_dir}/plans/PLAN-NN-{plan_slug}.md` spec. ⛔ **A fold that adds a file or module surface updates that spec's `## Expected Surface` in the SAME edit** — or the decision line records why the fold added no surface. See the same-act obligation below. |
| **Stage** | Stage a NEW spec at `{epic_dir}/plans/PLAN-NN-{plan_slug}.md` plus its queue entry, appending the row with `queue --add-row` (see [`orchestration-model.md` § The queue-write boundary](../../persona-plan-orchestrator/standards/orchestration-model.md#the-queue-write-boundary)) — one new row file, `queue/PLAN-NN.json`, created atomically and touching no other row. |
| **Discard** | The signal is already shipped, refuted, or out of the epic's scope — no corpus entry, no spec, no queue item. |

**Every message receives exactly one recorded, auditable disposition.** The record is two-sided and both sides are required: an entry in `{epic_dir}/epic.md`, and a decision-log line naming the message filename and the chosen disposition:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging decision \
  --plan-id {slug} --level INFO --message "inbox {message_name}: {disposition} — {rationale}" --store orchestrator
```

This mirrors the per-lesson disposition obligation [`lessons-handling.md`](lessons-handling.md) Step 3 already carries — no message leaves the drain without one.

**Apply the same dedup discipline.** A recurrence of an already-tracked signal FOLDS into the existing item (spec, queue entry, defect, watch, or corpus lesson) and never creates a duplicate. Recurrence is itself information: record it on the existing item rather than as a second one.

#### A fold that adds scope updates the declared surface in the same act

⛔ **This step is one of the TWO writers of post-staging scope, and it is the one that used to be invisible.** The other is the plan itself during execute. A fold appends narrative naming new files while leaving `## Expected Surface` untouched, so the spec's real footprint grows and its DECLARATION does not — and because the disjointness gate reads that declaration, the gate's error grows monotonically with epic age. Folds are steady-state behaviour in a maturing corpus, not an occasional event, so every drain widens real surfaces and none widens declared ones unless this obligation is honoured.

The **Fold** disposition therefore carries a same-act obligation, discharged in exactly one of two ways:

- **The fold adds a file or module surface** → update that spec's `## Expected Surface` in the SAME edit that appends the narrative. Not a follow-up, not a later pass: a fold whose declaration lands separately is a window in which the gate reads a surface that is already known to be wrong.
- **The fold adds no surface** → say so in the decision line. A fold that genuinely widens nothing (a sharpened rationale, a corrected count, a recurrence note) owes no surface edit, and recording that explicitly is what separates it from a fold that simply forgot.

The existing two-sided auditable-record rule carries this without a second mechanism: the decision line already names the message and the disposition, so it names the surface outcome alongside them.

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging decision \
  --plan-id {slug} --level INFO --message "inbox {message_name}: folded into PLAN-NN — {rationale}; expected surface {updated: +N entries | unchanged: adds no file surface}" --store orchestrator
```

⚠ **A collision recorded at Step 4 item 5 is evidence a declared surface was wrong.** When the parallelization-consequence reconciliation there surfaces an overlap the gate did not predict, the spec whose surface under-declared it is corrected under this same rule rather than noted and left.

**Verify rather than assume.** After a fold that updated a surface, the spec's new declaration is readable from the parser, not from the edit:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator corpus surfaces \
  --slug {slug}
```

A folded spec whose row reports a `claimed_count` that does not reflect the added surface has not discharged the obligation, whatever the narrative says.

**One carve-out, and it is [`cleanup.md`](cleanup.md)'s, not a second rule.** A spec whose surface genuinely IS a function of other plans' stays `derived` — an indeterminate status — and that declaration is permitted to stand, so a `derivation_status` in the indeterminate set is NOT by itself an undischarged obligation. Requiring the fold to convert such a spec to `declarative` would demand a declaration the spec cannot honestly make, and the gate is already safe without it: an indeterminate candidate is SEQUENCED rather than passed. What the fold owes in that case is the same thing cleanup.md asks for — say so explicitly in the decision line, recording that the spec is deliberately unpickable until those plans land. An unrecorded `derived` fold is undischarged; a recorded one is not.

### Step 6: Log and set the resume anchor

**Under inbox scan, state WHICH KIND OF ZERO a drained queue was, from `live_count`, `closed_senders` AND `invalid_count` together — never from `count`, and never from `live_count` alone.** `count` is the enumerated total, so it says only how many files were there; it cannot distinguish a queue that has nothing left from one whose senders have all declared they will send no more. The `inbox list` payload carries the discriminator directly:

| `live_count` | `closed_senders` | `invalid_count` | The conclusion to record |
|---|---|---|---|
| `0` | empty | `0` | **Empty** — nothing is queued and no sender has declared closure, so a later message is still possible. |
| `0` | non-empty | `0` | **Finished** — every named sender filed a `stream-end` marker, so no further message is coming from them. Name the senders. |
| `0` | any | `> 0` | **Blocked** — nothing drainable, but messages remain that the drain refuses to consume. This is neither finished nor empty; name the `invalid_count` and the Open Defects recording them. |

⛔ These are three distinct states and the log must not collapse them: recording a blocked queue as "empty" claims a completed drain over messages nobody read, and recording an empty queue as "finished" claims a closure no sender declared. A non-zero `live_count` at the end of a drain is itself a discrepancy — the drain did not consume what it enumerated — and is recorded as an Open Defect.

Log the analysis decisions and reconciliations:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging decision \
  --plan-id {slug} --level INFO --message "{analysis decision / reconciliation statement, each operator overlap answer}" --store orchestrator
```

When the proactive emit (Step 4 item 7 / Step 5 item 4) asked an overlap prompt, the message names each operator answer, with the content [`orchestrate.md`](orchestrate.md) Step 6 states for its own log line — not restated here.

The anchor is written to the anchor file, `resume_anchor.md`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status update-field \
  --plan-id {slug} --field resume_anchor --value "{next action}" --store orchestrator
```

START HERE renders the anchor, so regenerate the view after writing it, and commit the anchor file and `queue-view.md` together as `git -C {store_checkout}`:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator regenerate-view \
  --slug {slug}
```

## Output

```toon
status: success | error
display_detail: "analyze {slug}: {full-ship PLAN-NN | observation | N drained} reconciled"
slug: {slug}
mode: paste | on_disk | cross_repo | inbox_scan
granularity: full_ship | observation | -
plan: PLAN-NN | -
landing_report: landings/PLAN-NN.md | -
messages_scanned: {N}
messages_archived: {N}
messages_invalid: {N}
messages_archive_failed: {N}
landings_incomplete: {N}
drained[D]{message,kind,disposition}:
  orchestration-inbox-channel-001.md,landing,reconciled
  orchestration-inbox-channel-002.md,candidate-lesson,promoted
queue_items_retired: {N}
defects_added: {N}
watches_added: {N}
epic_md_bytes: {N} | unknown
relocation_candidate_count: {N} | unknown
relocation_unclassified_count: {N} | unknown
relocation_archive_state: present | absent | unlistable | unknown
relocation_archive_unreadable_count: {N} | unknown
relocation_scan: examined | not_examined
relocation_scan_reason: "refused_closed"
relocation_population[P]{section,section_present,entries_examined,candidates}:
  Open Defects,true,14,3
  Watches,true,9,1
overlap_prompts[P]{plan,candidate,shared_file_count,answer}:
  PLAN-NN,PLAN-KK,2,emit
emitted[E]{plan,command}:
  PLAN-NN,/plan-marshall task="implement .plan/orchestrator/{slug}/plans/PLAN-NN-{plan_slug}.md"
shortfall[S]{plan,reason}:
  PLAN-MM,"shares {paths} with PLAN-KK — declined by the operator"
resume_anchor: "{next action}"
```

`display_detail` is ≤80 chars, ASCII, no trailing period.

The block carries a singular half and a plural half, and `mode` says which half is live:

- **Single-item modes** (`paste` / `on_disk` / `cross_repo`) — `granularity`, `plan`, and `landing_report` carry the analysis result exactly as before (`plan` and `landing_report` carry `-` for the observation granularity). The drain fields carry `0` and `drained[]` is empty.
- **Inbox scan** (`inbox_scan`) — the singular fields `granularity`, `plan`, and `landing_report` carry `-`, and the per-message outcomes ride `drained[]`. `messages_scanned` counts every enumerated message, `messages_archived` counts those consumed and retired, `messages_invalid` counts those reported invalid and deliberately left un-archived, and `messages_archive_failed` counts those whose disposition was persisted but whose archival was refused (item 4a). `landings_incomplete` counts the `kind: landing` messages the drain-completeness check (Step 4) reported `complete: false` — the landings that carried only narrative or a partial facts block, each recorded as an Open Defect. A zero-drain with `landings_incomplete: 0` is what establishes that every REQUIRED fact drained — not that nothing whatsoever is outstanding, since the optional keys lie outside the check; a non-zero value names exactly the plans whose manual paste may still surface a required fact the inbox did not get. `messages_archived + messages_invalid + messages_archive_failed == messages_scanned` at a clean exit; a gap means a message was neither consumed nor recorded as a defect, and the epic ledger carries the discrepancy as an open defect. **The two lifecycle dispositions (item 2) are counted inside `messages_archived`**, because both archive — so the closure equation is unchanged by them and needs no fourth term. Each `drained[]` row's `disposition` is one of: the recorded Step 5b disposition (`promoted` / `folded` / `staged` / `discarded`); `reconciled` for a landing; `observed` for a finding absorbed by Step 5; `retired_by_successor` for a `lifecycle: superseded` row recorded as retired without running its `kind` branch (item 2); `stream_end_noted` for a `lifecycle: stream-end` control record noted as the sender's closure without being absorbed as an observation (item 2); `invalid` for an unprocessed message; or `archive_failed` for a processed message whose archival was refused.

This is a clean break, not a shim: there is one Output block, and a consumer reads `mode` to know which half to trust.

`epic_md_bytes`, `relocation_candidate_count`, `relocation_unclassified_count`, `relocation_archive_state`, `relocation_archive_unreadable_count`, `relocation_scan` and `relocation_scan_reason` carry the Step 4 relocation-candidate read through: the measured size of `epic.md`, the number of entries that qualified and were neither relocated nor kept, the number the detector could not classify, the archive's own read state beside the count of its unreadable rows, whether that read happened at all, and — when it did not — the refusal code that stopped it. `not_examined` is an ANSWERED absence and is never reported as a zero candidate count; a refused scan read no archive either, so `relocation_archive_state` and `relocation_archive_unreadable_count` are `unknown` there rather than an invented `present`/`0`. An archive state of `unlistable`, or a non-zero unreadable count, qualifies the zero: an archived plan id may exist that the read could not resolve; an `absent` archive holds no row and leaves it complete.

`overlap_prompts[]`, `emitted[]` and `shortfall[]` mirror the `orchestrate.md` `next` verb output shape (see there, which owns the row schemas) for every mode, with one blocking reason per unemittable candidate and one `overlap_prompts[]` row per overlap prompt the proactive emit asked — empty when it asked none.
