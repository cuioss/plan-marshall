# Landing Analysis: PLAN-LB-209 — An orchestrator-tier e2e canonical gets its own manifest step, and a pending operator question is not a no-progress error

epic: live-blockers
workstream: WS-01
pr: #2142

> Landing record for one shipped plan (runbook lane, sender `rb-lb-209-orchestrator-tier-e2e-step-and-escalation-exemption`, harness `opencode`, model `deepseek-v4.1-flash/high`). Written by `analyze` after the message's claims were read against the pull request, the merge commit, the lane's progress file and the merged code.

## Deliverable Fidelity vs Spec

PR #2142 is `merged` through the CI abstraction (merge commit `11137cc57`, head branch `feature/lb-209-orchestrator-tier-e2e-step-and-escalation-exemption`, on `origin/main`). The lane's progress file (`.plan/temp/rb-lb-209-…/progress.md`) matches the message: D1 `d86b5b6ec`, D2 `54f083eac`, D3 `918e645d3`, D4 `0011dc92d`, the red run at `df3aad40b`, self-review rounds 1 to 3 (round 1 found four defects, all fixed), CodeRabbit's four inline findings fixed in `c933d5c2f` and `4a3c49bbc`, merge `11137cc57`. `runbook_lane review-gate --pr-number 2142` re-read: 0 unresolved threads, 0 body findings, `merge_allowed: true`, `all_handled` — equal to the landing's three numbers.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 an orchestrator-tier command the existing steps do not cover gets a matching step | shipped-modified | `manage-execution-manifest.py:1661-1712` (canonical from `--canonical` or a single mapped profile, `verify:{canonical}` appended once, a command that does not resolve kept with the task); `:1195-1233` the tier resolve by canonical identity; routed commands recorded in `verification.routed_commands` (`:1758`, `:1773-1777`), re-routed on the next compose (`:1599-1604`), restored when the tier drops to `per_task` or resolution fails (`:1760-1768`); tests `test_parse_verification_command.py:178-411`. Modified against the spec: a module-restricted `verify` whose canonical maps to the verb-only step is kept with the task, and a multi-profile or unresolved canonical stays with the task |
| D2 a pending operator escalation is progress-neutral | shipped-modified | `_tasks_query.py:671-706` (`escalation_valid`, a one-task credit under the owed-hold guard, reasons `pending_operator_escalation` and `no_progress_predicate_holds_beside_operator_escalation`), `manage-tasks.py:487-506` (`--operator-escalation`, `--operator-escalation-questions`); tests `test_manage_tasks_loop_exit_guard.py:767-906`. Modified against the spec: on main the "scoped to the task the return is about" can only be a one-task count credit, because the predicate receives counts and no task id (`_tasks_query.py:674-684` states this) |
| D3 both behaviours stated once | shipped-as-specified | `execution.md:255-257` the exemption paragraph and the cross-reference from the hand-back paragraph; `manage-execution-manifest/SKILL.md:750-758` the composed e2e step beside the kept-command kinds. The restatement elsewhere is a layer-3 minor |
| D4 tests that fail when the behaviour is removed | shipped-as-specified | matched one-variable controls (profile-only against the unclassified-args control; escalation against the no-escalation and stalled-neighbour controls); one pre-existing assertion rewritten with its reason (`test_compose_execution_tier_rung_deferral.py:205-211`); `test_compose_execution_tier_route.py:19-24` changes only a docstring |
| Not in the spec: `manage-tasks.py`, `decision-rules.md`, `manage-tasks/SKILL.md`, `phase-4-plan/SKILL.md`, `phase-5-execute/SKILL.md` | added-unplanned | the new CLI flags need `manage-tasks.py`; the four documents restate the routing and B7 rules and were kept in step. The lane's "supporting files stayed inside the named modules" holds at the bundle level only: `phase-4-plan` and `phase-5-execute` are separate skills |

The diff is **14 files, +781/-63** against a declared Expected Surface of **7**; the declared files were all touched and seven more were changed (the five above and two test files).

## Three-Layer Analysis

One read-only `execution-context-level-5` leaf read the landing on three layers (one leaf per landing, as the verb requires). The orchestrator re-read the load-bearing `checked` points at their lines and records which. The reading is by reading only, no build, no test run, no write.

- **Dispatch:** one read-only leaf per landing — reason: the landing is a 14-file, 781-line diff whose layer-3 reading needs the composer's whole routing pass and the footprint filter that runs after it, which the dispatch rule reserves for a leaf.
- **Verdict:** layer 1 findings (1 minor, 5 info); layer 2 findings (1 minor, rest confirmations); layer 3 findings (2 major, 7 minor, 3 info) and three points not shown by reading.
- **Re-read by the orchestrator:** `manage-execution-manifest.py:801-838` (the footprint pre-filter), `:1195-1233` (the tier resolve), `:1745-1784` (routed command recording and restoration), `:3050-3090` (the pre-filter's place after the routing pass); `_tasks_query.py:664-708` (the escalation credit, the reasons). **Not re-read, kept as unverified leads:** the Maven canonical command shape `X -pl {path} -am` (`_maven_cmd_discover.py:1277`, `:1283-1305`) that makes the module-identity loss real for Maven; the untested branches in layer 2 (`:1226-1232`, `:1272-1273`, `_manifest_rules.py:1228-1244`); the module comment and docstring drift (`_manifest_rules.py:1059-1065`, `manage-execution-manifest.py:1473`); the restated-rule duplication in `phase-4-plan/SKILL.md:817` and `phase-5-execute/SKILL.md:1385`; the inconsistent module-restriction rule (`:1665-1702`); the rewrite of finished task records on a re-compose (`:1760-1771`); that `execution.md:213`, `:235` still list eight causes and that no `manage-metrics` file is in the diff (the diff stat shows none); the leaf's one rule breach (a read-only `git show | python3 -c` pipe, changed nothing).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | D1 asks for a matching step "at a planned point", but main already runs a footprint pre-filter after the routing pass that drops an e2e-role step when the live, non-empty footprint carries no e2e path; the spec never reconciles D1 with that filter (the layer-3 major follows from this) | checked (re-read) | refutes | `manage-execution-manifest.py:3060-3079`, `:831-836` |
| L1-2 | D2 says "scoped to the task the return is about", but the predicate receives counts and no task id, so on main the scoping can only be a conservative one-task credit | checked (re-read) | refutes | `_tasks_query.py:674-685` |
| L1-3 | The spec's expected surface leaves out `manage-tasks.py` (the CLI flags) and the four documents that restate the routing and B7 rules | checked | refutes | `manage-tasks.py:487-506` |
| L1-4 | The objective's premise that `-Pe2e` became the module token, producing `verify:module-tests`, only holds if the architecture resolve accepted a flag-shaped module value, which argparse normally rejects, leaving the command unrouted; only a run can settle it | not_shown_by_reading | none | `manage-execution-manifest.py:1215` |
| L1-5 | HYPOTHESIS: the e2e step needs no new canonical in the resolver vocabulary — `e2e` is already in `_CANONICAL_TO_ROLE`, `ALL_CANONICAL_COMMANDS` and `PROFILE_PATTERNS`; the diff adds no vocabulary | checked | confirms | `_manifest_core.py:471-478` |
| L1-6 | HYPOTHESIS: a pending escalation can be recognised from an orchestrator-passed flag, as `--verification-handback` is | checked | confirms | `manage-tasks.py:487-506` |

**Layer 1 verdict:** findings — 1 minor (L1-1 becomes the layer-3 major), 4 info, 1 not shown by reading. Persisted by `corpus set-verdict`: claim 4 (a flag can carry the escalation) `corroborated`; claim 5 (no new canonical needed) `corroborated`.

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `manage-execution-manifest.py:1661-1712`, `:1755-1780` | `test_parse_verification_command.py:178-411`; the profile-only test differs from the unclassified-args control by `-Pe2e` alone | the verb fallback when the canonical resolve has no tier (`:1226-1232`), the empty-executable branch (`:1272-1273`), `--activate-profiles` and `!profile` parsing (`_manifest_rules.py:1228-1244`) and the routed step meeting the footprint pre-filter: no test reaches them | checked, 1 minor |
| D2 | `_tasks_query.py:671-706`, `manage-tasks.py:487-506` | `test_manage_tasks_loop_exit_guard.py:767-906`: alone, stalled neighbour, no-escalation control, none/0 questions, owed task, CLI | none | checked |
| D3 | `execution.md:255-257`, `manage-execution-manifest/SKILL.md:750-758` | the documents are checked by reading | none | checked |
| D4 | the rewritten assertion at `test_compose_execution_tier_rung_deferral.py:205-211` | the lane's red run at `df3aad40b` | none | checked |

**Layer 2 verdict:** findings — 1 minor (untested branches), rest confirmations. The lane's claims match the diff (the `routed_commands` lifecycle, the module-restricted keep, `manage-metrics` untouched), except "inside the named modules", which holds only at the bundle level.

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `manage-execution-manifest.py:1758`, `:3060-3079`, `:831-836` | a re-compose with a non-empty footprint that has no e2e-role path (a change under `web/`, say) while a task declares `verify -Pe2e -pl web-e2e -am` | the routing pass removes the e2e command from the task and appends `verify:e2e` to `phase_5.verification_steps`; the footprint pre-filter then drops that step (its own comment says it sees steps "appended by orchestrator-tier routing"). The result is no e2e step and no task command: the declared e2e build never runs. This breaks the spec's own "never dropped" constraint and reproduces the objective's "no e2e step composed". `decision-rules.md` § Idempotence documents the step drop as intended; the pruned task command is the loss | **major** (re-read) |
| L3-2 | `manage-execution-manifest.py:1215` | a Maven sub-module command such as `test -pl core -am --canonical module-tests` where the root `module-tests` is unmeasured (orchestrator, fail-closed) while `core` is measured `per_task` | the module token is taken only when the second argument does not start with `-`; Maven's non-root canonicals are written `X -pl {path} -am`, so the `-pl` value is never passed and the resolve classifies the root module's canonical. The per-task test command is routed to the end-of-phase whole-reactor `verify:module-tests`, and a kept command takes the root's `bash_timeout_seconds`. The code point is re-read; the Maven command shape is an unverified lead | **major** (code re-read, shape not re-read) |
| L3-3 | `_tasks_query.py:685` | `in_progress=2` with one owed task, delta 0, tokens over 50000, and a valid escalation from the non-owed task | the credit is taken only when `owed_count == 0`, so `predicate_in_progress` stays 1 and a legitimate operator question beside a non-stalled owed hold is classified `error`; a test codifies this | minor (re-read) |
| L3-4 | `_tasks_query.py:685` | the leaf escalates about a task it has not yet marked `in_progress` while another `in_progress` task is stalled | the one credit is a count and then exempts the stalled task | minor (not shown by reading whether a phase-5 leaf can escalate before setting `in_progress`) |
| L3-5 | `manage-execution-manifest.py:1226-1232` | `e2e` unresolved at the root while the root `verify` is `per_task` | the function returns the plain `verify` resolve, so the e2e command stays with the task carrying `verify`'s `bash_timeout_seconds` | minor (re-read) |
| L3-6 | `manage-execution-manifest.py:1665-1702` | `test -pl X -am --canonical module-tests`, `… quality-gate`, `… e2e` | `verify -pl X -am --canonical verify` is kept because the restriction would be lost, yet these three are routed to whole-tree steps that lose the same `-pl` restriction — the rule is applied inconsistently | minor |
| L3-7 | `_manifest_rules.py:1059-1065`, `manage-execution-manifest.py:1473`, `phase-4-plan/SKILL.md:817` | any reader | the comment still says three kinds stay with the consumer (four now); the docstring counts orchestrator-tier commands only; the `phase-4-plan` restatement omits "does not resolve for the project" and the multi-profile case | minor |
| L3-8 | `phase-5-execute/SKILL.md:1385` | any reader | says the scoped exemptions "are stated once in `execution.md` … and are not restated here", then restates the escalation terms | minor |
| L3-9 | `_tasks_query.py:705-706` | the predicate false for another reason (`delta > 0` or tokens at or under 50000) | `classification_reason: pending_operator_escalation` is reported even then, so the reason overstates the exemption; nothing in code consumes the reason string | info (re-read) |
| L3-10 | `manage-execution-manifest.py:1760-1771` | a re-compose after the tier drops to `per_task` or the resolve fails | `routed_commands` are restored into `verification.commands` for tasks that are already done, rewriting finished task records | info |

**Layer 3 not shown by reading:** L3-11 — whether the Maven `e2e` canonical, which exists only on modules that declare the profile, resolves when probed with no `--module` (`_maven_cmd_discover.py:1318-1326`), which decides whether D1 composes `verify:e2e` in a typical layout or keeps the command with the task; L3-12 — the D1 routing tests leave `_check_step_resolvable('verify:e2e','phase_5')` unmocked and depend on the real canonical universe treating it as resolvable (`test_parse_verification_command.py:237`); L3-4 above. Only a run shows them.

**Layer 3 verdict:** findings — 2 major (L3-1, L3-2), 7 minor, 3 info, 3 not shown by reading.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Documentation Standards | No duplication — cross-reference instead | deviates | the routing rule is restated in `manage-execution-manifest/SKILL.md:750-758`, `decision-rules.md`, `phase-4-plan/SKILL.md:817` and the docstring at `manage-execution-manifest.py:1459-1484`; `phase-5-execute/SKILL.md:1385` restates what it says is stated once (L3-7, L3-8; unverified leads, not re-read) |
| CLAUDE.md § Documentation Standards | No timestamps, no version history, current state only | conforms | the doc edits carry no dates; the rewrite reason sits in the test comment as D4 requires |
| plan-marshall:ref-code-quality | Fail closed — a function does not report a complete result after dropping work | deviates | a routed e2e command is pruned from the task and its step is then dropped by the pre-filter (`:3075`), leaving no record that will run (L3-1) |
| plan-marshall:ref-code-quality | A guard or refusal branch has a test that reaches it | deviates | the four untested branches in layer 2 |
| plan-marshall:ref-code-quality | Complexity thresholds / SRP | deviates | `_route_task_verification_commands` (`:1452-1808`) gains a further roughly 60-line nested block inside an already deeply nested loop (unverified lead) |
| plan-marshall:ref-code-quality | Contract and doc drift | deviates | L3-7 |
| pm-dev-python:python-core | Type hints, built-in generics, `X | None` | conforms | `_manifest_rules.py:1164`, `:1192`, `:1208`, `manage-execution-manifest.py:1261` |
| pm-dev-python:python-core | No bare or broad `except` without re-raise | conforms | the new code adds only `except ValueError` around `shlex.split` |
| pm-dev-python:python-core | Imports at module top | deviates | `_manifest_rules.py:1219` imports `PROFILE_PATTERNS` inside the function, the same pattern the file already uses at `manage-execution-manifest.py:1507` |
| spec standing constraint | A command the composer cannot classify is kept with the task, never dropped; the manifest is deterministic | deviates | determinism holds (`:1599-1604`, `:1755-1757`); "never dropped" fails under the footprint pre-filter (L3-1) |
| spec standing constraint | The genuine-stall marker, lessons signal, `verification_handback` meaning and the closed cause list are unchanged | conforms | `execution.md:279`, `:282` untouched; `_tasks_query.py:670`, `:697-704` keep the hand-back first; no `manage-metrics` file in the diff |

## Minors kept here (no deliverable)

Which severities stay in this record is the plan profile's decision (`default`: layer-3 defects are reported to the operator at once, minors and infos stay here). L3-1 and L3-2 are reported to the operator, not recorded here.

| Finding | Severity | File:line |
|---------|----------|-----------|
| M-1 (L3-3) an escalation beside an owed task gets no credit | minor | `_tasks_query.py:685` |
| M-2 (L3-4) the credit is a count and can cover a stalled neighbour | minor | `_tasks_query.py:685` |
| M-3 (L3-5) the verb fallback reports another command's tier | minor | `manage-execution-manifest.py:1226-1232` |
| M-4 (L3-6) the module-restriction rule is applied inconsistently | minor | `manage-execution-manifest.py:1665-1702` |
| M-5 (L3-7) comment, docstring and restated-list drift | minor | `_manifest_rules.py:1059-1065`, `manage-execution-manifest.py:1473`, `phase-4-plan/SKILL.md:817` |
| M-6 (L3-8) the escalation terms restated against the stated-once claim | minor | `phase-5-execute/SKILL.md:1385` |
| M-7 untested branches: verb fallback, empty-executable, profile parsing, pre-filter interaction | minor | `manage-execution-manifest.py:1226-1232`, `:1272-1273`, `_manifest_rules.py:1228-1244` |
| M-8 (L3-9) the reason string overstates the exemption | info | `_tasks_query.py:705-706` |
| M-9 (L3-10) finished task records are rewritten on a re-compose | info | `manage-execution-manifest.py:1760-1771` |
| M-10 function-local import of `PROFILE_PATTERNS` | info | `_manifest_rules.py:1219` |

## Metrics and Anomalies

- Tokens: `unknown` (the lane carries no token figure; `landing-check` answers `complete: false` on that key alone, which is no defect).
- Duration: the lane began 2026-12-15T16:27Z and the landing message was written 23:41Z — about seven hours, with CodeRabbit quota waits inside it.
- Anomalies: CodeRabbit refused on quota at 18:40Z and was re-triggered at 20:12Z, reviewing `3fc6e1f9f`; it reviewed `5b51daeb8` again at 22:09Z with two more findings; Sourcery refused on its free allowance; the base moved twice and was merged into the branch (`021693d23`, `5b51daeb8`); local `quality-gate`, `module-tests` and `verify` hit their bounds several times (330 s, 1428 s) and were retried with longer bounds or split; the lane restarted once and resumed from its progress file; every build ran as `in_process_fallback` (build server unreachable, 41 builds).

## Routing and Merge Behavior

- Review: CodeRabbit (required) left four inline findings (re-compose retention, profile-restricted e2e, multi-profile canonical, unresolved project canonical) plus a follow-up on tier-change loss; all fixed in `c933d5c2f` and `4a3c49bbc`, answered and resolved. Sourcery (optional) refused on quota. `review-gate` re-read at analysis time reproduces the landing's three numbers (0 unresolved threads, 0 body findings, handled 0); the merge-head count is `0/0/0`, so the read-back finds no difference. `review_body_findings_handled` is **not re-verified** against the run's own `finding:` lines beyond the progress file's five `finding:` entries (the four inline findings and one follow-up).
- CI/merge: `verify / verify` green on the head, 35421 tests; settled `merged` as `11137cc57` through the merge queue; no rebase conflicts. PLAN-LB-210 landed right after on the same base; the two plans share no file, so the concurrent pairing held.
- Sonar: `n/a` — Sonar is not enabled in this repository; the landing's `sonar_open_new_issues=n/a` is correct.

## Reconciliation Actions

- [ ] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-209 --status shipped`
- [ ] row `pr` stamped — `orchestrator queue --set-row PLAN-LB-209 --field pr --value 2142`
- [ ] row `landing` stamped — `orchestrator queue --set-row PLAN-LB-209 --field landing --value landings/PLAN-LB-209.md`
- [ ] row `plan_marshall_plan_id` stamped — `orchestrator queue --set-row PLAN-LB-209 --field plan_marshall_plan_id --value lb-209-orchestrator-tier-e2e-step-and-escalation-exemption`
- [ ] epic.md Decisions entry, and the two layer-3 majors (L3-1, L3-2) opened as an Open Defect
- [ ] message archived, plan archived (`archive-plan`), `compact`, resume anchor, `regenerate-view`

## Follow-Ups

Routing applied per the `default` plan profile (`standards/plan-profiles/default.md`, Handling leftovers): the two layer-3 majors — a routed e2e command dropped by the footprint pre-filter (L3-1), and the Maven `-pl` module identity lost at the tier resolve (L3-2) — are **reported to the operator at once and not fixed inline**; a fix plan is staged only on the operator's word. The residue the lane names (the `compile` / `test-compile` carve-out left unchanged) bears on the standing decision (c) of the PLAN-LB-208 landing and is carried there. Minors M-1 to M-10 stay in this record.
