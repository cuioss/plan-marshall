# Landing Analysis: PLAN-LB-177 — `ci-verify` truthful green

epic: live-blockers
workstream: WS-01
pr: #2053 (merge commit `7ad128327b782f61f7aab1fa2d9d0c60e0348582`)

> Landing record for one shipped plan. Written by the `analyze` verb after verifying claims against ground truth (actual code, PR state). A pasted claim is a lead, never a fact.

## Deliverable Fidelity vs Spec

Ground truth read by the orchestrator: `ci pr view` (merged), `git diff --stat 7ad128327^ 7ad128327` (`ci_verify.py` +573, `standards/ci-verify.md`, `phase-6-finalize/SKILL.md`, `review_completeness.py` +9, `test_ci_verify_core.py` +680, two smaller `ci_verify` test modules, `test_roster_read_failclosed.py`), `review-gate --pr-number 2053`, `inbox landing-check`. `ci_complete_precondition.py` is absent from the diff, as the lane reports.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 population and merge-state rules | shipped-modified | bot exclusion via the roster read (`ci_verify.py:380-419`, `:811-820`), DIRTY refusal with its own code (`:541-549`), no-workflow refusal (`:551-559`), population published; the "no run for the head SHA" clause is implemented only as "no row carries a workflow marker" (L2-1) |
| D2 completion trail | shipped-modified, record-step half dropped | the decision entry is written on every verdict branch (leaf: `:1254`, `:1283`, `:1329`, `:1413`); the record-step half was dropped because it did not reproduce by reading `phase-6-finalize/SKILL.md` item 5e |
| D3 tests | shipped-modified | twenty seam-driven cases in `test_ci_verify_core.py`; the recorded failing run proves only that the tests bound to the new surface (`TypeError ... roster_runner`) |

`deliverables_done=2` of 3 is the lane's own count. Declared surface: `ci_verify.py`, `ci_complete_precondition.py`, tests under `test/plan-marshall/phase-6-finalize/`. Outside it: `review_completeness.py` (a structured `error_code`), `phase-6-finalize/SKILL.md`, `standards/ci-verify.md` and `test_roster_read_failclosed.py`, each explained by a deliverable. `ci_complete_precondition.py` stays unchanged and still counts bot contexts in its wait.

## Three-Layer Analysis

- **Dispatch:** one read-only leaf (`execution-context-level-5`) — reason: every full-ship landing gets its own leaf.
- **Verdict:** layer 1 findings (1 major per the leaf, 2 minor); layer 2 findings (1 minor); layer 3 findings (5 major per the leaf, 5 minor).
- **Points re-read by the orchestrator at `file:line`:** `ci_verify.py:210-233`, `:418-441`, `:486-502`, `:526-560`, `:1360-1440`. **Leaf-reported and NOT re-read (unverified leads):** everything in `gitlab_ops.py` and `github_ops.py` (the `manual` result, the `-` stage sentinel, the merge-status vocabulary), `_resolve_failing_set`'s empty-set behaviour, the item-5e self-contradiction at `phase-6-finalize/SKILL.md:1290`, the producer-claim asymmetry at `ci_verify.py:1251`, the local-HEAD-versus-remote-head gap at `:1271`, the executor proxy's exit-code handling, and the `step_not_found` semantics.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence |
|---------|-------|---------|----------|----------|
| L1-1 | the D2 record-step drop rests on item 5e, which contradicts itself (its first sentence says the call fires per dispatched step, the same paragraph says every step); the non-reproduction came from reading, not from a run | checked (leaf), not re-read | refutes | `phase-6-finalize/SKILL.md:1290` |
| L1-2 | D2 and D3 as written could not be met inside the declared surface: the row is written by the dispatcher, a second writer in `ci_verify` would double it; the drop was sound under the spec's own drop clause | checked (leaf), not re-read | confirms | `phase-6-finalize/SKILL.md:1233`, `:1298` |
| L1-3 | D1 asks for non-green when no workflow run exists for the head SHA while reusing the CI abstraction's reads, which carry no head SHA | checked (leaf), not re-read | refutes | `github_ops.py:347-362` |

**Layer 1 verdict:** findings — 3. The record-step drop is recorded as sound but not run-verified.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `ci_verify.py:380-441`, `:526-560` | `test_review_bot_contexts_alone_are_never_green`, `test_a_dirty_merge_state_is_never_green`, `test_an_unreadable_roster_refuses` | the head-SHA half has no code and no test: `:551-559` checks only for a workflow marker (re-read) | checked |
| D2 | decision entry on all four branches (leaf) | `test_the_completion_records_the_evaluated_population_in_the_decision_log` | the record-step half is dropped | checked |
| D3 | the test modules | the narrative's 34,507 tests | the totals can only be shown by a run | not_shown_by_reading |

**Layer 2 verdict:** findings — 1 (L2-1 minor: head-SHA clause unimplemented).

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `ci_verify.py:541-549` (re-read), `:215-220` | a `merge_state` outside the seven listed values | the check refuses a list of values instead of allowing one; any other value passes, against the spec's "unknown refuses". On GitHub the enum is covered by `dirty` and `unknown`, so the reach is a future value or GitLab's unlisted `rechecking` forms (not re-read) | major per the leaf; **orchestrator regrade: minor for this repository, which runs GitHub** |
| L3-2 | `ci_verify.py:435` (re-read), `gitlab_ops.py:1354` (leaf) | a GitLab job with no stage | any non-empty `stage` counts as a workflow marker, the `-` sentinel is honoured for `workflow_name` (`:433`) but not for `stage`; on GitLab bot exclusion and the no-workflow guard can never fire | major per the leaf; GitLab only |
| L3-3 | `ci_verify.py:496-497` (re-read), `gitlab_ops.py:1335-1343` (leaf) | a GitLab `when: manual` job beside green jobs | `_population_verdict` counts any non-passing conclusion as failing, so a manual job reads red and files a false build-failure finding | major per the leaf; GitLab only |
| L3-4 | `ci_verify.py:1364-1440` (return re-read; the empty-set precondition not) | a red run where every non-passing row is a configured bot, e.g. CodeRabbit pending at the wait deadline | `needs_triage` with `findings_filed: 0` and `producers: []`: neither green nor triageable; what the dispatcher does next is not shown | major per the leaf |
| L3-5 | `ci_verify.py:553` (re-read) | an empty evaluated population with zero bot rows | the refusal reason blames "review-bot status contexts" for any empty population | minor |
| L3-6 | `ci_verify.py:1251`, `:1271`, `:546` (leaf) | a refused finding write; a local HEAD ahead of the PR head; DIRTY with a pending row | producer claimed after a refused write; done stamped at a head whose CI was never evaluated; DIRTY surfaces only on a later run (never a pass) | minor |

**Layer 3 not shown by reading:** the executor proxy's handling of the non-zero `roster` exit, `step_not_found` for a legacy manifest, and the GitLab vocabularies. **Layer 3 verdict:** findings — 6 groups (no blocker; 4 majors per the leaf, two of them GitLab-only and one regraded).

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| ref-code-quality | fail closed on an unrecognised value | deviates | `ci_verify.py:541-549` |
| ref-code-quality | no success-shaped result after dropping part of the work | deviates | `ci_verify.py:1364-1440` (bot-only red run) |
| ref-code-quality | fixtures match the real provider shape | deviates (leaf) | GitLab rows have no `stage` key, which the real formatter always emits |
| pm-dev-python:python-core | type hints on public signatures | deviates (leaf) | `ci_verify.py:1045-1047` new seam parameters |
| spec constraint | no bot name hard-coded | conforms | tokens come only from the roster (`:380-398`) |
| spec constraint | an unreadable roster / merge state refuses | conforms | `ci_verify.py:533-545` |

## Metrics and Anomalies

- Tokens: `unknown`.
- Anomalies: two guard refusals (R5 mistyped executor form, R1 a sub-agent `git ls-files | head`); `git restore --source=HEAD -- uv.lock` three times, a declared deviation from the lane's own Git rule; SonarCloud is not a registered review-bot kind, so it is counted in the population on the default roster (the lane names this as residue); three routed `module-tests` jobs hit the daemon's bound.

## Routing and Merge Behavior

- Review: CodeRabbit required, ten inline findings over three heads, all fixed and resolved; Sourcery refused on its own 7-day budget (optional). `review-gate --pr-number 2053` re-reads 0 threads and 10 findings, which agree; `handled` re-reads 0 and is **not re-verified**.
- CI/merge: merged through the queue as `7ad128327`.
- Sonar: `n/a`.

## Reconciliation Actions

- [x] row `status` → `shipped`
- [x] row `pr` stamped `2053`
- [x] row `landing` stamped `landings/PLAN-LB-177.md`
- [x] row `plan_marshall_plan_id` stamped `rb-lb-177-ci-verify-truthful-green`
- [x] `epic.md` narrative reconciled
- [x] resume anchor updated; `queue-view.md` regenerated

## Follow-Ups

- The layer-3 majors are reported to the operator at once and are NOT staged; they become a fix plan only on the operator's word. L3-4 (the bot-only red run) and L3-1 (the allowlist) are the ones that matter on GitHub; L3-2 and L3-3 are GitLab-only.
- `ci_complete_precondition.py` still counts bot contexts in its wait, which is the source of L3-4's trigger.
- `/apply-changes` is owed: bundle sources changed.
