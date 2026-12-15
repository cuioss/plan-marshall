# Landing Analysis: PLAN-LB-208 — The platform seam returns the foreground window, and result-bearing waits and the execution tier are sized against it

epic: live-blockers
workstream: WS-04
pr: #2139

> Landing record for one shipped plan (runbook lane, sender `rb-lb-208-foreground-window-for-result-bearing-waits`, harness `opencode`, model `muse-ember-1.1-free/max`). Written by `analyze` after the message's claims were read against the pull request, the merge commit, the lane's progress file and the merged code.

## Deliverable Fidelity vs Spec

PR #2139 is `merged` through the CI abstraction (merge commit `138cee3cb`, on local `main` and `origin/main`; head branch `feature/lb-208-foreground-window-for-result-bearing-waits`). The lane's progress file (`.plan/temp/rb-lb-208-…/progress.md`) matches the message line for line: commits `e7c831d07` (D1+D2), `121e58f1d` (D3), `f7d678cec` (D4), the red run at `df3aad40b` (9 failed), the self-review rounds, `3c96c0ca8`, `7c8cbb0dc`, `92b599985`, merge `138cee3cb`.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 seam states the foreground window beside the ceiling | shipped-as-specified | `claude_runtime.py:101` (`HARNESS_FOREGROUND_WINDOW_SECONDS = 180`) beside the unchanged `:91` ceiling 600; `_claude_runtime_impl.py:352-369` adds the field and refuses a window above the ceiling; OpenCode and Antigravity report their ceiling as the window (leaf read); tests in `test_harness_bash_timeout_ceiling.py` |
| D2 execution tier resolved against the window | shipped-as-specified | `_cmd_client_build.py:453-457` (per_task only when measured, window established, at or under the window, not over the ceiling); `:109-136` fails closed to `(None, None)` on a non-success, raising or malformed seam read and drops a window above its ceiling; `bash_timeout_seconds` and `exceeds_bash_ceiling` keep their ceiling meaning |
| D3 waits sized against the window | shipped-as-specified | `automatic-review/SKILL.md:202`: the 60 s margin stated once, the pair kept inside the window, over-window requests passed as window − margin with the shortening named in the decision log |
| D4 tests that fail when the behaviour is removed | shipped-modified | Window per target, ceiling unchanged, tier at/above/below with a matched control (180 vs 181); altered assertions rewritten with a stated reason (leaf read each rewritten file for a `REWRITTEN` reason). Two fail-closed branches have no test that reaches them (see layer 2) |
| Not in the spec: `ci_base.py` `poll_until` sleep clipped to the remaining budget; `ci_complete_precondition.py` reads a non-success seam as "no ceiling" | added-unplanned | A CodeRabbit fix (`7c8cbb0dc`) and a consistency edit; only the lane's report explains them |

The diff is **33 files, +831/-317** against a declared Expected Surface of **6**. The 27 undeclared files are the tier-contract and wait-sizing documents (`manage-architecture`, `manage-execution-manifest`, `phase-5-execute`, `phase-6-finalize`, `plan-marshall` workflow, `ref-workflow-architecture`, `platform-runtime` contract) and five more test files. The lane names them as surface-drift consistency corrections; the outline did not enumerate them.

## Three-Layer Analysis

One read-only `execution-context-level-5` leaf read the landing on three layers (one leaf per landing, as the verb requires). The orchestrator re-read the load-bearing `checked` points at their lines and records which. The reading is by reading only, no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: the landing is a 33-file, 831-line diff whose three layers need the merged code read, which the dispatch rule reserves for a leaf.
- **Verdict:** layer 1 findings (3 major, 1 info); layer 2 findings (3 minor, rest confirmations); layer 3 findings (3 minor) and one point not shown by reading.
- **Re-read by the orchestrator:** `_cmd_client_build.py:105-146` and `:405-470` (the fail-closed read, the floor clamp at `:414`, the tier conjunct at `:453-457`, the silent `except Exception` at `:128`); `claude_runtime.py:85-106`; `ci_complete_precondition.py:200-231`; `automatic-review/SKILL.md:196-203` and `:418-423`; `test_consumer_ceiling_via_seam.py:255-290`. **Not re-read, kept as unverified leads:** that two refusal branches have no reaching test (`_cmd_client_build.py:134-135`, the `int()` path at `:125/127`); the dropped zero-margin guard in `test_review_wait_bash_timeout_statement.py`; the `ci_base.py:2202` clip and its test; the line numbers of the six margin cross-references; the engine floors (300/330) that make a Claude per_task stamp unreachable (the lane's own residue states the 330/360 floor stamps); `await-long-running.md:26` (the leaf did not trace the wrapper factory); the leaf's one rule breach (one `git grep` call, read-only, changed nothing).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | The objective "sizes the result-bearing waits against the window" holds only for the two `automatic-review` verbs. The completion-aware `github_pr bot_completion` poll keeps a FIXED 480 s per-call clamp, scoped out by D3 itself, and the document still says it "returns before the host's per-call limit" on the reference target | checked (re-read) | refutes | `automatic-review/SKILL.md:200`, `:421` |
| L1-2 | The CI-complete wait is still ceiling-derived: `_MAX_INNER_WAIT_SECONDS = ceiling − 30 − 1 = 569 s` on Claude, a result-bearing Bash call far past the 180 s window. The landing touched this file and left the clamp on the ceiling | checked (re-read) | refutes | `ci_complete_precondition.py:223-224` |
| L1-3 | D2's "at or under the window stays per_task" cannot be reached by any build on Claude: every engine floors its stamp at `min_timeout` plus a buffer (330 or 360 s), above the 180 s window, so every Bucket B build including compile is orchestrator-tier. The spec did not acknowledge it; the tests say so ("runnable slice is empty BY DESIGN") | checked (floor clamp re-read at `:414`, the 330/360 figure is the lane's own residue) | refutes | `_cmd_client_build.py:414`, `:453-457` |
| L1-4 | The spec's 180 s figure is a HYPOTHESIS never measured; it now ships as a constant that routes every Claude build to the orchestrator tier. The code comment is honest ("consumer reports"); `platform-runtime/standards/contract.md:323` states it as fact | checked (re-read `claude_runtime.py:93-101`) | confirms | `claude_runtime.py:93-101` |
| L1-5 | The tier was decided in `_cmd_client_build.py` from the ceiling alone (spec HYPOTHESIS), as the spec supposed | checked | confirms | `_cmd_client_build.py:453-457` |

**Layer 1 verdict:** findings — 3 major (L1-1, L1-2, L1-3: the objective is only partly met), 2 info. Persisted by `corpus set-verdict`: claim 5 (tier decided from the ceiling alone) `corroborated`; claim 4 (the 180 s figure) `unverifiable` — nothing here measured it.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 window | `claude_runtime.py:101`, `_claude_runtime_impl.py:352-369`, `opencode_runtime.py`, `antigravity_runtime.py` | `test_claude_states_its_foreground_window_beside_the_ceiling`, the two target tests, `test_window_larger_than_the_ceiling_is_refused_never_returned` | none | checked |
| D2 tier | `_cmd_client_build.py:109-136`, `:453-467` | `test_arch_tier_at_and_above_the_window_with_matched_control`, no-op, error, raising and no-window stubs | two refusal branches unreached by a test (window > ceiling → `None` at `:134-135`, malformed `int()` at `:125/127`): deleting either leaves every test green | checked, 1 minor |
| D3 doc | `automatic-review/SKILL.md:202` | `test_review_wait_bash_timeout_statement.py` (rewritten); the zero-margin guard was dropped and nothing now checks that the margin is ADDED | none | checked, 1 minor |
| D4 | the rewritten tests | each carries a `REWRITTEN` reason, except the ceiling-monkeypatch test at `test_harness_bash_timeout_ceiling.py:62`, which now also patches the window to 42 without a stated reason | `ci_base.py` `poll_until` clip (test at `test_ci_base_primitives.py` ~639) and `ci_complete_precondition.py:210`: explained only by the lane's report | checked, 1 info |

**Layer 2 verdict:** findings — 3 minor, 2 info. The lane's claims match the diff (window values, refusal, conjunct, fail-closed reads, single margin statement, rewrites with reasons, the `poll_until` clip). `await-long-running.md:26` (the wrapper-level background fallback) is not shown by reading.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `_cmd_client_build.py:128` | any programming error inside `parse_toon`, `_runtime_for_target` or the runtime op, at import time | a bare `except Exception` with no log turns both bounds into `None`; every build resolve on every target is orchestrator-tier with the "window unknown" hint and nothing records the cause. The comment documents the intent, the swallowing stays silent | minor (re-read) |
| L3-2 | `ci_complete_precondition.py:210-212`, `:223-224` | a seam read that returns `status: error` (a refused window/ceiling pair) | read as "target imposes no ceiling": `_MAX_INNER_WAIT_SECONDS` becomes `None`, the wait falls back to `NO_CEILING_FALLBACK_INNER_SECONDS` (600), so the outer bound is 630 s, above even the 600 s ceiling; `test_consumer_ceiling_via_seam.py:263-275` pins this. An unread input is handled as read-and-absent | minor (re-read) |
| L3-3 | `test_consumer_ceiling_via_seam.py:278-286` | a checkout configured for OpenCode | `test_arch_window_follows_default_target_via_seam` asserts 180 without pinning the runtime, where sibling tests added in the same change pin it; a false red there | minor (re-read) |

**Layer 3 not shown by reading:** whether a Bash call of exactly 180 s (a 120 s wait plus the 60 s margin) stays in the foreground on the real Claude host depends on the unmeasured 180 s backgrounding point; only a live run can show it.

**Layer 3 verdict:** findings — 3 minor, 1 not shown by reading. No blocker.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| `pm-dev-python:python-core` | no broad `except Exception` without re-raising | deviates | `_cmd_client_build.py:128` (re-read) |
| `plan-marshall:ref-code-quality` | an unreadable input is not treated as read-and-empty | deviates | `ci_complete_precondition.py:210-211` (re-read); `_cmd_client_build.py:122-135` conforms |
| `plan-marshall:ref-code-quality` | each refusal branch has a test that reaches it | deviates | `_cmd_client_build.py:134-135` (leaf; unverified lead) |
| `pm-dev-python:python-core` | type hints and docstrings on public functions | conforms | `_cmd_client_build.py:109-119`, `:141-145` |
| `plan-marshall:ref-code-quality` | code and its governing doc agree | conforms | `resolve-command.md` hint table against `_cmd_client_build.py:458-467` (leaf) |
| CLAUDE.md § Documentation Standards | current state only, no duplication | conforms | margin stated once at `automatic-review/SKILL.md:202` |
| spec standing constraints | the ceiling keeps name, value, shape; an unestablished window fails closed | conforms | `_claude_runtime_impl.py:362-368`; `_cmd_client_build.py:453-457` |

## Minors kept here (no deliverable)

Which severities stay in this record is the `default` profile's decision (`standards/plan-profiles/default.md` § Handling leftovers): minors and infos stay here and are not separately chased.

| Finding | Severity | File:line |
|---------|----------|-----------|
| M-1 (L3-1) silent broad except at import | minor | `_cmd_client_build.py:128` |
| M-2 (L3-2) an error seam read lifts the CI wait to 630 s | minor | `ci_complete_precondition.py:210` |
| M-3 (L3-3) default-target window test unpinned | minor | `test_consumer_ceiling_via_seam.py:278` |
| M-4 two refusal branches with no reaching test | minor | `_cmd_client_build.py:134-135`, `:125/127` |
| M-5 the dropped zero-margin guard | minor | `test_review_wait_bash_timeout_statement.py` ~506 |
| M-6 the ceiling-monkeypatch test patches the window with no stated reason | info | `test_harness_bash_timeout_ceiling.py:62` |
| M-7 `contract.md:323` states the unmeasured 180 s as fact | info | `platform-runtime/standards/contract.md:323` |

## Metrics and Anomalies

- Tokens: `unknown` — the harness measured none (the landing writes `unknown`, not a zero). `inbox landing-check` reports `complete: false` on `total_tokens` alone: no defect, per the ruling of 2026-10-23 item 4 (recorded in `epic.md` at the PLAN-LB-206 landing).
- Duration: not measured by the lane.
- Anomalies: self-review ran three rounds and ended `budget-exhausted` (the operator chose "fix it, then PR"; the last fix, `3c96c0ca8`, was made without a round-4 dispatch); the local full `verify` hit its 1428 s bound and the full `module-tests` its 1155 s bound in-process (the build server was down, `unreachable`), so the lane continued in split form and CI verify on the merge head (run 49620969461) is the full-suite gate; CI failed twice on the way (ruff format; three rewritten tests) before going green at `92b599985`.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed head `c4b0643dd` (COMMENTED), six inline findings: four fixed in `7c8cbb0dc`, two answered with a stated reason and resolved (the compile/test-compile handback as a pre-existing gap, the hint roster mirroring). One handled review authorizes the merge under the epic's stall policy. Sourcery (optional) refused twice on diff size. Re-read against the provider with `review-gate --pr-number 2139`: `unresolved_review_threads: 0`, `review_body_findings_total: 0`, `merge_allowed: true` (`reason: all_handled`) — equal to the landing's numbers, so no difference to classify. `review_body_findings_handled` (0) is not re-verified beyond the gate: the progress file carries six `finding:` lines for the inline threads, which the body-findings counter does not count.
- CI/merge: merged through the queue path; merge commit `138cee3cb` is the current `main` head.
- Sonar: not enabled in this project; the landing carries `n/a`, which is a legal answer there.
- Collision read: the realized footprint (33 files) is far wider than the declared one (6). Against the plans still in the queue it shares three files with PLAN-LB-209 (`manage-execution-manifest.py`, `manage-execution-manifest/SKILL.md`, `plan-marshall/workflow/execution.md`, all comment and documentation edits) and `test_cmd_resolve.py` with PLAN-LB-212; PLAN-LB-210, PLAN-LB-211 and PLAN-LB-207 declare none of the 208 files. The 209 lane runs on a base older than `138cee3cb` and must rebase over these edits.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-208 --status shipped`
- [x] row `pr` stamped — `#2139` (written as `2139`)
- [x] row `landing` stamped — `landings/PLAN-LB-208.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-208-foreground-window-for-result-bearing-waits`
- [x] epic.md narrative reconciled (one Decisions entry, one Open Defect for the three layer-1 majors, the layer-2/3 minors kept here)
- [x] claim verdicts persisted (claim 5 corroborated, claim 4 unverifiable)
- [x] resume anchor updated, `queue-view.md` regenerated

## Follow-Ups

Routing applied under the `default` profile (`standards/plan-profiles/default.md` § Handling leftovers): no follow-up becomes a spec without the operator's word.

- **L1-1 and L1-2 (sibling result-bearing waits still sized to the ceiling: `bot_completion` 480 s, the CI-complete wait 569 s, plus the runbook-lane Sonar budget the lane names)** — recorded as an Open Defect in `epic.md`, NOT staged. They are the same recurring failure the plan was written to end (`result_bearing_wait_backgrounded`); the lane itself raised them as a follow-up. A fix would be one spec (the two waits plus the documents that call them). Offered to the operator.
- **L1-3 (per_task unreachable on Claude; build-phase canonicals have no resolvable handback)** — the same Open Defect: it is the residue the lane and CodeRabbit's major thread name, and PLAN-LB-209 leaves the carve-out unchanged. The decision belongs to the operator.
- **Layer-3 minors M-1 to M-3 and the layer-2 minors M-4 to M-6** — kept in this record, not chased.
