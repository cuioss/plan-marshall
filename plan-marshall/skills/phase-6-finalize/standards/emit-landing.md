---
lane:
  class: core
  cost_size: XS
name: default:emit-landing
description: Terminal machine-readable emission — assembles the run's facts into one kind:landing inbox message for the epic to drain, in the reserved terminal-emission band after every reporting step and before the archive move
order: 1000
default_on: true
presets:
  - local
  - standard
  - full
mutates_source: false
post_run_review: true
reads:
  - metrics
records_facts:
  - work_performed
implements: plan-marshall:extension-api/standards/ext-point-finalize-step
---

# Finalize Step: emit-landing

The terminal machine-readable emission. It assembles the run's facts — every finalize step's outcome and
typed facts, the deliverables, the PR reference, the token totals — into ONE `kind: landing` inbox
message the governing epic drains, and it is the LAST thing that happens before `archive-plan` moves the
plan directory. The payload it produces is specified by
[`../../plan-orchestrator/standards/landing-payload-spec.md`](../../plan-orchestrator/standards/landing-payload-spec.md);
this document is the producer, that document is the contract, and the drain-completeness check
(`_orchestrator_inbox.check_landing_completeness`) is the validator — the three share one spec.

**Why a dedicated terminal step, separate from `lessons-capture`.** The landing was historically emitted
inside `lessons-capture` at `order: 991` — before the run's own token totals (`record-metrics`, 998) and
the archive path exist, so the emission could not carry facts produced after it. This step occupies the
reserved terminal-emission band (`1000–1099`, see
[`../../extension-api/standards/finalize-step-order-bands.md`](../../extension-api/standards/finalize-step-order-bands.md))
so it runs AFTER every reporting step and can carry their facts. `lessons-capture` keeps its
candidate-lesson emission; only the landing moved here. Relocating a whole step past what it needed is
how the read-direction defect this epic tracks was created, so the two were separated deliberately.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

This step is **non-fatal**: a failure to read a fact or to write the landing never blocks archive (see
Error Handling) — but the emission is unconditional when the step runs, so a read failure degrades a
FIELD, never the whole message.

This document carries NO step-activation logic. Activation is controlled by the dispatcher in
`phase-6-finalize/SKILL.md` Step 3, driven solely by presence of `emit-landing` in
`manifest.phase_6.steps` (bare name — the dispatcher prepends `default:` when looking up the
dispatch-table row).

## The step exists only under an orchestrator

This step's WHOLE reason to exist is to write to an epic's inbox, and a non-orchestrated plan has no epic
inbox to write to. So it is composed **OUT** of a non-orchestrated plan at COMPOSE time — an observable
compose-time decision (a `[STATUS]` decision-log line naming the drop), never a silent runtime no-op that
leaves a dead step in the manifest. The compose gate is
`manage-execution-manifest`'s `_apply_terminal_emission_orchestration_gate`, which reads the plan's
`request.md` `source_id` and classifies it through the single sanctioned detector
(`_orchestrator_inbox.classify_source_id`) — no second detector, no new persisted field.

**Consequence for this body: when this step RUNS, the plan IS orchestrated by construction**, so it does
not re-resolve orchestration and it emits unconditionally. The `orchestrated` / `epic` runtime inputs
below are the dispatcher's already-resolved verdict, carried in so the body never re-issues the detection.

## Inputs

- `--plan-id` — plan identifier (required).
- `--iteration` — finalize iteration counter (accepted for contract compliance).
- `{worktree_path}` has been resolved at finalize entry (see SKILL.md Step 0).

**Orchestration context (resolved once per finalize entry by the dispatcher, never re-derived here)**: this step writes to
the epic inbox, so it consumes the same orchestration verdict `lessons-capture`,
`plan-retrospective`, and `finalize-step-preference-emitter` consume. The dispatcher resolves it once per finalize entry
at Step 3 entry — `phase-6-finalize/SKILL.md` Step 3 § "a0. Resolve orchestration context (Step 3
entry)" (`manage-plan-documents request read --section source_id`, then `orchestrator inbox detect`) —
before the step loop and independent of any step's resumable skip, so it holds the verdict when this
inline step runs at `order: 1000` on every finalize entry, a re-entry included.

- `orchestrated` — bool; `true` by construction when this step runs (see above). This step MUST NOT
  re-issue either resolution call.
- `epic` — string; the epic slug the landing is addressed to. Same must-not-recompute obligation.

## Ordering rationale

`order: 1000` is the reserved terminal-emission band's first slot. This step is `post_run_review: true`:
its output is a derived record of the just-finished run (P1), and the facts it carries include the merge
outcome and the token totals, which are only determined at or after the merge gate `branch-cleanup` (70)
and `record-metrics` (998) respectively (P2). It therefore MUST run after those, and `1000` places it
after every reporting step. It runs BEFORE `archive-plan` (1100), which `destroys: [plan-directory]` — so
`manage-status`, `manage-solution-outline`, and `manage-execution-manifest` reads still resolve in place
when this step runs. `1001–1099` stays reserved for a future co-terminal step; this step does not consume
the whole band.

**The derived-figure timing rule.** Every count a landing carries is DERIVED, not authored — the token
totals, the deliverable counts, the per-step outcomes, the merge state. A derived figure is taken AFTER
the last event that can change it; taken any earlier it is not an early reading of the same number but a
different number, and the landing reports it as settled. The rule has two distinct consequences, and the
`order: 1000` placement is what satisfies both:

- **The last event may be a step that has not run yet.** A figure derived before the review cycle closes
  misses whatever that cycle changes, which is why this step sits after `branch-cleanup` (70) and
  `record-metrics` (998) rather than beside the step that happens to produce each input.
- **The producer completes before the consumer reads.** The landing is drained by the orchestrator well
  after this step returns, so a figure that is still moving when the message is written is read by the
  consumer as a final one. There is no later correction path: `archive-plan` (1100) destroys the plan
  directory immediately after, so whatever this step emits is what the epic sees.

Where a figure genuinely cannot be settled by the time this step runs, it is recorded as a gap through
the degraded-value vocabulary of [§ Which degraded token a field gets](#which-degraded-token-a-field-gets)
— never as a provisional number presented as final.

## Workflow

### Step 0: Defensive orchestration guard

The compose gate guarantees this step is absent from a non-orchestrated plan, so reaching this body means
the compose gate classified the plan orchestrated. Check the `epic` input against that: when `epic` is
empty (or `orchestrated` is false), the two verdicts contradict each other — the compose gate classified
the plan orchestrated, and the dispatcher supplied no epic. Do NOT write a landing to nowhere, and do NOT
record a skip. Log a WARNING naming the contradiction, then record a `loop_back` to `6-finalize` carrying
`work_performed=false`, and return:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level WARNING \
  --message "[VERIFY] (plan-marshall:phase-6-finalize:emit-landing) orchestration verdict contradiction - the compose gate classified this plan orchestrated (emit-landing is in the manifest) but the dispatcher supplied no epic (orchestrated={orchestrated}); emitting no landing and looping back so archive-plan is not reached"
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step emit-landing --outcome loop_back \
  --loop-back-target 6-finalize \
  --fact work_performed=false \
  --display-detail "no epic supplied, landing not emitted"
```

**Why `loop_back` and not a skip.** A skip here is the same fail-open shape the failed-write branch
rejects (see § Error Handling): a `skipped` record does not stop the FOR loop, so `default:archive-plan`
(order 1100, `destroys: [plan-directory]`) runs next in the same pass and destroys the only copy of the
run's facts, while the one step that should have written the landing reports a clean skip. There is no
later entry on which the landing could still be written. `loop_back` keeps the run recoverable: it stops
the loop advancing past this step so `archive-plan` is never reached, and the re-entry re-fires this step
with the verdict the dispatcher resolves at Step 3 entry (see [`../SKILL.md`](../SKILL.md) Step 3 § "a0.
Resolve orchestration context (Step 3 entry)"). The `max_iterations` ceiling bounds the retry, so a
persistently contradictory verdict halts the run for the operator instead of spinning — and a halted,
un-archived plan is the recoverable end state, a destroyed one is not.

### Step 1: Read the run's facts

Read each fact from its authoritative source. Every read is on the LIVE plan directory (archive has not
run yet). A read that does not produce a value degrades its FIELD, never the whole message; which
degraded token it writes is decided by the CONDITION, and the rule is spelled out under the source list
below.

1. **Per-step outcomes and typed facts** — the phase-6 step records:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read \
     --plan-id {plan_id}
   ```

   Read `metadata.phase_steps["6-finalize"]` — a dict of `{step_name: {outcome, display_detail, facts}}`.
   The `facts` sub-dict is the typed per-step facts each step recorded via `mark-step-done --fact`
   (`branch-cleanup`'s `merge_mechanism` / `action`, `record-metrics`'s `total_tokens` /
   `total_wall_seconds`, `sonar-roundtrip`'s scan facts, `functional-review`'s verdict facts,
   `code-review`'s finding counts, and so on). These are transcribed into the payload as-is — do NOT
   re-narrate them into prose.

2. **Composed step order** — the order the manifest declares, so the landing carries the composed order
   rather than a re-narrated one:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest read \
     --plan-id {plan_id}
   ```

   Read `phase_6.steps` (bare step IDs, composed order).

3. **Deliverables** — count and completion from the solution outline:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline read \
     --plan-id {plan_id}
   ```

4. **PR reference, merge state, and owed cleanup** — the STEP's own recorded claim, never a
   corroboration (see the payload spec's finding #4: a contradiction of a step's merge claim is operator
   narrative, not a fact this step fabricates). All three are **typed facts**, read from the `facts`
   sub-dict of the step records in item 1 — do NOT re-parse any of them out of a `display_detail` string:

   - `pr` ← `create-pr`'s `pr_number` fact, rendered as `#{pr_number}`.
   - `merge_state` ← `branch-cleanup`'s `merge_state` fact, transcribed verbatim over the payload
     spec's full five-value vocabulary: `merged` / `open` / `closed` / `unknown` / `n/a`. `closed` is
     a PR the merge queue dequeued without merging and `unknown` is a PR whose state could not be
     read — neither collapses into `open`. See
     [`../../plan-orchestrator/standards/landing-payload-spec.md`](../../plan-orchestrator/standards/landing-payload-spec.md)
     § "Required machine-readable fact keys" for what each value asserts. Transcribe whatever the step
     recorded; never narrow it to a shorter set, and never substitute a value the run did not observe.
   - `cleanup_owed` ← `branch-cleanup`'s `cleanup_owed` fact, transcribed verbatim (`true` / `false`).
     It is the structured carrier of cleanup the run still owes — the only one for a PR the merge queue
     dequeued, whose `merge_state=closed` is a fully-readable value that would otherwise leave the
     landing looking complete and clean.

5. **The runtime stamp** — which harness, model, effort and plan-marshall version produced the run,
   read from the plan's `status.json` metadata that phase-1-init Step 8a.6 stamped through the
   orchestrator preflight hook. The start-time stamp cannot see a model switch that happened after
   plan start, so FIRST refresh the measured attributes at the landing (the last moment the run can
   be measured):

   ```bash
   python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator refresh-runtime-stamp \
     --plan-id {plan_id}
   ```

   The verb re-runs the measured read and merges it into the stamp: a tree that gained a second
   model becomes `model: mixed` with both labels, and a tree that collapsed back to one loses the
   stale `models`/`variant`. A re-read that CANNOT reach its source keeps the start-time value; when
   that value was itself measured its provenance is recorded as `model_source: measured_at_start`
   (`effort_source` likewise), while a SELF-REPORTED value keeps `self_reported` — never `unknown`
   over a value the run actually measured, and never a measurement tag on a value that was
   self-reported. Then read the fields
   (`manage-status` `metadata --get`, one field per key):

   - `harness` ← `metadata.harness`, `model` ← `metadata.model`, `effort` ← `metadata.effort`, and
     `plugin_version` ← `metadata.bundle_version`.
   - When the stamped `model` is `mixed`, the distinct `{model}/{variant}` labels are in
     `metadata.models`: write THOSE as the `model` fact rather than the bare `mixed`, so the landing
     names the models the run actually used (the payload spec's `model` row defines the list form).
   - When the stamp carries `metadata.variant` beside a single-model `metadata.model`, write `model`
     as `{metadata.model}/{metadata.variant}` (for example `deepseek-v4.1-flash/high`) — the
     `{model}/{variant}` form the payload spec's `model` row defines. A stamp with no `variant`
     leaves the bare model. For a SINGLE-MODEL OpenCode stamp `metadata.effort` is that same measured
     variant, so the two values agree. A `mixed` tree whose models share one variant still measures
     that variant as `effort`; only a `mixed` tree whose variants DIFFER has no single variant, so
     `effort` keeps its start-time value and tag (`measured_at_start` when it was measured,
     `self_reported` when the LLM reported it) and the model list carries the variants.
   - `executor_version` ← `metadata.executor_version` — OPTIONAL; omit the key when the stamp carries
     none rather than writing a degraded value.
   - A field whose stamp is ABSENT or unreadable is written as `unknown`. These four are REQUIRED, so an
     `unknown` there records the landing as INCOMPLETE — which is the honest outcome, never a reason to
     substitute a settled-looking value.

6. **The review counts** — the three review numbers are the PR's `review-gate` verdict read at emit
   time, the same parser the merge gate uses (`landing-payload-spec.md` owns the keys). When the run
   created a PR, call the plan-less verb and read its three count fields, passing the plan's
   `pr-comment` findings store (`manage-findings list --plan-id {plan_id} --type pr-comment`) — the
   lifecycle's review-bot handling record:

   ```bash
   python3 .plan/execute-script.py plan-marshall:runbook-lane:runbook_lane review-gate \
     --pr-number {pr_number} --plan-id {plan_id}
   ```

   `--plan-id` makes the verb read the plan's `pr-comment` findings store and map each parsed
   review-body finding to its source provider comment's recorded disposition: `fixed` requires a
   stamped fix commit (a task-allocation reason alone is not completed handling), every other
   terminal resolution requires a stated reason, and the disposition disposes every finding parsed
   from that review body only while the live comment's body-version edit term and stored raw-body
   digest match; a pending, missing or version-mismatched record disposes none. The lifecycle has no progress-file `--disposition` rows,
   so it passes `--plan-id`; a caller that recorded row-keyed progress dispositions instead passes
   one `--disposition` per finding in the verb's `{reviewer} {section} {id} — {sha|reason}` form.
   Write `unresolved_review_threads` and `review_body_findings_total` from the returned verdict. A
   readable verdict writes its measured integers, including a measured `0` when the PR has no review
   threads or body findings — a reviewed PR with none is a measured `0`, never `n/a`. For
   `review_body_findings_handled`: when `review_body_findings_total` is `0`, write the verdict's
   measured `0`; when the total is above zero and the verdict reports
   `review_body_findings_handled_complete: true`, write the measured count (equal to the total);
   when the total is above zero and `review_body_findings_handled_complete` is `false` — the run
   holds no disposition record for a parsed finding, the findings store could not be read, or one
   body finding is still undisposed — write `unknown` for that key (incomplete, honestly) rather
   than a false `0` or a partial figure, and still write the two other measured keys. A read that
   fails — the verb returns an error, its verdict carries no count fields, or its provider is not
   GitHub (`undecidable_read`) — writes `unknown` at all three keys, never `n/a`. When the run
   created no PR (its `pr` fact is `n/a`), write `n/a` at all three keys: the absence is observed,
   never `unknown`.

#### Which degraded token a field gets

Every field above keeps its key. WHICH degraded token stands in for a missing value is decided by the
CONDITION, never by the key (Error Handling):

- **There is no value to read** — no PR was ever created, the step legitimately did not run: write
  `n/a`. It asserts an absence the run observed, which at `pr`, `merge_state`, `cleanup_owed` and
  `sonar_open_new_issues` is a real answer.
- **The value could not be read** — the source errored, or the fact is absent for a reason this step
  cannot establish: write `unknown`. It asserts that nothing was observed, so it is a recorded gap at
  EVERY key, `pr`, `merge_state`, `cleanup_owed` and `sonar_open_new_issues` included.

Never write `n/a` for a value that could not be read — `unknown` is the token for that. `n/a` is exempt
at `pr`, `merge_state`, `cleanup_owed` and `sonar_open_new_issues`, so a failed read routed to it drains
as a settled fact: a
merge state nobody observed, reported to the epic as "no PR exists". Writing the honest `unknown` never
blocks the emission; it only records the gap the run actually has.

### Step 2: Assemble the machine-readable landing payload

Stage the payload body with the `Write` tool. The body is: an optional one-line narrative headline, the
required `landing-facts` fenced block, and an optional `## Residue` section for the narrative-only class.

```text
Write {plan_dir}/work/inbox-payload.md
```

The body has three parts, in order:

1. **An optional one-line narrative headline** under a `## What landed` heading — e.g. `{plan_id} shipped as {pr} ({merge_state}).`
2. **The required `landing-facts` fenced block** — it MUST open with the exact line stated below and close with a bare fence, and MUST carry every required key from the payload spec — `schema=landing-facts/1`, `plan_id`, `pr`, `merge_state`, `cleanup_owed`, `deliverables_total`, `deliverables_done`, `total_tokens`, `harness`, `model`, `effort`, `plugin_version`, `steps` (comma-joined `{step}:{outcome}` in composed order), `unresolved_review_threads`, `review_body_findings_total`, `review_body_findings_handled` and `sonar_open_new_issues`. A value the run has none of — no PR was created, the step did not run — is written as `n/a`, and a value this step tried to read and did not obtain is written as `unknown` (Step 1 states the two conditions); either way the key stays present. ⚠ **A degraded value is not a fact, and the consumer says so:** `n/a` is accepted for `pr`, `merge_state`, `cleanup_owed` and `sonar_open_new_issues` — "no PR exists", "no cleanup step ran" and "this project does not analyse with Sonar" are real end states — but for `plan_id`, `deliverables_total`, `deliverables_done`, `total_tokens`, `harness`, `model`, `effort`, `plugin_version`, `steps`, `unresolved_review_threads`, `review_body_findings_total` and `review_body_findings_handled` the drain's completeness check reads it as MISSING and reports the landing INCOMPLETE. Writing `n/a` there is still the correct thing to do when the fact genuinely does not exist (it never blocks the emission), but it is recorded as a gap rather than absorbed as a value — see [`landing-payload-spec.md`](../../plan-orchestrator/standards/landing-payload-spec.md) § "Required machine-readable fact keys". The four review-and-Sonar numbers are MEASUREMENTS, written from the merge gate's own reads — the three review counts from `review-gate` read at emit time (Step 1) and the Sonar figure from the run's Sonar read — and never recalled from the review cycle; the lifecycle's `sonar-roundtrip` step counts issues without the hotspots, so a lifecycle landing's Sonar figure remains incomplete until the Sonar read supplies them. A landing whose review gate read succeeded carries its three measured counts when the handled count is complete (`review_body_findings_handled_complete: true`, including a measured zero total); an incomplete handled count writes `unknown` at `review_body_findings_handled`, a failed read writes `unknown` at all three keys, and a run with no PR writes `n/a`. ⚠ **The could-not-read class is stricter, and it has no carve-out:** a value asserting only that a state could not be READ — written `unknown` — is a gap at EVERY required key, `pr`, `merge_state`, `cleanup_owed` and `sonar_open_new_issues` included, so it never inherits the exemption `n/a` gets at those four. Writing it when a state genuinely could not be read stays CORRECT producer behaviour and never blocks the emission; the landing is simply recorded INCOMPLETE at that key, which is the honest outcome. Never substitute a settled-looking value for one the run did not observe — a fabricated state is worse than a recorded gap. Optional keys (`epic`, `total_wall_seconds`, per-step `step.{name}.{fact}=…`) MAY follow. The block's contents are `key=value` lines:

The block opens with this exact line — three backticks, then the info string, with nothing
between them (the example block below repeats it as its first line):

    ```landing-facts

```landing-facts
schema=landing-facts/1
plan_id={plan_id}
epic={epic}
pr={pr}
merge_state={merge_state}
cleanup_owed={cleanup_owed}
deliverables_total={N}
deliverables_done={M}
total_tokens={tokens}
total_wall_seconds={seconds}
harness={harness}
model={model}
effort={effort}
plugin_version={plugin_version}
executor_version={executor_version}
steps={step1}:{outcome1},{step2}:{outcome2},...
unresolved_review_threads={threads}
review_body_findings_total={body_findings_total}
review_body_findings_handled={body_findings_handled}
sonar_open_new_issues={sonar_open_new_issues}
```

**The runtime-stamp keys.** Always emit `harness={harness}`, `model={model}`, `effort={effort}` and `plugin_version={plugin_version}` after `total_wall_seconds` — the plan metadata phase-1-init Step 8a.6 stamped (`metadata.harness`, `metadata.model`, `metadata.effort`, `metadata.bundle_version`), or `unknown` when a stamp is absent. They are REQUIRED: an `unknown` there records the landing as INCOMPLETE, which is honest rather than blocking. `executor_version={executor_version}` — the `metadata.executor_version` value — is OPTIONAL; omit the key when the stamp carries none. Never substitute a settled-looking value for one the run did not stamp: a `transcripts: none` run whose token figures read `unknown` is only interpretable beside the harness and model that explain why.

**The functional verdict facts.** When `functional-review` recorded its step, transcribe its four
verdict facts as optional per-step keys after the required ones —
`step.functional-review.deliverables_met`, `step.functional-review.deliverables_met_with_residuals`,
`step.functional-review.deliverables_not_met` and `step.functional-review.criteria_unevidenced` — each
carrying the integer the step recorded. They are how an epic learns whether its plan delivered what it
was asked to deliver without parsing a `display_detail` string. A step record that carries none of
them (the review was not in the manifest, or never produced a verdict) contributes no such key; the four are optional, so
their absence leaves the landing complete. Their meaning is specified in
[`landing-payload-spec.md`](../../plan-orchestrator/standards/landing-payload-spec.md) § "Functional
verdict facts".

**The code-review counts.** When `code-review` recorded its step, transcribe its three finding counts
as optional per-step keys after the required ones — `step.code-review.blocking_count`,
`step.code-review.advisory_count` and `step.code-review.rules_cited` — each carrying the integer the
step recorded. They are how an epic learns how the code review judged the change without parsing a
`display_detail` string. A step record that carries none of them (the review was not in the manifest,
or never produced findings) contributes no such key; the three are optional, so their absence leaves
the landing complete. Their meaning is specified in
[`landing-payload-spec.md`](../../plan-orchestrator/standards/landing-payload-spec.md) § "Code-review
counts".

3. **An optional `## Residue` section** — narrative-only items the epic should track that no step recorded as a fact (a contradicted merge claim, a review-bot withdrawal, a producer-gap the run could not mechanise). Omit the section when there is none.

The `## Residue` section is prose by design and is NOT validated by the completeness check — it is where
the irreducibly-narrative half of the delta rides. Do NOT put a required fact there; required facts belong
in the fenced block. The anti-pattern list for payload bodies (inline `python -c`, shell command
substitution, `#`-bearing heredocs) applies here exactly as it does for lesson bodies — the `Write`-first
staging is the shell-safety reason it exists.

### Step 3: Write the landing message

Exactly ONE `kind: landing` message per orchestrated finalize run:

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator inbox write \
  --slug {epic} --sender-type plan --sender-id {plan_id} --kind landing \
  --payload-file {plan_dir}/work/inbox-payload.md
```

The envelope schema, the `kind` enum, and the header-field table are owned by
[`../../plan-orchestrator/standards/inbox-envelope.md`](../../plan-orchestrator/standards/inbox-envelope.md)
and the payload body by
[`../../plan-orchestrator/standards/landing-payload-spec.md`](../../plan-orchestrator/standards/landing-payload-spec.md);
do not restate them here.

This step writes only UNTRACKED plan state under `.plan/` (the staged payload body), so its
`mutates_source: false` fact is unchanged and it never reaches the dispatcher's commit instrumentation
at all — item 5f reads the declared `mutates_source` fact first and skips (a)-(d). The declaration is
not trusted blind: this step also declares `post_run_review: true`, so item 5f's sub-item (0) observes
the MAIN CHECKOUT on return (the worktree is gone by this order) and reports any dirty TRACKED path —
source, or a tracked `.plan/` config/descriptor, the exemption being keyed on git trackedness rather
than the path prefix — as a non-blocking WARNING plus a recorded finding.

### Step 4: Mark step done

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step emit-landing --outcome done \
  --fact work_performed=true \
  --display-detail "landing -> epic {epic}"
```

The `display_detail` string appears in the renderer's per-step `[OK]` row.

`work_performed=true` records that a landing message actually reached the inbox on this path. The
step declares `records_facts: [work_performed]` because its terminal call sites disagree about whether
the characteristic work happened: this one emitted a landing, while the Step 0 contradiction guard and
the failed-write branch below each record `work_performed=false` having emitted none. `records_facts` is the union over terminal call sites, and
a `loop_back` is a terminal call site, so the declaration covers both.

A consumer asking *"did this run actually emit a landing?"* reads the fact rather than the outcome.
Since the failed-write branch became `loop_back`, `outcome: done` on this step does now imply the
landing was written — but the fact remains the thing to read, because it is what the union declares and
what survives a future branch that reintroduces a work-free `done`.

## Error Handling

| Scenario | Action |
|----------|--------|
| A fact read (`manage-status` / `manage-solution-outline` / `manage-execution-manifest` / `review-gate`) returns an error, or the fact is absent for a reason this step cannot establish | Write that field as `unknown` in the fenced block (key still present) and continue — a degraded field never blocks the emission or archive, and `unknown` records the gap at every key instead of claiming an end state at the four where `n/a` is exempt |
| A fact has no value to read: its step did not run (the manifest excluded it), or there is no such thing (no PR was ever created) | Write that field as `n/a` in the fenced block (key still present) and continue — the absence was observed, so at `pr`, `merge_state`, `cleanup_owed` and `sonar_open_new_issues` it IS the answer |
| `orchestrator inbox write` returns an error | Log the failure, then mark **`loop_back`** to `6-finalize` recording `work_performed=false` (the call is spelled out below). This does NOT silently continue: the landing is the plan's only machine-readable hand-off to the orchestrator, and `default:archive-plan` (order 1100) destroys the plan directory immediately after this step |
| `epic` is empty / `orchestrated` is false while the step is in the manifest | Step 0 fires — no landing is written, a WARNING names the contradiction (compose gate classified the plan orchestrated, dispatcher supplied no epic), and the step records **`loop_back`** to `6-finalize` with `work_performed=false`, never `skipped`, so `default:archive-plan` is not reached |

The failed-write branch terminates with this call — spelled out rather than left to prose, because it
is, with the Step 0 contradiction guard, one of the two terminal branches on which no landing was
emitted:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step emit-landing --outcome loop_back \
  --loop-back-target 6-finalize \
  --fact work_performed=false \
  --display-detail "landing write failed: {error}"
```

**Why `loop_back` and not `done` or `failed`.** A landing that was never written is not recoverable
after this step: `default:archive-plan` at order 1100 declares `destroys: [plan-directory]` and moves
the plan out from under every later reader, so whatever this branch records is the last chance to keep
the run recoverable. The three candidate outcomes are not interchangeable here:

- **`done`** is skipped on re-entry ([`../SKILL.md`](../SKILL.md) § Resumability: *"Skip dispatch
  entirely … do not re-execute"*), so the retry never happens and the landing is lost silently.
- **`failed`** does not help either, and for a less obvious reason: a leaf's own `failed` record does
  **not** halt the FOR loop — item 5e records an `error` execution-log row and the loop advances, so
  `archive-plan` still runs and still destroys the directory. Only the *post-dispatch guard*
  (`step_record_missing`) halts, and that is a different path.
- **`loop_back`** is the one outcome that does both halves: it stops the FOR loop advancing past the
  marked step — on the default `loop_back_without_asking: true` the dispatcher breaks and re-enters
  the loop from the start, and on `false` it halts and returns control — so `archive-plan` is not
  reached either way, and the general resumability rule re-fires the step on re-entry (*"treat as no
  record"*). The `max_iterations` ceiling bounds it, so a persistently failing inbox cannot spin.

This is the same defect shape as `branch-cleanup` Branch F, and it takes the same remedy — a `done`
record standing in for work that did not happen, on a step with no re-entry override.

## Related

- [../../plan-orchestrator/standards/landing-payload-spec.md](../../plan-orchestrator/standards/landing-payload-spec.md) — the payload contract this step produces (single source of truth for the required fact keys)
- [../../plan-orchestrator/standards/inbox-envelope.md](../../plan-orchestrator/standards/inbox-envelope.md) — the envelope schema and the `landing` kind
- [finalize-step-preference-emitter.md](finalize-step-preference-emitter.md) — the inline post-merge-ordered finalize-step exemplar this step is modeled on
- [../../extension-api/standards/finalize-step-order-bands.md](../../extension-api/standards/finalize-step-order-bands.md) — the reserved terminal-emission band this step occupies
