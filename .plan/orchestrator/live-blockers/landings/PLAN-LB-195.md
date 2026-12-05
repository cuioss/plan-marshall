# Landing Analysis: PLAN-LB-195 — Plan profile

epic: live-blockers
workstream: WS-03
pr: #2100

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-195.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact. See
> `persona-plan-orchestrator/standards/orchestration-model.md` for the analysis and
> reconciliation contract.

The lane (runbook lane) reported four of five deliverables done and deliverable 4 not met as written. PR #2100 merged at `8852e16b5` through the merge queue. The landing message is `complete: false`, `self-review:budget-exhausted`, `total_tokens=unknown`; the token figure alone is no defect (ruling 2026-10-23 item 4). The lane's own progress file confirms every figure the landing states, including the post-merge self-review and its R1 to R17 residue.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1 `plan-profiles/` documents (`README.md`, `default.md`, `consolidating.md`), the `plan_profile` metadata key | shipped-modified | the three documents exist (re-read `default.md`, `consolidating.md`); the premise that `default` restates today's rules without change does not hold: `default.md:34-37` widens the operator's-word gate from layer 3 to every follow-up and adds a minors rule (L1-2) |
| 2 `consolidating` states its six rules | shipped-as-specified | `consolidating.md:10-45` carries the severity rule, minors and infos with file and line, the lane misstatement stated once, no closeout of a minor-only closeout, append to an open plan, fold with `superseded` and archive (re-read) |
| 3 `profile list\|get\|set`, `resume-summary` reports the profile, `init` records it | shipped-as-specified, with defects | `orchestrator.py:1470-1666` (leaf read); `profile get` resolves the pointer at `:1515-1563` (re-read); the defects are L3-2 to L3-7 |
| 4 Verb docs name the profile document and restate none of its rules | **not met as written** | three restatements remain at the cited lines, a fourth at `analyze.md:183` (below); the lane names this itself (R1 to R3) |
| 5 `orchestration-model.md` states the review and lane-run limit and the advisory guard; `SKILL.md` documents the verb | shipped-modified | the paragraph exists; it says the profile's Creating plans section owns "what becomes a plan" while `consolidating.md:36` and the README skeleton put that rule in Handling leftovers (L3-12) |

Surface: the merge changed two test files outside the declared surface, `test_analyze_three_layer_contract.py` and `test_orchestrator_queue_view.py`. Both changes follow from the work (D4 moved the routing rules; D3 added a live **Plan profile** line); the lane recorded the first as surface drift. The surface was under-declared.

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, resolved through `orchestrator.analyze`) over the merge commit; the orchestrator re-read the points marked "re-read" at their file and line and recorded every other point as a lead. The reading is **by reading, no build, no test run, no write**.

- **Dispatch:** one read-only leaf per landing — reason: reading merged code is the depth the dispatch rule exists for; the landing is a script, five documents and tests across two surfaces.
- **Verdict:** layer 1 findings — 3 (all minor); layer 2 findings — 5 (1 major, 4 minor); layer 3 findings — 1 major, 8 minor, 3 info, 2 not shown by reading.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | Done-when 4 ("each verb doc names its profile document and restates none of its rules") carries no holds-at or fails-at label while clauses 1 to 3 do, so it cannot be re-grounded against the merge head | checked | refutes | spec Done-when 4 (lead) |
| L1-2 | Deliverable 1's premise that `default` restates today's rules WITHOUT changing them does not hold: `default.md:34-36` gates every follow-up on the operator's word where base `analyze.md` gated layer 3 only, and `:37` adds a minors rule the base text lacks | checked | refutes | `default.md:34-37` (re-read); base Step 5b `analyze.md:277` (lead; whether a persona-level rule already supplies the gate was not read) |
| L1-3 | Done-when 3 measures against a baseline that is inconsistent with main: base Step 5b stages a new spec on the Stage disposition with no operator gate | checked | refutes | base `analyze.md:277` (lead) |
| — | H1 (the metadata store accepts a second key with no schema change) is confirmed; H2 (the verb reads a cap) is refuted: no code reads the cap, `consolidating.md:6` and `:17-18` ("the orchestrator reads the cap from this document") are true only as the agent reading prose | checked | confirms / refutes | `_status_core.py:695-718`, `_orchestrator_ledger.py:629-650` (leaf read); `consolidating.md:15-18` (re-read) |

**Layer 1 verdict:** findings — 3 (minor). No claim of a staged spec of this epic is settled by the reading, so no corpus verdict is persisted.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1-D3, D5 | as in the fidelity table | the Done-when evidence tests exist and assert what is claimed (`TestProfileSet`, `TestResumeSummaryPlanProfile`, `TestProfileGet`, `TestPlanProfileDocuments`; leaf read) | two undeclared test files, explained by the work | checked |
| D4 | four documents still restate profile rules | `test_no_consumer_document_restates_a_profile_rule` pins one phrase per document and passes over the restatements that exist | none | **findings** |

- L2-1 (major, re-read): D4 and Done-when 4 are not met. The restatements: `landing-analysis.md:65-67` ("reported to the operator at once and is never fixed inline; it becomes a staged fix-plan spec only on the operator's word") against `default.md:29-30`; `cleanup.md:153` ("component first and task second") against `default.md:21`; `cleanup.md:157-158` (the two merge guards) against `default.md:21-25`; `decompose.md:50` ("a spec approaching six deliverables ships whole or is split along deliverable-group boundaries") against `default.md:10-13`; and `analyze.md:183` ("Nothing the analysis finds in the merged code is fixed inline") against `default.md:29-30`. The lane counted three; four documents restate a rule.
- L2-2 (minor, lead): the restating text contradicts `consolidating.md` where an epic records that profile: `cleanup.md:153` regroups "component first", `consolidating.md:28-30` distributes by workstream and surface; `decompose.md:50` frames the fork as ships whole or splits, `consolidating.md:15-18` never splits on count alone; `landing-analysis.md:65-67` stages a fix plan, `consolidating.md:10-14` appends.
- L2-3 (minor, lead): `test_orchestrator.py:2733-2747` cannot fail on those restatements (R12 confirmed): it checks one hand-picked phrase per document, and none of them is the phrase at `landing-analysis.md:65-67`, `decompose.md:50` or `analyze.md:183`.
- L2-4 (minor, lead): `test_orchestrator.py:2386` checks that two phrases appear in `default.md`; it would pass under the behaviour change L1-2 names, so it cannot show that `default` reproduces main.
- L2-5 (minor, lead): "init records a plan-profile" is prose in `init.md` Step 5 that no test drives; Done-when 1 is evidenced by `profile set` and `resume-summary` only.
- Corrected by the leaf: R16 (the follow-up forms omit Discard) is mostly refuted; the three forms restate the base template faithfully (lead).

**Layer 2 verdict:** findings — 5 (1 major, 4 minor)

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `consolidating.md:36-37`, `:10-14`; `analyze.md:183`; `landing-analysis.md:65-67` (re-read) | An epic that records `plan_profile: consolidating`, and a layer-3 defect found in a landing | `analyze.md:183` dropped the standing rule that a layer-3 defect is reported to the operator at once, in the same turn, and moved it into `default.md:29-30`; `consolidating.md` has no equivalent (operator ownership appears only in its preamble), so for such an epic the rule survives only in the `landing-analysis.md:65-67` restatement that Done-when 4 requires removing. Fixing D4 as specified silently drops a safety obligation for consolidating epics; the spec does not list it as a profile-owned rule | major |
| L3-2 | `orchestrator.py:1525-1539`, `:2249`, `:2854` (re-read) | `plan_profile` set to `My_Profile`, or to a non-string such as `["x"]` | `pointer_state` is `invalid`, `name` becomes `default` (`:1536`) and `document_state` `missing` (`:1539`); START HERE renders "default (document missing …)" and `plan_profile_named` reads `default`, though `default.md` is present and the invalid pointer is never stated. The docstring at `:2241` and ADR-019's "fact stated" disagree; `test_should_report_a_malformed_pointer_without_carrying_it` locks the outcome in (R9) | minor |
| L3-3 | `orchestrator.py:1522` (re-read) | header `metadata` is a list or a string | `raw` is `None`, so `pointer_state` is `absent` and `falls_back_to_default` is `false`; `profile get` and `resume-summary` report "nothing recorded" for a corrupt entry. `init.md` Step 5 then prompts the operator, but `profile set` refuses with `metadata_not_an_object` (`:1659-1666`): the question has no recordable answer | minor |
| L3-4 | `orchestrator.py:1481`, `:1621`, `:1525`, `:1626`, `:1637` (leaf) | a document named `My_Profile.md` or `Strict.md` | `profile list` offers every `*.md` stem and counts unreadable documents in `profiles_count`; `init.md` Step 5 offers those names; `set` refuses them as `invalid_plan_profile` and `get` marks them `invalid`. The `available` lists also include unreadable documents that `set` refuses (R8) | minor |
| L3-5 | `orchestrator.py:1658-1667` (leaf) | a concurrent writer leaves non-object metadata between the check and `set_metadata_field` | the check reads the header outside its critical section while `set_metadata_field` (`_orchestrator_ledger.py:641-644`) replaces any non-dict metadata inside the lock, so the documented refusal can be bypassed. Whether the race occurs can only be shown by a run (R10) | minor |
| L3-6 | `orchestrator.py:1548` (leaf) | the pointer names a missing document and `default.md` is itself absent | `effective_profile` is `default` and names nothing; `document_path` is empty so no consumer has a path to the fallback, and no field says the fallback is also absent | minor |
| L3-7 | `analyze.md:267`, `:275` (leaf) | a mid-flight observation under a profile that keeps a finding back | Step 5b sends the finding to the Step 5 absorb arm after Step 5 chose escalate under "act on exactly one arm", and `consolidating.md:38-40` keeps such findings in "the landing record", which a mid-flight message does not have; `:267` still says anything beyond the small-ops carve-out becomes a plan (R15) | minor |
| L3-8 | `consolidating.md:10`, `:15-18` (re-read) | an append that would exceed six deliverables | "until that plan holds the configured cap" reads as a hard ceiling, "is allowed to exceed it" as a soft threshold; the cap is prose that no script reads (R13, R14) | minor |
| L3-9 | `orchestration-model.md:188`; `status-lifecycle.md:229-231` (leaf) | — | the metadata-writer table lists only `parallelization_scope`, not `plan_profile` (R4) | minor |
| L3-10 | `SKILL.md:194`, `:200`, `:208` (leaf) | — | the START-HERE order omits **Plan profile**; `plan_profile_named` is described as "the recorded pointer" though `:1536` makes it `pointer or default`; rows are described as `{name, path}` though `document_state` is emitted and `default_profile` is undocumented (R5) | minor |
| L3-11 | `orchestrator.py:2360-2371`; `init.md:158-166` (leaf) | — | the `_build_summary` docstring omits `archived` and `plan_profile`; the `init.md` Output TOON omits `plan_profile` (R6) | minor |
| L3-12 | `orchestration-model.md:515` against `consolidating.md:36`, `README.md` (leaf) | — | two documents name different sections as the owner of what becomes a plan | info |
| L3-13 | `orchestrator.py:1528`, `:1532` (leaf) | — | `candidate` is assigned and never read in those branches | info |
| L3-14 | `_status_core.py:695-718` (leaf) | `metadata --set plan_profile X` | the orchestrator branch writes any field with no grammar or document check; the read side mitigates it (`pointer_state` `invalid`). `PROTECTED_STATUS_METADATA_KEYS` was not read (R11) | info |

Refuted by the leaf: R7 holds only partly: `read(1)` through `TextIOWrapper` decodes a whole first chunk of about 8 KB, so an invalid byte in a shipped document is detected; no path traversal or symlink escape exists (the grammar excludes `/` and `.`, and a document is found by name lookup in the listing).

**Layer 3 not shown by reading:**

- whether the lane's process lapses (self-review after the merge, declared skills and personas loaded late or not at all) match the order the lane states: process order is not in the diff;
- whether the lane's two guard refusals (R7 write to the main checkout, R1 chained shell) touched anything beyond the refused call.

**Layer 3 verdict:** findings — 1 major, 10 minor/info (L3-2 to L3-14); not shown by reading — 2

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md | No duplication — cross-reference | deviates | L2-1 (four restating documents) |
| CLAUDE.md | No version history, no timestamps, current state only | conforms | the profile documents and the changed docs carry none (leaf) |
| CLAUDE.md | Script execution through the executor | conforms | `SKILL.md:204-219`, `init.md` Step 5 (leaf) |
| spec standing constraint | Profile is a document set, not an extension point | conforms | no `extension-api` file in the diff; `README.md` "Adding a profile" |
| spec standing constraint | The operator owns every fix-plan decision and every emit | conforms, with L3-1 | `README.md`; `consolidating.md:3-6`; `default.md:14-15` |
| ADR-019 | A missing or unreadable pointer falls back only with the fact stated | deviates | L3-2, L3-3 |
| spec Expected Surface | Changed files within the declaration | deviates | two undeclared test files (explained) |
| plan-marshall:ref-code-quality | Documentation matches the code | deviates | L3-10, L3-11 |
| pm-dev-python:pytest-testing | Each test can fail for the defect it targets | deviates | L2-3, L2-4 |
| lane process | Declared skills loaded and self-review run before the merge | deviates | admitted by the lane (progress file): self-review ran after the merge; `python-core`, `pytest-testing`, `ref-code-quality`, `persona-documenter`, `persona-implementer` not loaded, `plugin-architecture` loaded after the merge |

## Metrics and Anomalies

- Tokens: `unknown` (unobserved, never zero).
- Duration: not recorded in the landing.
- Anomalies: the lane's `self-review` is `budget-exhausted` after one post-merge round. Its rule check names two guard refusals in session `ses_dbd5171aeffeDm1npQWEtN5tXd` (R7 write to the main checkout, redone in the worktree; R1 chained shell) and seven read-class shell file operations; none touched the ledger.

## Routing and Merge Behavior

- Review: CodeRabbit (required) triggered at `68c15a907`; the lane replied to and resolved all 35 inline threads at `d01286afe` (35 fixed-in-commit replies, 4 with stated reasons, 1 false positive) and recorded one additional finding as fixed. The lane's progress file records `merge_allowed true` with body findings 1/1 at `d01286afe`. A read at the merged PR with `runbook_lane review-gate --pr-number 2100` reports `merge_allowed: false`, `body_findings_undisposed` with handled 0: the handled count the lane records is its own disposition and the provider read does not reproduce it. Recorded as lane-consistent, not provider-reproducible; the merge happened under the lane's gate read. Sourcery (optional) was triggered.
- CI/merge: the merge commit is `8852e16b5bb9ee03ab0573628d80fe1277cc7dcd`, settle `merged`, base not moved before enqueue; `verify` at `d01286afe` passed (35077 tests per the lane's log).
- Sonar: `n/a` as stated; Sonar is not enabled for this project (ruling 2026-10-28). The lane's progress file lists a SonarCloud check among the CI results; not relied on.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-195 --status shipped`
- [x] row `pr` stamped — `orchestrator queue --set-row PLAN-LB-195 --field pr --value 2100`
- [x] row `landing` stamped — `orchestrator queue --set-row PLAN-LB-195 --field landing --value landings/PLAN-LB-195.md`
- [x] row `plan_marshall_plan_id` stamped — `rb-lb-195-plan-profile`
- [x] epic.md narrative reconciled (decision entry, queue annotations, the Open Defect below)
- [x] Open Defect opened for L2-1 and L3-1, reported to the operator and not staged
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated

## Follow-Ups

- L2-1 (deliverable 4 unmet) and L3-1 (the at-once rule lost for consolidating epics): one Open Defect in `epic.md`, a fix plan only on the operator's word. They are one fix: the four restating documents lose their rules only after `consolidating.md` carries the at-once rule, so the order is part of the plan. The surface is `landing-analysis.md`, `cleanup.md`, `decompose.md`, `analyze.md` and `consolidating.md`.
- L3-2 to L3-6 (the profile verb's pointer and fallback reads) ride one fix plan on `orchestrator.py` if one is staged; L3-8 to L3-12 are document and test corrections (L2-3, L2-4, L3-9 to L3-12) for the same plan.
- Minors and infos stay in this record with their file and line.
- `/apply-changes` is owed for the `plan-orchestrator`, `persona-plan-orchestrator` and `manage-status` source this landing changed.
