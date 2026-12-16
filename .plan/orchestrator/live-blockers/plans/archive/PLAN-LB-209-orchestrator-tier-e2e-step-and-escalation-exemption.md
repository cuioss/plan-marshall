# PLAN-LB-209: An orchestrator-tier e2e canonical gets its own manifest step, and a pending operator question is not a no-progress error

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-209-orchestrator-tier-e2e-step-and-escalation-exemption.md` and is queued as one row file,
> `queue/PLAN-LB-209.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

Two defects in the phase-5 execution pipeline both end with a correct run recorded as a failure or a missing step. The
manifest router maps an orchestrator-tier build command by its verb alone, so a task-declared e2e canonical such as
`verify -Pe2e -pl web-e2e -am` becomes `verify:module-tests`, is de-duplicated against the module-tests step and leaves
the task: no e2e step is composed and every execute envelope blocks on a build nobody planned. Separately, the
no-progress guard reclassifies a `voluntary_checkpoint` as `error` when the leaf legitimately returns a pending
operator question, so a correct escalation is counted as a script-failure cluster and fed to the lessons signal. This
plan composes the e2e step and exempts a pending escalation the way a verification hand-back is exempt.

## Deliverables

1. Compose a step for an orchestrator-tier command the existing steps do not cover. In the manifest composer, when a
   task's verification command resolves to the orchestrator tier and carries arguments that change what it runs (an
   e2e profile, a module restriction) so the verb-only step would not run the same build, compose a matching step into
   `phase_5.verification_steps` (or one batched end-of-deliverable step), once, at a planned point; a command the
   verb-only step does cover is still de-duplicated as today. Settle at outline whether the step id is derived from the
   canonical or the profile. Consumer-visible fields with one criterion each: `phase_5.verification_steps`, the task's
   remaining verification commands, and the step id; the edges are `verify -Pe2e -pl web-e2e -am` beside a plain
   module-tests step, the same command twice across tasks, a plain `verify` (unchanged), a raw-shell command and the
   `compile` / `test-compile` carve-out (both unchanged).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Exempt a pending operator escalation from the no-progress reclassification. In the loop-exit evaluation, a return
   that carries a pending operator escalation (`escalate_ask` or any prompt-required envelope) is progress-neutral the
   way a valid `verification_handback` is, so a `voluntary_checkpoint` that holds an operator question stays
   `voluntary_checkpoint` (or the cause settled at outline) and is not counted as an error; the exemption is scoped to
   the task the return is about and never licenses a stalled neighbouring task. State it once in `execution.md` § the
   no-progress mode, and keep the logged reclassification marker and its lessons signal unchanged for a genuine stall.
   Consumer-visible fields with one criterion each: the evaluation's `classification`, `predicate_holds` and
   `classification_reason`, and the termination cause recorded by `record-dispatch-boundary`; the edges are an
   escalation beside no other stalled task, an escalation beside a genuinely stalled neighbour (still `error`), a return
   with no escalation (unchanged) and an escalation whose question is absent (not exempt).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. State both behaviours in the documents once. In `execution.md`, the exemption sentence of deliverable 2 and its
   cross-reference from the hand-back-exemption paragraph; in `manage-execution-manifest/SKILL.md`, the composed e2e
   step beside the statement of which commands stay with the task.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
4. Cover deliverables 1 and 2 with tests that fail when the behaviour is removed, each with a matched control that
   differs in the one variable: the e2e command beside module-tests and its plain-verify control; the escalation
   exemption and its no-escalation control and stalled-neighbour control; and, if a new termination cause is added, the
   closed-set assertion for the cause list. A test whose assertion the change alters is rewritten with the reason stated.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- The manifest stays deterministic for equal input; a command the composer cannot classify is kept with the task, never
  dropped.
- The no-progress reclassification of a genuine stall keeps its marker string and its lessons signal; `phase-6-finalize`
  `lessons-capture.md` and `_signal_scan.py` change in neither or in both.
- `verification_handback` keeps its exemption and its meaning; nothing in the closed termination-cause list is renamed.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: for an orchestrator-tier command the composer discards the arguments and maps the verb alone
  (`manage-execution-manifest.py:1565-1566`), appends the step once through `seen_steps` and drops the command from the
  task (`:1637-1641`), and `verify` maps to `verify:module-tests` (`_manifest_rules.py:1087-1092`) — re-read by the
  lessons sweep at `443800fc1`, not re-read at `cba678aa6`.
- OBSERVED: the reclassification predicate and its marker live in `execution.md:262-284` and `verification_handback` is
  the only prescribed-yield cause in `manage-metrics.py:121-130`; the evaluation itself is `manage-tasks loop-exit-guard`
  (`_tasks_query.py`, content sweep for `predicate_holds` at `cba678aa6`).
- OBSERVED: consumer evidence for the second defect is Audit-Notary PR #154 (TASK-1 held at step 17/18 with three owner
  questions, reclassified as error with tokens 151023), with two related reclassifications (`ui-extensibility-037`,
  `client-framework-aspects-055`); the figures are the consumers' reports and were not re-measured.
- HYPOTHESIS: a pending escalation can be recognised by the loop-exit evaluation from a flag the orchestrator passes, as
  `--verification-handback` is — confirm/refute at outline by reading `_tasks_query.py` § the `loop-exit-guard` argument
  and predicate handling and `execution.md` § the evaluating call (verify-at-outline).
- HYPOTHESIS: the e2e step needs no new canonical in the resolver vocabulary — confirm/refute at outline by reading
  `manage-execution-manifest.py` § the orchestrator-tier branch (`:1565-1641`) and `_manifest_rules.py` § the verb map
  (verify-at-outline).
  - verdict: corroborated | checked_at: 11137cc577f328bf38c1659b52cbf7095c88b410 | by: live-blockers/analyze | rescoped: n/a | evidence: manage-tasks.py:487-506 declares --operator-escalation and --operator-escalation-questions beside --verification-handback; _tasks_query.py:671-706 consumes them
- Verify-first clause: settle at outline whether a prompt-required return is its own termination cause or stays
  `voluntary_checkpoint` with an exemption flag; either keeps the closed cause list's existing members unchanged.
  - verdict: corroborated | checked_at: 11137cc577f328bf38c1659b52cbf7095c88b410 | by: live-blockers/analyze | rescoped: n/a | evidence: e2e is already in _CANONICAL_TO_ROLE (_manifest_core.py:471-478), ALL_CANONICAL_COMMANDS and PROFILE_PATTERNS; the diff adds no resolver vocabulary (leaf read, vocabulary files not re-read by the orchestrator)

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/manage-execution-manifest.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/_manifest_rules.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_query.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md`
- OBSERVED: `test/plan-marshall/manage-execution-manifest/test_parse_verification_command.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_manage_tasks_loop_exit_guard.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none observed; no other live or staged spec declares these files
- Adjacent to: `manage-metrics.py` and its termination-cause tests stay untouched unless outline adds a cause; the tier
  sizing of PLAN-LB-208 reads the same manifest tier stamp but changes `_cmd_client_build.py`, not these files.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-209-orchestrator-tier-e2e-step-and-escalation-exemption.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
