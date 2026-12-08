# Landing Analysis: PLAN-LB-201 — A step the Done-when requires survives the posture cutoff

epic: live-blockers
workstream: WS-01
pr: #2117 (merge commit 4bda1baf4fced2b4537cf56c48190c989652f512, merge queue, base main)

> Landing record for one shipped plan. Runbook lane, sender `rb-lb-201-required-step-survives-posture-cutoff`, inbox message
> `-001`. The landing narrative was treated as a lead and corroborated against git, the CI abstraction, the lane's progress
> file and the merged code.

## Deliverable Fidelity vs Spec

PR state read through the CI abstraction: `pr_state: merged`, merge commit `4bda1baf4`, no queue entry, newest merge-group run
`48034123312` completed with `success`. `git merge-base --is-ancestor` confirms the merge commit is on `main`; the committer
date is 2026-12-08T09:53:45Z and the message was filed at 10:36:30Z, so there is no clock skew. `git show --stat` reads 13
files, +1098/-31, which matches the landing's description. Review numbers re-read from the provider with
`runbook_lane review-gate --pr-number 2117 --required-reviewer coderabbit`: 0 unresolved threads, 0 review-body findings,
`merge_allowed: true`, `all_handled` — equal to the landing's claims, so there is no difference to classify (the narrative's
earlier-round findings are not part of the current count, which the single parser reads from the provider's present state).
`review_body_findings_handled` is 0 of 0, so there is nothing to re-verify. The narrative's later fix commits `1b2b8193e` and
`e67c07b9e` exist as objects in the repository; the progress file does not record that review round, so it rests on the
narrative and those commit objects.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 read the declared criteria before the lane resolution applies, keep a named step, record which criterion kept it on the `lane_warnings` channel, fail closed when unreadable | shipped-modified | New module `_manifest_criteria.py` (`plan_criteria` `:123-167`, `identity_tokens` `:59-80`, `criterion_naming_step` `:83-96`); the single read before the pass at `manage-execution-manifest.py:3118-3131`; the keep predicate `_required_step_immunity` (`:2240-2278`) consulted after `_lane_keep_decision` declines (`:2215-2223`); the warning carries a stable marker (`:2237`). Modified against the literal wording: an explicit per-element `off` override still drops the step, with no warning naming the criterion (L2-1) |
| D2 tests through the compose entry point, and the SKILL.md statement beside the floor immunity | shipped-as-specified | 19 cases through `cmd_compose` and 4 through `lanes preview` in `test_manage_execution_manifest_compose_lanes.py` (+595), covering named-and-dropped, already kept, unnamed, absent and unreadable (leaf; the explicit-`off` test at `:338-367` re-read); the rule at `SKILL.md:831` directly after the floor-immunity statement at `:829` (re-read) |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, resolved on the
`orchestrator.analyze` surface), and the orchestrator re-read the `checked` points listed below at their `file:line`
before writing them here. The reading is **by reading, no build, no test run, no write**.

- **Dispatch:** one read-only leaf per landing — reason: the change adds a criteria reader, a token matcher and a fail-closed
  contract to the execution-manifest compose path, across 13 files; whether any state can still drop a required gate is the
  depth the dispatch rule exists for, and one landing's read must not share context with another's.
- **Re-read by the orchestrator:** `_manifest_criteria.py:1-167` (whole file); `manage-execution-manifest.py:2060-2090`,
  `:2205-2330`, `:3108-3133`, `:3338-3357`; `SKILL.md:826-834`; `phase-1-init/SKILL.md:988-1003`;
  `test_manage_execution_manifest_compose_lanes.py:338-367`, `:470-506`, `:700-743`; a content search of the test directory
  for the integrity-record writers. No cited file changed between the merge commit and `main` (`git diff --stat` over the
  cited paths is empty). Points not re-read are marked below.
- **Verdict:** layer 1 findings (1 minor); layer 2 findings (1 major, 3 minor); layer 3 findings (1 major, 6 minor) — a
  layer-3 defect is present.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | The OBSERVED premise holds at the parent: ceremony selection runs first, then the lane pass reads `execution_profile`, calls `_apply_lane_resolution` and replaces `phase_6.steps` with the kept list (parent `:2886-2912`) | checked | confirms | the parent blob is not re-readable through the file tools; not re-read |
| L1-2 (minor) | The OBSERVED premise "the drop is reported on the `lane_warnings` channel (lines 2914-2930)" is half wrong. Those parent lines are the ceremony pre-filter warnings; a posture-cutoff drop went to the `lane_dropped` records and the decision-log lines, and `lane_warnings` carried only the floor-off neutralisation note and the ceremony note. The other half holds: a drop is not a failure and compose returns `status: success` | checked | refutes | parent lines not re-read; the merged channel and records re-read at `:2205-2230` |
| L1-3 (info) | The OBSERVED premise "no criteria read exists on the path" holds: the merge adds the first criteria import and the only criteria read, before the pass | checked | confirms | `manage-execution-manifest.py:3118-3131` re-read |
| L1-4 (info) | The HYPOTHESIS holds and the verify-first clause settles: the criteria are reachable through the solution-outline criteria snapshot, which `snapshot-criteria` freezes at the end of phase 3 in both lanes, so the init compose runs before the freeze and sees `absent`, and the end-of-phase-4 compose reads a frozen record. Consequence: under `minimal` and `standard` the init compose never prunes by the cutoff, and a plan whose snapshot froze no criteria never prunes by it at all | checked | confirms | `_manifest_criteria.py:11-17`, `:38`, `:135-167` re-read; the freeze sites in `phase-3-outline` not re-read |

L1-1 and L1-4 settle HYPOTHESES the spec marked verify-at-outline; the plan is shipped, so no `corpus set-verdict` call was
made — the spec leaves the live corpus with this reconciliation.

**Layer 1 verdict:** findings — 1 minor (L1-2), 3 info

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `_manifest_criteria.py:123-167`, `manage-execution-manifest.py:2205-2278`, `:3118-3131` | the compose and preview cases listed above (leaf, not re-read except those named) | none unexplained: `_manifest_criteria.py`, `decision-rules.md`, `manifest-schema.md`, `phase-1-init/SKILL.md`, `phase-4-plan/SKILL.md`, `call-graph.md`, the fixture helper and three seeded posture tests are all explained by the rule or by the fail-closed default changing their expectations. The narrative names `read_snapshot` as the source, but the module imports only `SCHEMA`, `SNAPSHOT_FROZEN_KEY`, `integrity_record` and `snapshot_path` and does its own single `read_bytes` (L2-3) | checked |
| D2 | `test_manage_execution_manifest_compose_lanes.py`, `SKILL.md:829-833` | see L2-4 | none | checked |

- **L2-1 (major, per the leaf — a deliberate, documented decision that narrows the literal deliverable):** deliverable 1 says a
  named step that the lane resolution would drop is KEPT. `_required_step_immunity` returns `None` for an explicit `off`
  override (`:2259-2260`, re-read; its docstring at `:2251` names it), so a step a criterion names is still dropped when
  `marshal.json` or a plan-local override holds the lane `off`, the drop is recorded only with the explicit-off reason, and
  no warning names the criterion — the spec's alternative (a blocking finding that names the criterion) is not delivered
  either. The code, `SKILL.md:831`, `decision-rules.md` and the test at `:338-367` (re-read, whose docstring says "the plan's
  objective is the broad-brush posture cutoff, so the opt-out still drops the step") all state the choice, and the spec's own
  Objective names "the posture cutoff", so the spec is internally inconsistent between its Objective and the literal wording
  of deliverable 1. Whether an operator's `off` should outrank a criterion that names the step is a decision, not a defect to
  fix inline; it is the operator's.
- **L2-2 (minor):** the standing constraint "reuse the existing immunity mechanism rather than adding a second one" is not met
  literally. The floor immunity stays in `_manifest_lanes._lane_keep_decision` / `_effective_lane_tier`; the new keep is a
  separate predicate (`manage-execution-manifest.py:2240-2278`) with its own message and marker (`:2237`), consulted only after
  `_lane_keep_decision` declines (`:2215-2223`), and `lanes preview` needs the marker to tell the two apart. `SKILL.md:831`
  calls it "that ONE mechanism" (re-read). They share the pass and the channel. Re-read.
- **L2-3 (minor):** the narrative names `read_snapshot` / `snapshot_path` as the source; the module uses `snapshot_path` and its
  own read (`_manifest_criteria.py:38`, `:137`, re-read), not `read_snapshot`.
- **L2-4 (minor):** the production state is untested. The tests that write a frozen integrity record are `:488` (a digest of
  zeros, tampered), `:685` (no digest) and `:723` (a matching digest over an unparseable body); the shared writer
  `_write_criteria_snapshot` (`..._compose_fixtures.py:323`) writes none. No test composes against a frozen record whose digest
  matches a valid snapshot, which is the only state a real end-of-phase-4 compose sees, and the deleted-freeze branch
  (`_manifest_criteria.py:138-142` with a freeze), the `OSError` branch (`:143-144`) and the wrong-schema branch (`:162-163`)
  are reached by no test. Effect: a regression that turned every frozen snapshot unreadable would make production never prune
  while every test stays green. Re-read by search and at the three tests.
- Not shown by reading: the lane's mutation evidence (10 failed / 287 passed), that the new and changed tests pass, that
  `quality-gate` passes, that the generated executor resolves the new `_manifest_criteria` module on its import path, and
  that commit `f768827b2` is red on its own.

**Layer 2 verdict:** findings — 1 major (L2-1), 3 minor (L2-2..4); not shown by reading — 4

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `_manifest_criteria.py:56`, `:77` | a criterion that writes `__finalize-step-security-audit__ must run`, `_finalize-step-security-audit_` (markdown underscore emphasis), or `finalize-step-security-audit--before push` (a double-hyphen dash) | the token pattern `[A-Za-z0-9][A-Za-z0-9:_\-]*` keeps a trailing `_` or `-` inside the token and only trailing colons are stripped, so the tokens are `finalize-step-security-audit_` and `finalize-step-security-audit--before`, which equal no registered identity. With readable criteria under `minimal` or `standard` the named step is dropped into `lane_dropped` with no immunity note — the exact failure the plan closes. Backtick, bold-asterisk, `.md`, `/` and trailing-colon spellings do match. Re-read; not run | major |
| L3-2 | `manage-execution-manifest.py:2077-2081` | an external step whose skill-name segment is an ordinary word, and any criterion that contains that word as a token | the segment is added as a bare identity, so a criterion that merely uses the word keeps the step — effectively a free-text match, which the standing constraint forbids. The direction is over-keep (fail safe); the registered external steps today (`plan-retrospective`, `automatic-review`) are hyphenated, so the present impact is low. Re-read | minor |
| L3-3 | `manage-execution-manifest.py:2319-2326` | posture `minimal`, a criterion names `finalize-step-simplify` (or the criteria are absent at the init compose), and the simplify ceremony pre-filter fires | `_ceremony_prefilter_warnings` asks `_lane_keep_decision` alone whether the lane would keep the step and ignores criterion keeps and fail-closed keeps, so it suppresses the warning as "the lane would have dropped it" although the lane pass keeps the step through the immunity; only `simplify_omitted=true` remains to name the removal. Re-read | minor |
| L3-4 | `_manifest_criteria.py:99-120`, `:164-166` | a schema-valid snapshot where one criteria entry is not a string, or a spec row has a mistyped field, beside valid entries; or a wholly malformed structure | the unreadable entries are skipped silently, so the rest yield `readable` and a step named only by the skipped entry is pruned, against the constraint that unreadable text is "may name the step"; a wholly malformed structure is labelled `absent` rather than `unreadable` (it still fails closed). Exposure is reduced because the writer is controlled and the content is digest-bound. Re-read | minor |
| L3-5 | `_manifest_criteria.py:152-161`, module docstring `:22-27` | `status.json` keeps `execution_profile: minimal` but has lost `metadata.criteria_integrity`, and the snapshot was edited to delete a naming criterion | `integrity_record` returns `{}` for a missing block, so `frozen` is false and the snapshot is trusted with no digest check — a silent prune against an unverified artifact. The docstring's claim that losing the record also reverts the profile to `full` holds only when the whole status record is unreadable. The key is protected and written by a guarded writer, so exposure is low. Re-read the reader; the record's guard not re-read | minor |
| L3-6 | `SKILL.md:831`, `manage-execution-manifest.py:3345-3352` | a criterion-kept step whose stored lane is `full`, under the `minimal` posture | the doc says "the manifest carries step ids only, so no tier is assigned at execution time", but compose snapshots the effective lane per final step into `phase_6.step_params`, so the manifest can record lane `full` rather than the class-default tier the immunity message names. Whether phase 6 reads `step_params.lane` at run time was not traced. Re-read the doc sentence and the snapshot call; `_resolve_effective_lane` not read | minor |
| L3-7 | `phase-1-init/SKILL.md:992`, `:1001` | a re-run of init on a plan whose criteria are already frozen (`criteria_state: readable`) | the `AskUserQuestion` template always carries the caveat that the criteria "are not frozen yet", while `:1001` says `criteria_state` decides whether the question carries it, and the template has no such branch — following the template prints a false statement to the operator. Re-read | minor |

Info, leaf-checked unless stated: the token pattern has no nested or overlapping quantifier, so no ReDoS (`:56`, re-read); a
step id that is a prefix or suffix of another is a different whole token, and namespaced ids stay single tokens; the floor
immunity is neither weakened nor double-counted, because the required-step immunity is evaluated only after
`_lane_keep_decision` returns `keep=False` (`:2215-2223`, re-read); `plan_criteria` fails closed in every state it names
(`:135-167`, re-read), reads the file once and checks the digest against the parsed bytes; the criterion text goes verbatim
into `lane_warnings` and the decision log with no length bound, and a criterion that negates or merely documents a step also
keeps it (matching is by mention, not by requirement), so every effect is over-keep or bloat; `_apply_lane_resolution`
defaults `criteria_state` to `not_applied`, the fail-open configuration projection (`:2161`, not re-read), though both
production callers pass it; a deeply nested `status.json` raises `RecursionError` out of `integrity_record`, which predates
this change.

**Layer 3 not shown by reading:** whether any flow reaches the end-of-phase-4 compose without a phase-3 freeze (a
recipe-generated outline or a loop-back path), and whether a criteria re-freeze after phase 4 triggers a re-compose — if not,
phase 6 runs a manifest composed against superseded criteria; whether the tests and quality-gate pass.

**Layer 3 verdict:** findings — 7 (1 major, 6 minor); not shown by reading — 3

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md | No version history, no timestamps, current state only | conforms | the doc hunks carry no dates, changelog or version notes (leaf) |
| CLAUDE.md | No duplication, cross-reference instead | deviates | the rule is restated near-verbatim in `SKILL.md:831` and `decision-rules.md` (its declared normative home), including the identity list, the message template, the fail-closed states and the preview caveat; the twice-compose paragraph also appears in both (`SKILL.md:833`), and `phase-1-init`, `phase-4-plan`, `call-graph.md` and `manifest-schema.md` add further restatements (`SKILL.md:831-833` re-read) |
| CLAUDE.md | Markdown for SKILL and standards | conforms | every touched document is `.md` |
| plugin-script-architecture | SPDX header on new files | conforms | `_manifest_criteria.py:2` (re-read) |
| plugin-script-architecture | Typed signatures | conforms | the new functions are fully annotated (`_manifest_criteria.py` re-read; the others leaf) |
| plugin-script-architecture | `allow_abbrev=False` | conforms | the diff adds no parser or subparser |
| exit-code convention | Operation failure is `status: error` at exit 0 | conforms | the new paths return named states inside `status: success` (re-read `:135-167`) |
| plugin-script-architecture | Specific exception handling | conforms | `FileNotFoundError`, `OSError`, `(ValueError, RecursionError)` and no broad except (`_manifest_criteria.py:138-151` re-read) |
| plugin-script-architecture | No cross-module private reach | conforms | the module imports the public names of the shared snapshot seam (`:38` re-read); `_CLASS_DEFAULT_TIER` is a same-skill private import following the existing pattern (leaf) |
| python-core | Google-style docstrings on public functions | deviates | `identity_tokens`, `criterion_naming_step` and `plan_criteria` have prose docstrings with no Args or Returns sections (re-read) |
| ref-code-quality | SRP, CQS and complexity thresholds | deviates | the script grows by 254 lines on a script already in the thousands, `cmd_compose` was already past the hard limit and grows, `_registered_step_identities` is a third copy of the source-resolution branch, and `_required_step_immunity` takes 7 parameters; the new functions are pure queries. Leaf; not measured |
| ref-code-quality | Regex boundary matches the intended inputs | deviates | `_manifest_criteria.py:56`, `:77` (L3-1, re-read) |
| ref-code-quality | Every added refusal branch has a test that reaches it | deviates | the deleted-freeze, `OSError`, wrong-schema and frozen-readable paths (L2-4) |
| ref-code-quality | Contract and doc drift | deviates | L3-6, L3-7 and the "ONE mechanism" claim against `:2240` (re-read) |
| spec | Match by registered identity, never a free-text guess | deviates | L3-1 misses a named step; L3-2 keeps a step on an ordinary word |
| spec | Unreadable criteria text is "may name the step" | deviates | L3-4 skips an unreadable entry silently |
| spec | A neutralised drop is visible, never silent | conforms | `lane_warnings` carries the marker-led note naming the criterion (`:2275-2278` re-read) — except the explicit-`off` drop (L2-1) and the L3-1 miss |
| CLAUDE.md | Tests, quality-gate and verify pass; the executor resolves the new module | not_shown_by_reading | no run |

## Minors kept here (no deliverable)

Under the default plan profile no minor or info finding becomes a deliverable on its own; they stay in this record.

| Finding | Severity | File:line |
|---------|----------|-----------|
| L1-2 | minor | `manage-execution-manifest.py:2914` (parent) |
| L2-2, L2-3, L2-4 | minor | `manage-execution-manifest.py:2240`, `_manifest_criteria.py:38`, the compose fixtures and tests |
| L3-2 to L3-7 | minor | `manage-execution-manifest.py:2077`, `:2319`, `:3345`; `_manifest_criteria.py:103`, `:152`; `SKILL.md:831`; `phase-1-init/SKILL.md:992` |

## Metrics and Anomalies

- Tokens: `unknown` — the harness measured none (a plan-less run records no metrics); recorded as an unobserved fact. The
  drain-completeness check reads `unknown` as a missing key, so the landing is `complete: false` on `total_tokens` alone,
  which is no defect (ruling 2026-10-23 item 4); no Open Defect is recorded for it.
- Duration: not supplied. The lane waited about 21 hours for its required reviewer's quota (triggered 2026-12-07T09:00Z,
  reviewed 2026-12-08T06:09Z), after three refused triggers and an escalated one.
- Model: `deepseek-v4.1-flash/high` on harness `opencode`, effort `high`, executor `0.1.2247`, plugin `0.1`.
- Anomalies: self-review is `budget-exhausted` (four rounds, the fourth authorised by the operator; round 4's three low fixes
  were gate-green but not re-reviewed). The build server preflight read `down (unreachable)`, 21 builds ran
  `in_process_fallback` and 12 `daemon_longpoll`, and `verify` and `module-tests` hit their 1820 s bound before a raised bound
  completed — the second landing in a row (PLAN-LB-200 is the first) whose setup preflight read the daemon down and which
  recovered it mid-run, which is evidence for the running PLAN-LB-205 (marshalld start readiness), on the lane's account only.
  The guard log carries one refusal, `R7` (a new marketplace file written into the main checkout), redone inside the worktree,
  and the lane reports four `tail` reads on build logs as its own violations. One server restart mid-run was recovered by
  re-attaching to the job id. The leaf wrote nothing and ran no shell file operation.

## Routing and Merge Behavior

- Review: coderabbit (required) refused on quota at four triggers over 21 hours, then reviewed `4b0f59a8f` (5 inline threads and
  1 body finding, all minor), and per the narrative later reviewed the merge heads `e1564a287` and `6b179fe41` (1 major and 4
  minor); every finding fixed and every thread resolved. sourcery (optional) refused on its monthly quota. Review numbers
  re-read from the provider: 0 / 0 / `merge_allowed: true`.
- CI/merge: CI `verify` green on `4b0f59a8f`; the merge queue merged after one enqueue at `6b179fe41` with no dequeue recorded (merge-group run `48034123312`, read as `success`).
  Commit `f768827b2` is red on its own (a fixture landed one commit later), which a squash merge hides.
- Cleanup: worktree removed, local and remote branch pruned, main checkout fast-forwarded on retry after another session's
  unstaged files refused the first pull; `cleanup_owed=false`, so no Watch is owed for cleanup.
- Sonar: `n/a` — Sonar is not enabled for this project.
- Collisions: none observed. The files outside the declared surface (`_manifest_criteria.py`, `decision-rules.md`,
  `manifest-schema.md`, `phase-1-init/SKILL.md`, `phase-4-plan/SKILL.md`, `call-graph.md` and five test files) are in no
  other live or staged spec's declared surface (PLAN-LB-205 declares `manage-build-server`; PLAN-LB-206 declares
  `phase-5-execute` and `execute-task`). Authoring lesson: a rule that changes behaviour makes statements false in every
  document that restates it, so the Expected Surface of three files understated a 13-file footprint; a spec that adds a rule
  should declare the documents that restate the behaviour it changes.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-201 --status shipped`
- [x] row `pr` stamped — `#2117`
- [x] row `landing` stamped — `landings/PLAN-LB-201.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-201-required-step-survives-posture-cutoff`
- [x] epic.md narrative reconciled (landing decision entry; one Open Defect for the layer-3 major, which carries the layer-2 decision)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated

## Follow-Ups

Routing applied: the epic's plan profile is `default` (`standards/plan-profiles/default.md`). A layer-3 defect is reported to
the operator at once and is never staged without the operator's word.

- **L3-1 (major, an identity matcher that misses underscore and double-hyphen spellings of a step id) — reported, not
  staged.** The fix is to treat a trailing run of `_` and `-` as punctuation the way a trailing colon is, or to tokenise on
  those characters; it would be one small fix plan on `_manifest_criteria.py` and its tests, and could carry L3-3 (let the
  ceremony pre-filter consult the immunity), L3-4 (an unreadable entry makes the state `unreadable`), L2-4 (a test against a
  frozen record whose digest matches a valid snapshot, and the three untested branches) and the documentation corrections
  (L3-6, L3-7, the "ONE mechanism" claim) if the operator wants it.
- **L2-1 is the operator's decision, not a fix.** The explicit-`off` override still drops a step a criterion names, as a
  documented choice that follows the spec's Objective rather than the literal wording of deliverable 1; whether an operator's
  `off` should outrank a criterion that names the step is for the operator to settle, and nothing is staged for it.
- L3-2, L3-5 and L2-2 ride that plan only if the operator widens it.
