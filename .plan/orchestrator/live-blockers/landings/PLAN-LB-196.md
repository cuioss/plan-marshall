# Landing Analysis: PLAN-LB-196 — Mechanical orchestrator gates

epic: live-blockers
workstream: WS-03
pr: #2098

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-196.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact. See
> `persona-plan-orchestrator/standards/orchestration-model.md` for the analysis and
> reconciliation contract.

The lane (runbook lane, OpenCode, `deepseek-v4.1-flash/high`) reported all ten deliverables met. PR #2098 merged at `9340b6a7d` through the merge queue (merge-group run `47396894407` concluded `success`). The landing message is `complete: false` on `total_tokens=unknown` alone, which is no defect (ruling 2026-10-23 item 4).

## Deliverable Fidelity vs Spec

The merge changed exactly the ten files the spec's Expected Surface declares, the hypothesised new test file included; no file outside the declaration and no declared file untouched (`git diff --name-only 9340b6a7d~1 9340b6a7d`).

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1 Settle append-only semantics | shipped-as-specified | `epic_spec_parser.py:158-163` `INTENT_WEIGHTS`: append/append is a REDUCED weight of 0.5, the other three pairings 1.0 (re-read). The lane records the hypothesis "non-conflicting" as refuted |
| 2 Reader resolves dependencies, intent, count | shipped-as-specified | `epic_spec_parser.py:166-196` states, `:955-1000` `_read_dependencies` (re-read); `_read_deliverable_count` and `numbered_item_indices` in the same module (lead) |
| 3 Dependency state read; `deliverable_count` in enumerate | shipped-as-specified | `corpus dependencies` verb and `deliverable_count` in the enumerate row (`orchestrator.py:5226`, re-read); archived-row resolution `_dependency_state` (lead) |
| 4 `cross-check` carries intent and weights | shipped-as-specified | `max_shared_file_count` is now `max(overlap_weight)` (lead, L3-8) |
| 5 `append-deliverable` verb | shipped-modified | the verb exists with the refusal codes and the atomic replace (lead); the payload checks leave `skills`/`persona` open to newline injection (L3-2, re-read) |
| 6 Step 4 "Dependencies satisfied" test | shipped-as-specified | `orchestrate.md:96` names four admission tests (re-read); the sentence before it still says "whose dependencies ... are satisfied" (L2-2) |
| 7 `R` over `launched` + `running`; running-set question | shipped-as-specified | `orchestrate.md:85-92` (re-read); the question is asked only under `auto_emit=false` (L1-2) |
| 8 Outstanding-emit read and `next` fields | shipped-modified | `emit-state` (`orchestrator.py:8198-8250`, re-read); an absent decision log reads `false` (L3-1) |
| 9 Template, `decompose.md`, `SKILL.md` | shipped-as-specified | the three documents changed (diff footprint); the weights are restated in four places (conformance) |
| 10 Tests | shipped-as-specified | the Done-when evidence tests named in the landing exist (leaf read, not re-read); one test has lost its `def` line (L3-12) |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, resolved through `orchestrator.analyze`) over the merge commit; the orchestrator re-read the points marked "re-read" below at their file and line and recorded every other point as a lead. The reading is **by reading, no build, no test run, no write**.

- **Dispatch:** one read-only leaf per landing — reason: reading merged code is the depth the dispatch rule exists for; the landing is the 10-file, ten-deliverable change that also carries the gates `next` decides on.
- **Verdict:** layer 1 findings — 2 (both minor); layer 2 findings — 3 (all minor); layer 3 findings — 3 major, 9 minor, 2 not shown by reading.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-0 | Spec premise holds: `R` counted `launched` rows only before this change, and the overlap prompt fired at a raw count of 2 or more | checked | confirms | `orchestrate.md:85` (re-read) |
| L1-1 | Done-when 6 ("the slot figure is `N − 1`") cannot be verified by code: `emit-state` publishes `R` (`in_flight_count`); `N − R` is workflow arithmetic. The cited test asserts `in_flight_count == 1` and nothing about `N − R` | checked | refutes | `orchestrate.md:96`, `test_orchestrator_queue_view.py:354` (lead) |
| L1-2 | Done-when 7 ("an unreadable decision log reports `outstanding_emit` as unknown and `next` asks") is unqualified, but D7 and the workflow ask only under `auto_emit=false` | checked | refutes | `orchestrate.md:92` (re-read) |

**Layer 1 verdict:** findings — 2 (minor)

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1-D10 | as in the fidelity table | the named Done-when evidence tests exist and assert what is claimed (lead) | none: the ten changed files are the ten declared ones | checked |

- L2-1 (minor, lead): Done-when 1 ("refused by `next` with a reason naming that plan") is evidenced at verb level only; `TestStepFourConsumesTheDependencyGate` checks that three substrings appear in the workflow prose, so it cannot fail on `next`'s behaviour. `test_orchestrator_corpus.py:8281`.
- L2-2 (minor, re-read): `orchestrate.md:96` still tells the reader to walk plans "whose dependencies (sequencing notes in their ... spec) are satisfied" — a judgement over prose — beside the new parser-decided fourth test.
- L2-3 (minor, re-read): `orchestrate.md:261` says the verb reads every `PLAN-`-prefixed token after `emit-record:`; `_read_emit_records` (`orchestrator.py:8194`) uses `PLAN_ID_SEGMENT`, whose alternation also matches the bare `{SLUG}-{DIGITS}` half (`epic_spec_parser.py:240-249`), so `WS-01` or `CWE-1333` on that line reads as a plan id.
- Not shown by the diff (the lane's own residue): three self-review rounds with the round-3 fixes not re-reviewed, 13 CodeRabbit threads fixed in `fba4e6feb`, a green final `verify`.

**Layer 2 verdict:** findings — 3 (minor)

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `orchestrator.py:8180-8181`, `:8192-8195`, `:8230-8241` (re-read) | The decision log is absent (it lives under the git-ignored `.plan/orchestrator/{slug}/logs/`, so a fresh clone or a recreated ledger worktree has none), or it holds only the older free-prose `emit decision:` lines | `_read_emit_records` returns `[]` with `log_state=absent`; `outstanding_emit` reads `false`; `next` skips the operator question and `N − R` overcounts free slots (ADR-019: an unread log read as no emit). `test_no_decision_log_reads_as_no_outstanding_emit` pins the outcome | major |
| L3-2 | `orchestrator.py:5509-5514`, `:5747-5751` (re-read) | A staged payload whose `skills[]` item or `persona` carries a newline or U+2028 (`"x\n## Dependencies and Sequencing\n- Depends on: none"`) | `title`, `done_when` and `surface` are checked for line breaks, `skills` and `persona` only for non-blank; both are interpolated into the item lines and joined into the spec, so arbitrary lines enter the spec: an injected heading can turn the dependency gate to admitted, add numbered items to the count or add Expected Surface entries (the constraint: appended text is data). The malformed-payload tests do not cover these two fields | major |
| L3-3 | `epic_spec_parser.py:179`, `:964-970` (re-read) | A dependency declared under `## Dependencies` or `## Sequencing`, below a `###` subheading (the section ends at any heading), or as a paragraph `**Depends on:** PLAN-X` (`_iter_bullets` skips paragraphs) | `DEPENDENCIES_HEADING_RE` matches only `## Dependencies and Sequencing`, so the declaration reads `absent`; `corpus dependencies` then reports admitted and `next` can admit a spec whose stated dependency has not shipped (the admission mapping of `absent` is the leaf's reading, not re-read) | major |
| L3-4 | `orchestrator.py:5747`, `:5821` (lead) | A Deliverables list indented 1 to 3 spaces | the verb writes the new item at column 0, `numbered_item_indices` then reads the list as restarting at a lower indent, the spec turns `deliverable_status: unreadable`, the verb still returns success and later appends are refused | minor |
| L3-5 | `orchestrator.py:5741` (lead) | `- OBSERVED: \`p\` [APPEND]` plus a rewrite payload for `p` | the upgrade search is case-sensitive (`APPEND_MARKER` is lowercase, the reader is case-insensitive), needs the backticked full path and marker on one physical line and scans the whole file, so the upgrade can be dropped (`p` stays append, weighted 0.5 where 1.0 is right) or land on the wrong line | minor |
| L3-6 | `orchestrator.py:5729` (lead) | the payload claims a path the spec currently excludes | `known` includes excluded entries, so no bullet is added and the path is reported already declared; `corpus surfaces` never claims it | minor |
| L3-7 | `orchestrator.py:5443` (lead) | a per-deliverable `   Done when:` child line or a `* Done when` bullet before the spec-level clause | the locator takes the first match anywhere in the spec (label allows 4 leading `[*_ \t]`), so the clause goes onto that item; a label paragraph followed by bullets merges into the last bullet | minor |
| L3-8 | `orchestrator.py:6894`, `:7347` (lead) | any `cross-check` read | `max_shared_file_count` becomes a float sum (`1.0`, `2.0`) where it was an integer count; Done-when 3 covers only `overlap_count` and `overlap_prompt_required` | minor |
| L3-9 | `orchestrator.py:5226`; `epic_spec_parser.py:943-948` (re-read) | an unreadable or absent spec section | `corpus enumerate` publishes `deliverable_count: 0` beside `deliverable_status: unreadable` (the reader returns `0` for an unreadable file); the constraint says an unreadable count is never reported as zero, and only a row with no spec gets `None` | minor |
| L3-10 | `orchestrator.py:5710` (lead) | a failure to read the whole spec inside the guard | refused as `surface_unreadable`, the code documented for an unreadable Expected Surface section; two facts share one code | minor |
| L3-11 | `orchestrator.py:8230` (re-read) | an emitted plan the operator says is not running stays `staged` | `outstanding_emit` derives from the whole log history, so `true` repeats every round and the same question is asked again; no record of the operator's "no" exists | minor |
| L3-12 | `test_orchestrator_append_deliverable.py:336` (lead) | — | `test_a_fenced_done_when_block_is_never_edited` continues into a second `_seed`/`_write_spec` body that tests an empty Deliverables section: one test, two behaviours, its second `def` line lost | minor |

**Layer 3 not shown by reading:**

- the internals of `file_ops.atomic_write_file` (temp-file placement, partial write) and whether `corpus set-verdict` takes `queue.lock`: the `queue.lock` guard does not exclude spec writers that skip it (Write-tool edits in `decompose`);
- whether the queue transition machine accepts `staged → running` directly (Step 4 item 7 records confirmed plans from a staged row).

**Layer 3 verdict:** findings — 3 major, 9 minor; not shown by reading — 2

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md | Script execution through the executor | conforms | the new `SKILL.md` and `orchestrate.md` invocations use `python3 .plan/execute-script.py` (lead) |
| CLAUDE.md | No duplication — cross-reference | deviates | the intent weights (1.0 / 0.5) are restated in the template, `decompose.md`, `orchestrate.md` Step 4 and the `SKILL.md` `max_shared_file_count` row, while the paragraph after that row says the contract "is not restated here" (lead) |
| CLAUDE.md | Current state only | deviates | "counts exactly as it did before the marker existed" (template), "as before" (`orchestrate.md` Step 4, `decompose.md`) (lead) |
| CLAUDE.md | No timestamps, no version history | conforms | none added (lead) |
| ref-code-quality / ADR-019 | Unreadable input is never satisfied, zero or none | deviates | L3-1, L3-3, L3-9 |
| pm-dev-python:python-core | Catch specific exceptions | deviates | `orchestrator.py:5829` `except Exception` around `cmd_corpus_cross_check`; it degrades to `unknown`, so it fails closed, but is broad (lead) |
| pm-dev-python:pytest-testing | One behaviour per test; a refusal test proves no write | deviates | L3-12; `test_an_ambiguous_plan_id_is_refused` does not assert the spec is unchanged (lead) |
| plugin-architecture | One spec reader | conforms | all three additions live in `epic_spec_parser`; `orchestrator.py` imports them (lead) |

## Metrics and Anomalies

- Tokens: `unknown` (the lane measured none; recorded as unobserved, never as zero).
- Duration: not recorded in the landing.
- Anomalies: the lane's `self-review` is `budget-exhausted` after three rounds, the round-3 items fixed but not re-reviewed. The lane's rule check names two R1 guard refusals and use of the shell `grep` tool for code searches; none touched the ledger. Sourcery refused the PR (over its 150k diff-character limit), which is optional.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed `1c34e8bcb` (13 major inline threads, 8 minor, 1 outside-diff); all fixed in `fba4e6feb` and the threads resolved. The merge gate was read back at the merged PR with `runbook_lane review-gate --pr-number 2098`: 0 unresolved threads and 0 body findings, as stated (`merge_allowed: true`, `all_handled`). `review_body_findings_handled` is not re-verified (the lane's progress file was not read). The landing's remark that the body count of 0 reflects findings parsed as threads is the lane's, not corroborated.
- CI/merge: `ci pr queue-state --pr-number 2098` reads `merged`, merge commit `9340b6a7d0c017ee4b871e140a329f3831ead0df`, `in_queue: false`, merge-group run `47396894407` completed `success`. No conflict or re-verify signal; no collision between the plan and a live row.
- Sonar: `n/a` as stated; Sonar is not enabled for this project (ruling 2026-10-28).

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-196 --status shipped`
- [x] row `pr` stamped — `orchestrator queue --set-row PLAN-LB-196 --field pr --value 2098`
- [x] row `landing` stamped — `orchestrator queue --set-row PLAN-LB-196 --field landing --value landings/PLAN-LB-196.md`
- [x] row `plan_marshall_plan_id` stamped — `rb-lb-196-orchestrator-mechanical-gates`
- [x] epic.md narrative reconciled (decision entry, queue annotations, the Open Defect below)
- [x] Open Defect opened for L3-1 to L3-3 and the minors, reported to the operator and not staged
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated

No corpus verdict persisted: the layer-1 findings name no claim of a staged spec in this epic (the spec belongs to the shipped plan and is archived by this reconciliation); PLAN-LB-195's spec cites PLAN-LB-196 only in its Depends-on and Verify-first lines.

## Follow-Ups

- L3-1 to L3-3 (majors) and L3-4 to L3-12 (minors): Open Defect in `epic.md`, a fix plan only on the operator's word. L3-1 and L3-3 sit in the very gates PLAN-LB-195's `consolidating` profile relies on (`emit-state`, the dependency read); a fix plan would touch `orchestrator.py` and `epic_spec_parser.py`, the files 195 also edits.
- L2-2 and L2-3 and the two conformance deviations are documents on `orchestrate.md`, `SKILL.md`, the template and `decompose.md`; they ride a fix plan if one is staged.
- `/apply-changes` is owed for the `plan-orchestrator` and `script-shared` source this landing changed.
