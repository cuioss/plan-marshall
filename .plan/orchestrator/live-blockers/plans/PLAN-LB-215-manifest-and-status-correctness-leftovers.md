# PLAN-LB-215: Execution-manifest, status and executor-refresh correctness leftovers

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-215-manifest-and-status-correctness-leftovers.md` and is queued as one row file,
> `queue/PLAN-LB-215.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

This is the epic's reusable leftover plan (the operator's standing rule of 2026-12-16): one plan that takes the
confirmed open defects that sit on the `manage-execution-manifest`, `manage-status`, `manage-solution-outline` and
`workflow-integration-git` scripts, so the epic opens few plans instead of one per defect. It closes eight defects the
landings of PLAN-LB-184, 189, 199, 201, 204, 208 and 209 left open, each re-read at the code before staging: the Maven
module identity and the routed e2e step the manifest loses, the compile builds that have no orchestrator handback, the
criteria identity token that keeps a trailing separator, the accepted-scope hash taken from the live tree, the whole-tree
supersede that covers an unreadable row, the byte-identical executor read as "wrote nothing", the missing observable test
of the executor refresh verb, and the halt answer that records nothing about who gave it. Later incoming open issues on
the same surfaces are appended to this plan while it is staged (`corpus append-deliverable`), never opened as new plans.

## Deliverables

1. Keep the Maven module identity and the routed e2e step. In `manage-execution-manifest.py`, the tier resolve loses the
   `-pl` module identity of a Maven command (`:1215`), and the footprint pre-filter drops the `verify:e2e` step of an
   orchestrator-tier e2e command once the command has left the task (`:3060-3079`, the drop at `:3075`), so the declared
   e2e build never runs. Carry the module identity through the tier resolve and keep a routed e2e step through the
   pre-filter. Consumer-visible fields with one criterion each: the step's resolved command string (module identity
   kept), the step's presence in `phase_5.verification_steps`, and the tier and `execution_tier` the step carries; the
   edges are a command with `-pl a,b`, a command with no `-pl`, a routed e2e command whose footprint is empty, a routed
   command that is not e2e (still pre-filtered) and a task that keeps its command (unchanged).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Route compile and test-compile through the orchestrator handback (operator decision of 2026-12-16, PLAN-LB-208
   landing (c)). Every other build is `orchestrator`-tier on the Claude target, but compile and test-compile stay on the
   task with no resolvable handback, because the engine floor stamps (`_cmd_client_build.py:407-415`) exceed the 180 s
   window (`claude_runtime.py:101`). In `manage-execution-manifest.py` and `_manifest_rules.py`, give compile and
   test-compile the same orchestrator handback as every other build, and keep the task's fallback for a target whose
   window holds the call. Consumer-visible fields with one criterion each: the `execution_tier` of the compile and
   test-compile steps and the handback the step names; the edges are the Claude window (180 s), a target whose window
   equals its ceiling, a target with no ceiling and an unreadable seam (fails closed to the orchestrator handback, never
   to a task-side call the window cannot hold).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Match a criteria step spelled with markdown emphasis or a double-hyphen dash. In `_manifest_criteria.py` the identity
   token keeps a trailing `_` or `-` (`:56`, `:77`), so a step spelled with markdown underscore emphasis or a
   double-hyphen dash is not matched and is dropped by the posture cutoff. Normalise the token on both sides of the
   comparison. Consumer-visible fields with one criterion each: whether the step survives the cutoff and the identity the
   verdict names; the edges are `_step_`, `step_`, `step--`, `step-`, `a--b` against `a-b`, an identity that is only
   separators and an unchanged plain spelling.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
4. Hash the accepted scope at the reviewed head. The accepted-scope hash is taken from the live evidence root
   (`_cmd_loop_back.py:718-728`; `_criteria_snapshot.py:563-580` reads live file bytes) and the close compares `--head`
   only with the validated review heads (`:844-871`, `:957-970`), never with the checkout HEAD, so content committed after
   the review can be accepted unseen. Make the acceptance bind to the reviewed head (hash the content at that head, or
   refuse a close whose checkout HEAD is not the head the hash was taken at) — settle at outline which, against the
   recorded head the close already holds. Consumer-visible fields with one criterion each: the accepted hash, the head it
   names and the close verdict; the edges are a checkout equal to the reviewed head, a later commit on the branch, an
   uncommitted edit, a detached head and an unreadable head (fails closed).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
5. Fail closed on an unreadable row in the supersede (operator decision of 2026-12-16, item 16). The whole-tree supersede
   at `_cmd_mark_step.py:650` and the post-gate read at `:950-951` let a success on one arm cover a row that could not be
   read. Only a same-arm whole-tree success supersedes an unreadable row, and the re-stamp reads every own row. Consumer-
   visible fields with one criterion each: the step's recorded state, the row set the re-stamp read and the refusal code;
   the edges are all rows readable, one unreadable row with a same-arm success, one unreadable row with a different-arm
   success, every row unreadable and a row that becomes unreadable between the gate and the re-stamp.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
6. Tell a byte-identical executor regeneration from a write that did nothing. `prepare_execute.py:579` reads a
   regeneration that produced bytes identical to the existing executor as "wrote nothing", and the detached-tree cache
   fallback (`:724-734`) is taken in a state the check cannot tell from that. Report the two as different outcomes and
   keep the fallback only for the state that needs it. Consumer-visible fields with one criterion each: the outcome field
   of the verb and the executor file's presence and content; the edges are an identical regeneration, a changed one, a
   write that failed, an absent executor and a detached tree.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
7. Make the executor refresh verb's effect observable. `worktree-executor-refresh` (`git-workflow.py:2268-2314`) is
   claimed to make a script verb added on a branch resolve in a worktree, but no test shows it. Add a test that builds a
   fixture worktree, adds a notation the main executor does not carry, runs `worktree-executor-refresh` and asserts the
   notation resolves through the worktree's executor; and the same test without the refresh asserts it does not. The
   open entry retires on that test.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester
8. Record who answered a halt, and gate on it (operator decision of 2026-12-16, PLAN-LB-184 trust-model residual). A leaf
   can call `halt answer` itself, and the answer records only `selected` and `answered_at` (`_cmd_halt.py:395-438`). Record
   `answered_by` — the dispatch context from the platform-runtime seam — and have the halt gate (the reader of
   `answered_at` in `_cmd_mark_step.py`) and the landing audit refuse or flag a leaf-sourced answer. The first step is a
   verification: settle at outline whether the seam distinguishes a leaf from the main context at all. A seam that cannot
   is a finding that re-scopes this deliverable (record the declared source and report that the gate cannot enforce it),
   never a guess. Consumer-visible fields with one criterion each: `answered_by` on the recorded answer and the gate's
   verdict; the edges are a main-context answer, a leaf answer, an answer recorded before the field existed (read as
   `unknown`, never as main) and an unreadable context.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer

## Standing Constraints

- Every deliverable is verified at the code first: reproduce the defect with a failing test before changing code. A
  defect that does not reproduce re-scopes its deliverable rather than proceeding on the report.
- A test whose assertion a change alters is rewritten with the reason stated, never deleted; a refusal branch a change
  adds has a test that reaches it, and each new test has a matched control that differs in the one variable.
- A value the code did not observe is reported unknown and fails closed (ADR-019), never assumed.
- The eight deliverables are on separate scripts; none depends on another's result, so the lane may take them in any
  order and may stop at a deliverable that does not reproduce.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

- OBSERVED: the Maven `-pl` identity is lost at the tier resolve and the routed e2e step is dropped by the pre-filter
  (`manage-execution-manifest.py:1215`, `:3060-3079`, re-read at `cfbffc478`).
- OBSERVED: the identity token keeps a trailing `_` or `-` (`_manifest_criteria.py:56`, `:77`, re-read at `cfbffc478`).
- OBSERVED: the accepted-scope hash reads live bytes and the close compares `--head` only with the validated review heads
  (`_cmd_loop_back.py:718-728`, `:844-871`, `:957-970`; `_criteria_snapshot.py:563-580`, re-read at `cfbffc478`).
- OBSERVED: the whole-tree supersede and the post-gate read (`_cmd_mark_step.py:650`, `:950-951`, re-read at `cfbffc478`).
- OBSERVED: the byte-identical read and the detached-tree fallback (`prepare_execute.py:579`, `:724-734`, re-read at
  `cfbffc478`).
- OBSERVED: `cmd_worktree_executor_refresh` (`git-workflow.py:2268-2314`) and the floored stamp
  (`_cmd_client_build.py:407-415`); the Claude window is 180 (`claude_runtime.py:101`), re-read at `cfbffc478`.
- OBSERVED: `halt answer` records only `selected` and `answered_at` (`_cmd_halt.py:395-438`, re-read at `cfbffc478`).
- HYPOTHESIS: a routed compile can be given the same orchestrator handback as the other builds without a new engine
  verb — confirm/refute at `manage-execution-manifest.py` § the tier resolve and `_manifest_rules.py` (verify-at-outline).
- HYPOTHESIS: the platform-runtime seam distinguishes a leaf from the main context — confirm/refute at
  `marketplace/bundles/plan-marshall/skills/platform-runtime/scripts/` (verify-at-outline); a refutation re-scopes
  deliverable 8 as stated there.
- HYPOTHESIS: the files named under Expected Surface for the tests are the right homes; a test file may be new —
  confirm at outline.
- Verify-first clause: for each deliverable reproduce the defect with a failing test at the file and symbol named before
  changing code; a refutation loops back to re-scope that deliverable.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/manage-execution-manifest.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/_manifest_rules.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/_manifest_criteria.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_halt.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-solution-outline/scripts/_criteria_snapshot.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/prepare_execute.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/git-workflow.py`
- OBSERVED: `test/plan-marshall/manage-execution-manifest/test_compose_execution_tier_resolve.py`
- OBSERVED: `test/plan-marshall/manage-execution-manifest/test_compose_execution_tier_orchestrator.py`
- HYPOTHESIS: `test/plan-marshall/manage-execution-manifest/test_routed_e2e_prefilter.py` (new)
- HYPOTHESIS: `test/plan-marshall/manage-execution-manifest/test_criteria_identity_token.py` (new)
- OBSERVED: `test/plan-marshall/manage-status/test_loop_back_close.py`
- OBSERVED: `test/plan-marshall/manage-status/test_mark_step_done_build_verdict_unreadable.py`
- HYPOTHESIS: `test/plan-marshall/manage-status/test_halt_answered_by.py` (new)
- OBSERVED: `test/plan-marshall/workflow-integration-git/test_prepare_execute_execute_core.py`
- OBSERVED: `test/plan-marshall/workflow-integration-git/test_lane_worktree_executor.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: PLAN-LB-217 shares `_criteria_snapshot.py` (one file; 217 adds a recorded `check` to the criteria
  snapshot entries, this plan changes the accepted-scope hash — different functions, and the lane rebases over whichever
  lands first). No other live or staged spec declares these files.
- Adjacent to: `claude_runtime.py` and `_cmd_client_build.py` (the window and the floored stamp, read and not changed),
  and `halt` call sites in `phase-6-finalize` (read for the gate, changed only if the gate reader lives there).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-215-manifest-and-status-correctness-leftovers.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
