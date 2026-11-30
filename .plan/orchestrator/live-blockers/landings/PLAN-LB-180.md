# Landing Analysis: PLAN-LB-180 — Findings filed on a PR that close-and-reopen replaced are answered on GitHub, or surfaced as unanswered, never read as handled

epic: live-blockers
workstream: WS-05
pr: #2067 (merge `d12314f001cbe0265a74363a7b7cf67d37009508`, merge queue, 8 files, +694 −54)

> Landing record for one shipped plan. Source: inbox message `rb-lb-180-close-and-reopen-orphaned-findings-001` (landing-check `complete: false`, missing key `total_tokens`; the OpenCode harness measured none, so the lane wrote `unknown`: no defect, ruling 2026-10-23 item 4). The lane's report is a lead; the PR state, the merge commit and the merged code were read independently below.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. The orphaned set is handled, the unanswered set carried as ids, never reported as handled | shipped-modified | Settled on answering on the closed PR (`automatic-review/SKILL.md:1074-1109`, re-read); re-homing rejected with a reason. `review_completeness.py` now returns the foreign rows as `{hash_id, pr_number, unanswered}` and a non-empty unanswered set forces `participation_complete: false` in both triage modes (`:1717-1719`, re-read). The step's return carries `foreign_stored_finding_ids`, `foreign_unanswered_finding_ids` and `foreign_unanswered_finding_rows`. Modified: the merge barrier (`pre_merge_gate.py`, `branch-cleanup.md`) was changed too, because it is the second consumer of the verdict; the spec's Expected Surface names neither (L1-5). `github_pr.py` is unchanged, as the lane says. |
| 2. Tests pin it | shipped-as-specified | `TestTheReplacedPullRequestsOrphans` in `test_review_completeness_cli.py` (unanswered rows named with their PR, the current PR's rows unchanged, answered, pending and no-rationale controls, the serialized response), a close-and-reopen scenario in `test_github_pr_dedupe.py` (a regression pin that passes before and after, stated as such in its docstring), and barrier tests in `test_pre_merge_gate.py`. The fail-first order is `mutation-after`, as the lane says. |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, the `orchestrator.analyze` surface, `[DISPATCH]` recorded at the resolve). The leaf returned 24 findings and 8 conformance rows. The orchestrator re-read the points marked below at their `file:line` at the merge commit; the reading is by reading only, no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: the change reaches a merge barrier (`pre_merge_gate.py`) whose refusal logic and authorization check only a read of the gate shows; the lane's own residue already names a gap there.
- **Verdict:** layer 1 findings (1 minor, 4 confirming); layer 2 findings (2 minor); layer 3 findings (1 major, 5 minor, 3 info, no blocker).

**Re-read by the orchestrator at file:line (held):** the authorization read (`pre_merge_gate.py:1658-1674`: plan, head and gap class only, no ids), the admission site (`:1754-1758`), the composed incomplete reason (`:1640-1655`), the Branch 5 rule and its release sentence (`automatic-review/SKILL.md:1074-1109`), the participation hold (`review_completeness.py:1711-1719`), and the stat (8 files, +694 −54) with the file list. **Not re-read, recorded as unverified leads:** the foreign-fixed hold path in the respond pass (`github_pr.py:3661-3681`), the dangling `§ Branch 5` title cited at `SKILL.md:244`, `:1445`, `:1831-1832`, the "deliverable answer" wording at `SKILL.md:1829`, the merge record's pending-count-only field (`pre_merge_gate.py:2580-2585`), the empty-`hash_id` filter divergence (`:1547`), the changed refusal wording (`:1810`), the comment typo (`:1538`), the test contents (`test_pre_merge_gate.py:1040`, `test_github_pr_dedupe.py:788`), and the code-comment history narration.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | Branch 5 re-binds `{pr_number}` and said nothing about stored findings before the change. | checked | confirms | `automatic-review/SKILL.md:1039-1072` (leaf) |
| L1-2 | The respond pass skips a foreign finding with `belongs_to_pr_{n}` and records `{hash_id, reason}`. | checked | confirms | `github_pr.py:3619-3620` (leaf; the file is unchanged) |
| L1-3 | The count `foreign_stored_findings` is composed in `review_completeness.py`, not under `workflow-integration-github/scripts`; the ids were dropped in the step's return. | checked | confirms | `review_completeness.py` (leaf, history pickaxe) |
| L1-4 | Branch 5 is reached only for a per-PR or unobserved quota scope (PLAN-LB-179). | checked | confirms | `automatic-review/SKILL.md:1050` (leaf) |
| L1-5 | The Expected Surface under-declares: `pre_merge_gate.py`, `branch-cleanup.md` and `review_completeness.py` are not listed, and the spec has no Done-when section. The change is explained by deliverable 1's "never reported as handled" clause. | checked | refutes | `pre_merge_gate.py:1544` (leaf) |

**Layer 1 verdict:** findings — 1 minor (L1-5), 4 confirming. No corpus verdict is persisted: PLAN-LB-180 is a landed spec and no longer belongs to the staged corpus.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `review_completeness.py:1229-1257`, `:1331-1337`, `:1717-1719`; `pre_merge_gate.py:1594-1602`, `:1611-1655`, `:1834-1852`, `:2584-2585`; `automatic-review/SKILL.md:1074-1109` | the six guards in `TestTheReplacedPullRequestsOrphans`, five of which fail at the base per the lane (log not read) | `pre_merge_gate.py`'s refusal wording changed beyond the lane's narrative (L2-1) | checked |
| 2 | `test_review_completeness_cli.py:699`; `test_github_pr_dedupe.py:788`; `test_pre_merge_gate.py` | matched controls (answered, pending, no rationale) | none | checked |

- **L2-1 (minor).** `_participation_refusal` now names only required unproven bots and adds `required_unproven_bots`; its message lead changed from "Required review-bot participation is not proven" to "The pre-merge participation gate is not proven"; `pending_bots` is forwarded; `_incomplete_reason` drops optional unproven bots (before, an optional bot counted as "one required reviewer"). These sit inside the plan's scope but are behaviour changes the lane's report does not announce. Whether any consumer matches the old message text is not shown (leaf, `pre_merge_gate.py:1810`, not re-read). The lane's narrative does record the `inline-1`, `inline-2` and `inline-4` fixes for these.
- **L2-2 (minor).** No test drives a foreign `fixed` row through `post_responses` on the replaced PR, which is the hold path at `github_pr.py:3661-3681`. The incident's own fixed row is pinned only as unanswered in `review_completeness`, never as answered or held on the closed PR (leaf, not re-read).
- **Lane claims the diff bears out:** 8 files, +694 −54, `github_pr.py` unchanged, nothing under `.plan/`. The id-binding residue the lane records is confirmed (L3-1). **Not shown by reading:** the 5-of-6 failing run at the base (`1c99fa1d`) and every green head run.

**Layer 2 verdict:** findings — 2 minor.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `pre_merge_gate.py:1754-1758`, `:1658-1674` | The operator grants a `review-barrier-gap` authorization at HEAD H for a `refused_hard` required bot; triage then records a rejected disposition on a replaced-PR row with no commit, so HEAD stays H. | The authorization check takes plan, head and gap class and no finding ids, so any admissible authorization at the head admits the merge over unanswered foreign findings the operator never saw. The merge record lists the ids (`:2584-2585`), so the drop is not silent, but the refusal text ("naming those ids", `:1844-1845`) and `SKILL.md:1106-1109` ("which names the ids it covers") state an id-binding no code enforces. This is the lane's own declined `inline-3`, recorded by it as residue. (Re-read: the check at `:1658-1674` and its use at `:1754-1758`, and the SKILL sentence.) | major |
| L3-2 | `automatic-review/SKILL.md:1104-1108` | A foreign `fixed` row whose commit is not on the closed PR's head, or a thread-bearing row with no `thread_id`. | `post_responses` holds it with no `responded` marker, so it stays in the unanswered set and the FIND guard reads false on every pass; Branch 5 names only a HEAD-bound merge authorization as the release (a gate construct the FIND step never reads); the real exit is the force-done hatch (around `:1558-1566`), which Branch 5 does not name. (Leaf, release sentence re-read.) | minor |
| L3-3 | `SKILL.md:244`, `:1445`, `:1831-1832` | A reader follows the cited `§ Branch 5 — The replaced PR's findings are answered on the replaced PR`. | No heading or phrase with that title exists; the rule paragraph at `:1074` opens differently. Dangling cross-reference (leaf, not re-read). | minor |
| L3-4 | `SKILL.md:1829` against `:1105-1108` | n/a | The unanswered subset is called "the subset that still holds a deliverable answer", while Branch 5 says undeliverable rows stay in it. Internal contradiction (leaf, not re-read). | minor |
| L3-5 | `pre_merge_gate.py:2580-2581` | A foreign pending row at merge time. | The merge record carries its count but not `foreign_stored_finding_ids`; the ids appear in the verdict and refusal payloads only (leaf, not re-read). | minor |
| L3-6 | `pre_merge_gate.py:1547` against `review_completeness.py:1717-1719` | A store row with no `hash_id`. | The gate drops it and the completeness verdict still holds, so the refusal's ids are empty and `_incomplete_reason` falls back to the wrong cause text (`:1650-1654`, re-read) and the reviewer remedy. Unreachable through `manage-findings add`, which always generates a `hash_id` (leaf). | info |
| L3-7 | `pre_merge_gate.py:1538` | n/a | Comment typo: "A disabled answer" reads "A decided answer". | info |
| L3-8 | `review_completeness.py:1717` | A respond pass stamping markers while the check reads the store. | The read takes no lock; a stale read can only overstate the unanswered set, so it errs toward refusing the merge. GitLab's respond pass also sets the marker, so the predicate is provider-symmetric (leaf). | info |

**Layer 3 not shown by reading:** whether a thread reply, a resolve-thread call and a batched comment succeed on a CLOSED GitHub pull request, and whether a closed PR's head ever receives a fix commit pushed after the close. Both are provider behaviour, and they decide whether the incident's own fixed row can be answered at all. The complexity of `_participation_refusal` (`pre_merge_gate.py:1780-1910`, gained a branch with nested string building) was not measured.

**Layer 3 verdict:** findings — 1 major (L3-1), 5 minor, 2 info (8 rows). No blocker.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Documentation Standards | Current state only | deviates (minor) | code comments narrate the incident and the old behaviour: `pre_merge_gate.py:1541-1542`, `review_completeness.py:1304-1305`, `:1714`, `:2036-2037`; the standard targets documentation |
| CLAUDE.md § Documentation Standards | No duplication | conforms | `branch-cleanup.md` and `SKILL.md` point to Branch 5 instead of restating it (the cited title does not resolve, L3-3) |
| CLAUDE.md § Documentation Standards | No timestamps or version history | conforms | none in the changed docs |
| pm-dev-python:python-core | type annotations; no new broad `except`, fail closed | conforms | `review_completeness.py:1229`, `pre_merge_gate.py:1611`; the new cause blocks the merge |
| pm-dev-python:pytest-testing | AAA, matched controls, production entry points | conforms | `test_review_completeness_cli.py:699`, `test_github_pr_dedupe.py:766-788` |
| plan-marshall:ref-code-quality | complexity and SRP thresholds | not_shown_by_reading | `_participation_refusal`'s metric was not measured |

## Metrics and Anomalies

- Tokens: `unknown` (the harness measured none; recorded as unobserved, not zero).
- Duration: not measured by the landing.
- Anomalies: the self-review ran four rounds (the fourth operator-authorized) and ended `budget-exhausted`, not `clear`; the lane records one dissent on the evidence order (fix before test). Three guard refusals and three shell reads of its own are disclosed. One `verify` was invalidated by an edit made while it ran and re-run on the committed head.

## Routing and Merge Behavior

- Review: `coderabbit` (required) reviewed `91e5a8871` at the first trigger; four inline findings, three fixed in `0c9b36df0` and one answered with a reason (`inline-3`, the id binding, which is L3-1 here). `sourcery` (optional) refused on its own budget. Re-read at the merge: `review-gate --pr-number 2067` reports 0 unresolved threads and 4 body findings, matching the landing. `merge_allowed: false, reason: body_findings_undisposed` is the gate's own blindness to the progress file; `review_body_findings_handled` was re-read from the run's own `finding:` lines (4 of 4: `inline-1` to `inline-4`, the progress file lines 26 to 29) and matches.
- CI/merge: merged through the merge queue (run `46322095515`); `ci pr view` reports `state: merged`, merge commit `d12314f00`, which matches the landing. `origin/main` was merged into the branch before the PR.
- Overlap: this plan rewrote the Branch 5 region of `automatic-review/SKILL.md` (`:1074-1109` is new text). PLAN-LB-181 (running) edits the same file on the review wait verbs; a rebase of 181 over this change may conflict near that region. The one-file overlap was predicted and did not block.
- Sonar: `n/a` (not enabled; ruling 2026-10-28).

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-180 --status shipped`
- [x] row `pr` stamped — `2067`
- [x] row `landing` stamped — `landings/PLAN-LB-180.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-180-close-and-reopen-orphaned-findings`
- [x] epic.md narrative reconciled against the queue rows
- [x] layer-3 major opened as an Open Defect; minors recorded with it
- [x] inbox message consumed (`inbox archive`), then the row and spec archived as a pair
- [x] resume anchor updated; `queue-view.md` regenerated

## Follow-Ups

- **L3-1 is reported to the operator at once and is not staged.** It sits on the same surface as the PLAN-LB-182 L3-3 defect (the HEAD-bound merge authorization and its provenance in `manage-status`): one correction plan on the authorization record could bind the finding ids and the operator's answer together. Only on the operator's word.
- The documentation minors (L3-2 to L3-4) ride the next plan on `automatic-review/SKILL.md`; PLAN-LB-181 is running on that file and will not take them (its spec is the wait verbs' Bash timeout).
