# PLAN-LB-208: The platform seam returns the foreground window, and result-bearing waits and the execution tier are sized against it

epic: live-blockers
workstream: WS-04

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-208-foreground-window-for-result-bearing-waits.md` and is queued as one row file,
> `queue/PLAN-LB-208.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

`harness bash-timeout-ceiling` resolves 600 s for the Claude target, while the host moves a synchronous,
result-bearing Bash call to the background after about 180 s whatever explicit timeout the call carries. Workflows size
their waits, and the execution tier decides leaf-runnable versus orchestrator-tier, against the resolved 600 s, so a
call between about 180 s and 600 s leaves the synchronous path the workflows rely on: builds become verification
hand-backs after a 180 s loss, and the automatic-review settle wait returns `result_bearing_wait_backgrounded`. The
finding recurred in seven further consumer messages across three repositories. This plan makes the seam state the
window a synchronous result-bearing call really has, sizes the result-bearing waits against it, and resolves the
execution tier against it so a build above the window is orchestrator-tier from the start.

## Deliverables

1. Make the platform seam state the foreground window. Settle at outline how the window is measured or declared for the
   Claude target (the lesson reports about 180 s; the constant today is the 600 s ceiling) and add it beside the ceiling
   as its own named value of the same seam, for every target the seam serves (a target with no such behaviour reports
   its ceiling as the window, never a missing value). The ceiling keeps its meaning and no field is renamed or removed.
   Consumer-visible fields with one criterion each: the new window value for the Claude target, the value for a target
   without backgrounding, and the unchanged ceiling value; the edges are an unknown target, an unreadable seam and a
   window larger than the ceiling (refused, never returned).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Resolve the execution tier against the window. In the architecture client's build resolution, a canonical command
   whose resolved timeout exceeds the foreground window resolves to the orchestrator tier from the start; a command at
   or under it stays per-task. `bash_timeout_seconds` and `execution_tier` keep their meaning. Consumer-visible fields
   with one criterion each: `execution_tier` and `bash_timeout_seconds` of a resolved command; the edges are a command
   exactly at the window, one second above it, a command with no timeout and a seam that cannot be read (resolves to
   the orchestrator tier, never silently per-task).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Size the result-bearing waits against the window in the documents. In `automatic-review/SKILL.md` § result-bearing
   wait, replace the clamp to the 600 s ceiling with the window minus a stated margin, and say what the wait does when
   the requested timeout exceeds it (it is shortened and named, never admitted and then backgrounded); keep the one
   statement of the margin in one place and cross-reference it. Consumer-visible fields with one criterion each: the
   sizing sentence, the margin statement and the over-window behaviour; the edges are the 180 s default plus margin, a
   caller timeout above the window and a caller timeout below it.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
4. Cover deliverables 1 and 2 with tests that fail when the behaviour is removed: the window value per target, the
   ceiling unchanged, and the tier at, above and below the window with a matched control that differs in the one
   variable. A test whose assertion the change alters is rewritten with the reason stated, never deleted.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- `harness bash-timeout-ceiling` keeps its name, its value and its output shape; the window is a NEW value beside it.
- A window that could not be established is reported as unknown and fails closed to the orchestrator tier; it is never
  assumed equal to the ceiling.
- `PLAN-LB-181` (explicit Bash timeouts on the wait verbs) shipped and is not redone here.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: the ceiling is the constant `HARNESS_BASH_TIMEOUT_CEILING_SECONDS = 600` returned by the Claude runtime
  (`platform-runtime/scripts/claude_runtime.py:85-91`, `_claude_runtime_impl.py:338-350`, re-read by the lessons sweep
  at `443800fc1`, not re-read at `cba678aa6`).
- OBSERVED: `automatic-review/SKILL.md:196-203` bounds the result-bearing wait by the resolved ceiling (re-read by the
  lessons sweep at `443800fc1`).
- OBSERVED: `manage-execution-manifest/SKILL.md:790-795` states the tier stamp is advisory and sized against the
  ceiling (re-read by the lessons sweep at `443800fc1`).
- OBSERVED: `bash_timeout_ceiling` is read by `_cmd_client_build.py`, `ci_complete_precondition.py`, `runbook_lane.py`
  and every platform runtime script (content sweep over the script inventory at `cba678aa6`); `execution_tier` is
  produced by `_cmd_client_build.py` and `manage-execution-manifest.py`.
- HYPOTHESIS: the host backgrounds a synchronous result-bearing call at about 180 s on the Claude target — confirm/refute
  at outline by a measured call or the consumer logs the lesson cites (`result_bearing_wait_backgrounded` records); the
  figure is the consumers' report and was never measured here.
  - verdict: unverifiable | checked_at: 138cee3cb46b772028696989f5482ebfc2d51d29 | by: live-blockers/analyze | rescoped: n/a | evidence: the 180 s host backgrounding point ships as a declared constant from consumer reports (claude_runtime.py:93-101); no measurement exists and reading cannot show one
- HYPOTHESIS: the tier is decided in `_cmd_client_build.py` from the seam's ceiling alone — confirm/refute at outline by
  reading `_cmd_client_build.py` § the `execution_tier` assignment and `manage-execution-manifest.py` § its tier stamp
  (verify-at-outline).
  - verdict: corroborated | checked_at: 138cee3cb46b772028696989f5482ebfc2d51d29 | by: live-blockers/analyze | rescoped: n/a | evidence: landing analysis re-read _cmd_client_build.py:453-457: the tier is decided in this script from the seam's stamp and bounds
- Verify-first clause: settle the measured window before scoping deliverables 1 and 2; a measurement that contradicts
  the 180 s report re-scopes the plan rather than proceeding on the report.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/platform-runtime/scripts/claude_runtime.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/platform-runtime/scripts/_claude_runtime_impl.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/platform-runtime/scripts/runtime_base.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-architecture/scripts/_cmd_client_build.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md`
- OBSERVED: `test/plan-marshall/platform-runtime/test_harness_bash_timeout_ceiling.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none observed; no other live or staged spec declares these files
- Adjacent to: `manage-execution-manifest/SKILL.md` and `manage-execution-manifest.py` stay untouched unless outline
  shows the tier stamp is decided there; the manifest e2e routing of PLAN-LB-209 sits in the same script.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-208-foreground-window-for-result-bearing-waits.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
