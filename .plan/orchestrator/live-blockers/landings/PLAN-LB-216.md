# Landing Analysis: PLAN-LB-216 — The post-merge wait releases the merge mutex, the required-queue stop fires only on a content conflict, and a landing with body findings completes

epic: live-blockers
workstream: WS-04
pr: #2156 (https://github.com/cuioss/plan-marshall/pull/2156)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-216.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2156 is `merged` through the CI abstraction: merge commit `7dbc815f9fabd87f16bb6b56d1684003e28b5e6d`, parent `5f3341698` (the #2157 merge), head branch `feature/lb-216-merge-mutex-release-queue-stop-scope-and-landing-handled-count`. `git show --stat` reads 14 files, +1108/-110, against 7 declared: six declared files were touched, `test_landing_completeness.py` was not (the drained-landing completeness edge is covered by `test_runbook_lane_review_gate_lifecycle.py:293-299` instead), and eight files beyond the declared set are explained by the review fixes and the D3 consumer side (`merge_lock.py` with its test, `doc/user/parallelism-and-locking.adoc`, `runbook-lane/SKILL.md`, `analyze.md`, `landing-analysis.md`, and the two new test modules). The lane's progress file (`.plan/temp/rb-lb-216-…/progress.md`) matches the message: D1 `92b3d09eb`, D2 `ab4708d5c`, D3 `c570cffc0`, D4 `45fbea466`, review fixes through `30ce50417`, merge-queue run through #2156 with CI `verify` green at the final head. `review-gate --pr-number 2156` re-read at the merged PR: 0 unresolved threads, 0 body findings, `review_body_findings_handled_complete: true`, `merge_allowed: true`, `reason: all_handled`. The guard-log line the message cites (`.plan/temp/guard.log:1345`, `rule=R1`, a `grep … | head -80` over `emit-landing.md` and `runbook_lane.py`, 2026-12-16T18:42:31Z, session `ses_d7fdc1349ffe…`) reads exactly as stated and is this plan's own work. It is the line the PLAN-LB-215 record credited to that plan by timestamp alone (corrected in `landings/PLAN-LB-215.md`). It is a runbook-lane message from harness `opencode`, model `deepseek-v4.1-flash/high`, effort `high`.

`inbox landing-check` reports `complete: false` on `total_tokens` alone, `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured` (neither side supplied), so the declared-versus-realized comparison above is the orchestrator's own `git show --stat`.

**Halt-answer provenance:** none to read. A runbook lane has no halt store; the message records no halted step and no operator question ("none asked"). Nothing is flagged.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Release the merge mutex before the post-merge CI wait | shipped-modified | the spec's hypothesis (a script implements the hold) is refuted by the lane and the leaf agrees: `merge_lock.py` has only acquire/release primitives, so D1 is workflow text (`branch-cleanup.md:1972`, leaf) plus one script fix found in review, an unreadable lock file now returns `INVALID_INPUT` instead of a noop (`merge_lock.py:2103`, leaf). Every release path is covered (leaf, `:1959`, `:2074`, `:2145`). The serialization the old hold also gave post-merge local cleanup is not addressed (L3-3) |
| 2. Narrow the required-queue stop to a content conflict | shipped-as-specified | `resolve_merge_route` (`conflict_gate.py:549-566`, re-read): an unreadable queue stops, `forbidden` beside a queue stops, `permitted` routes `merge-queue` when a queue is required and `safe-merge` otherwise, so no direct merge is reachable beside a required queue. With no queue a non-content `needs_user` carries `queue_wait=permitted` (it was `forbidden`) and its route stays `safe-merge` (leaf) |
| 3. Let a landing for a PR with body findings complete | shipped-modified | `review-gate --plan-id` maps parsed body findings to their source comment's recorded disposition, bound to the live edit term and a stored raw-body digest (`runbook_lane.py:5113-5133`, re-read). The hypothesis (per-row dispositions already exist) is refuted: the store holds one finding per provider comment, so disposition is per comment, not per parsed row (L3-4) |
| 4. Tests with matched controls | shipped-modified | D2 and D3 controls are single-variable and the altered assertions are rewritten with reasons (`test_conflict_gate_d2.py:176-179`, `:194-195`, leaf); two refusal branches the change adds have no test (L2-1) and the D1 negative control is a different document (L2-2) |

## Three-Layer Analysis

The landing was read on three layers by one read-only `execution-context-level-5` leaf, dispatched for this landing alone as the dispatch rule requires for every full ship. The orchestrator re-read the points marked "re-read" at the checkout HEAD `d8a83ed53` (the files cited are untouched between `7dbc815f9` and HEAD, the leaf confirms); every other point is an unverified lead. The reading is by reading: no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing, dispatched together with the 217 and 218 leaves — reason: the change spans a gate script, a lock script, the runbook-lane review gate, three workflow documents and four test modules whose statements must agree with the code.
- **Verdict:** layer 1 findings (2 minors, infos); layer 2 findings (3 minors, infos); layer 3 findings (**0 majors**, 5 minors, 5 infos, 3 not shown). No blocker.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | The stop premise holds at the parent: `queue_wait` was `FORBIDDEN` for every `question_required` verdict, so any `needs_user` beside a required queue stopped | checked | confirms | `conflict_gate.py:470` (leaf, hunk read) |
| L1-2 | D1's spec asks for a release at merge without considering that the old hold also serialized the post-merge local cleanup on the shared main checkout (capture-footprint, worktree-remove, switch-and-pull, prune); the lane lists it as accepted residue | checked | refutes | `branch-cleanup.md:1972`, `:2078` (leaf) |
| L1-3 | D3's edge "one body finding undisposed" presumes per-row dispositions; the producer records one finding per provider comment (`github_pr.py:2748-2804`, leaf), so the edge can only be met at comment granularity, and one comment-level disposition disposes every finding parsed from that body | checked | refutes | `runbook_lane.py:5117` (leaf) |

**Layer 1 verdict:** findings — 2 minors. Both verify-at-outline hypotheses were correctly refuted at outline. Layer-1 verdicts are not persisted onto the spec: it is archived in this same reconciliation.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `branch-cleanup.md:1972`, `merge_lock.py:2103` (leaf) | the ordering test and its pre-fix detector exist (`test_branch_cleanup_mutex_release_at_merge.py:69`); the negative control `_PRE_FIX_WAIT_DOC` (`:78-95`) is a whole different section text, not the real document with one variable changed, and the other D1 tests pin wording (**L2-2**, leaf) | `merge_lock.py` and `parallelism-and-locking.adoc` are explained (review fix and the user-doc mirror) | partly |
| 2 | `conflict_gate.py:549-566` (re-read) | controls are single-variable (classification fixed or queue fixed), changed assertions rewritten with reasons (leaf) | none | checked |
| 3 | `runbook_lane.py:5113-5133` (re-read) | the lifecycle test file matches the spec's edges and its control differs in one variable; removing the mapping, the edit-term check or the raw-digest check each fails a test (leaf). **L2-1** no test reaches the empty-edit-term branch (`:5123`) or the `sha256:` edit term without a stored digest (`:5129-5132`) (re-read the branches; a grep of the test file for their terms returned nothing; leaf: no test). **L2-3** every store record in the tests is hand-built, none comes from the producer, so equality of the producer's comment id, bot kind and edit term with the gate's live values is not exercised end to end (not shown, leaf) | `analyze.md`, `landing-analysis.md`, `runbook-lane/SKILL.md` document the consumer side and agree with the code (leaf) | partly |
| 4 | the test modules | see rows 1 to 3 | `test_landing_completeness.py` untouched, explained above | partly |

**Layer 2 verdict:** findings — 3 minors (L2-1 two untested refusal branches against the spec's own D4 clause, L2-2 a control that is a different document, L2-3 hand-built store records), infos. Not shown by reading: the mutation-after runs, the 35691-test pass at the final head.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `branch-cleanup.md:2145` (re-read), `:1972` (leaf) | reading the terminal release section | it says the lock is still held on "the legacy `pre_merge_only` hold", which contradicts `:1972`, where a `pre_merge_only` lock is also released before the post-merge wait; harmless, the release is idempotent | minor |
| L3-2 | `emit-landing.md:248` (leaf) | reading the landing step | it says to call the plan-less verb passing the plan's `pr-comment` findings store, but the command passes `--plan-id` and the verb reads the store itself | minor |
| L3-3 | `branch-cleanup.md:2078`, `:2093-2096` (leaf) | two plans reaching switch-and-pull on the shared main checkout at once | the release now precedes worktree-remove and switch-and-pull, so those are no longer serialized; git lock contention would send one plan into the abort path with its local cleanup undone. The document states it nowhere; whether the overlap occurs is not shown by reading | minor, not shown |
| L3-4 | `runbook_lane.py:5117`, `:4817` (re-read `:5117`; `:4817` leaf) | a review comment marked `fixed` with a commit that carries N parsed findings; a review body over 64 KB | all N findings count handled even if one was addressed (comment granularity); a body over `DEFAULT_RAW_INPUT_MAX_BYTES` (65536) has its raw body elided, so the stored digest never matches and `handled` stays `unknown` forever (fails closed, misses D3's goal for very large bodies) | minor |
| L3-5 | `branch-cleanup.md:1756`, `pre_merge_gate.py` ~2318 (leaf) | an orchestrator that skips `push-authorization --action merge-queue` | the call is an executable instruction in the workflow, but `pre_merge_gate merge` does not check it; only the `--conflict-merge-route` route equality is script-enforced, matching the existing rebase and force-push pattern | minor |
| L3-6 | `runbook_lane.py:4806`, `merge_lock.py:2103` (leaf) | a `taken_into_account` resolution; an empty lock file seen by a concurrent non-holder release | whether `taken_into_account` is completed handling is not settled by reading; whether `acquire`'s create-then-write exposes an empty window to a release, and whether any release caller treats the new error as fatal, is not shown | not shown |

**Layer 3 not shown by reading:** the L3-3 overlap in practice, whether the producer's comment ids equal the ids `review-gate` reads (the leaf could not find where the producer gets its comment list), the `taken_into_account` semantics, the empty-lock window.

**Layer 3 verdict:** findings — 0 majors, 5 minors, 3 not shown. Confirmed by the leaf and not re-read: no path leaves the lock unreleased, and the post-merge work does not assume a pinned base (the merge SHA is read from the PR, `:2115-2120`).

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md | current state only | conforms | the added doc text carries no transitional wording; test docstrings carry "now"/"no longer" as the spec-mandated rewrite reason (leaf) |
| CLAUDE.md | no duplication | deviates | the lifecycle mapping rule (fixed needs a commit, reason required, edit term plus raw digest, `handled_complete`) is restated in `emit-landing.md:257-263`, `runbook-lane/SKILL.md:254` and `analyze.md:157` instead of cross-referenced (leaf) |
| CLAUDE.md | docs consistent with code | deviates | L3-1 and L3-2 (leaf; `:2145` re-read) |
| ADR-019 | an unobserved value is unknown and fails closed | conforms | unreadable `use_merge_queue` stops (`conflict_gate.py:549`, re-read); unreadable store, import failure or raise gives `handled_complete: false`; a missing or mismatched edit term or digest stays undisposed (`:5120-5132`, re-read) |
| spec standing constraint | `queue_wait: forbidden` never routes to a direct merge beside a required queue | conforms | `conflict_gate.py:554-563` (re-read) |
| pm-dev-python:pytest-testing | a test fails when the behaviour is removed | conforms | route, lifecycle mapping and unreadable-release tests would each fail under removal (leaf) |
| pm-dev-python:pytest-testing | a matched control differs in one variable | deviates | the D1 detector control (L2-2); the gate and lifecycle controls conform (leaf) |
| spec D4 | a refusal branch the change adds has a test that reaches it | deviates | L2-1 |

## Metrics and Anomalies

- Tokens: `unknown` (harness measured none).
- Self-review ran three rounds, clear at round 3, F1-F9 closed. CodeRabbit (required) reviewed several heads, handled threads were replied to and resolved; four findings are recorded as accepted residue (merge_lock plan-id-only ownership, shared-checkout cleanup serialization, a write-side version check in the findings store, route recomputation after a base advance); Sourcery refused twice (monthly quota). The merge rested on a qualifying handled review, per the standing policy; no operator question was asked.
- CI `verify` timed out once on `test_executor_recovery::test_the_printed_command_recovers_the_executor` (over 300 s, not touched by this branch) and passed on rerun; a local `verify` hit the 1715 s timeout and the split form was used. This is the fourth landing hit by the same test (211, 215, 216, 218); on 218 it dequeued the PR from the merge queue.
- Build server `down` (`unreachable`); every build ran through the in-process fallback. One session restart at 2026-12-17T09:29:19Z, resumed from the progress file.
- Lane process: one guard-logged R1 (`grep … | head`); own shell file operations not guard-logged (a `find /` outside the repository and several `grep` content searches). `executor-skew` `not_applicable`.
- `/apply-changes` is owed (bundle source changed).

## Collisions with plans in flight

- PLAN-LB-217 and PLAN-LB-218 share no file with this plan's merge diff (the three `git show --stat` file lists are disjoint, re-read).
- The `analyze.md` and `landing-analysis.md` edits are the orchestrator's own verb documents, now on main (they state the `--plan-id` source for the handled count).

## Reconciliation Actions

- [x] row `status` → `shipped`; `pr` 2156; `landing`; `plan_marshall_plan_id` `lb-216-merge-mutex-release-queue-stop-scope-and-landing-handled-count`
- [x] epic.md: one Decisions entry for the 216, 217 and 218 round
- [x] inbox message archived; row and spec moved to the archive directories
- [x] resume anchor updated; `queue-view.md` regenerated

## Follow-Ups

- **Reported to the operator and NOT staged** (default profile): the layer-2 minors L2-1 to L2-3, the layer-3 minors L3-1 to L3-5 and the not-shown points.
- The minors on `runbook_lane.py`, `branch-cleanup.md` and the lifecycle tests would join the next reusable leftover plan on the operator's word.
- OWED: `/apply-changes` for 207, 211, 212, 214, 215, 216, 217 and 218.
