# PLAN-LB-226: A quality gate that activates a Maven profile counts as the gate

epic: live-blockers
workstream: WS-02

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-226.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

In a Maven project whose quality gate is `verify -Ppre-commit`, `mark-step-done` refuses the build-gated step with
`build_verdict_no_gate_arm` although the gate ran green on the current tree. The shared row reader treats every flag it does
not know as unreadable, so the row has no arm. The operator then records an override or the plan pays for a second whole-tree
build. Source: `lessons-routing-134`.

## Deliverables

1. Read a build row whose only unknown flags activate a Maven profile, when the row itself says it ran the gate. The proof is
   the canonical the caller declared on the dispatch (`--canonical quality-gate`), which the row keeps in its recorded
   arguments; without that declaration the row stays unreadable. The fix is in `parse_row_scope`, the one reader both the
   build-verdict tie and the push freshness check use, so both agree on the row. Settle at outline what the readable row
   reports as its canonical, and keep two rows with different profiles different arms wherever the tie compares arms.
   Consumer-visible fields with one criterion each: the canonical, the scope tokens, the verdict code of `mark-step-done`
   and the freshness answer. The edges are `-Ppre-commit`, `-P pre-commit`, `--activate-profiles pre-commit` (read), the
   same row without a declared canonical (unreadable), with a declared canonical that is not a gate (not a gate row), with
   `-pl module` beside the profile (scoped, never whole-tree), with `-Dtest=…` or any other `-D` (unreadable), a deactivated
   profile (`-P !x`; settle at outline, unreadable unless shown harmless) and a non-Maven row (unchanged).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Prove it at the consumer. Tests through `mark-step-done` show that a green whole-tree `verify -Ppre-commit` row on the
   current tree satisfies the tie, a red one refuses with the red verdict and not with a missing arm, and a later plain
   `verify` success does not clear a red profile row. That last behaviour is the operator's 2026-12-16 fail-closed decision,
   shipped with PLAN-LB-219; a test that pins it is kept, and rewritten only where the row became readable, with the reason
   stated.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester

Done when: A green whole-tree `verify -Ppre-commit` row that declares the quality gate satisfies the build-verdict tie on the current tree and is adequate for the push freshness check; the same row without the declaration, with `-Dtest=...`, or with a module selector does not count as a whole-tree gate; a red profile row refuses with its own verdict and is not cleared by a success of a different arm; every row the reader reads today is read the same way; each edge has a test, each test of a changed behaviour fails without the change, and each has a matched control that differs in the one variable (a control and a pin of unchanged behaviour pass before the change too).

## Standing Constraints

- **No code review on this plan (operator instruction for this batch: "They all are to be run without code-review, so
  each pr needs the skip-bot-review").** The pull request is created with `--label skip-bot-review` in the `ci pr create`
  call itself, after `ci repo label ensure --label skip-bot-review`. The run triggers no reviewer, by comment or
  otherwise, waits for none, and starts no quota or stall recovery. The required-reviewer list is empty for this plan:
  `review-gate` is called WITHOUT `--required-reviewer`, and a missing bot review is not a gap and not a reason to ask.
  Everything else of the merge gate stays: the build gate, green required checks, the lane's own self-review, and
  `review-gate` reporting `merge_allowed: true`. A comment that a bot or a person posts anyway is handled as usual.
- `-P` and `-D` do not become neutral flags. A flag that may narrow a run keeps the row unreadable, and unreadable is never
  whole-tree (ADR-019).
- `_cmd_mark_step.py` is not changed: it reads the arm through `parse_row_scope`. If the outline shows the fix cannot
  stay in the reader, stop and report it.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: a flag outside the two flag tables makes the whole row unreadable — read at
  `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py` § `parse_row_scope` (the
  `arity is None` branch) and § `_SCOPE_FLAGS` / `_SCOPE_NEUTRAL_FLAGS`.
  - verdict: corroborated | checked_at: 41260903e | by: live-blockers/cleanup | rescoped: n/a | evidence: parse_row_scope returns None in the arity is None branch; -P is in neither flag table; file unchanged since staging
- OBSERVED: the tie's arm is `parse_row_scope(...).canonical`, and `build_verdict_no_gate_arm` is returned when no row has a
  gate arm — read at `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py` § `_build_row_arm`
  (`:593-604`) and `:1015-1028`.
  - verdict: corroborated | checked_at: 41260903e | by: live-blockers/cleanup | rescoped: n/a | evidence: _build_row_arm now at _cmd_mark_step.py:600-611 and the refusal at :1021-1026 after PLAN-LB-223 shifted the lines; the logic is unchanged
- OBSERVED: a ledger build row keeps the executor's whole argument string (`args`) beside the single `--command-args` value,
  and has no field for the canonical — read at
  `marketplace/bundles/plan-marshall/skills/manage-change-ledger/scripts/_ledger_core.py` § `build_record`.
  - verdict: corroborated | checked_at: 41260903e | by: live-blockers/cleanup | rescoped: n/a | evidence: build_record at _ledger_core.py:268-328 keeps args, command and command_args and has no canonical parameter
- HYPOTHESIS: the gate's resolved Maven command carries `--canonical quality-gate`, so the declaration is in `args` —
  confirm/refute with `architecture resolve` on a Maven fixture and at
  `marketplace/bundles/plan-marshall/skills/manage-architecture/scripts/_cmd_client_query.py` (verify-at-outline). If it does
  not, use the other route the sender names: accept the row only when it equals the command the architecture resolves for the
  gate.
  - verdict: corroborated | checked_at: 41260903e | by: live-blockers/cleanup | rescoped: n/a | evidence: _cmd_client_query.py:877-920 states that the builder appends --canonical NAME to every stored command string, so a caller running the resolved command has it in args; by reading, not run on a Maven fixture
- HYPOTHESIS: the supersede comparison for a readable row does not look at the profile, so making the row readable could let a
  plain `verify` clear a red profile row — confirm/refute at `_cmd_mark_step.py` § the same-arm comparison
  (verify-at-outline).
  - verdict: corroborated | checked_at: 41260903e | by: live-blockers/cleanup | rescoped: n/a | evidence: _build_row_identity at _cmd_mark_step.py:818-821 is canonical, scope and goals with no profile, so a readable row reported as plain verify could be cleared by a plain verify
- Verify-first clause: reproduce the refusal over a green profile row with a failing test before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_freshness_notation_crosscheck.py`
- OBSERVED: `test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py`
- OBSERVED: `test/plan-marshall/manage-status/test_mark_step_done_build_verdict_unreadable.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none
- Adjacent to: PLAN-LB-221
  (`manage-tasks/SKILL.md`); the reader's contract is documented in its own docstrings, which this plan updates.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-226-gate-row-with-a-maven-profile-is-readable.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
