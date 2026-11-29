# Landing Analysis: PLAN-LB-182 — A `done` re-stamp of `pre-push-quality-gate` never passes over a red build, and the build-verdict override carries operator provenance

epic: live-blockers
workstream: WS-01
pr: #2061 (merge `a255f0f894f250f82ab6149e3ac40bb7496d2f26`, merge queue, 11 files, +898 −152)

> Landing record for one shipped plan. Source: inbox message `rb-lb-182-mark-step-done-restamp-fails-closed-001` (landing-check `complete: false`, missing key `total_tokens`; the OpenCode harness measured none, so the lane wrote `unknown`). The lane's report is a lead; the PR state, the merge commit and the merged code were read independently below.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. The re-stamp exemption fails closed | shipped-modified | `_restamp_anchor_refusal` (`_cmd_mark_step.py:808-849`) refuses a red newest row with `build_verdict_restamp_not_success` and a status-less one with `build_verdict_restamp_unreadable`; a hashless newest row is `build_verdict_newest_row_unhashed` (`:625-640`); the comment is rewritten (`:1301-1311`). Modified against the spec's intent: "the newest build row for the step's scope" was implemented as the newest row of the whole repository ledger (`:618`), see L1-2 and L3-1, so a red row of this plan can be followed by an admitted re-stamp. |
| 2. The override carries operator provenance | shipped-modified | `--operator-answer` and `--override-label` are required beside `--build-verdict-override`, compared with the merge-authorization grant's `_normalize_option` and against a closed `BUILD_OVERRIDE_LABELS` population, and recorded on the step entry (`_cmd_mark_step.py:727-805`, `:1337-1343`). Modified: the check is the mechanism the spec named, and that mechanism proves a typed string, not an operator's choice (L1-1, L3-3). |
| 3. The remaining tie gaps close | shipped-as-specified | `skipped` is tied through `_BUILD_GATED_OUTCOMES = ('done', 'skipped')` (`:281`, `:1313`); a hashless newest row refuses (`:625-640`); the `other_head` payload and message carry the newest row's `log_file` (`:643-657`). |
| 4. The documentation states what the code does | shipped-modified | `manage-status/SKILL.md`, `phase-6-finalize/SKILL.md` and `pre-push-quality-gate.md` carry the new codes. One statement stays wrong: `SKILL.md:467` says the tree-scoped tie is "the same predicate the push freshness gate applies" (L2-4), which the spec's D4 told the outline to check and state only what holds. |
| 5. Tests pin all of it | shipped-modified | `test_mark_step_done_build_verdict.py` and `_mark_step_done_fixtures.py` extended, plus two reader tests in `test_manage_change_ledger.py`; the spec's "positive control for each refusal" is not fully met (L2-5). |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, the `orchestrator.analyze` surface, `[DISPATCH]` recorded at the resolve). Reason for its own leaf: every full-ship landing gets one, because reading the merged tie, its provenance check and the shared ledger reader is the depth the dispatch rule exists for. The leaf returned 27 findings and 9 conformance rows. The orchestrator re-read the points marked below at their `file:line` in the checkout at the merge commit; the reading is by reading only, no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: a shared-ledger tie, a provenance check copied from a second module and a changed reader consumed by two other skills, none of which the lane's report can vouch for.
- **Verdict:** layer 1 findings (1 major, 1 minor); layer 2 findings (5 minor); layer 3 findings (3 major, 5 minor, no blocker).

**Re-read by the orchestrator at file:line (held):** the repository-wide newest row (`_cmd_mark_step.py:611-618`, `:659`), the re-stamp refusal and its admission site (`:808-849`, `:1318`, `:1371-1375`), the provenance check and its position before the verdict read (`:727-805`, `:1337-1343`), the hashless and `other_head` diagnostics (`:625-657`), the `skipped` tie (`:281`, `:1313`), the private import (`:207`), the push gate (`_push_gate.py:109-121`), the strict and tolerant reader (`_ledger_core.py:166-201`), the latest-job recovery (`build_server.py:455-465`), the `SKILL.md:467` sentence, and the stat (11 files, +898 −152). **Not re-read, recorded as unverified leads:** the merge-authorization side of the provenance comparison (`_cmd_merge_authorization.py:124-185`, only the mark-step copy was read), the pre-commit freshness gate's own predicate (`_cmd_pre_commit_verify_freshness.py:467-486`, `:1046-1070`) and so the exact statement at `SKILL.md:467` against it, `SKILL.md:494` (the residue sentence), `SKILL.md:486` and `phase-6-finalize/SKILL.md:1424` (code lists), the stale test docstring at `test_mark_step_done_build_verdict.py:687`, the test file's contents (the "missing controls" reading), and the other tolerant `read_entries` callers (`_cmd_lifecycle.py` and three more, whose read sites the leaf did not open).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | The spec's Outcome says "the override cannot be supplied by a leaf alone", and D2 says to reuse the merge-authorization mechanism and invent no second one. The mechanism checks two command-line strings against a closed label tuple and against each other; it reads no operator-question or halt-answer record. Reusing it cannot meet the Outcome: a caller that prints the published label passes. The two sentences of the spec cannot both hold. | checked | refutes | `_cmd_mark_step.py:727-805` (re-read), `_cmd_merge_authorization.py:124-185` (leaf) |
| L1-2 | D1 says "the newest build row for the step's scope" and defines no scope. Ledger rows carry no step key, so the lane had to choose, and chose the whole repository ledger. | checked | refutes | `_cmd_mark_step.py:618` |
| L1-3 | OBSERVED: `_push_gate.py` passes on an absent or matching head and never reads a build verdict. | checked | confirms | `_push_gate.py:109-121` |
| L1-4 | LEAD: the strict reader's non-UTF-8 behaviour. It holds, and the file is `manage-change-ledger/scripts/_ledger_core.py`, not `manage-status/scripts/_ledger_core.py` as the spec's Expected Surface hypothesis named. | checked | confirms | `_ledger_core.py:166-201` |

**Layer 1 verdict:** findings — 4 recorded (1 major, 1 minor, 2 confirming). No corpus verdict is persisted: PLAN-LB-182 is a landed spec and no longer belongs to the staged corpus, so `corpus set-verdict` has no claim to address; the verdicts stay in this report.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `_cmd_mark_step.py:808-849`, `:1371-1375` | `test_a_restamp_over_a_red_newest_row_at_another_tree_is_refused` and companions (`test_mark_step_done_build_verdict.py:412-452`, not re-read) | L2-1 | checked |
| 2 | `_cmd_mark_step.py:727-805` | the five provenance tests the lane names (not re-read) | L2-2 | checked |
| 3 | `_cmd_mark_step.py:281`, `:625-657` | the skipped-red and skipped-green cases, the hashless re-stamp case | none | checked |
| 4 | `manage-status/SKILL.md:467`, `:486`, `:494` | n/a | L2-4 | checked |
| 5 | `test_mark_step_done_build_verdict.py:412-475` | the module | L2-5 | checked |

- **L2-1 (minor).** `build_server.py:455-465` and `test_build_server_tree_reply.py` changed (`_latest_job_id_for_plan` now reads the strict reader) and no deliverable names them; the lane's report lists them as "surface drift" with a reason. The tolerant `read_entries` also changed meaning (a decode error is now swallowed, `_ledger_core.py:197-199`) for every other caller.
- **L2-2 (minor).** The spec said "reuse the mechanism, invent no second one". Only `_normalize_option` is imported (a private name across modules, `_cmd_mark_step.py:207`); the three-stage check is a near copy of `_cmd_merge_authorization.py:132-185`, so the two can drift (leaf; the mark-step copy re-read).
- **L2-3 (minor).** D5 asks for a positive control per refusal; the leaf reports no control for a hashless row with an older hashless row beside a newer hashed green one, none for a first-completion hashless case, and no case where another plan's or another tree's green row is newest after this plan's red row, so the fail-open at `:618` is unpinned (not re-read).
- **L2-4 (minor).** `manage-status/SKILL.md:467` keeps "the same predicate the push freshness gate applies". `_push_gate.py` has no tree predicate (re-read); the leaf reads the pre-commit freshness gate as admitting any success row at the sha, where this tie takes the last row for the tree, so green-then-red at one tree is fresh there and refused here (not re-read). The sentence is unproven in the repository's own wording, which D4 told the outline to avoid.
- **L2-5 (minor, lead).** `SKILL.md:494` says distinguishing the item-5f re-anchor from a no-build re-fire "would need a signal the record does not carry"; the leaf finds the item-5f commit leaves a `kind=change` row naming the step (`phase-6-finalize/SKILL.md:1381-1386`). Not re-read.
- **Lane claims the diff bears out:** 11 files, +898 −152, nothing under `.plan/`. **Not shown by reading:** the 14-failures-at-base run (`fe2f7a32b`) and every green head run.

**Layer 2 verdict:** findings — 5 minor (one a lead).

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `_cmd_mark_step.py:618`, `:1371-1375` | The step is stored `done` at T0; this plan's build at T1 goes red; any green `kind=build` row is then appended (another plan's worktree, an older tree's build finishing late, a later arm); the tree is edited to T2; `mark-step-done --outcome done` with no override. | `newest = rows[-1]` is read over the whole shared ledger, `other_head` is taken, `_restamp_anchor_refusal` sees a green newest row and admits; `head_at_completion` moves to T2 and the push gate passes. A red row of this plan CAN be followed by an admitted re-stamp, which is the incident the plan was staged to close. It closes only for a single-writer ledger. The lane's declared residue is a narrower case of this. | major |
| L3-2 | `_cmd_mark_step.py:611`, `:659` | At one tree T, the quality-gate arm row is red and a later test-compile or module-tests row for T is green; then `mark-step-done --outcome done`. | Rows match on `worktree_sha` alone and `matching[-1]` decides regardless of arm, so it is admitted with no override. Present since PLAN-LB-176 and unchanged here; `pre-push-quality-gate.md:540` concedes a red arm that is the latest row. Whether the gate runs later arms after a red one is not shown by reading. | major |
| L3-3 | `_cmd_mark_step.py:727-805`, `:1337-1343`; `SKILL.md:159-167` (leaf) | A leaf runs `--build-verdict-override x --operator-answer 'Override the build verdict (record reason)' --override-label <same>`, copied from the published example. | `done` over a red row is admitted and recorded as operator provenance. The check proves string membership and equality, nothing about an operator; no workflow defines a question that offers this option. The root is L1-1. | major |
| L3-4 | `_ledger_core.py:179-192`; `build_server.py:455-465` | One historic malformed or non-object line anywhere in the shared ledger. | Every build-gated completion and re-stamp is refused (`build_ledger_unreadable`) until the file is repaired by hand, and `_latest_job_id_for_plan` returns `None`, so every `run_wait` with no `--job-id` answers `NOT_FOUND`. The remedy text names no verb. Fails closed: availability, not safety. | minor |
| L3-5 | `_cmd_mark_step.py:618` | A seam-only row (outcome `route`, no tree hash) lands last. | A legitimate item-5f re-stamp is refused as `build_verdict_newest_row_unhashed`; the freshness gate excludes such rows (`_cmd_pre_commit_verify_freshness.py:467-486`, not re-read). Availability, not safety. | minor |
| L3-6 | `_cmd_mark_step.py:1337-1343` | `--build-verdict-override` with no provenance over a green row; or `--operator-answer` and `--override-label` with no override. | The first is refused though nothing would be waived (it was a silent no-op); the second is silently ignored. | minor |
| L3-7 | `manage-status/SKILL.md:486`; `phase-6-finalize/SKILL.md:1424` (leaf, not re-read) | n/a | The error table describes `operator_answer_not_the_override_option` only for the label mismatch (the code also emits it with `accepted_options` for an out-of-population answer); the re-stamp refusal list omits `build_ledger_unreadable`, `build_verdict_absent` and `build_worktree_sha_unresolvable`. | minor |
| L3-8 | `test_mark_step_done_build_verdict.py:687` (leaf, not re-read) | n/a | A docstring still says "only `done` is a completion claim". | minor |

**Layer 3 not shown by reading:** the other tolerant `read_entries` consumers (`_cmd_lifecycle.py`, `_review_support_attribution.py`, `analyze-logs.py`, `manage-change-ledger.py query`) were found by history search and their read sites were not opened, so whether any relied on the old `ValueError` to fail closed is not established; whether `append_entry` is atomic against a concurrent reader (a transient torn tail), which would turn L3-4 into a spurious refusal.

**Layer 3 verdict:** findings — 8 (3 major, 5 minor), 2 not shown by reading.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| ref-code-quality | complexity thresholds, SRP | deviates | `cmd_mark_step_done` (`_cmd_mark_step.py:1007` on) was already oversized; the provenance, re-stamp and `skipped` branches go in inline (`:1312-1405`) |
| ref-code-quality | fail closed on unknown input | deviates | unknown rows refuse (`:625-640`, `:662-674`, `:808-849`) but a third party's green newest row counts as known-green for this plan's tree (`:618`), and provenance is self-declared (`:727-805`) |
| ref-code-quality | no duplication | deviates | the provenance check copies `_cmd_merge_authorization.py:132-185` |
| python-core | a leading underscore is module-private | deviates | `from _cmd_merge_authorization import _normalize_option` (`_cmd_mark_step.py:207`, re-read) |
| python-core | specific exceptions, chained | conforms | `_ledger_core.py:182-200` |
| CLAUDE.md | scripts through the executor in docs | conforms | `SKILL.md:160-167`, `pre-push-quality-gate.md` |
| CLAUDE.md | documentation: current state only | conforms | no dated or changelog section added |
| CLAUDE.md | documentation: state only what holds | deviates | `SKILL.md:467` (L2-4) |
| CLAUDE.md | no change under `.plan/orchestrator/` | conforms | 11 files, all under `marketplace/` and `test/` (re-read) |

## Metrics and Anomalies

- Tokens: `unknown` (harness `opencode`, model `deepseek-v4.1-flash/high`, effort `high`); recorded as unobserved, never as zero. Under the 2026-10-23 ruling a `total_tokens`-only `complete: false` is no defect.
- Duration: the lane's wall clock spans 2026-11-29 about 10:00Z to 20:55Z; most of it is quota waits, not work.
- Anomalies: five self-review rounds (the third-round limit was reached and the operator authorised a fourth; a fifth confirmed); one guard refusal (`R2`, a `cp` used to seed the base tree, redone with Read and Write); a server restart during the review cycle; the routed `verify` and the first unfiltered `module-tests` hit the daemon's 1131 s bound and were split. The lane's one inbox-writer limit (guard `R2`) is the only rule friction.

## Routing and Merge Behavior

- Review: CodeRabbit (required) refused on quota at 13:24Z and 15:33Z, a full review was published at 17:13Z on `3dad7eaa8` (5 inline findings, 4 accepted and fixed, 1 declined with a reason and accepted by the bot); Sourcery (optional) refused on its own diff-character budget. Re-read: `review-gate` shows 0 unresolved threads and 5 body findings, matching the landing. `review_body_findings_handled` is 5 of 5 against the progress file's `finding:` lines (lines 49-53), re-read and held; the gate's own `handled: 0` is the gate's lack of the progress file, not a difference. No record post-dates the merge.
- CI/merge: CI green at `ef623efad`; `origin/main` was merged into the branch once (`bc7f419ec`, a `SKILL.md` script-row conflict resolved by combining `--loop-back-cause` with the provenance flags); the merge queue settled `merged` at `a255f0f89`. The base worktree was removed, branch deleted locally and remotely.
- Sonar: `n/a`; Sonar is not enabled for this project (2026-10-28 ruling).

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-182 --status shipped`
- [x] row `pr` stamped — `orchestrator queue --set-row PLAN-LB-182 --field pr --value 2061`
- [x] row `landing` stamped — `orchestrator queue --set-row PLAN-LB-182 --field landing --value landings/PLAN-LB-182.md`
- [x] row `plan_marshall_plan_id` stamped — `orchestrator queue --set-row PLAN-LB-182 --field plan_marshall_plan_id --value lb-182-mark-step-done-restamp-fails-closed`
- [x] epic.md narrative reconciled (the 182 queue annotation retired; the 176 blocker moved to `history.md`; the layer-3 majors recorded as an Open Defect; the incomplete-landing defect recorded)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated and committed with the row change

## Follow-Ups

- **Layer-3 majors L3-1 to L3-3: reported to the operator at once, not staged.** The repository-wide newest row (L3-1) reopens the incident the plan closed; the cross-arm match (L3-2) is the same class from PLAN-LB-176; the provenance (L3-3) proves a string, because the spec's Outcome and D2 conflict (L1-1). A correction is staged only on the operator's word, as one plan on `manage-status` with the change-ledger reader.
- Minors L3-4 to L3-8 and L2-1 to L2-5 ride that plan if it is staged; nothing else is staged for them.
- Owed: `/apply-changes` (the override flag now needs `--operator-answer` and `--override-label`), and the new strict-reader behaviour of `manage-change-ledger` reaches harness installs only after the sync.
