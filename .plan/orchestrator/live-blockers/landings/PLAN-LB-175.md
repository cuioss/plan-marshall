# Landing Analysis: PLAN-LB-175 — A finalize inline-fix source commit obtains its sanction

epic: live-blockers
workstream: WS-01
pr: #2051 (merge commit `49668d89f7ced3c58f470d7f64d91792b122a452`)

> Landing record for one shipped plan. Written by the `analyze` verb after verifying claims against ground truth (actual code, PR state). A pasted claim is a lead, never a fact.

## Deliverable Fidelity vs Spec

Ground truth read by the orchestrator: `ci pr view` (merged, merge commit above), `git diff --stat 49668d89f^ 49668d89f` (code files: `git-workflow.py` +90, `workflow-integration-git/SKILL.md`, `phase-6-finalize/SKILL.md`, `phase-6-finalize/workflow/functional-review.md`, `triage.md`, `verification-feedback.md`, `test_source_commit_gate_commit_path.py` +287, plus `uv.lock` +148), `runbook_lane review-gate --pr-number 2051`, `inbox landing-check`.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 gate canonicalises both sides and names the accepted ids | shipped-as-specified | `git-workflow.py:492-502` (`_canonical_manifest_steps` maps the shared `canonicalize_step_key`), `:564-577` (canonical comparison), `:606-621` (`no_sanction` carries `accepted_ids` beside the three routes); no second normaliser |
| D2 dispatches forward the owning step id; docs state the sanction | shipped-modified | forwarding at `phase-6-finalize/SKILL.md:1978-1980` (item 7c step 4a), `functional-review.md:618`; `triage.md` and `verification-feedback.md` state the sanction. Two files outside the declared surface carry the real dispatch sites |
| D3 tests pin both halves | shipped-as-specified, code-review replay unpinned | new tests in `test_source_commit_gate_commit_path.py`; the `--step default:code-review` half is stated only in `functional-review.md:618` and no test pins it (leaf-reported) |

Declared surface: four files. Files changed outside it: `phase-6-finalize/SKILL.md`, `functional-review.md`, `workflow-integration-git/SKILL.md` (each explained by D1 or D2) and `uv.lock` (out of spec, disclosed in the PR body as a `ruff>=0.17.6` re-lock). The lane's `deliverables_done=3` of 3 holds.

## Three-Layer Analysis

- **Dispatch:** one read-only leaf (`execution-context-level-5`, resolved from `orchestrator.analyze`) — reason: every full-ship landing gets its own leaf; reading merged code is the depth the dispatch rule exists for.
- **Verdict:** layer 1 findings (1 minor); layer 2 findings (3 minor); layer 3 findings (3 minor, no blocker, no major).
- **Points re-read by the orchestrator at `file:line`:** `git-workflow.py:492-502`, `:558-621`, `:855-864`, `:1296-1311`; `phase-6-finalize/SKILL.md:1974-1980`; `functional-review.md:614-618`. **Leaf-reported and NOT re-read (unverified leads):** the `_step_key_canonical.py:60` no-collapse claim, the `accepted_ids` caller inventory, `_review_support_attribution.py:151`, the test-gap claims at `test_source_commit_gate_commit_path.py:1101` and `:1310`, the verification-feedback line `:321`, and the commit-trailer reading.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence |
|---------|-------|---------|----------|----------|
| L1-1 | D2 names a "verification-feedback inline-fix dispatch", but verification-feedback is the dispatched triage and commits nothing; the one dispatch site that commits is item 7c(4a), which the Expected Surface omits, so D2 could not be met inside the declared surface | checked (leaf; the 7c(4a) forward re-read) | refutes | `phase-6-finalize/SKILL.md:1978` |

The premises that the `--step` route was an exact membership test and that no dispatch forwarded an id are confirmed (the removed pre-fix line and `SKILL.md` hunk). **Layer 1 verdict:** findings — 1 (minor).

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `git-workflow.py:564-577`, `:606-621` | `test_every_spelling_of_a_composed_step_sanctions_the_commit`, `test_the_refusal_carries_the_accepted_ids_as_structured_data` | none | checked |
| D2 | `SKILL.md:1978`, `functional-review.md:618` | substring pins incl. the negative pin on `**no** step` | code-review replay id has no test | checked |
| D3 | the test file | n/a | `uv.lock` re-lock (disclosed); narrative says 29,424 tests, the PR body 29,422 | checked / not_shown_by_reading |

**Layer 2 verdict:** findings — 3 (minor); the test totals disagree and only a run could settle them.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `git-workflow.py:502` | a manifest entry exactly `default:` | `if step` filters before canonicalisation, so `accepted_ids` gains `''` and the refusal prints `ids: , push`; it never sanctions (`canonical_step` is falsy at `:566`) | minor |
| L3-2 | `git-workflow.py:1306` | `commit --step bogus` in 6-finalize with an open fix task | the commit is allowed by the fix task, the change row records `deliverable_id: bogus` and the result reports it as the owner; recording an unvalidated step predates the change, the relabel to "canonical owner" is new | minor |
| L3-3 | `git-workflow.py:859` | n/a | docstring says "Reads both signals"; the verb now reads three inputs | minor |

**Layer 3 not shown by reading:** none beyond the test totals. **Layer 3 verdict:** findings — 3 (minor). Fail-closed boundaries (`--step ''`, `default:`, `default:default:push`) all refuse by the leaf's reading, not re-read.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| spec constraint | no second normaliser | conforms | `git-workflow.py:105`, `:492-502` |
| spec constraint | the guard stays deliberate | conforms | `git-workflow.py:606-621` still returns `allowed: False` |
| pm-dev-python:python-core | no broad `except Exception` | deviates (pre-existing, not in the diff) | `git-workflow.py:976`; the verb now routes through it |
| ref-code-quality | every refusal branch has a reaching test | deviates | the empty-manifest note arm `:604` has none (leaf) |
| CLAUDE.md § Commit Trailer | exactly the plan-marshall trailer | deviates (leaf-reported) | the squash commit carries a second `Co-authored-by` line added by GitHub |

## Metrics and Anomalies

- Tokens: `unknown` (the lane wrote `unknown`; recorded as unobserved, not zero).
- Duration: not measured here.
- Anomalies: the lane's own guard record reports one R1 refusal (a sub-agent piping `ls-files | head`), two shell directory listings (one outside the repository root), a routed `verify` that hit the daemon's bound (continued in the split form), and a `uv.lock` re-lock committed in the branch.

## Routing and Merge Behavior

- Review: CodeRabbit required, two inline findings, both fixed and resolved; Sourcery refused on its own quota (optional). `review-gate --pr-number 2051` re-reads 0 unresolved threads and 2 findings, which agree with the landing; `handled` re-reads 0 and is **not re-verified** (the gate reads dispositions the lane passes in).
- CI/merge: merged through the queue as `49668d89f`; `main` advanced twice during the run and the last advance was merged into the branch before the enqueue.
- Sonar: `n/a`, as the landing states.

## Reconciliation Actions

- [x] row `status` → `shipped`
- [x] row `pr` stamped `2051`
- [x] row `landing` stamped `landings/PLAN-LB-175.md`
- [x] row `plan_marshall_plan_id` stamped `rb-lb-175-finalize-inline-fix-commit-sanction`
- [x] `epic.md` narrative reconciled
- [x] resume anchor updated; `queue-view.md` regenerated

## Follow-Ups

- L1-1 and the unpinned code-review replay are minors, recorded in the Watch, not staged.
- `/apply-changes` is owed: bundle sources changed. Harness installs were not re-synced.
