# Landing Analysis: PLAN-LB-211 — The review gate reads a bot's in-place discharge and its post-resolution reopening, and the lane records which named skills it loaded

epic: live-blockers
workstream: WS-05
pr: #2146 (https://github.com/cuioss/plan-marshall/pull/2146)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-211.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2146 is `merged` through the CI abstraction: merge commit `8a843ff70b839666f0d6ffec585022bc75cba73f`, parent `b8a71a7da` (the #2152 merge), head branch `fix/lb-211-review-and-skill-evidence-gaps-in-the-lane`. `git show --stat` reads 8 files, +1021/-16, against 6 declared; the two extras are `script-shared/scripts/spec_skills.py` (the shared reader D3 delegates to) and `workflow-integration-github/SKILL.md` (the D2 output fields), both explained by a deliverable. The three test files carry additions only, as the lane says (the stat shows no removed test line). The lane's progress file (`.plan/temp/rb-lb-211-…/progress.md`) matches the message: D1 `2a1f720c2`, D2 `6e430da32`, D3/D4 `de177e179`, review fixes `4a5aaa09e`/`9fbb741c9`/`3a7745256`/`23d2e28a5`/`6e10d7197`, three base merges (`c67b2bb2a`, `444fd1c6c`, `22a6c4059`), merge head `22a6c4059`. The guard-log line the message cites reads exactly as stated: `.plan/temp/guard.log:1341`, `rule=R1`, `python3 .plan/execute-tool 2>/dev/null; true`, 2026-12-16T13:18:23Z, the lane's own probe. It is a runbook-lane message from harness `opencode`, models `deepseek-v4.1-flash/high` and `muse-ember-1.1-free/max` (a switch the lane records), effort `unknown`.

`inbox landing-check` reports `complete: false` on `total_tokens` and `effort`, both `unknown` because the harness measured neither: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured` (neither side supplied).

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Read an in-place bot discharge as a discharge | shipped-as-specified | `runbook_lane.py:4665-4728` (re-read): a sha-bearing unnegated acknowledgement discharges the markers written before it, a marker after it remains; the spec offered "an acknowledgement pattern" as one of three signals and the lane chose pattern plus position. The five edges are tested (`test_runbook_lane_review_gate.py:495-540`, re-read) |
| 2. File a bot comment that post-dates its thread's resolution | shipped-modified | the spec's "at minimum, reported" clause: `github_pr.py:1667-1719`, `:2496-2516`, `:2871-2877` (re-read) report a bot reply in a resolved thread in `post_resolution_followups` with a stated limit; the filing branch is unreachable with the real payload, which carries no resolution time (the lane says so, L2-1) |
| 3. Record which global skills a lane loaded | shipped-modified | `spec_skills.py:236-337` (re-read) reads `Skill:`/`Skills:` bullets under `## Standing Constraints`; `resolve` probes them; the `global-skill:` progress record and the resume reconciliation are prose instructions in `runbook-lane/SKILL.md:404-413` (re-read), written by the model, not by code (L2-4) |
| 4. Tests with matched controls; state D3 in `SKILL.md` | shipped-modified | controls differ in one variable for D1 and D2; the D3 record is asserted by `SKILL.md` substrings, not by written progress rows as the spec asked (leaf) |

## Three-Layer Analysis

The landing was read on three layers by one read-only `execution-context-level-5` leaf, dispatched for this landing alone as the dispatch rule requires for every full ship. The orchestrator re-read the points marked "re-read" at `8a843ff70` (the main checkout is on that commit); every other point is an unverified lead. The reading is by reading: no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: three scripts, three test files and a shared reader, with string-window logic whose edge inputs have to be traced.
- **Verdict:** layer 1 findings (1 minor, 1 info, 1 unproven lead); layer 2 findings (5 minors); layer 3 findings (**no blocker, no major** after the orchestrator's re-read; 6 minors, 2 infos). The leaf rated three layer-3 points and one layer-1 point major; the re-read lowered them for the reasons stated in the rows, and the operator may overrule.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-0 | Premises hold: the parent tested the markers against the whole lower-cased last bot body, and the provider carries no resolution time (the lane's REFUTED hypothesis is borne out: the thread query selects `isResolved` only, and the code's own docstring says so) | checked | confirms | `runbook_lane.py:3172-3180`, `:4719-4728` (re-read); `github_pr.py:1653-1658` (re-read) |
| L1-1 | The spec's OBSERVED claim that `_skill_probe_paths` / `_skill_exists` take a `bundle:skill` notation only is wrong: they delegate to `spec_skills.skill_probe_paths`, which qualifies a bare name with the lane bundle | checked (leaf) | refutes | `spec_skills.py:199-201` (leaf only) |
| L1-2 | The spec's "`count_stored: 0` can never stand for a head a bot has reopened" holds only partly: a bot that reopens by editing its thread-opening comment has position 0 and no reply flag, so it is classified noise and goes unreported; and the edge "a bot comment before the resolution stays noise" holds only for openers, because with no resolution time a bot reply that pre-dates it is reported (the limit text admits this) | checked | refutes | `github_pr.py:1712-1719` (re-read), `:1659-1664` (re-read) |
| L1-3 | Lead, not a defect: the leaf reads the shape that kept the lane's own gate red as a resolved thread whose bot FINDING comment quotes `still applies` with no acknowledgement, which D1 does not discharge. This is unproven: `review-gate --pr-number 2146` re-read on the merged code reports `merge_allowed: true`, `all_handled`, 0 unresolved threads, so the three threads no longer read red, and reading cannot tell whether D1 discharged them (an in-place acknowledgement the bot added later) or the thread state changed | not_shown_by_reading | none | `runbook_lane.py:4719-4728` (re-read) |
| L1-4 | The spec chose among three discharge signals at outline; the lane's pattern-plus-position choice is inside the spec's own list, so "wider than an in-place edit" (leaf) is not a spec deviation: no edit evidence (`updated_at`) is consulted at all | checked | confirms | `runbook_lane.py:4719-4728` (re-read); `SKILL.md:268-271` (leaf, not re-read) |
| L1-5 | Reading cannot settle that the bots' real in-place acknowledgement text matches `_CONCERN_DISCHARGE_RE` or which marker the Sourcery original comment matched | not_shown_by_reading | none | `runbook_lane.py:3194-3198` (re-read, the pattern only) |

**Layer 1 verdict:** findings — 1 minor (L1-2), 1 info (L1-1, a correction of the spec's premise), 1 unproven lead (L1-3); 2 not shown by reading. Layer-1 verdicts are not persisted onto the spec: it is archived in this same reconciliation.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `runbook_lane.py:4652-4728` (re-read) | the discharge, negation and marker-after cases (`test_runbook_lane_review_gate.py:495-540`, re-read); **untested:** the bare (unbackticked) sha alternative and the `commit ` prefix (`:3196`), and choosing among several acknowledgements (every bot body in the tests is backticked and the bare form appears only in human comments; leaf) | none | checked |
| 2 | `github_pr.py:1667-1719`, `:2496-2516`, `:2871-2877` (re-read) | the report test and the filing test with a stamp injected (leaf); **untested:** the position arm (`position_in_thread > 0`: every reply fixture sets `thread_reply` and `reply_to_id`, so removing the arm passes), the `resolved_at` fallback key and the non-ISO fallback (leaf) | `workflow-integration-github/SKILL.md` undeclared: explained by D2's output fields (leaf) | checked |
| 3 | `spec_skills.py:236-337` (re-read), `runbook_lane.py:795-807` and `:5105-5133` (leaf) | resolvable and unresolvable skill, none declared, bare beside qualified, wrapped, fenced (leaf); **untested:** the continuation-token branch, `Skills: none`, duplicate collapse, a wrap with no trailing comma, deliverable-before-global precedence, `flat_skill_identity_missing` (leaf) | `spec_skills.py` undeclared: the shared reader D3 needs | checked |
| 4 | the three test files | assertions read `resolve`'s `global_skills` rows and `SKILL.md` substrings, not a written `global-skill:` progress row: no code writes one (`SKILL.md:404-413` re-read) | the narrative files "continuation lines, indented headings" under D1; they are D3 code in `spec_skills.py` (info) | checked |

**Layer 2 verdict:** findings — 5 minors: **L2-1** the D2 filing branch is unreachable in production (the lane discloses it); **L2-2** the position arm, the `resolved_at` fallback and the non-ISO fallback are unreached (leaf); **L2-3** the bare-sha alternative, the `commit ` prefix and multi-acknowledgement selection are unreached (leaf); **L2-4** the D3 record is prose and the tests assert prose (re-read for the prose; the "not loaded" row is unreachable on a run that proceeds, because any `loaded: false` row stops `resolve`, and `loaded` means only that a `SKILL.md` exists, `spec_skills.py:373-374`, leaf); **L2-5** untested `spec_skills.py` branches (leaf). The narrative's "all test diffs are additions" and the survivor accounting (`:2506`, `:2872`) are borne out. Not shown by reading: the test-first failing run at base `3476aa269`.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `runbook_lane.py:3203`, `:4660-4662` (re-read; traced) | a bot body such as "This still applies; it cannot be considered fixed in `abc1234`." | the negation vocabulary is `not`, `never` and the `n't` suffix only, so `cannot`, `no`, `nor` and `without` do not veto; the acknowledgement is unnegated, `ack_end` is set, the tail is empty, and a thread whose comment says the concern remains is discharged. Fail-open in a gate whose standing constraint is fail-closed. The leaf rated it major; the trigger needs a negation outside the three recognised words inside the one sentence that carries a sha-bearing "fixed/addressed in" phrase, so it is minor, flagged for the operator | minor |
| L3-2 | `runbook_lane.py:4686-4698`, `:4724-4728` (re-read; traced), `test_runbook_lane_review_gate.py:501-511` (re-read) | "This still applies even though it was addressed in `abc1234`; the second call site is unguarded." | the marker precedes an unnegated acknowledgement in the same statement, so the body after the acknowledgement carries no marker and the thread is discharged. The positional reading cannot tell this restatement from original defect text with an appended acknowledgement, and the control at `:506` pins `This still applies: addressed in …` as a discharge; the leaf rated it major, but it is the design the spec chose (L1-4), not an implementation slip | minor |
| L3-3 | `github_pr.py:1718`, `:2503-2516`, `:2871-2877` (re-read) | any bot reply in a resolved thread, including an acknowledgement posted before the resolution | it is reported as a follow-up and counted as a survivor, so `stored_zero_state` reads `not_applicable` and never `covered_clean` on a PR with such a thread; the survivor check also precedes the `unreachable` check (`:1513-1516`, re-read), so an incomplete fetch or a refusal in the same pass is masked (the survivor-over-`unreachable` order is pre-existing, accepted by the lane, but follow-ups now feed it). **No consumer reads `stored_zero_state` outside its producer and `workflow-integration-github/SKILL.md` (re-read by search over the bundles)**, so no automated flow changes; the leaf rated it major | minor |
| L3-4 | `github_pr.py:2503-2516` (re-read) | a refusal-shaped bot reply (a quota notice) in a resolved thread | it takes the `report` path and `continue`s, never the refusal stage, so it is absent from `count_skipped_refusal` and `refused_bots`; the refusal-stage test runs only on the unreachable `file` path (leaf) | minor |
| L3-5 | `spec_skills.py:245`, `:253-268`, `:329-331` (re-read) | `- Skills: plan-marshall:a (load first)`, a wrapped line with no trailing comma, a one-word prose continuation such as `  required.` | the first-line value is not token-checked, so a trailing parenthesis becomes a junk name; a wrap without a comma is joined with a space into one name; a one-word prose continuation passes the token pattern (a trailing `.` is allowed) and is probed. Each fails closed but stops the run on a miss nobody made | minor |
| L3-6 | `spec_skills.py:245`, `:299`, `:311-316` (re-read) | `## Standing constraints` (lower case), a `###` subsection inside the section, a bold bullet `- **Skills:**` | the heading needs exact case-sensitive equality, the section ends at any heading of level 1 to 6, and the bullet pattern does not match the bold form, so a declared global skill produces no row and no stop: a silent omission, unlike the case-insensitive deliverables heading (leaf) | minor |
| L3-7 | `github_pr.py:1667-1683` (re-read) | a thread whose opener is absent from the fetched comments (a capped connection) | the first fetched reply gets position 0 and, with no reply flag, is treated as the opener and becomes silent noise | info |
| L3-8 | `spec_skills.py:291` (re-read) | importing `_HEADING_RE` and `_fenced_mask` from `epic_spec_parser` | a cross-module dependency on private names | info |

Also carried by the leaf and not re-read: a plural or range acknowledgement ("Addressed in commits a1b2c3d to e4f5a6b") never matches, so such a discharge stays red (fail-closed); hex-only words such as `deadbeef` and seven-digit numbers read as shas; the statement window splits at every `.`, `!` or `?` (a `utils.py` filename), so a negation before such a dot escapes it while a `not` in a period-less defect title above a genuine acknowledgement vetoes it (`:4687-4690`, code re-read). The timestamp comparison at `:1716-1717` is a plain string comparison, correct only if `_ISO_UTC_TIMESTAMP` admits one fixed shape (not shown by reading, and the branch is unreachable in production).

**Layer 3 not shown by reading:** nothing further beyond the points above.

**Layer 3 verdict:** findings — 6 minors, 2 infos. D1 is correct on the shapes it names; its failure modes are the two fail-open inputs L3-1 and L3-2. No injected instruction was found in the diff, spec or narrative (leaf).

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Documentation Standards | Current state only | deviates | `runbook-lane/SKILL.md:664` "the probing of the per-deliverable `Skills:` lines is unchanged" and `github_pr.py:1859-1860` "a survivor only since follow-ups were reported" are transitional wording (leaf) |
| CLAUDE.md § Documentation Standards | No version history, no timestamps, no duplication | conforms | the global-skill form is stated once (`runbook-lane/SKILL.md:652-664`) and referenced elsewhere (leaf) |
| pm-dev-python:python-core | Type annotations; no silent except | conforms | new functions annotated; `spec_skills.py:287-290` re-raises from the cause |
| pm-dev-python:python-core | A leading underscore marks an unused name | deviates | `github_pr.py:2496` loops with `_comment_index`, which `:2504` reads (re-read) |
| pm-dev-python:python-core | No private cross-module API | deviates | `spec_skills.py:291` (re-read) |
| pm-dev-python:pytest-testing | One act per test | deviates | `test_runbook_lane_review_gate.py:495-540` runs several verdicts in one test (re-read); the fetch tests embed control acts |
| pm-dev-python:pytest-testing | Matched controls differing in one variable; determinism | conforms | controls vary one of author, stamp, body or negation word; the control at `:506` encodes the L3-2 behaviour as intended |
| spec D4 | Assert on written progress rows and verdict bytes | deviates | the D3 tests assert `resolve` rows and `SKILL.md` substrings; no code writes a `global-skill:` row |
| plugin-script-architecture | Output contract and error taxonomy | conforms | new fetch fields documented at `workflow-integration-github/SKILL.md:131`; `named_skill_not_found` reused (leaf) |

## Minors kept here (no deliverable)

| Finding | Severity | File:line |
|---------|----------|-----------|
| L1-2 a bot's edit to its own opener reopens unreported; a pre-resolution reply is reported | minor | `github_pr.py:1712-1719` |
| L2-1 the D2 filing branch is unreachable with the real payload | minor | `github_pr.py:1714-1717` |
| L2-2/L2-3/L2-5 untested branches in the gate, the follow-up classifier and the skill reader | minor | `runbook_lane.py:3196`, `github_pr.py:1667-1719`, `spec_skills.py:253-333` |
| L2-4 the D3 record is prose and tested as prose | minor | `runbook-lane/SKILL.md:404-413` |
| L3-1 negation words outside `not`/`never`/`n't` do not veto | minor | `runbook_lane.py:3203` |
| L3-2 a marker before an acknowledgement in one statement discharges | minor | `runbook_lane.py:4686-4728` |
| L3-3 every bot reply in a resolved thread forces `not_applicable` | minor | `github_pr.py:2871-2877` |
| L3-4 a refusal-shaped follow-up skips the refusal stage | minor | `github_pr.py:2503-2516` |
| L3-5/L3-6 the skill reader's token and heading edges | minor | `spec_skills.py:245-331` |

## Metrics and Anomalies

- Tokens: `unknown`; effort `unknown` (the harness measured neither; no defect).
- Duration: spans 2026-12-15T21:58+01:00 to the merge on 2026-12-16 (about a day), mostly CodeRabbit quota waits: refused at 22:26Z, 00:24Z, 07:40Z, 09:12Z and 10:42Z, reviewed at 02:50Z, 07:08Z and 12:59Z, under the standing 90-minute policy.
- Anomalies: the build server preflight read `down` (`unreachable`) for the whole run (every build `in_process_fallback`); the red test-first `module-tests` run hit the learned 780 s bound and the lane used explicit `--timeout` values; the known-flaky `test_the_printed_command_recovers_the_executor` timed out above 300 s in CI at `3a7745256` (twice) and `444fd1c6c` and passed on rerun; three base merges into the branch, the last for the ledger-only move of #2153. **Rule check of the lane (its own report, the R1 line re-read at `guard.log:1341`):** one guard refusal, the lane's own mistyped probe, not retried; no shell file operation. **Merge authorization:** the lane merged with `review-gate` reading `merge_allowed: false` (`thread_concern_remains` on three resolved threads) and with CodeRabbit's last review on `c67b2bb2a`, not the merge head, on four question-tool selections of "Merge overriding the gate" (after a first selection of "Re-trigger CodeRabbit"), each re-asked when `main` or the head moved, one of them after a dismissed first ask. A qualifying CodeRabbit review was on record and the plan was `review_complete_after_handling`, so the standing one-handled-review rule applied; the lane's own account is not re-checked beyond the gate re-read below.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed `9fbb741c9`, `3a7745256` and `c67b2bb2a` (three reviews, six inline threads, architecture findings); every inline thread was fixed, replied and resolved, and the quoted-acknowledgement and report-only-handoff architecture rows were answered as spec-settled. Sourcery (optional) refused on quota until 2027-01-01. `review-gate --pr-number 2146` re-read for this analysis: 0 unresolved threads, 0 body findings, `merge_allowed: true`, `all_handled` — equal to the landing's three numbers, which are trivially 0 of 0 for body findings; the lane's own reading at its heads was `merge_allowed: false` (L1-3).
- CI/merge: merged through the merge queue after two `wait-for-queue-settle` timeouts at `AWAITING_CHECKS` (run `49858751953` success); CI green on every pushed head after reruns of the known flaky test.
- Sonar: `n/a` (the project does not enable Sonar here); the lane's `sonar-roundtrip` read `not_configured`.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-211 --status shipped`
- [x] row `pr` stamped — `2146`
- [x] row `landing` stamped — `landings/PLAN-LB-211.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-211-review-and-skill-evidence-gaps-in-the-lane`
- [x] epic.md narrative reconciled: a Decisions entry; no new Open Defect (nothing high or critical)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated and committed with the row change

## Follow-Ups

Routed per the `default` plan profile (`standards/plan-profiles/default.md`, Handling leftovers), with the operator's focus rule for this epic (only high and critical items are tracked in `epic.md`):

- **No layer-3 defect is a major** after the re-read, so nothing is reported as a layer-3 major this round. The layer-3 minors, the layer-2 minors and the unproven lead L1-3 are reported to the operator and NOT staged. The gate pieces (L3-1, L3-2, the untested branches of `runbook_lane.py`) sit on `runbook_lane.py`, which the staged PLAN-LB-216 declares; the follow-up classifier (L3-3, L3-4, L1-2) and the skill reader (L3-5, L3-6) sit on `github_pr.py` and `spec_skills.py`, which no staged plan declares. On the operator's word they go to the next reusable leftover plan, which would also carry the open minors of 212 and 214; PLAN-LB-215, the previous one, is full at 8 of 8 and running.
- The leaf's severity ratings for L3-1, L3-2 and L3-3 (major) were lowered on the orchestrator's re-read for the reasons in the rows; if the operator reads a merge-gate false allow as high, L3-1 and L3-2 are the ones to promote.
- L1-3 is the one point worth a cheap follow-up read: whether the three bot comments that kept the lane's gate red were in-place acknowledgements the merged D1 now discharges, or a shape D1 does not cover. It needs the bot comment text, which reaches this ledger only through the untrusted-content reader.
- Lane-level observation, recorded here and not tracked: the lane put its merge to the operator five times, four of them re-asks because `main` or its head moved under it (two logic moves and, last, the ledger-only land #2153); and the flaky executor-recovery test cost three CI reruns.
- Collision: PLAN-LB-211 and PLAN-LB-214 both edited `github_pr.py` and the merged tree carries both (the lane's base merges brought 214 in, no conflict recorded). PLAN-LB-216 declares `runbook_lane.py`, which this plan also changed.
- Bundle source changed (`runbook-lane`, `script-shared`, `workflow-integration-github`), so `/apply-changes` is owed for 211 as for 207, 212 and 214.
