# Landing Analysis: PLAN-LB-203 — Split a task that edits a very large file by method or region batch

epic: live-blockers
workstream: WS-01
pr: #2114 (merge commit ab84e3f2830300d3b309c7357bfba9767e46734e, base main)

> Landing record for one shipped plan. Runbook lane, sender `rb-lb-203-large-file-task-split`, inbox message `-001`.
> The landing narrative was treated as a lead and corroborated against git, the CI abstraction and the merged files.

## Deliverable Fidelity vs Spec

PR state read through the CI abstraction: `state: merged`, merge commit `ab84e3f28`, base `main`, committer date
2026-12-07T15:43:05Z (the message was filed 24 minutes later, so no clock skew). `git show --stat` shows 7 files,
+124/-7. Review numbers re-read from the provider with `runbook_lane review-gate --pr-number 2114 --required-reviewer
coderabbit`: 0 unresolved threads, 0 review-body findings, `merge_allowed: true` — equal to the landing's claims, so there
is no difference to classify. `review_body_findings_handled` is 0 of 0, so there is nothing to re-verify.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 task-split standard in `phase-4-plan`, threshold once, measurement, region declaration, linked from the task-creation step | shipped-as-specified | New `phase-4-plan/standards/large-file-task-split.md` (93 lines): § Threshold `:33`, measurement `:39-47`, region shape `:49-86`; linked at `phase-4-plan/SKILL.md:408` (Step 6) and `:176` (index). The new file is not in the spec's declared surface (a deliverable that adds a file did not declare it) |
| D2 cost-sizing consults the split rule first | shipped-as-specified | `cost-sizing.md:110` (consultation contract), `:104` rewritten |
| D3 `partial_envelope` named in the execute recovery standard | shipped-modified | `recovery.md:52-67` is a new section; the spec's hypothesis that `recovery.md` already classified envelope causes is REFUTED (at the parent it held only git recovery, `recovery.md:5-50`), as the landing reports. Reachability added in `execution.md` § B7 (`:285`) and `phase-5-execute/SKILL.md` (`:122`, `:944`), neither declared |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, resolved on the
`orchestrator.analyze` surface), and the orchestrator re-read the `checked` points listed below at their `file:line`
before writing them here. The reading is **by reading, no build, no test run, no write**.

- **Dispatch:** one read-only leaf per landing — reason: reading seven documents and the code they cite (the envelope
  assigner, the manifest `compose` surface, the tool-usage table) is the depth the dispatch rule exists for, and one
  landing's read must not share context with another's.
- **Re-read by the orchestrator:** `recovery.md:1-68`, `large-file-task-split.md:1-94`, the `compose --help` required
  arguments, and `tool-usage-patterns.md:26`. Points not re-read are marked below.
- **Verdict:** layer 1 findings (3 minor, 1 settled hypothesis); layer 2 findings (1 minor); layer 3 findings (1 major,
  9 minor) — a layer-3 defect is present.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | Spec premises hold at the parent: the only `10K` reference in `phase-4-plan/SKILL.md` is `:176`, and `cost-sizing.md:104` names unusually large files only as a consultation case | checked | confirms | `SKILL.md:176`, `cost-sizing.md:104` at parent `7f610b9` — not re-read |
| L1-2 (minor) | The HYPOTHESIS that `recovery.md` classifies envelope failure causes is refuted; the termination-cause classification lives in `execution.md:216-225` | checked | refutes | `recovery.md:5-50` — re-read; `execution.md:216-225` not re-read |
| L1-3 (minor) | The spec reads the 10K rule as a planner sizing signal; `dispatch-granularity.md:42` makes it a floor for whether a dispatch is worth making, and task sizing is cost-sizing plus the bin-packer (`_tasks_envelope.py:69-145`) | checked | refutes | not re-read |
| L1-4 (minor) | "`breaking-refactor-task-split.md` left unchanged" cannot hold with D3: a recovery-created batch must satisfy planned-failure condition 2, which requires the `depends_on` edge to be declared at planning time (`breaking-refactor-task-split.md:44`) | checked | refutes | not re-read |
| L1-5 | The verify-first calibration figures match: `orchestrator.py` 11,881, `runbook_lane.py` 5,438, `phase-6-finalize/SKILL.md` 2,622 | checked | confirms | not re-read |

L1-2 refutes a HYPOTHESIS the spec already marked verify-at-outline, and the landing absorbed it (it states the
refutation); the plan is shipped, so no `corpus set-verdict` call was made — the spec leaves the live corpus with this
reconciliation.

**Layer 1 verdict:** findings — 3 (L1-2, L1-3, L1-4), all minor

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `large-file-task-split.md`, `SKILL.md:176,408` | none (documentation) | the new standard file was not in the declared surface | checked |
| D2 | `cost-sizing.md:104,110` | none (documentation) | none | checked |
| D3 | `recovery.md:52-67`, `execution.md:285`, `phase-5-execute/SKILL.md:122,944`, `breaking-refactor-task-split.md:44` | none (documentation) | three files outside the declared surface, each explained by D3 | checked |

- **L2-1 (minor):** no deliverable has a check that can fail; nothing pins the single-threshold constraint or the
  cross-reference anchors. Documentation-only plans carry no test by spec, so this is noted, not a gap against the spec.
- No existing heading was removed or renamed (diff of all seven files; the only heading added is `recovery.md:52`),
  and the cross-references the new standard carries resolve — not re-read.
- Not shown by reading: that quality-gate, plugin-doctor and the link check pass on the seven files.

**Layer 2 verdict:** findings — 1 (L2-1); not shown by reading — 1

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `recovery.md:63` | The recovery step "raise the manifest `phase_5.envelope_count` by re-running `manage-execution-manifest compose --envelope-count {N}`" | `compose` also requires `--plan-change-type`, `--track` and `--scope-estimate` (`compose --help`), so the call as written is rejected. The leaf adds that a full call overwrites the whole manifest and re-snapshots step lists and step-params, losing mid-phase per-plan overrides, and that `compose` is the only writer of `envelope_count` — that consequence was not re-read | major |
| L3-2 | `recovery.md:62` | "Creation joins the lowest envelope with capacity" | `assign_envelope_at_creation` joins the lowest envelope that still has a pending or in-progress task, with no capacity check (`_tasks_envelope.py:166-173,194-198`), so the stalled task's own envelope is what replacements join — not re-read | minor |
| L3-3 | `large-file-task-split.md:47` | The planner is told to run `wc -l {target_path}` through Bash and that it is "not one of the content-reading commands the project's shell rule names" | `tool-usage-patterns.md:26` pairs `wc -l` via Bash with a Glob alternative; the project's no-shell-file-operation rule applies — whether the hook blocks it is not shown | minor |
| L3-4 | `large-file-task-split.md:59`, `:73` | The example at `:73` declares two ranges (`120-150,900-910`) with the single anchor `applyDiscount()` | breaks the standard's own rule at `:59` (one stable anchor per range) | minor |
| L3-5 | `large-file-task-split.md:60`, `:73-76` | One example file carries two separate `k/n` sequences (two batches labelled `1/2`, two labelled `2/2` in `Engine.java`) | the line format does not identify which split a batch belongs to, so the `:60` claim that completeness and disjointness are checkable from descriptions alone does not hold | minor |
| L3-6 | `large-file-task-split.md:15`, `:17`; `recovery.md:64` | An implementation batch k takes the planned-failure exception | later same-file batches k+1..n depend only on batch k and may run before the test-contract task, failing verification on the still-broken tests; nothing orders them after it — an inference over the re-read sentences, not run | minor |
| L3-7 | `execution.md:285`, `recovery.md:65` | The recovery marks the stalled task `infeasible` | no operator question as phase-5 Step 11 "For infeasible blocks" requires; the paragraph both replaces the generic escalation and ends "only the remedy the operator sees is named" — not re-read | minor |
| L3-8 | `execution.md:222,235,285` | The evidence test "write target above the large-file threshold" / "reason names the context-window limit" | no step instructs the orchestrator-side line count, and the record-dispatch-boundary flags carry no reason field, so the evidence is not observable as written — not re-read | minor |
| L3-9 | `recovery.md:56`, `:63` | "one verification-boundary group per run", "every replacement its own envelope" | dispatches small sequential same-file batches one envelope each, which `dispatch-granularity.md:83-95` calls the worst shape when iterations are cheap — not re-read | minor |
| L3-10 | `recovery.md:58`, `:3` | "Partition what remains" says nothing about the half-applied uncommitted edits the exhausted envelope left; the file's purpose line (`:3`) still says "when external state shifts during phase-5-execute" | batch boundaries must each verify, so the leftovers need a rule; the purpose line is stale — re-read | minor |

Info, leaf-checked, not re-read: `partial_envelope` is a decision-log label only, so metrics cannot count it (a named
cause, as the spec asked); point-in-time line counts of named files are embedded at `large-file-task-split.md:35` and
will drift (re-read: they are there).

**Layer 3 not shown by reading:** whether 2,000 lines separates files that fit an envelope from those that do not;
whether a `compose` overwrite also drops `execution_log[]`; whether `batch-add` calls `assign_envelope_at_creation`;
whether trailing replacement envelopes with higher ids run before dependants already in lower-numbered ones; whether
the PreToolUse hook or the OpenCode guard blocks `wc -l`; the landing's claim that review required the out-of-surface
edits (the review text was not fetched).

**Layer 3 verdict:** findings — 10 (1 major, 9 minor); not shown by reading — 6

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md | No version history, no timestamps, current state only | conforms | the seven files (line counts are not timestamps; the embedded sizes are a drift risk, L3 info) |
| CLAUDE.md | No duplication, cross-reference instead | deviates | the verification-boundary descent is repeated at `recovery.md:58` from `large-file-task-split.md:17-20`; the chain-tail sentence appears at `large-file-task-split.md:79` and `recovery.md:59` (both re-read); the condition-2 sentence is duplicated at `breaking-refactor-task-split.md:44` and `phase-5-execute/SKILL.md:944` (not re-read) |
| CLAUDE.md | No shell file operations | deviates | `large-file-task-split.md:43-47` (L3-3) |
| CLAUDE.md | Workflow steps: no improvisation, no invented arguments | deviates | `recovery.md:63` (L3-1); `commit-add`, `batch-add` and `update --envelope-id/--status infeasible` are real verbs |
| spec | Threshold stated in one place | conforms | `large-file-task-split.md:33` (re-read); the other documents cite it without the number — not re-read |
| spec | No runtime check added to the task runner | conforms | no phase-5 task-loop step added; `execution.md:285` classifies, it does not check |
| spec | Keep existing section anchors | conforms | no heading removed or renamed across the seven diffs |
| spec | `breaking-refactor-task-split.md` left unchanged | deviates | `:44` changed (L1-4) |
| spec | Edits confined to the declared surface | deviates | `phase-5-execute/SKILL.md`, `execution.md`, `breaking-refactor-task-split.md` and the new standard file, each explained by a deliverable |
| CLAUDE.md | Tests and quality-gate green | not_shown_by_reading | no run; the landing reports `quality-gate` green at `8c9e6dfe0` and CI `verify` green at `45fccd645` |

## Minors kept here (no deliverable)

Under the default plan profile no minor or info finding becomes a deliverable on its own; they stay in this record.

| Finding | Severity | File:line |
|---------|----------|-----------|
| L1-2, L1-3, L1-4 | minor | `recovery.md:5-50`, `dispatch-granularity.md:42`, `breaking-refactor-task-split.md:44` |
| L2-1 | minor | all seven files |
| L3-2 to L3-10 | minor | `recovery.md:62`, `large-file-task-split.md:47`, `:73`, `:60`, `:15-17`, `execution.md:285`, `:222-285`, `recovery.md:56-63`, `:58` |

## Metrics and Anomalies

- Tokens: `unknown` — the harness measured none; recorded as an unobserved fact. The drain-completeness check reads
  `unknown` as a missing key, so the landing is `complete: false` on `total_tokens` alone, which is no defect (ruling
  2026-10-23 item 4); no Open Defect is recorded for it.
- Duration: not supplied.
- Model: `deepseek-v4.1-flash/high` on harness `opencode`, effort `high`, executor `0.1.2247`.
- Anomalies: the landing calls `007663ea5` "the merged head" for the 35,188-test run, but the same landing lists `57b32f556`
  and a final fix `45fccd645` after it, so that label is stale (the PR branch is gone; not resolvable here); the lane
  reports one rule deviation (a second reviewer-trigger slot prepared and corrected before sending), one accidental
  no-op sub-agent, and a post-merge gate that was red on executor staleness (the merged main added `reversal_check.py`)
  and green after the worktree executor was refreshed; `.plan/temp/guard.log` carries no line for this run although
  `resolve` reported `guard: present`; the build server was `down` at setup, two early builds ran `in_process_fallback`
  and eight `daemon_longpoll`.

## Routing and Merge Behavior

- Review: coderabbit (required) refused four times on an account-scoped quota (the escalated `@coderabbitai full review`
  was accepted once after the 90-minute wait, per the standing recovery policy), then reviewed at `8c9e6dfe0`,
  `007663ea5` and `57b32f556`; 24 findings over three cycles, all fixed and answered; sourcery (optional) refused on its
  monthly cap, resumes 2026-12-08. Review numbers re-read from the provider: 0 / 0 / 0, equal to the landing.
- CI/merge: merged through the merge queue; `verify` green on `45fccd645` (1,486 s).
- Sonar: `n/a` — Sonar is not enabled for this project (`sonar_open_new_issues=n/a`, no figure to compare); the landing's
  note that a SonarCloud check passed is not a finding.
- Collisions: none observed against PLAN-LB-200, 201 or 204. The three files outside the declared surface
  (`phase-5-execute/SKILL.md`, `execution.md`, `breaking-refactor-task-split.md`) are in no other staged spec's declared
  surface. Authoring lesson: a deliverable that adds a file should declare its path, and an Adjacent clause of "left
  unchanged" should be checked against the deliverable that follows from it.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-203 --status shipped`
- [x] row `pr` stamped — `#2114`
- [x] row `landing` stamped — `landings/PLAN-LB-203.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-203-large-file-task-split`
- [x] epic.md narrative reconciled (landing decision entry; one Open Defect for the layer-3 major)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated

## Follow-Ups

Routing applied: the epic's plan profile is `default` (`standards/plan-profiles/default.md`). A layer-3 defect is reported
to the operator at once and is never staged without the operator's word.

- **L3-1 (major, the recovery step cannot run as written) — reported, not staged.** The fix is one documentation
  correction in `recovery.md`: name the required `compose` arguments, or point at the manifest skill's own path for
  raising the envelope count without a full overwrite. It could carry L3-2, L3-3, L3-4, L3-5, L3-6, L3-7, L3-10 and the
  duplication deviation, all in the same three or four skill documents, as one documentation plan if the operator wants it.
- L3-8 and L3-9 touch `execution.md` and the dispatch-granularity rule; they ride that plan only if the operator widens it.
