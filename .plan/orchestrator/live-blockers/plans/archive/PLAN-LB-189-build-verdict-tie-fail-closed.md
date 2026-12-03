# PLAN-LB-189: Close the fail-open edges the PLAN-LB-187 landing left in the build-verdict tie

epic: live-blockers
workstream: WS-05

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-189-build-verdict-tie-fail-closed.md` and is queued as one row file,
> `queue/PLAN-LB-189.json`, in the epic ledger (`lane=runbook`).
> The orchestrator EMITS the command below; it never launches the plan inline.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no
> brief, so every per-plan carry is authored here and nowhere else.
> See `persona-plan-orchestrator/standards/orchestration-model.md` for the tier and
> hand-off contract.

## Objective

PLAN-LB-187 (#2086) made the build-verdict tie read every arm and scope at the tree and put the
supersession rule in one predicate. The read of its merged code (`landings/PLAN-LB-187.md`) found two
layer-3 majors that still admit `done` or an anchor move over a red build: an unreadable row is superseded
by ANY later row, and the degraded re-stamp reads only the newest scoped gate row. It also found seven
minors on the same file and its documents, and test gaps behind both majors. This plan closes the two
majors fail-closed, folds the minors that ride in the files it edits, and makes the two readers answer the
same question over the same rows.

## Deliverables

Four deliverables, inside the 12-deliverable bundling authorization of 2026-10-08; no split is needed.
Every deliverable that fixes a defect carries a test that is red against the unmodified source and green
after the change.

1. **An unreadable build row is never cleared by a row that cannot cover it (PLAN-LB-187 landing, L3-1,
   L3-3 and L3-4).** `_unsuperseded_indexes` supersedes an unreadable row by any later row, so a narrower
   green (`module-tests bundle-a`) after an unreadable red clears it and `done` is admitted over a red build
   of unknown arm, possibly the whole-tree gate. The decided rule: an unreadable row is superseded only by
   a later READABLE success whose arm covers the whole tree, or by an operator override; a narrower or
   unknown-arm row never clears it. An old unparseable row therefore stays visible instead of silently
   vanishing, and the tree stays recoverable through the override path. The degraded branch of first
   completion (`_unsuperseded_failure(..., degraded=True)`) blocks on any unreadable row by a rule stricter
   than this one, and the docstring says otherwise: both readers apply the one rule and the docstring states
   it. Companion minor on the same predicate: rows of different goal sets or tools that share one identity
   (`clean test` then `clean compile`, both `('clean', ())`) supersede each other; settle at outline whether
   that is reachable through the way the tools record `command_args`, and fix it or record the evidence.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
   - Done-when: with rows at one tree `quality-gate` success, an unreadable row, then `module-tests bundle-a`
     success, `done` and `skipped` are refused (fails at `3a78f5c21`); a later readable whole-tree success
     after the unreadable row admits (holds at `3a78f5c21`); a stray old unreadable row in a degraded-shape
     project is judged by the same rule as in the ordinary reader (fails at `3a78f5c21`); the ordinary green
     path and the override path keep working (holds at `3a78f5c21`).
2. **The degraded re-stamp reads what first completion reads (PLAN-LB-187 landing, L3-2 and L3-9).** With no
   whole-tree gate row anywhere in the ledger, the re-stamp takes the newest scoped gate row as `gate_index`
   and inspects only the rows after it, so an earlier bundle's red (`quality-gate bundle-a` error, then
   `quality-gate bundle-b` success) is never read and the anchor move is admitted with no override, while
   first completion refuses the same facts. The re-stamp reads every arm and scope's newest row at the
   tree, through the same reader first completion uses, so "one predicate" holds for the row set and not
   only for supersession. Companion minor in the same function: the inline idempotency comparison repeats
   `_completion_is_unchanged` field by field instead of calling it, so the replay exception and the
   `changed: false` path can drift.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
   - Done-when: an already-done record with no whole-tree gate row, own rows `quality-gate bundle-a` error
     then `quality-gate bundle-b` success at an earlier tree and none at the current one, refuses the anchor
     move without an override (fails at `3a78f5c21`); first completion and the re-stamp return the same
     refusal for the same ledger (fails at `3a78f5c21`); one comparison function decides `changed: false` and
     the replay exception (fails at `3a78f5c21` for a field added to one comparison only); the
     whole-tree-row re-stamp reading is unchanged (holds at `3a78f5c21`).
3. **The tests can fail (PLAN-LB-187 landing, layer 2).** No test pins an unreadable red superseded by a
   narrower non-gate green; the degraded unreadable test uses `status='error'` only, so the D1-mandated
   behaviour for an unreadable SUCCESS has none; no test covers a degraded re-stamp across scopes;
   `_answer_via_production` builds a `Namespace` by hand where the project's test rule asks for the real
   parser; and the build-verdict test module has passed 1900 lines with repeated literals. Add the missing
   cases in a new module rather than the long one, give the fixture the real parser, and remove the repeated
   literals from the cases this plan touches.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester
   - Done-when: each new test is red against the unmodified source and green after deliverables 1 and 2
     (fails at `3a78f5c21`); the fixture's answer helper parses through the production parser (fails at
     `3a78f5c21`); the pre-existing tests are unchanged in outcome (holds at `3a78f5c21`).
4. **The comments and documents state the rule once and as it is (PLAN-LB-187 landing, L3-5, L3-7, L3-8 and
   conformance).** The comment at `_cmd_mark_step.py` that says "the change-ledger's LAST build row for the
   CURRENT tree" still describes the newest-row rule; two documents say "whole-tree gate row" where the code
   reads gate-evidence rows (scoped in the degraded shape); comments and docstrings narrate the old
   behaviour ("Reading only matching[-1] hid…", "no longer admits") against the current-state standard; and
   `phase-6-finalize/SKILL.md` and `pre-push-quality-gate.md` restate the decided rule beside the link to
   `manage-status/SKILL.md`, which states it in four places itself. State the rule once in
   `manage-status/SKILL.md`, cross-reference it everywhere else, and rewrite the comments in current-state
   wording.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
   - Done-when: no changed file narrates a previous behaviour (holds at `3a78f5c21` for the untouched files);
     the two documents name gate-evidence rows and link instead of restating (fails at `3a78f5c21`); the
     existing doc-conformance pin still passes and a pin for the single statement exists (fails at
     `3a78f5c21`).

## Standing Constraints

- **Fail closed.** An input the reader could not read never produces a clean verdict (ADR-019). A rule that
  clears an unread row must name what it proved about it.
- **The override path stays.** No deliverable removes or weakens the operator override, and its consumption
  comparison (`_completion_is_unchanged` and the replay exception, reached through `:1274-1290`) is read, not
  rewritten, beyond making one function decide it.
- Not in scope, so that a reader does not re-derive it: the trust-model residual and the concurrent status
  write; the PLAN-LB-184 minors on `ci_complete_precondition.py`, `ci_verify.py`, `runbook_lane.py` and
  `build_server.py`; the relocation detector (PLAN-LB-190).
- Companion minors ride only in files a deliverable already edits (operator ruling 2026-11-12).
- Every fix is test-first: the new test is shown red against the unmodified source before the change.
- Documentation follows the repository standards: no version history, no timestamps, cross-references over
  duplication.
- Review-bot handling follows the standing runbook-lane rules: CodeRabbit is the required reviewer and is
  never moved to optional to clear the gate.

## Claim Labels

- OBSERVED: an unreadable row is superseded by any later row — re-read 2026-12-02 at
  `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py:630-640`; the docstring states it as a choice (an old
  unparseable row must not make a tree permanently unwritable).
- OBSERVED: the re-stamp takes `gate_index` from the newest scoped gate row when no whole-tree gate row
  exists and inspects only the rows after it — re-read 2026-12-02 at `_cmd_mark_step.py:891-892`, `:911`,
  `:943-947`.
- OBSERVED: first completion reads every arm and scope's newest row at the tree — re-read 2026-12-02 at
  `_cmd_mark_step.py:991-992`; the degraded branch blocks on any unreadable row at `:661-667`.
- OBSERVED: the inline idempotency comparison repeats `_completion_is_unchanged` field by field — re-read
  2026-12-02 at `_cmd_mark_step.py:2041-2048` against `:1070-1098`.
- OBSERVED: the comment at `_cmd_mark_step.py:1796-1798` still describes the newest-row rule — re-read
  2026-12-02.
- HYPOTHESIS: a real build tool can record a row `parse_row_scope` returns `None` for, so L3-1 is reachable
  outside a constructed ledger — confirm/refute at `_cmd_mark_step.py` § `parse_row_scope` and the
  `command_args` the build wrappers record (verify-at-outline; the leaf named `quality-gate --fix`, not
  re-run).
  - verdict: corroborated | checked_at: f3892e1da6aa79b6618e7c153373c249a9433a25 | by: live-blockers/analyze | rescoped: n/a | evidence: _freshness_crosscheck.py:852-854 parse_row_scope returns None for an unknown flag; -Ppre-commit is outside _SCOPE_FLAGS, so a Maven verify -Ppre-commit row is unreadable
- HYPOTHESIS: two rows of different goal sets or tools can share one supersession identity — confirm/refute at
  `_cmd_mark_step.py:605` and `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py` § the identity helper (verify-at-outline; the leaf cited `:900`, not re-read).
  - verdict: corroborated | checked_at: f3892e1da6aa79b6618e7c153373c249a9433a25 | by: live-blockers/analyze | rescoped: n/a | evidence: _cmd_mark_step.py:598-613 _build_row_identity; at base parse_row_scope dropped goal positionals so clean test and clean compile both read as ('clean',()). The identity helper lives in _cmd_mark_step.py, not in _freshness_crosscheck.py as the claim named
- HYPOTHESIS: the operator override clears a tree an unreadable row would otherwise leave unwritable — confirm/refute
  at `_cmd_mark_step.py:1274-1290` (verify-at-outline; if it does not, report to the operator before
  scoping Deliverable 1).
  - verdict: corroborated | checked_at: f3892e1da6aa79b6618e7c153373c249a9433a25 | by: live-blockers/analyze | rescoped: n/a | evidence: _cmd_mark_step.py _override_provenance still waives a build_verdict_unreadable refusal with recorded provenance; the replay comparison at :1290 is intact
- HYPOTHESIS: `manage-status/SKILL.md:505` and `phase-6-finalize/SKILL.md:1427` carry the "whole-tree gate
  row" wording and `pre-push-quality-gate.md:542` the restatement — confirm/refute at those lines
  (verify-at-outline; the leaf's cites, not re-read).
  - verdict: corroborated | checked_at: f3892e1da6aa79b6618e7c153373c249a9433a25 | by: live-blockers/analyze | rescoped: n/a | evidence: The superseded wording sat at manage-status/SKILL.md, phase-6-finalize/SKILL.md and pre-push-quality-gate.md:542; all three are rewritten in the merge diff
- Verify-first clause: the HYPOTHESIS claims are settled by the outline against the implementing source
  before it scopes; a refuted claim re-scopes the deliverable it governs, and the override claim may end the
  plan's Deliverable 1 as a report to the operator.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py`:630 — the supersession predicate, both readers, the re-stamp
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py` — the identity helper (verify-at-outline)
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md`:505 — the one statement of the rule
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md`:1427 — restates beside the link
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/pre-push-quality-gate.md`:542 — restates beside the link
- OBSERVED: `test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py` — the long build-verdict module (read, not grown)
- OBSERVED: `test/plan-marshall/manage-status/_mark_step_done_fixtures.py`:144 — the hand-built `Namespace`
- HYPOTHESIS: `test/plan-marshall/manage-status/test_mark_step_done_build_verdict_unreadable.py` — the new module for the added cases (name settled at outline)

## Dependencies and Sequencing

- Depends on: PLAN-LB-187 landed (#2086) — met.
- Overlaps with: none. PLAN-LB-190 edits `plan-orchestrator` and its tests; no path is shared, so the two run
  together.
- Adjacent to: the PLAN-LB-186 build-verdict-tie landing (`history.md`), whose scope and answer-binding
  rules this plan reads and does not edit.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-189-build-verdict-tie-fail-closed.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
