envelope_version=1
sender_type=plan
sender_id=rb-lb-198-next-gates-fail-closed
epic=live-blockers
kind=landing
created=2026-12-05T22:10:38Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-198-next-gates-fail-closed
epic=live-blockers
pr=#2105
merge_state=merged
cleanup_owed=false
deliverables_total=4
deliverables_done=4
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2241
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present.

# Landing — PLAN-LB-198 (next gates fail closed)

Merge commit `fdf17d43c40afc645acff6c37fe85dc3dd8d4dfb`; PR #2105.

## Deliverables

- **D1 — `emit-state` absent decision log.** Done-when 1 **met**, order `test-first`: `test_an_absent_decision_log_with_a_staged_row_reports_unknown`; failing run `17da6d289` / `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-05-111457.log` (`assert 'false' == 'unknown'`); landed in `0d52fb6eb`. Done-when 2 **met**, order `none` (holds at `17da6d289`): `test_an_absent_decision_log_with_no_staged_row_reports_false`. Docs: SKILL.md and orchestrate.md Step 4 state the absent-log case beside the unreadable-log case.
- **D2 — `append-deliverable` separator guard.** Done-when 3 **met**, order `test-first`: `test_a_newline_in_persona_is_refused_and_leaves_the_spec_identical`, `test_a_newline_in_a_skills_entry_is_refused_and_leaves_the_spec_identical`; failing run `17da6d289` / `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-05-111614.log` (`assert 'success' == 'error'`); landed in `c105e7c54`.
- **D3 — dependency reader fail-closed.** Done-when 4 **met**, order `test-first`: `test_a_declaration_the_canonical_read_did_not_see_is_never_absent[other-heading,sequencing-heading,subheading,bold-paragraph,...]`, `test_a_canonical_bullet_beside_a_stray_declaration_is_unreadable`, `test_a_declaration_under_another_heading_is_not_admitted`; failing run `17da6d289` / `.plan/local/plans/NO_PLAN/build-results/plan-marshall/python-2026-12-05-111734.log` (`assert 'absent' in ('parsed','unreadable')`); initial commit `bd96325d6`, review-driven refinements `f2e8defe2`, `ecd82df9f`, `106cb75d2`, `66169fe8d`, `72ba497ce`.
- **D4 — tests.** Done-when 5 **met**, order `none` (holds at `17da6d289`): `test_no_depends_on_text_anywhere_still_reads_absent`; the old `test_no_decision_log_reads_as_no_outstanding_emit` was replaced by the new contract. Tests landed across `fa444ca79` (initial) and the review-driven commits.

Per-head test runs: full `verify` at `78f639569` (35,101 tests) and `4480eb036` (35,108); split `quality-gate` + `module-tests` at `1c408e41b` (35,130), `a8b5a5f8b` (35,152) and `72ba497ce` (35,154); targeted module-tests at each intermediate head; GitHub `verify / verify` green on every pushed head.

## Personas and skills

- D1–D3 persona `implementer`; skills `pm-dev-python:python-core`, `plan-marshall:ref-code-quality`.
- D4 persona `module-tester`; skills `pm-dev-python:pytest-testing`, `pm-dev-python:python-core`, `plan-marshall:ref-code-quality`.
- skills added: none — reason: `test_orchestrator_corpus.py` is a test file beyond the Expected Surface hint, in the same plan-marshall module.

## Hypotheses

- OBSERVED (absent log returns empty ids and `emit_log_state: absent`): confirmed, `orchestrator.py` `_read_emit_records` / `cmd_emit_state`.
- OBSERVED (`append-deliverable` validates `skills`/`persona` only for non-blank): confirmed, `orchestrator.py` `_load_deliverable_payload`.
- OBSERVED (dependency reader locates one heading): confirmed, `epic_spec_parser.py` `DEPENDENCIES_HEADING_RE` / `_read_dependencies`.
- H1 (log lives under git-ignored `logs/`): confirmed, `plan_logging.py:255` and `.gitignore:58`.
- H2 (section span ends at the next `##` heading, so a `###` subheading stays inside): **refuted**, `epic_spec_parser.py` `_section_span` ends at `_HEADING_RE` (any level 1–6). Deliverable 3 was re-scoped accordingly (a subheading declaration is a stray declaration → `unreadable`).
- H3 (a newline in `skills`/`persona` can inject a heading): confirmed by the `17da6d289` run (`python-2026-12-05-111614.log`), where the append accepted an injected persona heading.

## Findings

- Self-review round 1: F1 discriminating positive control, F2 parser docstring, F3 SKILL.md false clause, F4 absent-log reason — fixed in `78f639569`; F6 corpus absent→admitted test, F7 discriminating dependency test — fixed in `78f639569`; F5 (test-surface addition) recorded; F8 (broad stray scan) accepted by design. Round 2: clear, no new defect.
- Sourcery (optional): 32 inline threads across three reviews. Present-log staged-emit, concurrency reservation, malformed-row validation, archived-row population and documentation-duplication findings were declined with reasons; ordered-list, task-check, notice-marker, continuation, indented-continuation, incomplete-bare, decorated-none, backticked-value and embedded-canonical shapes were fixed (`f2e8defe2`, `ecd82df9f`, `106cb75d2`, `66169fe8d`, `72ba497ce`). Prose-vs-declaration was a direct contradiction between the two bots; the CodeRabbit-required prose rule was kept.
- CodeRabbit (required): 5 inline threads. Attempt-regex bound and prose external-reference fixed in `4480eb036`; inline-code example fixed in `ce1635f1e`/`106cb75d2`; backticked-value fixed in `66169fe8d`; embedded/HTML fixed in `72ba497ce`.
- All threads replied to and resolved; final `review-gate` on `72ba497ce`: `merge_allowed: true`, `unresolved_review_threads: 0`, `review_body_findings_total: 0`.

## Reviewers

- **CodeRabbit** (required, quota-limited, review-complete-after-handling): triggered 12:58:58Z, refused on rate limit with no qualifying review; waited the 90-minute window, re-triggered 14:30:05Z, reviewed 14:38:03Z. Subsequent heads were reviewed; every finding handled. The review-complete exemption covered the later heads.
- **Sourcery** (optional): triggered 12:59:08Z and re-triggered after later pushes; reviewed each time; every finding fixed or declined with a reason.

Guard: present.

## Operator questions

none asked.

## Rule check

- Guard `present`; guard log for this session records two refusals, both immediately corrected: R2 (a `cp` of a test file into the base worktree — replaced with file-tool edits) and R5 (a mistyped `execute-tool` — retried as `execute-script.py`). No shell file operations otherwise; the base worktree was removed with `git worktree remove` per section 7.
- Spec read: `spec_source: ledger_worktree`, no `spec_differ`.
- `executor-skew`: `not_applicable` (source checkout; answered and recorded, not asked).
- Model/effort switches: none. Restarts: none. Killed sub-agents: none.
- One read of the tool's own output cache outside the repo root, to inspect the body of a hidden review thread; it contained no credentials or configuration.

## Build server

Setup preflight `ready`. Every build resolved to `daemon_longpoll`; no `in_process_fallback`. One bound expiry: the full `verify` at `a8b5a5f8b` hit `timeout_used_seconds: 1245` (`timeout_source: explicit`); per the contract the split form (`quality-gate` + `module-tests`) was run instead, green. No launch-fault retry; no `killed` job. No `runtime_stamp_reason`.

## Residue

Declined review findings recorded as follow-up candidates: present-log emit-record semantics, concurrent `next` reservation, malformed-row validation in ledger assembly, soft-wrapped `Depends`/`on` labels, HTML-commented examples, multi-line code spans, archived-row population in the absent-log hedge, doc duplication between SKILL.md and orchestrate.md, and a plan-spec template clarification. The `test_orchestrator_corpus.py` test-surface addition is intentional.
