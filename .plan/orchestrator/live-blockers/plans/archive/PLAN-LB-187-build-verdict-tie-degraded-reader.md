# PLAN-LB-187: Close the degraded-reader gap and the residue the PLAN-LB-186 landing left in the build-verdict tie

epic: live-blockers
workstream: WS-05

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-187-build-verdict-tie-degraded-reader.md` and is queued as one row file,
> `queue/PLAN-LB-187.json`, in the epic ledger (`lane=runbook`).
> The orchestrator EMITS the command below; it never launches the plan inline.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no
> brief, so every per-plan carry is authored here and nowhere else.
> See `persona-plan-orchestrator/standards/orchestration-model.md` for the tier and
> hand-off contract.

## Objective

PLAN-LB-186 (#2082) tied a gate row to its module scope and bound the override answer to the refusal it
answered, but the read of its merged code (`landings/PLAN-LB-186.md`) found one gap that still admits a
`done` or `skipped` over a red build and several smaller ones on the same functions. In the degraded
shape (a ledger with no whole-tree gate row anywhere) the newest scoped row decides across scopes, so one
bundle's green stands for another bundle's red. This plan closes that gap, the unknown-tree comparison in
the override binding, the two readers' disagreement about which rows count, and the documents and tests
that state or pin them wrongly.

## Deliverables

Five deliverables, inside the 12-deliverable bundling authorization of 2026-10-08; no split is needed.
Each deliverable that fixes a defect carries a test that is red against the unmodified source and green
after the change.

1. **In the degraded shape every scope's newest row must be green (PLAN-LB-186 landing, L3-1).** Where the
   ledger holds no whole-tree gate row, `_is_gate_evidence` admits every scoped gate row and
   `matching[-1]` decides, so rows `quality-gate bundle-a` red then `quality-gate bundle-b` green at one
   tree admit `done` and `skipped`. Make the degraded reader read the newest row of EACH distinct scope at
   the tree and require every one to be a readable success, so a scoped green speaks for its own scope
   only. A row whose scope cannot be read blocks, because an unread scope asserts no blast radius. Record
   in the plan's Decisions which of the two readings the outline chose for a rerun that follows a red at
   the SAME scope (the newer row of that scope decides, which is the expected rerun shape) and state it in
   `manage-status/SKILL.md`, replacing the sentence that says the newest row at the tree decides across
   scopes.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: in a ledger with no whole-tree gate row, rows `quality-gate bundle-a` red then
     `quality-gate bundle-b` green at tree T refuse `mark-step-done --outcome done` and `--outcome skipped`
     (fails at `77b2b6d25`, the new behaviour); a red then a green rerun of the SAME scope plus a green of
     another scope still admits (holds at `77b2b6d25`); a ledger holding one whole-tree gate row anywhere
     keeps reading the whole-tree row only (holds at `77b2b6d25`).
2. **An unknown tree is never the same tree (PLAN-LB-186 landing, L3-2).** `_override_provenance` stamps
   `consumed = {refused, worktree_sha}` with `None` when the tree could not be read, and a later override
   with the same code compares `None == None` as the same tree, so one answer admits completions at any
   number of later trees while the tree stays unresolvable. Treat a missing tree on either side as no
   match, and decide at outline how an identical replay (the step entry unchanged) is still recognised
   before the comparison so the idempotent re-call contract survives; state the decision in
   `manage-status/SKILL.md` § "A recorded answer is spent by the refusal it answered". Companion minor on
   the same function: every waivable refusal that can return `worktree_sha: None` (the ledger-unreadable,
   verdict-absent, no-gate-arm and gate-set-unreadable paths when the tree is unresolved) is listed as such
   in the error-code table, replacing the sentence that says every one but `build_worktree_sha_unresolvable`
   carries its tree.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: an answer consumed on a refusal that recorded no tree does not admit a second override on
     the same code while the tree is unresolvable at both calls (fails at `77b2b6d25`); an identical replay
     of the first admission still reports `changed: false` (holds at `77b2b6d25`).
3. **One rule decides which rows count, at first completion and at the re-stamp (PLAN-LB-186 landing, L3-3
   and L3-4).** The ordinary reader inspects only the newest row at the tree, so a scoped red between a
   whole-tree green and a newer narrower green is hidden. The re-stamp takes any non-green own row after
   its newest whole-tree gate row, even one a later green of the same arm and scope superseded, so it
   refuses where first completion over the same facts admits. Give both one predicate: a row is
   superseded only by a LATER row of the same arm and scope, and every row not superseded must be a
   readable success. Delete the comment at the unreadable-arm branch that says first completion refuses
   what it admits, and rewrite the two comments that narrate the old behaviour as current-state rules.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: rows at T of `quality-gate` green (whole tree), `quality-gate plan-marshall` red, then
     `module-tests` green refuse first completion (fails at `77b2b6d25`); own rows after the gate row of
     `module-tests` red then `module-tests` green admit the re-stamp and first completion alike (fails at
     `77b2b6d25` for the re-stamp only, holds for first completion); a readable `success` row with an
     unreadable arm still vouches for itself (holds at `77b2b6d25`).
4. **The refusal list and the pins say what the code does (PLAN-LB-186 landing, layer 2).** The re-stamp
   refusal list in `phase-6-finalize/SKILL.md` omits `build_gate_set_unreadable`, which `mark-step-done`
   returns before any row is judged; add it, and pin the list against the error-code table of
   `manage-status/SKILL.md` so a code added to one cannot be missing from the other. The
   fresh-answer test writes its answer through the fixture, so `halt answer`, the production path that
   replaces the answer wholesale and clears `consumed`, is never run: drive it through `cmd_halt_answer`.
   Add the three missing tests: the same tree with a different refusal code, an identical replay over an
   existing consumption, and (with deliverable 1) two scoped bundles in the degraded shape.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: module-tester
   - Done-when: the refusal list names `build_gate_set_unreadable` and a test fails when a code of the
     table is missing from the list (fails at `77b2b6d25`); the fresh-answer test runs `cmd_halt_answer` and
     asserts the consumption mark is gone (holds at `77b2b6d25` as a control, passing there too).
5. **The documents state the decided rules once (PLAN-LB-186 landing, conformance).** `manage-status/SKILL.md`
   carries the one-scope-one-newest-row rule of deliverable 1, the unknown-tree rule of deliverable 2 and
   the supersession rule of deliverable 3 in the places that now say otherwise (the "Which scopes a green
   row speaks for" paragraph, the error-code table's tree sentence, the re-anchor paragraph), and
   `phase-6-finalize/SKILL.md` and `pre-push-quality-gate.md` cross-reference it instead of restating.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
   - Done-when: no document states that the newest row at the tree decides across scopes or that every
     refusal but one carries its tree (fails at `77b2b6d25`); each rule is stated in one place and the
     other documents link to it (holds at `77b2b6d25`).

## Standing Constraints

- **Not in scope: the trust-model residual.** A leaf can itself call `halt answer`, so a recorded answer
  is not proof that an operator gave it, and a second `halt answer` replaces the answer and clears the
  consumption mark. A fix needs a way to tell an operator's answer from an agent's, which this repository
  has no mechanism for; the plan neither builds one nor hides the gap. If the outline finds an existing
  mechanism in the halt seam it reports it to the operator and does not wire it in.
- **Not in scope: the concurrent status write.** The consumed mark and the step entry commit in one
  `write_status`, but a writer that read the plan before the stamp and commits after can drop the mark. A
  fix needs a single-owner redesign of the halt store. Whether `metadata.halts` is a protected key of
  `write_status` (`_status_core.py:252-264`) is the one fact to settle first; report it, do not redesign.
- Not in scope, so that a reader does not re-derive it: the PLAN-LB-184 minors on other files
  (`ci_complete_precondition.py`, `ci_verify.py`, `runbook_lane.py`, `build_server.py`), the
  `orchestration-model.md` contradiction (PLAN-LB-188 carries it), and the shared scope reader
  `parse_row_scope` in `manage-tasks/scripts/_freshness_crosscheck.py`, which belongs to the push
  freshness gate: the plan reads it and does not edit it.
- Companion minors ride only in files a deliverable already edits (operator ruling 2026-11-12).
- Every fix is test-first: the new test is shown red against the unmodified source before the change.
- Documentation follows the repository standards: no version history, no timestamps, cross-references over
  duplication.
- Review-bot handling follows the standing runbook-lane rules: CodeRabbit is the required reviewer and is
  never moved to optional to clear the gate.

## Claim Labels

- OBSERVED: in the degraded shape `_is_gate_evidence` admits every scoped gate row and `row = matching[-1]`
  decides, so a scoped green after another scope's red is admitted — re-read 2026-12-01 at
  `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py:766-779`, `:914`, `:970-974`, `:993-1023`.
- OBSERVED: the consumption comparison treats `None == None` as the same tree and the stamp writes `None`
  when the tree is unresolved — re-read 2026-12-01 at `_cmd_mark_step.py:1207-1211`, `:1234`.
- OBSERVED: with a whole-tree gate row in the ledger only the newest tree row is inspected for an
  unreadable arm (`:970-973`), and the re-stamp's offending search takes any later non-green own row
  without regard to a superseding green (`:870-877`) — re-read 2026-12-01.
- OBSERVED: the comment at `:885-888` says the first-completion path refuses an unreadable-arm success,
  while `_build_row_conceals_a_red` admits a readable success with an unreadable arm
  (`:599-611`, `:970-974`) — re-read 2026-12-01.
- OBSERVED: `phase-6-finalize/SKILL.md:1424-1441` omits `build_gate_set_unreadable`, and the refusal is
  returned at `_cmd_mark_step.py:1789-1809` — re-read 2026-12-01.
- OBSERVED: `halt answer` replaces the answer dict at `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_halt.py:427` with no already-answered check
  (`:340-427`), and the fresh-answer test writes its answer through the fixture
  (`test/plan-marshall/manage-status/_mark_step_done_fixtures.py:96-125`, `test_mark_step_done_build_verdict.py:412-436`) — re-read 2026-12-01.
- HYPOTHESIS: the re-stamp path is reachable with `gated_steps is None`, so `build_gate_set_unreadable`
  can be a re-stamp refusal — confirm/refute at `_cmd_mark_step.py` § the block above `:1780` (verify-at-outline; the leaf's reading, not re-read above `:1780`).
- HYPOTHESIS: the test module's docstring at `test_mark_step_done_build_verdict.py:1352-1357` and the
  comment at `:1429` repeat the false first-completion claim — confirm/refute at those lines (verify-at-outline; the leaf's cites).
- HYPOTHESIS: three further tests are missing (same tree with another code, an identical replay over an
  existing consumption, two scoped bundles in the degraded shape) — confirm/refute by reading
  `test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py` (verify-at-outline; the leaf's reading).
- Verify-first clause: the HYPOTHESIS claims are settled by the outline against the implementing source
  before it scopes; a refuted claim re-scopes the deliverable it governs.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py`:766 — gate-evidence selection, re-stamp, override provenance
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md`:475 — scope paragraph, error-code table, answer-consumption paragraph
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md`:1424 — re-stamp refusal list
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/pre-push-quality-gate.md`:349 — the fallback paragraph, only if it restates a rule this plan changes (verify-at-outline)
- OBSERVED: `test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py` — the build-verdict tests
- OBSERVED: `test/plan-marshall/manage-status/_mark_step_done_fixtures.py`:96 — the answer fixture, for the production-path answer

## Dependencies and Sequencing

- Depends on: PLAN-LB-186 landed (#2082) — met.
- Overlaps with: none. PLAN-LB-188 edits `plan-orchestrator`, `persona-plan-orchestrator` and
  `test/plan-marshall/plan-orchestrator/`; no path is shared, so the two run together.
- Adjacent to: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py`
  (the freshness gate's reader, read and not edited) and `_cmd_halt.py` (read; edited only if the outline
  finds the answer binding needs a field there).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-187-build-verdict-tie-degraded-reader.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
