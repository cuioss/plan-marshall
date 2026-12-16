# Landing Analysis: PLAN-LB-214 — The bot-completion poll and the CI-complete wait are sized against the foreground window, and an unreadable seam never lifts the wait

epic: live-blockers
workstream: WS-04
pr: #2150 (https://github.com/cuioss/plan-marshall/pull/2150)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-214.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2150 is `merged` through the CI abstraction: merge commit `c7a9523c18a15d44cc7bd1966937f4afee4e7870`, parent `fcc18ad6c` (the #2151 ledger land), head branch `fix/lb-214-window-sized-bot-completion-and-ci-complete-waits`. `git show --stat` reads 12 files, +1082/-244, against 7 declared. The lane's progress file (`.plan/temp/rb-lb-214-…/progress.md`) matches the message line for line: test commit `eeea1633a`, D1 `29f9a4dcd`, D2 `f716e60cb`, D3 `76041952a`/`4bc2117c3`, review fixes `2c4dba6d2`/`c3827a073`/`e15882f2d`, `uv.lock` `4862d5d55`, merge head `4862d5d55`, merge queue run `49812423431`. The guard log line the message cites (`.plan/temp/guard.log:1340`, `rule=R1`, a `git -C … grep … | head -50` chain, 2026-12-16T12:08:08Z) reads exactly as stated. It is a runbook-lane message from harness `opencode`, model `deepseek-v4.1-flash/high`, effort `high`.

`inbox landing-check` reports `complete: false` on `total_tokens` alone, `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4).

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Size the `bot_completion` per-call hold against the window | shipped-as-specified | `github_pr.py` hold = window − 60 − 30, call budget = window − 30, clock started before `check_auth` at `:3232`, each read capped at `:3283`, fail-closed 120 s smallest window; `:3261-3293` re-read |
| 2. Size the CI-complete wait against the window, fail closed on an unreadable seam | shipped-as-specified | `ci_complete_precondition.py:276-282` (clamp derives from the window; unknown window → 89 s), cumulative budget `:312-331` and `:684-726`, re-read; the spec's "settle at outline" choice (a total budget, not a count) is the cumulative `consumed_seconds` record |
| 3. Documents in line by cross-reference | shipped-modified | `automatic-review/SKILL.md`, `ci-verify.md` and the docstrings updated (leaf, figures match the code); two undeclared docs were also edited (`phase-6-finalize/SKILL.md`, `workflow-integration-github/SKILL.md`), both stated the old clamp. One cross-reference left stale, `ci_complete_precondition.py:212` (see Layer 3) |
| 4. Tests with matched controls | shipped-modified | 180-vs-600 hold and clamp controls, seam-error vs no-op control, malformed seam shapes, cumulative-budget tests (leaf); the stated Done-when clause "a refusal branch the change adds has a test that reaches it" is NOT met for the `remaining_call <= 0` branch (see Layer 2) |

## Three-Layer Analysis

The landing was read on three layers by one read-only `execution-context-level-5` leaf, dispatched for this landing alone as the dispatch rule requires for every full ship. The orchestrator re-read the points marked "re-read" at `c7a9523c1` (the main checkout is on that commit); every other point is an unverified lead. The reading is by reading: no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: the change spans two large scripts, their tests and the docs that state their figures.
- **Verdict:** layer 1 findings (1 minor, 1 info); layer 2 findings (1 minor, 2 info-level notes); layer 3 findings (5 minors). **No blocker, no major.**

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-0 | Every OBSERVED premise holds at the parent: the fixed 480 s clamp, the 569 s ceiling-derived inner wait, an `error` seam read read as "no ceiling" (600 s fallback, 630 s outer), the seam stating `foreground_window_seconds` beside `ceiling_seconds` | checked (leaf) | confirms | `_claude_runtime_impl.py:352-369`, `_cmd_client_build.py:109-145` (leaf only) |
| L1-1 | D2's formula `window − 30 − 1` keeps only the `ci wait` subprocess inside the window, not the whole resolver call: the resolver's own work (interpreter start, seam read, run-config lookup, `git rev-parse` with no timeout, cache and lapse writes, the TOON print) runs on a 1 s margin on the outer-kill path, while D1 reserves a 30 s whole-call margin; the code and `phase-6-finalize/SKILL.md:519` concede this | checked | refutes | `ci_complete_precondition.py:282` re-read (arithmetic); the concession at `:369-371` and the `git rev-parse` at `:417-422` are leaf only |
| L1-2 | The spec's D1 edge "one read per call, never a negative hold" and its objective "one call returns inside the window" cannot both hold for a window at or below the 30 s serialisation margin; the spec does not say which wins | checked (leaf) | refutes | `github_pr.py:3165` (leaf only) |
| L1-3 | The plan rests on the HYPOTHESIS that the host backgrounds a synchronous call at about 180 s on Claude (a consumer report, never measured); reading cannot establish it | not_shown_by_reading | none | `automatic-review/SKILL.md:202` |
| L1-4 | Lead, not re-read and the lines not located: `branch-cleanup.md` still carries three "480 s" statements (the merge waits) and `manage-locks/SKILL.md` one; whether those are result-bearing waits still sized to the 600 s ceiling is not established | not_shown_by_reading | none | `branch-cleanup.md` |

**Layer 1 verdict:** findings — 2 (minor, info); 2 not shown by reading. Layer-1 verdicts are not persisted onto the spec: it is archived in this same reconciliation.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `github_pr.py:3261-3293` (re-read), helpers `:3141-3165` (leaf) | 180-vs-600 matched control, below/at/above edges, OpenCode 120 → 30, window 60 → one read and hold 0, six malformed seam shapes → 30 and never 480, auth 59 s → read capped at 31 (leaf) | none | checked |
| 2 | `ci_complete_precondition.py:276-290`, `:684-726` (re-read), `:1072-1090` (leaf) | Claude-vs-Antigravity control (149 vs 569), error-vs-no-op control (89 vs 600), malformed shapes, mixed-request cumulative budget, lapse past bound, unwritable record (leaf) | none | checked |
| 3 | the docs named in the diff (leaf) | not applicable | `phase-6-finalize/SKILL.md` and `workflow-integration-github/SKILL.md` undeclared, both stated the old clamp: explained by D3 | checked |
| 4 | the five test files | see rows 1 and 2 | **the `remaining_call <= 0` branch `github_pr.py:3267-3282` has no test**: no test names it and only one budget test exists (`test_github_pr_bot_completion.py:752`, which leaves 31 s of budget); the lane disclosed this as residue, but its "4 of 4 deliverables met" overstates D4. Also undeclared: `test_ci_complete_precondition_cli.py` and `_reports.py` (rewrites of fixed 420/300/400/120 s requests the new clamps alter, each with a stated reason, none deleted; leaf), and `uv.lock` (only a dependency-resolution refresh of the `types-PyYAML` dev stub, synced to `pyproject.toml`, unrelated to any deliverable; leaf; the lane records it as kept on the operator's direction, which this reading cannot check) | checked |

**Layer 2 verdict:** findings — 1 minor (the unreached refusal branch). The branch is not reachable on a shipped target, which is why the leaf grades it minor; the spec nonetheless stated the clause. One info note: a rewritten test's stated reason (`test_ci_complete_precondition_reports.py:898`) names the OpenCode 89 s clamp, but the module loads at the Claude target where a 120 s request would still pass (leaf, not re-read). Not shown by reading: the three CodeRabbit inline fixes' effect, verify green at 35474 tests, CI green.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `github_pr.py:3267-3282` (re-read) | a seam window of 30 s or less (accepted because it is above 0 and not above the ceiling): call budget 0; or a window of 31 to 90 s with an auth check slower than the budget | the exhausted envelope returns `status: error` together with `timed_out: true`, which the consumer table reads two ways (`automatic-review/SKILL.md:427` re-issue, `:430` unreadable, move on) and which contradicts the docstring at `:3199-3203`; the consumer either spins zero-read re-issues or drops the bot as unreadable. Not reachable on a shipped target (smallest window 120 s; auth is bounded at 60 s by the `run_gh` default, leaf) | minor |
| L3-2 | `github_pr.py:3283-3289` (re-read) | window 120 (OpenCode or the fail-closed bound), auth 59 s, a checks read longer than the 31 s of remaining budget | the capped read times out, which the provider reports as an error (`ci_base.py:976-977` and `make_error`, leaf only), so the loop returns `timed_out: false` and the consumer moves to the next bot although its poll budget remains | minor |
| L3-3 | `ci_complete_precondition.py:684-695` (re-read) | a lapse record for the same HEAD from before this change (no `consumed_seconds`), or a truncated record from the non-atomic `write_text` (`:714`) | `int(None)` raises, the read returns `(0,0)` and the budget and count restart: one extra full 2276 s budget. The function's own docstring (`:676-679`) states this reset as intended, so it is a documented choice that sits beside a fail-closed record write | minor |
| L3-4 | `automatic-review/SKILL.md:421` (leaf only) | the `bot_completion` step issued without a stated Bash timeout | the removed text told the issuer to keep the timeout at the host's maximum, and `:200` says the step "states how it is issued"; a call may now run to window − 30 = 150 s plus serialisation, and the issuing contract is silent | minor |
| L3-5 | `ci_complete_precondition.py:212` (re-read) | reading the comment | the `DEFAULT_CI_WAIT_TIMEOUT_SECONDS` comment points to the module docstring's "Harness-ceiling clamp" section, which this change renamed "Foreground-window clamp" (`:78`) | minor |
| L3-6 | `ci_complete_precondition.py:282` (re-read arithmetic) | a window of 31 s or less | `max(1, window − 31)` gives inner 1, outer 31, which is not strictly below the window; the invariant at `:285-289` fails. No shipped target is affected | info |

**Layer 3 not shown by reading:** whether a harness-default Bash timeout cuts a long `bot_completion` call (L3-4); whether the test environment's `marshal.json` resolves the Claude target for `test_ci_wait_clamp_tracks_default_target_via_seam` (`test_consumer_ceiling_via_seam.py:128`); whether `parse_toon` can yield a boolean for a window value (a boolean would be accepted as 1 and give a zero hold; the shipped seams emit integers).

**Layer 3 verdict:** findings — 5 minors, 1 info. D1 and D2 are correct for every shipped target. Boundary points the leaf checked and I did not re-read: the budget stops at exactly 2276 consumed (`consumed < 2276`), a failed record write returns `wait_failed`, a record for another HEAD resets, negative values clamp to zero.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| plan-marshall:ref-code-quality | Fail closed on unknown input | conforms | unknown window → smallest-window bound `github_pr.py:3133-3138`, `ci_complete_precondition.py:276-282`; unwritable lapse record → `wait_failed` (leaf) |
| plan-marshall:ref-code-quality | Fail closed on unreadable persisted state | deviates | `ci_complete_precondition.py:684-695` (re-read), L3-3 |
| plan-marshall:ref-code-quality | No duplication, single source of truth | deviates | a third copy of the seam-pair resolver with divergent rules (`github_pr.py:3102-3125`, `ci_complete_precondition.py:228-259`, `_cmd_client_build.py:109-136`) and `_SMALLEST_FOREGROUND_WINDOW_SECONDS = 120` repeated at `github_pr.py:3099` and `ci_complete_precondition.py:225` (leaf, not re-read) |
| plan-marshall:ref-code-quality | Consistent error handling | deviates | the exhausted envelope `github_pr.py:3271-3281` (re-read) is hand-built without the `ErrorCode` the sibling error paths carry, and pairs `status: error` with `timed_out: true` |
| plan-marshall:ref-code-quality | Single responsibility, command-query separation | conforms | helpers extracted at `github_pr.py:3141-3165`, `ci_complete_precondition.py:276-331`; `_read_lapse` is a pure query (leaf) |
| pm-dev-python:python-core | Specific exception handling | deviates | broad `except Exception` at `github_pr.py:3119` and `ci_complete_precondition.py:241`, `:686` (the last re-read); the first carries no rationale comment, unlike `_cmd_client_build.py:128-132` (leaf) |
| pm-dev-python:python-core | Naming | deviates | the typo `_max_pending_rewails` at `ci_complete_precondition.py:320`, `:336`, `:1073` (re-read, grep); the tests pin the misspelling (leaf) |
| pm-dev-python:python-core | Module encapsulation | deviates | `github_pr.py:3112` calls the private `platform_runtime._runtime_for_target` (leaf) |
| pm-dev-python:python-core | Type annotations, resource management | conforms | new helpers are annotated; only `Path.read_text` / `write_text` / `mkdir` (leaf) |
| pm-plugin-development:plugin-script-architecture | TOON output contract | deviates | the exhausted return contradicts the docstring at `:3199-3203` (L3-1); the other additions (`consumed_seconds`, `clamp_state`) are documented (leaf) |
| CLAUDE.md § Documentation Standards | Current state only; no duplication | partially | no changelog or dated text in the changed docs; the hold derivation is stated in three places, `ci-verify.md:206-210` restates figures derived in code, and `:212` points to a renamed section (leaf, `:212` re-read) |
| plan-marshall:persona-module-tester | Matched controls; a refusal branch the change adds has a test | deviates | controls exist; no test reaches `github_pr.py:3267-3282` (re-read, grep) |

## Minors kept here (no deliverable)

| Finding | Severity | File:line |
|---------|----------|-----------|
| L1-1 D2's window formula bounds only the subprocess | minor | `ci_complete_precondition.py:282` |
| L1-2 spec edge contradiction at a window of 30 s or less | info | `github_pr.py:3165` |
| L2 the exhausted refusal branch has no test | minor | `github_pr.py:3267-3282` |
| L2 a rewritten test's stated reason does not describe its own environment | info | `test_ci_complete_precondition_reports.py:898` |
| L3-1 the exhausted envelope is `error` and `timed_out` together | minor | `github_pr.py:3267-3282` |
| L3-2 a capped read that times out reads as an unreadable check | minor | `github_pr.py:3283-3289` |
| L3-3 a legacy or corrupt lapse record resets the budget | minor | `ci_complete_precondition.py:684-695` |
| L3-4 the issuing Bash timeout for `bot_completion` is no longer stated | minor | `automatic-review/SKILL.md:421` |
| L3-5 stale cross-reference "Harness-ceiling clamp" | minor | `ci_complete_precondition.py:212` |
| L3-6 outer bound not below the window at 31 s or less | info | `ci_complete_precondition.py:282` |
| the `_max_pending_rewails` typo, the third resolver copy, the private `_runtime_for_target` call | minor | `ci_complete_precondition.py:320`, `github_pr.py:3102`, `:3112` |

## Metrics and Anomalies

- Tokens: `unknown` (the harness measured none; no defect).
- Duration: not supplied. The lane's own times: first CodeRabbit trigger `10:15:36Z`, refused on quota, 90-minute wait per the standing policy, re-triggered `11:48:07Z`, reviewed `12:06:51Z`.
- Anomalies: the build server preflight read `down` (`unreachable`) for the whole run, so all 35 builds ran `in_process_fallback` (the second run in a row after 212); one full `module-tests` run at `4bc2117c3` failed twice (an archive CLI timeout that passes alone, and a fixture above the new clamp, rewritten in `a3dd11f04`); the lane took a base merge (`a2064012b`) before the merge. **Rule check of the lane (its own report, the R1 line re-read at `guard.log:1340`):** one guard refusal (R1, `git grep … | head -50`), several non-piped `git grep` content checks that should have used the architecture search or Grep, and one shell `wc -l` read of the guard log; the lane lists them itself. These are process breaks, not code defects.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed `608bd7023` after the quota wait; three inline findings fixed (`2c4dba6d2`, `c3827a073`, `e15882f2d`) and their threads replied and resolved; four review-body architecture rows, three fixed and one (provider readable-evidence timing at short deadlines) answered as pre-existing provider behaviour outside the plan's surface. Sourcery (optional) refused on quota. `review-gate --pr-number 2150` re-read for this analysis: 0 unresolved threads, 0 body findings, `merge_allowed: true`, `all_handled` — equal to the landing's three numbers; `review_body_findings_handled` 0 of 0 is trivially equal. The four review-body rows are body content the parser counts as 0 findings, so `review_body_findings_total: 0` says nothing about them.
- CI/merge: merged through the merge queue (run `49812423431` success); a base merge into the branch, no conflict recorded. The lane's free-text operator messages (a quota-merge permission it did not need, and "keep the updated uv.lock and land it") are its own report and not re-checked here.
- Sonar: `n/a` (the project does not enable Sonar here); the lane's `sonar-roundtrip` read `not_configured`.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-214 --status shipped`
- [x] row `pr` stamped — `#2150`
- [x] row `landing` stamped — `landings/PLAN-LB-214.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-214-window-sized-bot-completion-and-ci-complete-waits`
- [x] epic.md narrative reconciled: a Decisions entry; the PLAN-LB-208 landing defect narrowed (sub-items (a) and (b) shipped in this plan, sub-item (c) carried by PLAN-LB-215 deliverable 2); no new Open Defect (nothing high or critical)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated and committed with the row change

## Follow-Ups

Routed per the `default` plan profile (`standards/plan-profiles/default.md`, Handling leftovers), with the operator's focus rule for this epic (only high and critical items are tracked in `epic.md`):

- **No layer-3 defect is a major**, so nothing is reported as a layer-3 major this round. The layer-2 minor (the unreached `remaining_call <= 0` branch) and the layer-3 minors are reported to the operator and NOT staged. The two `bot_completion` budget defects (L3-1, L3-2), the stale cross-reference and the typo share files with the running PLAN-LB-211 (`github_pr.py`) or with no staged plan; if the operator wants them fixed they join the reusable leftover plan, not a new plan.
- Lane-level observation, recorded here and not tracked: this is the second consecutive landing (PLAN-LB-212, PLAN-LB-214) whose Done-when carried an explicit "a branch the change adds has a test that reaches it" clause and whose merged code adds a branch no test reaches, with a lane self-review that cleared it twice.
- Collision: PLAN-LB-214 is on `main` and the running PLAN-LB-211 shares `github_pr.py` (predicted at staging, different regions); 211's lane rebases over it, so a conflict there is the thing to read when 211 lands. No other staged or running plan shares a file with this landing.
- Bundle source changed (`workflow-integration-github`, `phase-6-finalize`, `automatic-review`), so `/apply-changes` is owed for 214 as for 212.
