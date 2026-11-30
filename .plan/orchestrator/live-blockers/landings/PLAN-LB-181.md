# Landing Analysis: PLAN-LB-181 — Every review-bot wait call carries an explicit Bash timeout above its own wait, so the host never backgrounds a result-bearing call

epic: live-blockers
workstream: WS-05
pr: #2069 (merge `1bd4b60494c70ddb1a91fd700be33cab847bbcda`, 3 files, +591 −3)

> Landing record for one shipped plan. Source: inbox message `rb-lb-181-review-wait-verbs-explicit-bash-timeout-001` (landing-check `complete: false`, missing key `total_tokens`; the OpenCode harness measured none, so the lane wrote `unknown`: no defect, ruling 2026-10-23 item 4). The lane's report is a lead; the PR state, the merge commit, the lane's progress file and the merged text were read independently below.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. The timeouts are stated | shipped-as-specified | `automatic-review/SKILL.md:198-202` is the new § "Result-bearing wait calls and the Bash timeout": a backgrounded result-bearing call is a contract violation the leaf reports; the Bash timeout is the call's own `--timeout` plus a 60-second margin, inside the seam-resolved `harness bash-timeout-ceiling`, "never a second, independent wait constant". A `**Bash tool timeout**` statement follows each of the six wait fences (`:305`, `:393`, `:729`, `:999`, `:1287`, `:1533`) and the one in `branch-cleanup-rereview.md:58`. `:196` no longer says the wrapper is the only timeout authority without qualification: it now bounds the STEP's budget and says the Bash call that issues each wait is bounded separately. Re-read: `:196-202`, `:305`, `:393`, `:1533`, `branch-cleanup-rereview.md:58`. Not re-read: the statements at `:729`, `:999`, `:1287` (the guard below asserts all of them). |
| 2. A guard pins it | shipped-as-specified | `test/plan-marshall/phase-6-finalize/test_review_wait_bash_timeout_statement.py` (new, 547 lines): derives the population from the two documents, asserts a statement per site, and fails on an empty extraction per document (`:514-521`, re-read). The spec's Expected Surface listed the test as "named at outline", so it is declared. "Written against the unfixed tree first" is **not shown by reading**: the failing run is a daemon job log outside the repository, not opened here. |

Added unplanned: the `bot_completion` poll paragraph and its re-issue table row were rewritten (`SKILL.md:421`, `:427`), which no deliverable explains; see L2-1.

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, the `orchestrator.analyze` surface, `[DISPATCH]` recorded at the resolve). The leaf returned 22 findings, 13 conformance rows and 5 residue rows. The orchestrator re-read the points marked below at their `file:line` at the merge commit; the reading is by reading only, no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: the landing is a documentation contract plus a guard whose population is derived from the documents, so whether the contract is closed over every wait site only a sweep of the other documents shows.
- **Verdict:** layer 1 findings (1 minor scope gap, 2 confirming); layer 2 findings (1 minor); layer 3 findings (5 minor, no blocker, no major).

**Re-read by the orchestrator at file:line (held):** `automatic-review/SKILL.md:196-202`, `:298-306`, `:380-384`, `:386-429`, `:1528-1536`; `branch-cleanup-rereview.md:50-61`, `:98-105`, `:150-170`; `branch-cleanup.md:1290-1305`; `workflow-pr-doctor/standards/automated-review-lifecycle.md:20-33`; `tools-integration-ci/standards/pr-review-operations.md:198-209`; `github_pr.py:3074-3089`; the test module `:1-75`, `:104-110`, `:412-419`, `:510-547`; and the stat (3 files, +591 −3, no script changed). **Not re-read, recorded as unverified leads:** the statements at `SKILL.md:729`, `:999`, `:1287`, the guard's synthetic controls (`test:258-506`), the addition check at `test:247`, the second weak assertion at `test:474`, the ordering of `gh auth status` against the poll clock (`github_pr.py:3147`, `:3175`), the rule texts the leaf cited for the 400-line budget and the docstring rule, the OpenCode 120 s ceiling value, the shipped defaults 600 and 180 (`_config_defaults.py`), and the claim that neither wait verb clamps its own `--timeout`.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | The premise holds: the pre-image said the wrapper was the only timeout authority and no wait fence carried a Bash-timeout statement. | checked | confirms | `automatic-review/SKILL.md:196` (pre-image from the diff by the leaf; post-image re-read) |
| L1-2 | The spec's standing constraint (derive from the call's own wait, no second constant) is consistent with its Done-when and is stated verbatim. | checked | confirms | `automatic-review/SKILL.md:202` (re-read) |
| L1-3 | **The scope is narrower than the defect class.** The spec's verify-first clause (c) asked for "the documents that issue these calls beyond `automatic-review/SKILL.md`"; the lane found them, named one in its residue and the guard's docstring, and did not widen. At HEAD three documents issue a wait call with no Bash-timeout statement and sit outside the guard: `branch-cleanup.md:1297-1301` (a `github_re_review re-review --timeout {re_review_await_timeout_seconds}` await in "Before the barrier asks — refresh a stale reviewer"), `workflow-pr-doctor/standards/automated-review-lifecycle.md:25-28` (Step 1, `ci pr wait-for-comments --timeout {review_bot_buffer_seconds}`) and `tools-integration-ci/standards/pr-review-operations.md:203-206` (an API-reference example with `--timeout 180`, the exact value of the observed backgrounding). The lane named only the first. | checked | confirms | the three cites above (all re-read) |

**Not shown by reading (leads):** `workflow-integration-github/SKILL.md` (two executor-form `re-review` invocations and one `wait-for-comments`), `runbook-lane/SKILL.md`, `persona-plan-marshall-agent/standards/tool-usage-patterns.md` and `ref-workflow-architecture/standards/dispatch-walkthrough.md` each show an executor-form wait call and no `Bash tool timeout` text; the leaf did not locate the lines or establish whether each is a call site or a canonical-invocation block.

**Layer 1 verdict:** findings — 1 minor (L1-3), 2 confirming. No corpus verdict is persisted: PLAN-LB-181's claim verdicts were settled at Step 2b (`corroborated`, evidence at `7c5cb1bd0`) and a confirming reading never replaces a settled verdict; the spec is a landed spec and leaves the staged corpus.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `SKILL.md:196-202`, six statements, `branch-cleanup-rereview.md:58` | the three D1 tests in the guard module (`test:537-547`, `:524-534`) | the `bot_completion` rewrite at `SKILL.md:421`, `:427` (L2-1) | checked |
| 2 | `test_review_wait_bash_timeout_statement.py` | the module itself; per-document vacuity guard `:514-521` | the lane says test-first at `afacd723b`, not shown by reading | checked (order: not shown by reading) |

- **L2-1 (minor).** No deliverable explains the rewrite of the `bot_completion` paragraph and its table row: the 480 s fixed clamp, authentication outside the poll clock, the at-least-1-second subtraction, the `min(remaining budget, per-call bound)` re-issue (`SKILL.md:421`, `:427`, text re-read). The spec scopes D1 to the two wait verbs, and the lane's own § states the poll is a different mechanism (`:200`). The PR body attributes the change to CodeRabbit-round fixes (`inline-1`, `outside-diff-1`, `inline-4`). It is documentation, in the declared file, but it is a behavioural statement about a verb the plan did not name.
- **Lane claims the diff bears out:** 3 files, +591 −3, only two `.md` files and the new test (`git show --stat 1bd4b6049`, re-read); no script changed. **Not shown by reading:** every per-head `module-tests` / `verify` / `quality-gate` run and the 3-failed run at `afacd723b`.

**Layer 2 verdict:** findings — 1 minor (L2-1).

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `branch-cleanup-rereview.md:102`, `:156`, `:167`; `automatic-review/SKILL.md:384` | A re-review await on the Claude reference target with the shipped default `re_review_await_timeout_seconds` 600: `SKILL.md:202` lowers the call's `--timeout` to ceiling − margin (540 s). | The `{outcome_detail}` rendered into the decision log, the operator prompt and the persisted `--granted-over` record still says "within the 600s budget", and the option "Wait another 600s" promises the unlowered wait. `branch-cleanup-rereview.md:105` names the persisted authorization record the worst of the three places a wrong claim can land, because an audit reads it to learn which gap the operator accepted; it would now state a budget the call did not wait. (Re-read: the four texts and `SKILL.md:202`; the 540 s figure is computed from `:202` and the shipped default the document states at `:202`, not from `_config_defaults.py`.) | minor |
| L3-2 | `automatic-review/SKILL.md:302`, `:726`, `:996`, `:1284`, `:1530` against `:202` | A leaf copies a re-review fence under the shipped defaults. | Every fence shows the literal `--timeout {re_review_await_timeout_seconds}`; under 600 s the pair cannot fit (600 + 60 > 600) and the leaf must derive ceiling − margin from the statement beneath. The statement does carry the rule (`:305`, `:1533`, re-read), so this is a usability gap in the fence, not a contradiction. | minor |
| L3-3 | `automatic-review/SKILL.md:421` against `github_pr.py:3081-3082`, `:3086` | A reader sizes a `bot_completion` call from the document. | The document says the 480 s clamp is "two full reads plus a serialisation margin below the 600 s reference target's ceiling"; the code comment says "a full read plus a serialisation margin" (60 s `run_gh` read, `:3081`). By the document's own account 600 − 480 = 120 s holds two 60 s reads with no margin, so "one call therefore returns before the host's per-call limit" has no worst-case slack. The constant is fixed at 480 and does not read the resolved ceiling (re-read, `:3086`). Whether `gh auth status` at `:3147` runs before the clock at `:3175` was not re-read. | minor |
| L3-4 | `test_review_wait_bash_timeout_statement.py:109` | A future statement reads "`{x}` − the 60-second margin … plus …" (the symbol every real statement uses in "ceiling − margin"). | `_SUBTRACTION` matches only the words minus / subtract / subtracted / subtracting / less than, so the symbol and ASCII `-` are not refused by that predicate (re-read). Whether the whole statement then passes the addition check (`:247`, a substring test on "plus") was not re-read. | minor |
| L3-5 | `test_review_wait_bash_timeout_statement.py:418`, `:474` | A violation of either kind. | `assert 'no ' in violations[0]` holds for both "no statement follows" and "names no --timeout value", so the test does not pin which violation fired (`:418` re-read; `:474` not re-read). | minor |

**Layer 3 not shown by reading:** the lane's run evidence (every green head run, the build job logs), whether either wait verb clamps its own `--timeout` (the document states it does not; the verbs were not read), the OpenCode 120 s ceiling and the 600 / 180 defaults (stated in the document, not read from `_config_defaults.py` or `opencode_runtime.py`), and whether a host actually backgrounds a call whose Bash timeout is at or below the wait.

**Layer 3 verdict:** findings — 5 minor (L3-1 to L3-5). No blocker, no major.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Documentation Standards | No timestamps, no version history; current state only | conforms | the changed document hunks carry neither (leaf, `git show`) |
| CLAUDE.md § Documentation Standards | No duplication, cross-reference instead | deviates (minor) | seven near-identical four-line statements restate the lowering rule, the margin and the violation clause (`SKILL.md:305`, `:393`, `:729`, `:999`, `:1287`, `:1533`; `branch-cleanup-rereview.md:58`, three re-read) beyond naming the value and pointing at § "Result-bearing wait calls"; the spec requires each call to name its timeout, so part of it is required |
| spec standing constraint | Derive from the call's own wait; no second constant | conforms | `SKILL.md:202` (re-read) |
| spec D1 | A backgrounded result-bearing call is a contract violation the leaf reports | conforms | `SKILL.md:200` (re-read) |
| project code rule | Tests carry positive and negative controls and fail on an empty extraction | conforms | `test:514-521` (re-read); the controls at `:258-506` are the leaf's reading |
| project code rule | Scripts not changed by this landing | conforms | `git show --stat` |
| pm-dev-python:pytest-testing | Module budget of 400 lines (the leaf's citation; the rule text was not re-read) | deviates (minor) | the test module is 547 lines (`test:547`, re-read) |
| pm-dev-python:pytest-testing | Docstrings state the invariant, no plan or deliverable ids, no superseded behaviour (the leaf's citation; the rule text was not re-read) | deviates (minor) | `test:3-16` narrates the observed failure and "The defect is"; `:50` and `:70` cite "the two documents this plan names" and "the plan's named surface" (re-read) |
| plan-marshall:ref-code-quality | Contract and documentation drift between code and its governing document | deviates (minor) | L3-1 and L3-3 |

## Metrics and Anomalies

- Tokens: `unknown` (the harness measured none; recorded as unobserved, not zero). Harness `opencode`, model `deepseek-v4.1-flash/high`, effort `high`.
- Duration: not measured by the landing.
- Anomalies: the self-review ran six rounds (rounds 4 to 6 operator-authorized after the 3-round limit, the operator chose a fourth round) and ended `clear` at round 6; round 5 reverted an invented sub-clamp remedy to the `origin/main` text. 30 build submits, all `daemon_longpoll`, no fallback, no killed job; two runs queued behind another plan's job (longest 986 s). The guard log shows two refusals (R1 chained commands, R2 `cp` of a CI body file); the lane also discloses nine read-class shell calls the guard did not record and reads outside the repository root (the installed lane text and the build logs). The progress file says "7 findings total" for the reviews where the landing, the provider and the PR body say 8 (inline-1 to inline-7 plus outside-diff-1): consistent if the file counts inline findings only, not re-verified.

## Routing and Merge Behavior

- Review: `coderabbit` (required) reviewed `cb5980ce9` and `43526cc46` and found 8 findings (1 major, 7 minor), all fixed in `b01bfc56a` and `eacbb888f` and answered on their threads; `sourcery` (optional) refused on its own 7-day budget and was not waited for. The merge head `eacbb888f` was not re-reviewed (the hourly allowance was spent): by the 2026-10-25 ruling an unreviewed last head after a qualifying review is a note, not a finding. Re-read at the merge: `review-gate --pr-number 2069 --required-reviewer coderabbit` reports `unresolved_review_threads: 0` and `review_body_findings_total: 8`, matching the landing. It also reports `review_body_findings_handled: 0` and `merge_allowed: false, reason: body_findings_undisposed`, the gate's own blindness to the lane's dispositions (the same as PLAN-LB-180); the run's progress file carries no `finding:` lines, so `review_body_findings_handled: 8` is **not re-verified**, not a difference.
- CI/merge: `ci pr view --pr-number 2069` reports `state: merged`, merge commit `1bd4b60494c70ddb1a91fd700be33cab847bbcda`, which matches the landing; the lane merged `origin/main` into the branch (5 commits, at `43526cc46`) and re-ran its gates. The worktree and the branch were removed.
- Overlap: PLAN-LB-180 had rewritten the Branch 5 region of `automatic-review/SKILL.md`; the predicted one-file overlap did not conflict and did not block.
- Sonar: `n/a` (not enabled; ruling 2026-10-28).

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-181 --status shipped`
- [x] row `pr` stamped — `2069`
- [x] row `landing` stamped — `landings/PLAN-LB-181.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-181-review-wait-verbs-explicit-bash-timeout` (the lane sender's derived name)
- [x] epic.md narrative reconciled against the queue rows (queue annotations; PLAN-LB-184's sequencing condition is met)
- [x] layer-1 scope gap and the layer-3 minors opened as one Open Defect; the lane's residue folded into it
- [x] inbox message consumed (`inbox archive`), then the row and spec archived as a pair
- [x] resume anchor updated; `queue-view.md` regenerated

## Follow-Ups

- **L1-3 is reported to the operator at once and is not staged.** It is the same defect class as the observed incident, on calls the finalize flow issues inline. The fix is one statement per site plus widening the guard's population from two documents to every document that issues the two verbs; the guard derives its population, so widening is the data change in `_DOCS`. Only on the operator's word; the candidate carrier is PLAN-LB-184, whose `automatic-review/SKILL.md` deliverable already edits the file the L3-1, L3-2 and L3-3 minors sit on (the 2026-11-12 ruling lets minors ride only in files already edited).
- The lane's other residue is carried into the same Open Defect: the completion-poll clamp is a fixed 480 and does not read the resolved ceiling (`github_pr.py:3086`, re-read), and `waited_seconds` truncates a fast one-read call to `0` (not re-read; the poll step already carries a one-second floor).
