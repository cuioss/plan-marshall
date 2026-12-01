# PLAN-LB-186: Close the two gaps the build-verdict tie still has

epic: live-blockers
workstream: WS-05

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-186-build-verdict-tie-residue.md` and is queued as one row file,
> `queue/PLAN-LB-186.json`, in the epic ledger (`lane=runbook`).
> The orchestrator EMITS the command below; it never launches the plan inline.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no
> brief, so every per-plan carry is authored here and nowhere else.
> See `persona-plan-orchestrator/standards/orchestration-model.md` for the tier and
> hand-off contract.

## Objective

PLAN-LB-184 (#2077) tied `mark-step-done` to the build gate's own verdict, but the read of its merged
code (`landings/PLAN-LB-184.md`, Layer 3) found two gaps that still admit a `done` or `skipped` over a
red build. First, the gate row is matched on the tree hash and the arm only, so a green module-scoped
`quality-gate` run can speak for a red whole-tree one at the same tree. Second, `--build-verdict-override`
is admitted on any recorded halt answer, without checking that the answer was given for the refusal,
the tree and the time it is now used for. This plan closes both, with the two companion minors on the same
functions.

## Deliverables

Three deliverables, inside the 12-deliverable bundling authorization of 2026-10-08; no split is needed.
Each deliverable that fixes a defect carries a test that is red against the unmodified source and green
after the change.

1. **Module scope is part of the gate row's identity (PLAN-LB-184 landing, L3-1).** `_build_row_arm`
   reads the row's `canonical` only, so `mark-step-done` treats `quality-gate plan-marshall` (one bundle)
   and `quality-gate` (the whole tree) as one arm. A whole-tree gate row that is red at tree T, followed
   by a module-scoped run that is green at T, is admitted. Make the module scope part of what a gate row
   is, so a scoped green cannot speak for an unscoped red. Which scopes a green row may speak for (a
   whole-tree row for itself and for no narrower scope; a scoped row for the same scope only, or for
   none) is decided at outline against the freshness gate's own reading, and recorded in the Decisions
   the plan reports. Companion minor on a document this deliverable edits: the `manage-status/SKILL.md`
   sentence that says the record carries "no signal" where a `kind=change` row names the step.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: a ledger holding this plan's whole-tree `quality-gate` row red at tree T and then a
     module-scoped `quality-gate` row green at T refuses `mark-step-done --outcome done` and
     `--outcome skipped`; a green whole-tree row at T still admits; the scoped-green-after-red test is
     red against the source at `be59e6a75` and green after.
2. **The re-stamp reads this plan's newest observation across arms (PLAN-LB-184 landing, L3-3).** The
   item-5f re-anchor reads only this plan's newest GATE-ARM row, so a newer red narrower-arm row of the
   same plan at an earlier tree is ignored, while the first-completion path refuses on exactly that
   state. A test, `test_the_restamp_ignores_this_plans_newest_narrower_arm_row`, pins the present
   behaviour. Settle first whether that pin is deliberate (its docstring and the 184 commit that added it
   say); if it is, the plan records the behaviour as not a defect and corrects only the documents; if it
   is not, the re-stamp reads the newest own observation across the readable arms and the pin is rewritten
   with the reason. Companion minor on a document this deliverable edits: the re-stamp refusal list in
   `phase-6-finalize/SKILL.md` omits `build_verdict_no_own_gate_row` and `build_verdict_no_gate_arm`.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: either a re-stamp over this plan's newer red narrower-arm row is refused (test red
     against `be59e6a75`, green after, the old pin replaced) or the plan records that the pin is
     deliberate with its evidence and the refusal list names every code the re-stamp can return.
3. **The override answer is bound to what it answered (PLAN-LB-184 landing, L3-2).** `_override_provenance`
   reads `answer.selected` of the step's halt record and compares it to the closed override labels;
   `answered_at` is recorded and never compared, and nothing clears an answered halt. An answer given
   for a red build at tree X therefore admits the override again at a later red tree Y with no failed
   outcome recorded between. Bind the answer to the refusal it answered: the plan decides at outline the
   binding (the tree the override was offered for carried in the halt record and compared; or the answer
   consumed by the first override it admits; or both) and states why in the landing. Companion minor on a
   function this deliverable edits: the in-code comment near `_cmd_mark_step.py:1460` still describes the
   retired provenance ("the same operator-answer provenance the merge-authorization grant requires").
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: an override answer recorded for a refusal at tree X does not admit an override at a
     different tree Y, and (if the plan chooses consumption) a second override on the same answer is
     refused; a fresh answer for the new refusal still admits; each is red against the source at
     `be59e6a75` and green after.

## Standing Constraints

- **Not in scope: the trust-model residual.** The lane's own landing records that a leaf can itself call
  `halt answer`, so a recorded answer is not proof that an operator gave it. A fix needs a way to tell an
  operator's answer from an agent's, which this repository has no mechanism for; the plan neither builds
  one nor hides the gap. If the outline finds an existing mechanism in the halt seam, it reports it to the
  operator and does not wire it in; the decision is the operator's.
- Not in scope, so that a reader does not re-derive it: the minors of the PLAN-LB-184 landing on
  `orchestrator.py`, `ci_complete_precondition.py`, `ci_verify.py`, `runbook_lane.py` and `build_server.py`
  (other files; they ride the next plan on each), the `orchestration-model.md:565` and `:154-155`
  contradiction, and the D3 test-strength finding. The shared scope reader `parse_row_scope` lives in
  `manage-tasks/scripts/_freshness_crosscheck.py` and belongs to the push freshness gate: the plan reads
  it and does not edit it; a change it would need there is reported, not made.
- Companion minors ride only in files a deliverable already edits (operator ruling 2026-11-12).
- Every fix is test-first: the new test is shown red against the unmodified source before the change.
- Documentation follows the repository standards: AsciiDoc where the file is AsciiDoc, no version
  history, no timestamps, cross-references over duplication.
- Review-bot handling follows the standing runbook-lane rules: CodeRabbit is the required reviewer and
  is never moved to optional to clear the gate.

## Claim Labels

- OBSERVED: the gate-arm match keeps only `parse_row_scope(entry).canonical` and compares rows by tree hash
  and that arm — re-read 2026-12-01 at `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py:526-537`, `:637`, `:664`.
- HYPOTHESIS: the scope reader's result carries the module scope as a field beside `canonical`, so the match
  can include it without a second parser — confirm/refute at `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py` § `parse_row_scope` (verify-at-outline).
- HYPOTHESIS: `pre-push-quality-gate` records per-bundle `quality-gate` rows, which is how a scoped green
  row at the same tree arises — confirm/refute at `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/pre-push-quality-gate.md` and `_cmd_mark_step.py:637-664` (verify-at-outline; the leaf's reading, not re-read).
- OBSERVED: the re-stamp reads only this plan's gate-arm rows and takes the newest — re-read 2026-12-01 at `_cmd_mark_step.py:670-689`.
- HYPOTHESIS: the test pinning the re-stamp's ignoring of a newer narrower-arm row is deliberate — confirm/refute at `test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py` § `test_the_restamp_ignores_this_plans_newest_narrower_arm_row` (verify-at-outline).
- OBSERVED: `_override_provenance` compares `answer.selected` to the closed labels and does not read
  `answered_at` or the tree — re-read 2026-12-01 at `_cmd_mark_step.py:857-968`.
- HYPOTHESIS: nothing clears an answered halt except a later halt record or `mark-step-done --outcome failed` —
  confirm/refute at `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_halt.py` § `record_halt`, `answer` (verify-at-outline; the module docstring says a new record replaces the previous one).
- OBSERVED: the halt record carries `recorded_at` and `answer.answered_at`, and no tree hash — read at
  `_cmd_halt.py:17-26` (module docstring).
- HYPOTHESIS: the stale comment is at `_cmd_mark_step.py:1460` and the two documents' sentences are at `manage-status/SKILL.md:501` and `phase-6-finalize/SKILL.md:1424` — confirm/refute by reading those lines (verify-at-outline; the leaf's cites at `be59e6a75`).
- Verify-first clause: the HYPOTHESIS claims are settled by the outline against the implementing source
  before it scopes; a refuted claim re-scopes the deliverable it governs, and deliverable 2 may end as a
  documentation-only change.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py`:637 — gate-arm match, re-stamp, override provenance
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_halt.py` — halt record, only if the answer binding needs a field on it (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md`:501 — build-verdict sentences (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md`:1424 — re-stamp refusal list (verify-at-outline)
- HYPOTHESIS: `test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py` — the build-verdict tests (verify-at-outline)
- HYPOTHESIS: `test/plan-marshall/manage-status/_mark_step_done_fixtures.py` — the shared fixtures, only if a halt-record fixture needs a field (verify-at-outline)

## Dependencies and Sequencing

- Depends on: PLAN-LB-184 landed (#2077) — met.
- Overlaps with: none. PLAN-LB-185 (running) edits `orchestrator.py`, the plan-orchestrator skill, `orchestration-model.md`,
  `_config_defaults.py` and `test/plan-marshall/plan-orchestrator/`; no path is shared, so the two run together.
- Adjacent to: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py` (the freshness
  gate's reader, read and not edited) and the other PLAN-LB-184 minors named in Standing Constraints.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-186-build-verdict-tie-residue.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
