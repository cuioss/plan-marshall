# Landing Analysis: PLAN-LB-198 — the three `next` gates that still fail open fail closed

epic: live-blockers
workstream: WS-03
pr: #2105 (https://github.com/cuioss/plan-marshall/pull/2105), merge `fdf17d43c40afc645acff6c37fe85dc3dd8d4dfb`

> Landing record for one shipped plan. Written by the `analyze` verb after verifying claims against ground truth (the merged code at the merge commit, PR state through the CI abstraction, the lane's progress file and build logs) — a pasted claim is a lead, never a fact. Source: inbox message `rb-lb-198-next-gates-fail-closed-001` (runbook lane, OpenCode, `deepseek-v4.1-flash/high`, effort `high`, executor `0.1.2241`).

## Deliverable Fidelity vs Spec

PR state read through `ci pr view`: `merged`, `merge_commit_sha` `fdf17d43c40afc645acff6c37fe85dc3dd8d4dfb`, head branch `fix/lb-198-next-gates-fail-closed`. The merge commit's parent is `9a71a3240` (the PLAN-LB-199 merge). Eight files changed (+411 −22): four bundle files and four test files. The lane's own fourteen commits, `0d52fb6eb` … `72ba497ce` (two of them merges of `origin/main`), are readable in the local object store (`git log 17da6d289..72ba497ce`); the other five commits in that range are main's.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 `emit-state` reports `unknown` for an absent log with a staged row, `false` with none; present log unchanged; SKILL.md and orchestrate.md state it | shipped-as-specified | `orchestrator.py:8508-8513` (absent log returns `[]`, `absent`, a reason naming the path), `:8576-8580` (staged or unreadable row ⇒ `unknown`), `:8581-8583` (otherwise `false`); `SKILL.md` and `orchestrate.md:92`, `:382` state it — re-read, and the SKILL.md / orchestrate.md diff read in full |
| D2 `append-deliverable` refuses a line separator in `skills` and `persona` before any write | shipped-as-specified | `orchestrator.py:5828-5840` (per-entry guard, `persona` guard; both in the payload reader, which runs before the lock and any write — the leaf read the call at `:5957`) — re-read |
| D3 the dependency reader never reads a declaration it did not resolve as `absent` | shipped-as-specified for the fail-closed half, **with a defect on the other half (L3-1)** | `epic_spec_parser.py:1005-1030` (`_is_dependency_declaration`), `:1033-1070` (`_stray_dependency_declaration`), `:1073-1099` (`_read_dependencies`) — re-read |
| D4 tests pin each of the three | shipped-as-specified, three gaps (L2-2, L2-4, L2-5) | `test_orchestrator_queue_view.py:378-413` (absent+staged, absent+no staged, present log), `test_epic_spec_parser.py:1131-1145` (14 shapes, none-anywhere), `:1158-1166`, `test_orchestrator_corpus.py:8226-8250`, `test_orchestrator_append_deliverable.py:529-587` (read by the leaf; `:378-413`, `:1100-1179` and `:8220-8250` re-read) |

All five Done-when clauses are graded `met` by the lane: three under order `test-first` (failing at `17da6d289`), two under `none` (holding at `17da6d289`).

## Three-Layer Analysis

The landing was read on three layers — the spec, the deliverable trace and the merged code — by one read-only leaf (`execution-context-level-5`, resolved through `orchestrator.analyze`), and the orchestrator re-read every point recorded below as re-read before writing it. The reading is **by reading, no build, no test run, no write**; the orchestrator additionally ran two read-only measurements (below), which are the orchestrator's, not the leaf's.

- **Dispatch:** one read-only leaf per landing — reason: reading a 159-line new predicate family, an emit-state change and an injection guard across eight files, and testing the spec's Done-when against it, is the depth the Dispatch Decision Rule exists for.
- **Re-read by the orchestrator:** `epic_spec_parser.py:589-605`, `:962-1119`; `orchestrator.py:5822-5846`, `:8495-8606`; `orchestrate.md:90-92` and the whole SKILL.md/orchestrate.md diff; `plan-spec.md:170-192`; `test_orchestrator_queue_view.py:370-419` and its `unreadable` grep; `test_epic_spec_parser.py:1100-1179`; `test_orchestrator_corpus.py:8220-8252`; `.gitignore:55-60`; the regex definitions at `epic_spec_parser.py:192`, `:200`, `:236`, `:962`, `:972`, `:976`, `:980`, `:984`. **Not re-read, recorded as the leaf's lead:** `plan_logging.py:13` (the module docstring; `.gitignore:58` was re-read and says the same), `orchestrator.py:6075` and `:5957`, and the leaf's line numbers inside `test_orchestrator_append_deliverable.py:529-587`.
- **One citation the leaf got wrong:** it cited `epic_spec_parser.py:293` for the single-space label regex; that line is a code-fence comment. The regexes it meant are at `:192` (`_DEPENDS_ON_RE`), `:976` (label) and `:980` (separator); the claim holds there.
- **Orchestrator measurements (read-only, not leaf work):** (1) the merged `read_spec_facts` and the base-parent `read_spec_facts` (`9a71a3240`, loaded in memory) run over every spec in the ledger worktree, 210 specs in all (11 live, 199 archived), comparing `dependency_status`; (2) for the eight archived specs that moved from `none`/`parsed` to `unreadable`, the lines that contain `depends on`. Results are under L3-1.
- **Process note on the leaf:** it reports Read for files, the Skill tool for the persona, and Bash only for read-only `git show` and `git log`; `Grep` was not available to it; it ran no build or test, opened no `.plan/` path and wrote nothing. It did not read the pm-dev-python rules, so the Python-rule conformance rows below are the orchestrator's reading only where stated.
- **Verdict:** layer 1 — one point contradicted and re-scoped by the lane (H2), one minor; layer 2 — clean on the trace, five minors, one info; layer 3 — **one major (L3-1)**, three minors, one not shown by reading, four infos.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | H1: the decision log lives under the git-ignored `logs/`, so a fresh clone has none | checked | confirms | `.gitignore:58` (`.plan/orchestrator/*/logs/`) — re-read; `plan_logging.py:13` — the leaf's lead. Persisted `corroborated` (claim 3) |
| L1-2 | H2: the section span ends at the next `##` heading, so a `###` subheading stays inside it | checked | refutes | `epic_spec_parser.py:603` — re-read: the span ends at `_HEADING_RE`, any level 1-6. The Objective's "reads absent" still held at the base, for the opposite reason (the subheading ENDS the span, so its bullet is outside it). Persisted `contradicted`, `rescoped: yes` (claim 4); the lane re-scoped D3 as the Verify-first clause directs |
| L1-3 | H3: a newline in `persona`/`skills` injects a `## Dependencies and Sequencing` heading that changes the verdict | checked | confirms | `_section_span` takes the FIRST matching heading (`:596-599`) — re-read — and Deliverables precede Dependencies, so the injected heading wins and its bullet-less span reads `absent`. Persisted `corroborated` (claim 5) |
| L1-4 | D3's sentence says a stray declaration is "either read into plan ids or reported `unreadable`, so `corpus dependencies` answers `indeterminate`" | checked | refutes | a `parsed` read answers `blocked` or `admitted` from the dependency's state and only `unreadable` yields `indeterminate`; the lane's own test says so (`test_orchestrator_corpus.py:8228-8230`, re-read), and asserts `INDETERMINATE` (`:8244`), which narrows Done-when 4's "parsed or unreadable" to `unreadable` in practice. Done-when 4 is still satisfiable. **Minor**. Not persisted: it names a deliverable sentence, not a corpus claim |
| L1-5 | the `fails at {sha}` / `holds at {sha}` wording of the five Done-whens | checked | confirms | the template's rule (`plan-spec.md:48-50`, the leaf's lead): `fails at` only for new behaviour — Done-whens 1, 3, 4 — and `holds at` for preservation — 2, 5; neither `holds` clause rests on a HYPOTHESIS. Not persisted |
| L1-6 | the OBSERVED claims (absent log ⇒ `false`; `skills`/`persona` checked only for non-blank; one heading) | checked | confirms | the three base failing runs below. Persisted `corroborated` (claims 0, 1, 2). Claim 6 (the Verify-first clause) is a procedure, not a claim about code, and persists nothing |

**Layer 1 verdict:** findings — 1 contradicted-and-re-scoped (L1-2) and 1 minor (L1-4).

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `orchestrator.py:8508-8513`, `:8576-8583` | `test_an_absent_decision_log_with_a_staged_row_reports_unknown` fails at the base (`'false' == 'unknown'`, `python-2026-12-05-111457.log`, read); the no-staged-row and present-log tests (`:392`, `:403`) pin the other two clauses; the old test is replaced in place — re-read | none | checked |
| D2 | `orchestrator.py:5828-5840` | `test_a_newline_in_persona_…` and `…_a_skills_entry_…` fail at the base (`'success' == 'error'`, `python-2026-12-05-111614.log`, read) | none | checked |
| D3 | `epic_spec_parser.py:1005-1099` | the 14-shape test (`:1131`) and the `canonical bullet beside a stray declaration` test fail at the base (`python-2026-12-05-111734.log`: 7 failed, read); the first four shapes and `bold-paragraph-no-section` are the ones that run there | none | checked |
| D4 | the tests above | `test_orchestrator_corpus.py::test_a_declaration_under_another_heading_is_not_admitted` (`:8226`), in the one file outside the declared surface, carries Done-when 4's admission half and fails at the base (`python-2026-12-05-111734.log`) | `test_orchestrator_corpus.py` — a test file outside the Expected Surface, explained in the landing (declared surface listed seven files; the eighth carries the `corpus dependencies` half); the explanation holds | checked, with gaps below |

- **L2-1 (info, the lane's order claim is corroborated)** the three failing-run build logs the landing cites exist under `.plan/local/plans/NO_PLAN/build-results/plan-marshall/` and contain the cited assertions: `…111457.log` (`1 failed, 1 passed`, the passing one being the no-staged-row control), `…111614.log` (`2 failed, 1 passed`, the pass an unrelated executor test), `…111734.log` (`7 failed, 162 passed`). The leaf could not confirm the order by reading because the lane committed tests with their fixes (`0d52fb6eb`, `c105e7c54`, `bd96325d6` carry both); the logs are the evidence the lane produced for it.
- **L2-2 (minor)** no test seeds an absent log with an unreadable row and no staged row, so the `or unreadable_ids` clause of `orchestrator.py:8576` can be removed without a test failing. The narrative's "staged OR unreadable row" clause is in the code and in SKILL.md, but only the first half is pinned (grep of `test_orchestrator_queue_view.py` for `unreadable` shows only the pre-existing tests at `:243-266`, `:447-495`).
- **L2-3 (minor)** `orchestrate.md:92` adds behaviour no deliverable or narrative names: an `unknown` verdict "is reconciled even under `auto_emit`", where the previous text exempted `auto_emit` from the question entirely. The new clause also covers the pre-existing unreadable-log `unknown`, so it widens an operator-visible rule beyond the absent-log case. Re-read through the diff.
- **L2-4 (minor)** the prose guard test (`test_epic_spec_parser.py:1158-1166`) covers only lines that BEGIN `Depends on` with no PLAN id; no test pins mid-sentence prose carrying a PLAN id, or a sibling canonical bullet mentioning `depends on` — the two shapes behind L3-1. The narrative's "prose is not read as a declaration" holds only for line-leading prose.
- **L2-5 (minor, order evidence)** the lane's progress file claims the U+2028 injection cases as `order test-first` against `…111614.log`, but that log ran only the two newline tests; there is no failing run for U+2028. Ten of the fourteen parametrised shapes were added by review rounds after the base runs and have none either (the first four plus `bold-paragraph-no-section` do). The behaviour is the same guard (`str.splitlines` covers U+2028), so this is an evidence gap, not a defect.
- **L2-6 (minor)** the authoring contract `templates/plan-spec.md:178-182` is unchanged and still says only "an absent bullet and `none` both admit"; it does not say that a declaration elsewhere, or a `depends on` mention in a sibling bullet, now makes the spec unreadable and sequences it. The template is outside the Expected Surface. Re-read.
- **L2-7 (info)** the accepted-append test (`test_orchestrator_append_deliverable.py:587`) also passes at the base; it pins the interpolation shape, not the guard — the leaf's reading, not re-read.

**Layer 2 verdict:** clean on the trace; findings — 5 minors (L2-2 … L2-6), 2 infos.

### Layer 3 — Correct

All rows re-read at the cited line unless marked.

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `epic_spec_parser.py:1017-1030` (`_is_dependency_declaration`, notably `:1024`), `:1044-1051` (the stray scan, which applies it to EVERY unmasked line outside the canonical span, headings and prose included), `:1091-1097` (a canonical bullet that merely contains `depends on`) | (a) any line outside `## Dependencies and Sequencing` that contains `depends on` and a `PLAN-`-prefixed id anywhere on it, or `depends on` followed by a separator — a title `# PLAN-LB-210: gate what a spec depends on`, a claim bullet `… depends on `append-deliverable` … (PLAN-LB-196)`, a sentence `advice depends on: the compiler …`; (b) a canonical bullet such as `- Adjacent to: `_section_span`, which every section reader depends on` beside a valid `- Depends on: PLAN-LB-190` | `dependency_status` becomes `unreadable`, so `corpus dependencies` answers `indeterminate` and `next` sequences a spec that declares no dependency, or whose valid `- Depends on:` bullet was read correctly before. This breaks the spec's standing constraint "a spec carrying a valid `- Depends on:` bullet reads exactly as before". **Measured by the orchestrator over the 210 ledger specs:** 8 of the 64 archived specs that read `none` or `parsed` at the base now read `unreadable`. Three are the over-match itself: PLAN-LB-195 (`parsed`, a valid `- Depends on: PLAN-LB-196`, flipped by the claim bullet at line 51, "the `consolidating` fold depends on `append-deliverable` … (PLAN-LB-196)"), PLAN-LB-113 (`none`, flipped by prose at line 79, "advice depends on: the compiler …") and PLAN-LB-196 (`none`, flipped by its own sibling bullet at line 91, "`Overlaps with:` … 195 depends on this plan"). The other five (PLAN-LB-22, -23, -26, -27, -28, all `none`) carry a SECOND `- Depends on: none.` bullet outside the canonical section, which the stray scan treats as an unresolved declaration; that one is the predicate working as designed on a duplicated declaration, and is listed so the count is not read as eight false positives. Among the live specs, five moved from `absent` to `unreadable` (PLAN-LR-02 to -06); each declares a real dependency in a bold bullet, so that change is the fail-closed correction D3 exists for — except PLAN-LR-05, whose trigger is the reverse-direction line "`PLAN-LR-03` DEPENDS ON THIS". The direction is fail-closed (a spec is sequenced, never wrongly admitted), so this costs the operator a reconciliation per affected spec rather than a wrong emit | major |
| L3-2 | `epic_spec_parser.py:1018-1023` | `- `Depends on:` PLAN-LB-001` (label in inline code) under `## Dependencies`, or any line whose FIRST `depends on` sits inside an inline-code span | the exemption looks only at the first label match, so the line returns False and the spec reads `absent` and is admitted while PLAN-LB-001 is unshipped (fail-open). The same bullet inside the canonical section reads `unreadable` | minor |
| L3-3 | `epic_spec_parser.py:976`, `:980`, `:1024` | outside the canonical section: `Depends  on: PLAN-X` (two spaces or an NBSP), `**Depends on** LB-001` (no separator, bare slug id), or a label soft-wrapped over two lines | the label regex wants one literal space, and the stray test keys on a separator or a `PLAN-`-prefixed id, so each shape reads `absent` and the spec is admitted | minor |
| L3-4 | `orchestrator.py:8560`, `:8584-8606` | any `emit-state` call with an absent log and staged rows | the staged population behind the `unknown` is computed and not returned (no `staged_count`/list), although `orchestrate.md:92` requires the question to name the STAGED queue; a count carries its population (ADR-019) is not met for this verdict | minor |
| L3-5 | `orchestrator.py:8576-8580` | an epic with staged rows whose `logs/decision.log` does not exist | reports `unknown` on every round, under `auto_emit` too (`orchestrate.md:92`), until something creates the log; whether operator reconciliation without an emit writes it is not shown | not shown by reading |
| L3-6 | `orchestrator.py:8551` | `emit-state` reads the ledger with `allow_archived=True` | whether archived rows enter `statuses` and could be counted as staged needs `_ordered_plans`/`_read_ledger`; archived rows are terminal so this is unlikely | not shown by reading |
| L3-7 | `epic_spec_parser.py:984`, `:1017` | `<!-- Depends on: PLAN-X -->` | `_INLINE_HTML_RE` requires a letter after `<`, so an HTML comment is read as a declaration and the spec is `unreadable`; fails closed (re-read) | info |
| L3-8 | `orchestrator.py:5834`, `:5839` | a `skills` entry or `persona` with `\n`, `\r`, `\v`, `\f`, `\x1c`-`\x1e`, `\x85`, U+2028, U+2029, or a trailing separator | refused before the lock and any write; a string-typed or non-str `skills` is refused at `:5829`; blank values are refused earlier — re-read | info |
| L3-9 | `orchestrator.py:6075` | single-line `skills`/`persona` values are still interpolated unvalidated | a `persona` of `Depends on: PLAN-LB-001` makes the spec `unreadable` (fail-closed); persona vocabulary is not checked — the leaf's reading, not re-read | info |
| L3-10 | `orchestrator.py:8512`, `:8507`, `:8517`, `:8575` | every `unknown` arm | each carries a non-empty reason; an absent log with no staged and no unreadable row reports `false` and clears the reason (`:8581-8583`) — re-read | info |

**Layer 3 not shown by reading:** whether a real run of `next` against a freshly cloned ledger asks the operator exactly once (L3-5), and whether the parser's behaviour over a real staged spec is what the unit tests pin — the orchestrator's measurement above is the closest the reading comes, and it is a run of the merged parser, not of `next`.

**Layer 3 verdict:** findings — 1 major (L3-1), 3 minors (L3-2, L3-3, L3-4), 2 not shown by reading, 4 infos.

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| ADR-019 (spec standing constraint) | an input the gate could not read is reported `unknown`/`unreadable`, never clear — `emit-state` and `append-deliverable` | conforms | `orchestrator.py:8576-8580` returns `unknown` for an absent log with a staged or unreadable row; `:5834`, `:5839` refuse before any write |
| ADR-019 (spec standing constraint) | never clear — the dependency reader | deviates | `epic_spec_parser.py:1021-1023` reads a backticked-label declaration under another heading as `absent` and admits the spec (L3-2); `:976`, `:980` miss the shapes in L3-3 |
| ADR-019 | a count carries its population | deviates | `orchestrator.py:8560` computes the staged population and no returned field carries it (L3-4) |
| spec standing constraint | a valid `- Depends on:` bullet under the canonical heading reads exactly as before | deviates | `epic_spec_parser.py:1024` and `:1094-1097` turn a previously `parsed` or `none` spec `unreadable` (L3-1, measured) |
| spec standing constraint | the reader stays the single reader; no second parser | conforms | `_stray_dependency_declaration` lives in `epic_spec_parser.py:1033` and is called only from `_read_dependencies:1098` |
| spec standing constraint | no existing spec edited, no queue row touched | conforms | the merge diff lists eight files, none under `.plan/` |
| spec standing constraint | result fields that exist keep their names and meaning | conforms | the `emit-state` return keys at `orchestrator.py:8584-8606`; the dependency states at `epic_spec_parser.py:167-171` (the leaf's reading) |
| spec template | `fails at {sha}` only for new behaviour, `holds at` for preservation | conforms | `plan-spec.md:48-50` (the leaf's reading) against the five Done-whens |
| CLAUDE.md § Documentation Standards | no timestamps or version history; current state only | conforms | the SKILL.md and orchestrate.md diff read in full carries no date, version or changelog |
| CLAUDE.md § Documentation Standards | no duplication | deviates | the absent-log rule is stated three times: `SKILL.md:235`, `orchestrate.md:92` and `:382` (the lane's PR body says Sourcery's finding on this was declined) |

## Minors kept here (no deliverable)

Under the `default` plan profile the minors and infos below stay in this record and are not staged.

| Finding | Severity | File:line |
|---------|----------|-----------|
| L1-4 D3's "read into ids or unreadable, so `indeterminate`" is internally inconsistent | minor | the spec, D3; `test_orchestrator_corpus.py:8228-8244` |
| L2-2 the `unreadable_ids` arm of the absent-log verdict is not pinned | minor | `orchestrator.py:8576` |
| L2-3 an unreadable-or-absent `unknown` is now reconciled under `auto_emit`, unnamed by any deliverable | minor | `orchestrate.md:92` |
| L2-4 prose test covers line-leading prose only | minor | `test_epic_spec_parser.py:1158` |
| L2-5 no failing-at-base run for the U+2028 cases and the review-added shapes | minor | the lane's progress file; `test_epic_spec_parser.py:1131` |
| L2-6 the plan-spec authoring contract is not updated for the fail-closed read | minor | `templates/plan-spec.md:178-182` |
| L3-2 backticked label fails open | minor | `epic_spec_parser.py:1018-1023` |
| L3-3 double space, NBSP, bare slug id and soft-wrapped label read `absent` | minor | `epic_spec_parser.py:976`, `:980`, `:1024` |
| L3-4 the staged population is not returned | minor | `orchestrator.py:8560` |
| L3-5, L3-6 | not shown by reading | `orchestrator.py:8576-8580`, `:8551` |
| L2-1, L2-7, L3-7 to L3-10 | info | as in the tables above |
| duplicated absent-log paragraph | info | `SKILL.md:235`, `orchestrate.md:92`, `:382` |

## Metrics and Anomalies

- Tokens: `unknown` (the harness measured none; recorded as unobserved, not zero). The `landing-check` verb reports `complete: false` on `total_tokens` alone: no defect (ruling 2026-10-23 item 4).
- Duration: not reported by the lane (the progress file opens 11:03Z and the merge landed 21:41Z, most of it a 90-minute CodeRabbit quota wait and review rounds).
- Model: `deepseek-v4.1-flash/high`, harness `opencode`, effort `high`. The executor version the lane reports (`0.1.2241`) is older than the registry pin (`0.1.2243`).
- Anomalies: the lane's progress file stops at the `4480eb036` head (it records the first two CodeRabbit findings and the CI flake) and carries nothing for the five later heads (`ecd82df9f` … `72ba497ce`, the second and third CodeRabbit rounds, the two merges of `origin/main`) or for the 37 review threads' later handling; the landing message is the only record of those. A routed full `verify` at `a8b5a5f8b` hit its explicit 1245 s bound and the lane re-ran it split; the narrative says so, the progress file does not. One `verify` failure on `4480eb036` was an unrelated 300 s timeout in `test_executor_recovery.py` (re-run requested). Guard refusals recorded by the lane: R2 (a `cp` of a test file into the base worktree) and R5 (a mistyped `execute-tool`), both corrected; `guard.log` itself was not read by this analysis, so the refusal count is the lane's account.

## Routing and Merge Behavior

- Review: CodeRabbit (required, quota-limited) refused the first trigger at 12:58:58Z on quota, was re-triggered at 14:30:05Z after the 90-minute window and reviewed at 14:38:03Z; later heads were covered by the `review_complete_after_handling` exemption. Sourcery (optional) reviewed every head. Thirty-seven review threads exist (the provider's `reviewThreads` total is 37, matching the narrative's 32 + 5). Re-read of the three review numbers with `runbook_lane review-gate --pr-number 2105` at the time of this analysis: `unresolved_review_threads: 0`, `review_body_findings_total: 0`, `review_body_findings_handled: 0`, `merge_allowed: true`, `reason: all_handled` — equal to the landing's 0, 0 and 0. The comment listing reports `unresolved: 16`: those are the eight review-body rows and eight issue-comment rows, which are not threads; all 86 inline rows are resolved. `review_body_findings_handled` is **not re-verified**: the progress file's `finding:` lines are inline threads and end at `4480eb036`.
- CI/merge: `verify` green on every pushed head per the lane; merged through the merge queue as the single squash commit `fdf17d43c`. Cleanup: done (`cleanup_owed=false`).
- Sonar: the landing's `sonar_open_new_issues` is `n/a`; Sonar is not enabled for this project and is ignored (decision 2026-10-28).
- Collision: the lane merged `origin/main` into its branch twice (`1c408e41b`, `a8b5a5f8b`), the second one carrying PLAN-LB-199's merge; no conflict or re-verify signal was recorded. The lessons-routing specs PLAN-LR-08 and PLAN-LR-09 waited on this plan's files and read `none` under the merged reader (measured).
- Surface declaration: the seven declared files plus `test_orchestrator_corpus.py`, which carries the `corpus dependencies` half of Done-when 4. No other staged spec of THIS epic exists, so no declared surface needs a correction here; the PLAN-LR-08/09 specs are another epic's and were not compared.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-198 --status shipped`
- [x] row `pr` stamped — `orchestrator queue --set-row PLAN-LB-198 --field pr --value 2105`
- [x] row `landing` stamped — `orchestrator queue --set-row PLAN-LB-198 --field landing --value landings/PLAN-LB-198.md`
- [x] row `plan_marshall_plan_id` stamped — `orchestrator queue --set-row PLAN-LB-198 --field plan_marshall_plan_id --value rb-lb-198-next-gates-fail-closed`
- [x] layer-1 verdicts persisted — `corpus set-verdict` for claim indexes 0 to 5 (done before this report was written)
- [x] epic.md narrative reconciled against the queue rows (queue annotations, the PLAN-LB-196 entry's keep marker, a layer-3 Open Defect, a Decisions entry)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated
- [x] inbox message `rb-lb-198-next-gates-fail-closed-001.md` archived, then `archive-plan --plan-id PLAN-LB-198`

## Follow-Ups

Routing applied under the `default` plan profile (`standards/plan-profiles/default.md`, Handling leftovers and Creating plans):

- **L3-1 (layer-3 major) is reported to the operator at once and is NOT staged.** A fix plan only on the operator's word. If asked, the surface is `epic_spec_parser.py` (anchor the stray test on the label the declaration form carries — a leading label, a separator, or an id directly after it — not on any `depends on` plus an id elsewhere on the line, and stop treating a non-leading mention inside a canonical bullet as a declaration), the plan-spec template's authoring contract and two or three test files; the same plan would carry L3-2 and L3-3, which sit in the same predicate.
- Minors L2-2 to L2-6 and L3-2 to L3-4 stay in this record.
- `/apply-changes` is owed before the installed bundles carry this plan: `plan-orchestrator` and `script-shared` changed bundle source, and the executor does not regenerate on its own. The installed `next` therefore still reads the old, fail-open dependency reader until it runs.
- PLAN-LR-08 and PLAN-LR-09 (lessons-routing) no longer wait for this plan.
