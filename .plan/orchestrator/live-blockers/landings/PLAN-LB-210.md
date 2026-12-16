# Landing Analysis: PLAN-LB-210 — The lifecycle landing carries its review counts, and a required merge queue is never routed to a direct merge

epic: live-blockers
workstream: WS-01
pr: #2141

> Landing record for one shipped plan (runbook lane, sender `rb-lb-210-landing-review-counts-and-required-queue-merge-route`, harness `opencode`, model `deepseek-v4.1-flash/high`). Written by `analyze` after the message's claims were read against the pull request, the merge commit, the lane's progress file and the merged code.

## Deliverable Fidelity vs Spec

PR #2141 is `merged` through the CI abstraction (merge commit `cfbffc478`, head branch `fix/lb-210-landing-review-counts-and-required-queue-merge-route`, on `origin/main`). The lane's progress file (`.plan/temp/rb-lb-210-…/progress.md`) matches the message: commits `c0ac810d7` (D1), `f4065a056` (D2), `b2675e4a5` (D3), four self-review rounds (the fourth chosen by the operator at the round limit), CodeRabbit's three findings fixed in `510c41358`, merge head `ff1285371`. `runbook_lane review-gate --pr-number 2141` re-read: 0 unresolved threads, 0 body findings, `merge_allowed: true`, `all_handled` — equal to the landing's three numbers.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 the three review counts come from the review gate | shipped-modified | `emit-landing.md:246-269` (new item 6): the emit-time `review-gate --pr-number` read, measured `0` never `n/a`, `unknown` on a failed read, `n/a` for a run with no PR. Modified against the spec: `review_body_findings_handled` is `unknown` whenever the total is above zero and the run holds no row-keyed disposition (`:263-265`), because the verb measures it only against caller-passed `--disposition` rows (`runbook_lane.py:4902-4911`). The false "lifecycle producer records none of them yet" sentence is gone (diff) |
| D2 `queue_wait: forbidden` beside a required queue has a stated outcome | shipped-modified | the lane chose STOP over the queue route. `conflict_gate.py:456-491` (`resolve_merge_route`), `:404-415` (the stop arm), `:137-149` the CLI token parser; `pre_merge_gate.py:2319-2332` the opt-in `--conflict-merge-route` guard; `branch-cleanup.md:276-282`, `:404-412`. Modified against the spec: the rule is wider than the spec's conflict case — see L1-1 / L3-1 |
| D3 tests that fail when the behaviour is removed | shipped-as-specified | `test_conflict_gate_merge_route.py`: forbidden+queue stops, forbidden without queue keeps `safe-merge`, permitted+queue keeps `merge-queue`, the pure matrix, the unreadable arm, the guard's refusals; the lane's mutation run (2 failed, 23 passed after restore); the retired reroute test is renamed with a stated reason and its body unchanged |
| Not in the spec: `refine-workflow-detail.md`, `phase-6-finalize/SKILL.md`, `landing-payload-spec.md`; the declared `test_conflict_gate_d2.py` was not touched | added-unplanned | each is a drift correction the lane names; the new test file replaces the declared one |

The diff is **9 files, +452/-66** against a declared Expected Surface of **6**; four realized files are undeclared (the three documents above and the new test file) and one declared file was not touched.

## Three-Layer Analysis

One read-only `execution-context-level-5` leaf read the landing on three layers (one leaf per landing, as the verb requires). The orchestrator re-read the load-bearing `checked` points at their lines and records which. The reading is by reading only, no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: the landing is a 9-file, 452-line diff whose layer-3 reading needs the merged code and the gate payload shapes, which the dispatch rule reserves for a leaf.
- **Verdict:** layer 1 findings (1 major, 1 minor); layer 2 findings (4 minor, rest confirmations); layer 3 findings (1 major, 4 minor) and one point not shown by reading.
- **Re-read by the orchestrator:** `conflict_gate.py:370-491` (the `question_required` derivation at `:380`, the stop arm at `:404-415`, `resolve_merge_route`); `branch-cleanup.md:272-286`, `:312-329`, `:404-415`; `emit-landing.md:246-269` and its diff; `runbook_lane.py:4895-4915`; `pre_merge_gate.py:120-139`, `:2312-2336`. **Not re-read, kept as unverified leads:** the test count (21 collected against the claimed 23) and the token set the CLI accepts (`1/yes/0/no` as well); that no test drives a non-conflict `needs_user` into the stop and that the CLI wiring of `--conflict-merge-route` is untested; that the matched control in `test_conflict_gate_merge_route.py:180` reads the real machine merge-lock state; the claim that "the same parser the merge gate uses" misdescribes the lifecycle gate (the lifecycle gate is `pre_merge_gate`, not `review-gate`); the step-record outcome the stop path leaves unspecified (`branch-cleanup.md:408`, `:1739`); the duplicated statement of the stop rule (`:276/280/408/1739` and the code literals); that the new top-level `from conflict_gate import …` at `pre_merge_gate.py:123` resolves on the executor's path for every verb (not shown by reading); the leaf's one rule breach (one read-only `git grep`, changed nothing).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | The spec treats `queue_wait: forbidden` as meaning a content conflict the queue cannot resolve. The gate sets `forbidden` for EVERY `needs_user` (`question_required` at `:380`, `queue_wait` at `:405`), which includes `overlap_no_content_conflict` under the default `no_overlap_only` threshold and `unclassified` under `never` or a skipped classifier. The spec's stop rule therefore also catches overlaps the queue itself could rebase | checked (re-read) | refutes | `conflict_gate.py:380`, `:404-415` |
| L1-2 | "`review-gate` already computes all three" holds only partly. `review_body_findings_handled` is measured against the `--disposition` rows the caller passes; a lifecycle caller has none keyed to the parser's rows, so with a total above zero it is not a measurement. D1's "`unknown` only when that read fails" conflicts with the spec's own standing rule that a value the run did not observe stays `unknown`; the landing resolves it toward the standing rule | checked (re-read) | refutes | `runbook_lane.py:4902-4911`, `emit-landing.md:263-265` |
| L1-3 | The spec's HYPOTHESIS that the routing decision is made in `pre_merge_gate.py` from the carried `queue_wait` verdict is false: that gate takes `--route` from the caller (`ROUTES` is the two merge verbs) and the routing lived in `branch-cleanup.md` prose | checked (re-read) | refutes | `pre_merge_gate.py:133`, `:2317-2318` |
| L1-4 | The HYPOTHESIS about the TokenSheriff landing that arrived complete through another producer cannot be settled from this repository | not_shown_by_reading | none | — |
| L1-5 | On stop the gate forces `question_required: false` and drops the prompt, so the operator is never asked about the conflict. It is not a silent default, but the spec left open ("settle at outline") whether the question should still fire | checked (re-read) | refutes | `conflict_gate.py:408` |

**Layer 1 verdict:** findings — 1 major (L1-1), 1 minor (L1-2), 1 refuting hypothesis (L1-3), 1 minor (L1-5), 1 not shown by reading (L1-4). Persisted by `corpus set-verdict`: claim 1 (the false "records none of them yet" sentence) `corroborated`; claim 5 (routing decided in `pre_merge_gate.py`) `contradicted`; claim 6 (the TokenSheriff counter-example) `unverifiable`.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `emit-landing.md:246-269` (documentation only) | none: the change is documentation and `test_landing_completeness.py` is untouched | none. A lifecycle landing whose PR carries body findings still drains `complete: false` at `handled`, so D1's objective is met only for a PR with zero body findings | checked, 1 minor |
| D2 | `conflict_gate.py:404-415`, `:456-491`; `pre_merge_gate.py:2319-2332`; `branch-cleanup.md:276-282`, `:404-412`, `:1739` | `test_forbidden_with_required_queue_stops_with_a_conflict_reason`, `test_resolve_merge_route_matrix[forbidden-with-queue]`, the guard-refusal tests; removing the stop arm turns them red | `refine-workflow-detail.md`, `phase-6-finalize/SKILL.md`, `landing-payload-spec.md`: drift corrections that match the new behaviour; the "23 tests" claim (21 collected) and the "store-coverage condition" claim: `emit-landing.md:254-259` names the findings store and forbids synthesizing a disposition from it, and defines no coverage condition under which `handled` becomes measured (re-read) | checked, 2 minor |
| D3 | `test_conflict_gate_merge_route.py`, `test_pre_merge_gate.py:1714` | the three matched controls and the matrix; the renamed test keeps its body and states its reason | no test drives a non-conflict `needs_user` with the queue into the stop (the arm behind L3-1) and none exercises the CLI wiring of `--conflict-merge-route`; the matched control reads the real merge-lock state | checked, 2 minor |

**Layer 2 verdict:** findings — 4 minor. The lane's claims otherwise match the diff (the route matrix, the fail-closed arms, the guard, the rewritten test).

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `conflict_gate.py:380`, `:404-415`; `branch-cleanup.md:410` | `state=open`, `use_merge_queue=true`, and `decision=needs_user` — from `threshold=never` (always) or from `overlap_no_content_conflict` under the default `no_overlap_only` | the gate returns `merge_route: stop` with no question, the queue path never rebases (`branch-cleanup.md:410`), so the next finalize sees the same overlap and stops again; there is no in-workflow way out. Before this change the operator was asked and the run took `safe-merge`. Whether a queue-enabled repository meets it in practice needs a run | **major** (re-read) |
| L3-2 | `branch-cleanup.md:280` against `:314` and `:327` | any stop | `:314` says the gate is mandatory when `decision == needs_user` and `:327` keys the interactive path on `decision`; the stop payload keeps `decision=needs_user` with `question_required: false`, so a reader following `:327` renders prompt fields the payload does not carry | minor (re-read) |
| L3-3 | `conflict_gate.py:477-481`, `:241-245` | `overlap_no_content_conflict` or `unclassified`, `needs_user`, queue true | the stop reason reads "queue_wait=forbidden conflicts with the required merge queue" and `queue_wait_reason` speaks of "a content conflict" the classifier did not report, which misleads the operator about why the run stopped | minor |
| L3-4 | `branch-cleanup.md:408`, `:1739` | any stop | names no `mark-step-done` outcome, `display_detail` or `records_facts` branch, so the executor improvises the step record and the landing's `merge_state` / `cleanup_owed` on a stopped run are unspecified | minor |
| L3-5 | `emit-landing.md:247` | the lifecycle emit | "the same parser the merge gate uses" is true only for the runbook lane; the lifecycle merge gate is `pre_merge_gate` over the findings store, not `review-gate` | minor |

**Layer 3 not shown by reading:** L3-6 — whether the new top-level `from conflict_gate import …` at `pre_merge_gate.py:123` resolves on the generated executor's path for every `pre_merge_gate` verb (`record-merge` included), whether the review-gate provider is non-GitHub on a consumer (`undecidable_read`), and whether documents outside the diff (e.g. `verdict-currency.md`) still describe the retired forbidden-to-`safe-merge` reroute — none can be settled by reading; a run would show them.

**Layer 3 verdict:** findings — 1 major (L3-1), 4 minor, 1 not shown by reading.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Documentation Standards | No duplication — cross-reference instead | deviates | the stop rule and its reason are restated at `branch-cleanup.md:276`, `:280`, `:408`, `:1739` and as code literals at `conflict_gate.py:471`, `:477-481` (unverified lead, not re-read at every site) |
| CLAUDE.md § Documentation Standards | Current state only | conforms | the retired reroute prose is removed from `branch-cleanup.md` and `refine-workflow-detail.md`; the renamed test states its reason |
| CLAUDE.md § Commit Trailer | exactly the plan-marshall trailer, no PR footer | conforms | the merge commit carries `Co-authored-by: plan-marshall <noreply@cuioss.de>`; the PR body carries no footer |
| plan-marshall:ref-code-quality | Fail closed — unreadable input never yields a permissive verdict | conforms | `conflict_gate.py:468-472`, `:486-491`; `pre_merge_gate.py:2320-2324` |
| plan-marshall:ref-code-quality | A new normative statement must not contradict an existing one | deviates | `branch-cleanup.md:280` against `:314`, `:327` (L3-2) |
| plan-marshall:ref-code-quality | A test exercises the input that must be refused, not only the change's own input | deviates | no test drives a non-conflict `needs_user` with the queue into the stop (layer 2) |
| spec standing constraint | `use_merge_queue == false` keeps its present routing | conforms | `conflict_gate.py:483`, `:485` |
| spec standing constraint | `landing-check` keeps its required-key set and `unknown`-is-missing rule | conforms | no `landing-check` code in the diff; `emit-landing.md:266-269` |

## Minors kept here (no deliverable)

Which severities stay in this record is the plan profile's decision (`default`: layer-3 defects are reported to the operator at once, minors and infos stay here). L3-1 is reported to the operator, not recorded here.

| Finding | Severity | File:line |
|---------|----------|-----------|
| M-1 (L1-2) `handled` is a measurement only against row-keyed dispositions, so D1 completes a landing only for a PR with zero body findings | minor | `emit-landing.md:263-265`, `runbook_lane.py:4902-4911` |
| M-2 (L1-5) the operator is not asked about the conflict on stop | minor | `conflict_gate.py:408` |
| M-3 (L3-2) the stop path contradicts the "mandatory when needs_user" prose | minor | `branch-cleanup.md:314`, `:327` |
| M-4 (L3-3) the stop reason names a content conflict the classifier did not report | minor | `conflict_gate.py:477-481` |
| M-5 (L3-4) the stop path names no step-record outcome | minor | `branch-cleanup.md:408`, `:1739` |
| M-6 (L3-5) "the same parser the merge gate uses" misdescribes the lifecycle gate | minor | `emit-landing.md:247` |
| M-7 no test for the non-conflict `needs_user` stop arm or the CLI guard wiring; the matched control is non-hermetic | minor | `test_conflict_gate_merge_route.py:37`, `:180` |
| M-8 lane claims drift: 21 tests collected against 23 claimed; the CLI accepts `1/yes/0/no` as well as true/false; "store-coverage condition" is undefined | minor | `test_conflict_gate_merge_route.py`, `conflict_gate.py:133-149`, `emit-landing.md:254-259` |
| M-9 the stop rule is stated in five places | info | `branch-cleanup.md:276`, `:280`, `:408`, `:1739` |
| M-10 the `--conflict-merge-route` guard is opt-in; the dispatch-seam guarantee rests on the two call sites passing it | info | `pre_merge_gate.py:2319`, `branch-cleanup.md:1773`, `:1850` |

## Metrics and Anomalies

- Tokens: `unknown` (the lane carries no token figure; `landing-check` answers `complete: false` on that key alone, which is no defect).
- Duration: the lane began 2026-12-15T16:27Z and the landing message was written 2026-12-16T01:34Z — about nine hours, most of it CodeRabbit quota waits.
- Anomalies: CodeRabbit refused on quota four times (18:29, 20:19, 21:59, then reviewed at 23:51 after the fourth 90-minute wait) — the stall policy held and one handled review authorized the merge; one guard refusal (R5) of `python3 -c "print('no')"` with no action performed; local `verify` and full `module-tests` exceeded their bounds and the background run was terminated; the server restarted during the quota wait and the lane resumed from its progress file; every local build ran as `in_process_fallback` (build server unreachable).

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed once on `4514c7a7b` with three inline findings (route vocabulary from one definition, no rebase actions offered on a stop route, drop the synthetic store-coverage disposition); all three fixed in `510c41358`, answered and resolved; Sourcery (optional) refused on its monthly quota. `review-gate` re-read at analysis time reproduces the landing's three numbers (0 unresolved threads, 0 body findings, handled 0); the merge-head count is `0/0/0`, so the read-back finds no difference and no post-merge record to classify. `review_body_findings_handled` is **not re-verified** against the run's own `finding:` lines beyond the progress file's three `finding: coderabbit inline` entries.
- CI/merge: `verify / verify` green on `4514c7a7b`, `510c41358` and the merge head `ff1285371` (1713 s); origin/main advanced to `11137cc57` (PLAN-LB-209's merge) during the run and was merged into the branch; settled `merged` as `cfbffc478`. No rebase conflicts. The surface overlap with the concurrent PLAN-LB-209 is nil (no shared file).
- Sonar: `n/a` — Sonar is not enabled in this repository; the landing's `sonar_open_new_issues=n/a` is correct.

## Reconciliation Actions

- [ ] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-210 --status shipped`
- [ ] row `pr` stamped — `orchestrator queue --set-row PLAN-LB-210 --field pr --value 2141`
- [ ] row `landing` stamped — `orchestrator queue --set-row PLAN-LB-210 --field landing --value landings/PLAN-LB-210.md`
- [ ] row `plan_marshall_plan_id` stamped — `orchestrator queue --set-row PLAN-LB-210 --field plan_marshall_plan_id --value lb-210-landing-review-counts-and-required-queue-merge-route`
- [ ] epic.md Decisions entry, and the layer-3 major (L3-1) opened as an Open Defect
- [ ] message archived, plan archived (`archive-plan`), `compact`, resume anchor, `regenerate-view`

## Follow-Ups

Routing applied per the `default` plan profile (`standards/plan-profiles/default.md`, Handling leftovers): the layer-3 major L3-1 — the required-queue stop is wider than a content conflict and leaves a queue-enabled repository with no in-workflow exit — is **reported to the operator at once and not fixed inline**; a fix plan is staged only on the operator's word. Layer-1 L1-1 is the same defect seen from the spec. M-1 (D1 completes a landing only for a PR with zero body findings) is a layer-2 consequence of the same design and is recorded in the epic's Open Defects beside L3-1 for the operator's decision, not staged. Minors M-2 to M-10 stay in this record.
