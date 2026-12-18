# PLAN-LB-219: The close gate binds the verdict to the check, the review step cites the rubric once and keeps its operator decision, and a build-row supersede reads the whole arm

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-219-close-gate-binding-rubric-restatement-and-supersede-arm.md` and is queued as one row
> file, `queue/PLAN-LB-219.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

The operator asked for one follow-up plan for the open issues the 2026-12-17 landing round reported and did not stage.
Three families, each on its own surface, ride together by that instruction. First, PLAN-LB-217's closing
`finalize-step` accepts the reversal verdict as free flags and binds only a worktree digest to the close, so a
reversal can close as `done`, a stale or empty diff gets a clean verdict, an empty decisions document gets `none`
beside approved decisions, the orchestrator's owed close meets a stale verdict, and an uninitialized submodule makes
every close refuse (`landings/PLAN-LB-217.md`, L2-1 and L3-1 to L3-4). Second, PLAN-LB-218 left the functional review
step restating rubric section 2 where its detector cannot see it, and its rewrite names an operator decision record it
deleted (`landings/PLAN-LB-218.md`, L2-1 and L2-2). Third, PLAN-LB-215's supersede of an unreadable build row reads the
arm as its first positional token, so a plain `verify` success clears an unreadable red `verify -Ppre-commit` row
(`landings/PLAN-LB-215.md`, L3-1). A recurring CI timeout of `test_executor_recovery` is the eighth item. Six
deliverables are over the six-deliverable guide, and the plan proceeds unsplit because the operator asked for a single
plan and the 2026-10-08 authorization allows bundles of up to twelve deliverables.

## Deliverables

1. Bind the closing reversal verdict to the check's own output and to the diff and decisions the check read. Today the
   close accepts `--reversal-status`, `--reversal-count`, `--reversal-not-checkable` and
   `--reversal-confirmed-reading` as free flags and compares only `supplied_digest == digest`
   (`manage-tasks/scripts/_cmd_step.py:299-341`), and the check's digest hashes the live worktree independently of
   the `--diff` file it read (`phase-5-execute/scripts/reversal_check.py:1046`, `:1059`). Settle at outline the
   mechanism (the check emits a verdict record whose digest covers the verdict fields, the diff it read, the base and
   the decisions document, and the close reads that record instead of free flags) and the refusal code of a verdict
   that is not the check's own. Consumer-visible fields with one criterion each: the recorded `status`,
   `reversal_count` and `not_checkable`, the digest the check emits, and the refusal code of the step. The edges are a
   clean verdict the check produced (closes), the digest of one run paired with fields of another (refused), a
   reversal paired with `clean` (refused), a diff captured before a later edit (refused as stale), an empty diff over
   a changed tree (refused), a diff missing an untracked file (refused or produced by the script with the pinned
   flags) and a verdict recorded before a later edit (refused as stale).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Give the verdict `none` an authority. `reversal_check.py:1021` returns `none` whenever the leaf's own decisions
   document is empty, and nothing compares that document with the decisions the plan approved, so an omitted approved
   decision is still invisible at the gate. The closing step compares the decisions the check evaluated with the
   decisions `criteria-decisions` returns for the plan (the `authorized_changes` entries) and refuses a close whose
   document omits one. A decision recorded in prose only stays the leaf's to enumerate, and the contract says so.
   Consumer-visible fields with one criterion each: the `decisions_count` the check reports, the decisions the
   authority returns, the recorded verdict word and the refusal code. The edges are a plan with no approved decisions
   (closes with `none`), an approved decision absent from the document (refused as an omission), an approved decision
   present with its recorded check (closes), a snapshot the authority reports `tampered` or `deleted` (stops, never
   `none`) and an authority that cannot be read (refused as unobserved, never read as no decisions).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Make the orchestrator's owed close and the in-progress rollout work. The owed close is documented as
   `finalize-step --step {last} --outcome done --verification-complete` with no verdict flags, after the build's
   rewritten files are staged and committed (`plan-marshall/workflow/execution.md:443`), so a build that rewrote files
   meets `reversal_verdict_stale` (`manage-tasks/scripts/_cmd_step.py:343-364`). A task already `in_progress` with no
   `task_start_sha` refuses `reversal_verdict_unobserved` permanently, because an already-opened task never captures a
   baseline at finalize (`_cmd_step.py:253`, `:321`) and `phase-5-execute/standards/workflow.md:82` names literal
   `HEAD`, which the object-id pattern rejects. Name in `execution.md` who runs the check for the owed close and with
   which flags, and give a baseline-less task a documented recovery or a refusal that states it. Consumer-visible
   fields with one criterion each: the flags of the owed close, the refusal code and its message, and the recorded
   baseline. The edges are a build that rewrote files (the close carries a fresh verdict and closes), a build that
   rewrote none (closes), a task with no `task_start_sha` (the recovery works or the message names the exact step) and
   a rollout note that appears in a changed document.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-documents:ref-documentation
   - Persona: implementer
4. Stop an uninitialized submodule from refusing every close. `worktree_digest.py` recurses into a submodule path
   whenever the directory exists (`script-shared/scripts/worktree_digest.py:131-137`), and for the empty gitlink
   directory `git worktree add` leaves, the nested `git rev-parse --show-toplevel` resolves to the parent worktree and
   the nested diff fails, so the digest is `None`. An uninitialized submodule contributes its recorded gitlink sha as a
   stable token instead of recursing. Consumer-visible fields: the digest and `None`. The edges are an initialized
   unmodified submodule, an initialized modified submodule (the digest differs), an uninitialized empty directory (a
   stable digest, never `None`), a submodule whose gitlink changed and a deleted submodule. The tests live in a new
   sibling module under `test/plan-marshall/script-shared/` when no existing module covers `worktree_digest.py`.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: implementer
5. Make the functional review step cite rubric section 2 once, and make its detector see a restatement. The step body
   still copies rubric sentences ("A declared removal is accepted, and an undeclared one blocks until an operator
   accepts it", "Both key the accepted set by what the entry NAMES", "A declaration without a count decides a removal
   only", the four-case loss rule) at `phase-6-finalize/workflow/functional-review.md:300-302`, which
   `phase-6-finalize/standards/review-rubric.md:42` carries, and the contract test's clause for that bullet is the bold
   label alone, which the passage never uses. Replace the body passage with a citation of the rubric, and extend the
   scanner so a rubric bullet with no bold label contributes its whole first sentence as a clause that a step body must
   not restate. Consumer-visible fields: the clauses the scanner extracts per rubric bullet and the contract test's
   verdict on a body. The edges are a body that restates a sentence of an unlabelled bullet (flagged), a body that cites
   the rubric (passes), a paraphrase of one clause beside a citation (the matched control differs in that variable
   alone) and a rubric rewording that empties a bullet's clause set (a test fails rather than passes on a non-empty
   set).
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-dev-python:pytest-testing
   - Persona: documenter
6. Restore the operator decision record the review rewrite deleted, and make the claim true. `functional-review.md:91`
   says the document records the rejection of `verify-first` (operator decision on PLAN-LB-70 D3e) and the
   fixture-changed reading (PLAN-LB-70 D4c), and the PLAN-LB-218 edit deleted the only text that recorded the first:
   "`verify-first` — re-running the check before the verdict may grade it — is not a path, because it would record a
   pre-fix evidence run as a second acceptance route to the same decision the authorization already owns". Restore that
   sentence verbatim from `01ab1ee06` into the owner of the grading, `review-rubric.md` section 2, and make
   `functional-review.md:91` cite it, and settle at outline whether the D4c reading is carried there as well. A test
   pins that every operator-decision record the step body says it carries is present in the file it points at.
   Consumer-visible fields: the rubric section 2 text and the step body's sentence naming the record. The edges are the
   restored sentence present (passes), the sentence removed (the test fails), a claim naming a record no file carries
   (the test fails) and a body that cites the rubric for the record (passes).
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-dev-python:pytest-testing
   - Persona: documenter
7. Read the whole arm in the unreadable-row supersede. `_build_row_arm_token` returns the first positional token, so
   `verify -Ppre-commit` and `verify` are one arm, and an unreadable red row is superseded by a later plain whole-tree
   success (`manage-status/scripts/_cmd_mark_step.py:742-750`, and the helper at `:619-663` whose docstring names this
   example as intended). The operator decided fail closed for this family (handle-open 2026-12-16, proposal 1), so the
   arm includes the profile and `-D` arguments and an unreadable row is cleared only by a success of the same arm.
   The test that pins the token-level behaviour as intended
   (`test/plan-marshall/manage-status/test_mark_step_done_build_verdict_unreadable.py:475-491`) is rewritten with the
   reason stated, never deleted. Consumer-visible fields: the verdict of `mark-step-done` and the row it names. The
   edges are the same command (clears), a different profile (does not clear), a different `-D` argument (does not
   clear), a different arm (does not clear) and a readable row (not affected).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: implementer
8. Fix the recurring timeout of `test_the_printed_command_recovers_the_executor`. It exceeded its 300 second
   pytest-timeout in the CI run of the PLAN-LB-211, 215, 216 and 218 landings and dequeued PLAN-LB-218 from the merge
   queue. Reproduce it and measure where the time goes before changing anything, then remove the cause, never raise the
   timeout or skip the test as the remedy. Consumer-visible fields: the test's duration on the CI runner and its
   verdict. The edges are a run in the merge group (completes inside the budget), a run in a cold checkout (completes
   inside the budget) and the assertions the test makes (unchanged in strength).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: module-tester

Done when: The close takes no verdict from a free flag, and a verdict whose fields or digest are not those of a run of the check over the diff and the decisions the close reads is refused with a stated code, while a verdict the check itself produced closes; consumer-visible fields with one criterion each are the recorded status, the reversal count, the not-checkable ids, the emitted digest and the refusal code, and each edge of deliverable 1 has a test that reaches it; every new test fails when the binding is removed and has a matched control that differs in the one variable; a test whose assertion the change alters is rewritten with the reason stated, never deleted. A decisions document that omits a decision `criteria-decisions` returns is refused as an omission, a plan with no approved decisions closes with the verdict none, and an authority that cannot be read is refused as unobserved and never read as none. The owed close carries a fresh verdict and closes after the build rewrote files, a task with no task start sha is given a recovery or a message naming the exact step, and `execution.md` names who runs the check and with which flags. The digest of a worktree with an uninitialized submodule is stable and not None, and an initialized modified submodule changes it. The functional review step body carries no sentence of rubric section 2 that the rubric states, the scanner extracts a whole-sentence clause from each unlabelled rubric bullet, the test fails at `d8a83ed53` over the real body, and the matched control that cites the rubric passes. The rubric carries the restored verify-first rejection sentence verbatim from `01ab1ee06`, the step body cites it, and a test fails when a record the body claims is absent from the file it points at. An unreadable build row is cleared only by a success of the same whole arm, a profile or define difference does not clear it, and the pinning test is rewritten with the reason stated. The recurring test completes inside its budget with its assertions at full strength and the timeout untouched.

## Standing Constraints

- The check stays a deterministic script: the same decisions and the same diff always yield the same verdict, and a
  decision it cannot evaluate is `not_checkable`, never a pass.
- A decision recorded in prose only keeps binding exactly as a structured one does; the recorded `check` is an addition,
  never a requirement that drops prose decisions.
- A value the code did not observe is reported unknown and fails closed (ADR-019).
- A step body cites the rubric and never restates a rule the rubric owns; a test is never deleted to make the change
  pass, and a test whose assertion the change alters is rewritten with the reason stated.
- An operator decision record is restored from the commit that held it, verbatim, never re-worded.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: the closing `finalize-step` takes the verdict from free flags and compares only `supplied_digest == digest`
  — read at `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_cmd_step.py` § `finalize-step` (`:299-341`),
  re-read at `d8a83ed53` (PLAN-LB-217 landing L3-1).
- OBSERVED: the check's digest is `worktree_state_digest(repo_root, base_ref)` of the live worktree and is computed
  independently of the `--diff` file read earlier in `cmd_check`; `_verdict` returns `none` whenever the decisions count
  is zero — read at `marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py` (`:1021`,
  `:1046`, `:1059`), re-read at `d8a83ed53` (L3-2, L3-3).
- OBSERVED: the orchestrator's owed close row carries no verdict flags and tells the orchestrator to stage and commit
  gate-rewritten files before it — `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md:443`,
  re-read at `d8a83ed53`; with no supplied verdict the close takes the stored-verdict arm and refuses stale when the
  digest differs (`_cmd_step.py:343-364`, re-read). That a build rewrite changes the worktree content, and so the digest,
  is read from the digest's definition, not run.
- OBSERVED: an already-opened task captures no baseline at finalize — `_cmd_step.py:253`, and the close refuses
  unobserved when the digest is `None` (`:313-318`), re-read at `d8a83ed53`.
- HYPOTHESIS: `phase-5-execute/standards/workflow.md:82` tells a baseline-less task to use literal `HEAD`, which the
  object-id pattern rejects — confirm/refute at `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md`
  § Reversal Check and `worktree_digest.py:22` (verify-at-outline; the leaf read it, the orchestrator did not).
- OBSERVED: `worktree_digest.py` recurses into a submodule path when its directory exists — `:131-137`, re-read at
  `d8a83ed53`. HYPOTHESIS: for an empty gitlink directory the nested `rev-parse --show-toplevel` resolves to the parent
  worktree and the nested diff fails, so the result is `None` — confirm/refute by reproducing it with `git worktree add`
  on a repository with a submodule (verify-at-outline; the leaf read it, the orchestrator did not).
- OBSERVED: `functional-review.md:300-302` carries the sentences "A declared removal is accepted, and an undeclared one
  blocks until an operator accepts it", "Both key the accepted set by what the entry NAMES", "A declaration without a
  count decides a removal only" and the four-case loss rule, and `review-rubric.md:42` carries the same sentences, both
  re-read at `d8a83ed53` (PLAN-LB-218 landing L2-1).
- HYPOTHESIS: the contract test's clause for that rubric bullet is the bold label "weakened existing test" alone, because
  rubric section 2 bullets 1 and 2 carry no bold label, so an unlabelled bullet falls back to a first-sentence clause
  that the real body does not match — confirm/refute at `test/plan-marshall/phase-6-finalize/_review_contract_scanners.py`
  § clause extraction (`:294-302`) and `test_functional_review_contract.py:541-573` (verify-at-outline; the leaf read it).
- OBSERVED: `functional-review.md:91` says the document records the rejection of `verify-first` (PLAN-LB-70 D3e), the diff
  `01ab1ee06..5f3341698` deleted the bullet that carried it, and a search of the phase-6-finalize skill tree finds the
  sentence nowhere else — re-read at `d8a83ed53` (PLAN-LB-218 landing L2-2).
- HYPOTHESIS: the fixture-changed reading (PLAN-LB-70 D4c) is carried by `review-rubric.md:42` — confirm/refute at that
  line and in the deleted bullet at `01ab1ee06` (verify-at-outline).
- OBSERVED: the supersede compares `_build_row_arm(other) == arm` with `arm = _build_row_arm_token(row)` — read at
  `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py:742-750`, re-read at `d8a83ed53`
  (PLAN-LB-215 landing L3-1). HYPOTHESIS: the token skips scope flags, Maven value options and `-P` and `-D` tokens and
  returns the first positional, so `verify -Ppre-commit` reads as `verify` — confirm/refute at `_cmd_mark_step.py:619-663`
  (verify-at-outline; read in the 215 round, not re-read in this one). Whether a plain `verify` omits the checks the
  profile ran is not shown by reading and is not needed: the operator decided fail closed.
- OBSERVED: `test_executor_recovery::test_the_printed_command_recovers_the_executor` exceeded its 300 second
  pytest-timeout in the CI runs recorded in the PLAN-LB-211, 215, 216 and 218 landing records, and dequeued PLAN-LB-218.
  HYPOTHESIS: the time goes to a full executor regeneration or a whole-tree command the test runs — confirm/refute by
  measuring at `test/plan-marshall/tools-script-executor/test_executor_recovery.py` (verify-at-outline).
- Verify-first clause: reproduce the free-flag close (a reversal closing with `--reversal-status clean` and the digest of
  an empty-decisions run), the stale-diff clean, the owed-close stale refusal, the empty-submodule refusal, the plain
  `verify` clearing an unreadable `verify -Ppre-commit` row, and the slow test, each with a failing test or a recorded
  measurement before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_cmd_step.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/worktree_digest.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md` [append]
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/workflow/functional-review.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/review-rubric.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py`
- OBSERVED: `test/plan-marshall/phase-5-execute/test_reversal_check.py` [append]
- OBSERVED: `test/plan-marshall/manage-tasks/test_manage_tasks_finalize_step.py` [append]
- OBSERVED: `test/plan-marshall/phase-6-finalize/_review_contract_scanners.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_functional_review_contract.py`
- OBSERVED: `test/plan-marshall/manage-status/test_mark_step_done_build_verdict_unreadable.py`
- OBSERVED: `test/plan-marshall/tools-script-executor/test_executor_recovery.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none. No plan is running or staged; PLAN-LB-215, 216, 217 and 218 are merged, so every file above is
  read as it stands on main at `d8a83ed53`.
- Adjacent to: the cause of the slow test may sit in the executor generator rather than in the test file; deliverable 8
  settles that at outline and the surface widens by one path if it does. `criteria-decisions` in
  `marketplace/bundles/plan-marshall/skills/manage-solution-outline/scripts/_criteria_snapshot.py` is READ by
  deliverable 2 and is not changed. The minors the four landings left stay in their landing records.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-219-close-gate-binding-rubric-restatement-and-supersede-arm.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
