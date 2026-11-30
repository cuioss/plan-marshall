# PLAN-LB-184: Correct the six open MAJOR landing defects

epic: live-blockers
workstream: WS-05

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-184-open-major-defects-correction.md` and is queued as one row file,
> `queue/PLAN-LB-184.json`, in the epic ledger (`lane=runbook`).
> The orchestrator EMITS the command below; it never launches the plan inline.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no
> brief, so every per-plan carry is authored here and nowhere else.
> See `persona-plan-orchestrator/standards/orchestration-model.md` for the tier and
> hand-off contract.

## Objective

Six landings of this epic left an OPEN, MAJOR defect each: PLAN-LB-182 (the build-verdict tie
still fails open on three paths), PLAN-LB-180 (a merge authorization is not bound to the foreign
finding ids it covers), PLAN-LB-179 (the wait ceiling still halts the incident it was written for),
PLAN-LB-183 (`condense` hands a read-only leaf the verb document), PLAN-LB-177 (a red run whose
only non-passing rows are configured bots returns `needs_triage` with nothing to triage) and
PLAN-LB-174 (a symlinked or unreadable `.github/workflows` directory reads as a normal or empty
workflow set). This plan corrects all six in ONE pass, together with the companion minors that sit
on files the plan already edits, and with two delegating-consumer follow-ups on the runbook lane's
workflow reading. The operator decided on 2026-11-30 (handle-open, option 1) that these six go
into one correction plan.

## Deliverables

Eight deliverables, inside the 12-deliverable bundling authorization of 2026-10-08. The split-or-proceed
record is the epic decision of 2026-11-30 that staged this plan. Each deliverable names its own
verification; a deliverable that fixes a defect carries a test that is red against the unmodified
source and green after the change.

1. **Build-verdict tie (PLAN-LB-182 landing).** Close the three paths on which a
   `mark-step-done --outcome done` is admitted over a red build:
   (1) the re-stamp must look only at THIS plan's own build rows for the SAME arm, not the newest row
   of the whole shared ledger; (2) rows must match on the tree hash AND the arm, so a red
   `quality-gate` row followed by a green `module-tests` row at one tree is not admitted as one verdict;
   (3) an override of a build verdict must be tied to a recorded operator answer, not to two
   command-line strings checked against a closed label and each other, so a leaf that prints the
   published label alone no longer passes. Companion minors on files this deliverable edits: the
   strict ledger reader refuses any malformed line and `_latest_job_id_for_plan` then answers
   `NOT_FOUND` for good; a seam-only row last refuses a legitimate re-anchor; the provenance check runs
   before the verdict is read; the provenance check copies the merge-authorization one and imports a
   private name; documentation claims that disagree with the code (`phase-6-finalize/SKILL.md`
   build-verdict text and refusal list, the `manage-status` skill document's "same predicate" and "no
   signal" sentences).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: a test with this plan's red build, then another plan's green row, then an edit, then
     `mark-step-done --outcome done`, is refused; a red `quality-gate` row followed by a green
     `module-tests` row at one tree is refused for the gate arm; an override that carries the
     published label but no recorded operator answer is refused; each is red against the unmodified
     source and green after.
2. **Merge authorization bound to foreign finding ids (PLAN-LB-180 landing).** The pre-merge barrier
   reads an authorization by plan, head and gap class only, so any admissible `review-barrier-gap`
   grant at the head admits a merge over unanswered findings of a replaced PR that the operator never
   saw, although the refusal text and `automatic-review/SKILL.md` say the grant "names the ids it
   covers". Make the grant carry the foreign finding ids it covers and make the barrier refuse a merge
   whose unanswered foreign set is not covered by the grant. Companion minors on files this
   deliverable edits: the merge record names a foreign pending row by count only; an undeliverable
   foreign row has no documented exit at the FIND step except the force-done hatch, which Branch 5
   does not name; the cited title `§ Branch 5 — The replaced PR's findings are answered on the
   replaced PR` exists nowhere; one passage calls the unanswered subset deliverable while another keeps
   undeliverable rows in it; no test drives a foreign `fixed` row through the respond pass on the
   replaced PR.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: a grant that names finding ids A does not admit a merge whose unanswered foreign set
     contains an id outside A; a grant naming the full unanswered set admits it; the merge record
     lists the ids; each is red against the unmodified source and green after.
3. **Wait ceiling (PLAN-LB-179 landing).** Every `automatic-review` loop-back is `await`, the wait
   ceiling defaults to 3, and four wait loop-backs still refuse round 4 and need an operator grant:
   the halt the PLAN-LB-179 change was written for is unchanged. **Decided here (the open design
   fork): raise the default of `max_wait_iterations` from 3 to 10; participation waits stay inside
   the wait budget.** The reason is the operator's standing quota policy (2026-10-09 and 2026-10-23
   item 1: a CodeRabbit quota refusal means wait, 90 minutes per wait, up to 10 waits), which the
   default of 3 contradicts, and the budget must stay finite so a wait still halts on its own count;
   taking participation waits out of the budget would make a stalled bot an unbounded wait. The
   ceiling stays tunable per project. Update every document that states the default (the
   phase-6-finalize skill's iteration-limit line, its parameter table, the per-source-and-cause
   budget paragraph and the ceiling paragraph) and the contradictory Branch 1 prose and the Branch C
   statement in `automatic-review/SKILL.md` that two fix-bearing targets spend the wait budget.
   Companion minors on files this deliverable edits: `phase-6-finalize/SKILL.md` routes on a reason
   the envelope does not publish and picks a budget key before the cause is recorded.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: with no `max_wait_iterations` configured, a source's tenth wait loop-back is admitted
     and its eleventh is refused with the wait-exhaustion grant remedy; a configured value still
     overrides; the existing wait-budget contract test is updated and green; each new assertion is
     red against the unmodified source.
4. **`condense` leaf document (PLAN-LB-183 landing).** `condense.md` dispatches its Phase A leaf with
   `--workflow plan-marshall:plan-orchestrator/workflow/condense.md`. Under the convention PLAN-LB-183
   deliverable 7 introduced (`--workflow` names the document the leaf loads), that hands a read-only
   leaf the verb document, which carries `git mv epic.md`, the `epic.md` write,
   `archive-plan --sweep --apply`, `compact` and the `manage-status` writes: the defect `handle-open`
   had, re-created. Add a leaf document for the section classification (frontmatter and return
   contract of a dispatch target), point the dispatch at it, and add a test beside
   `TestHandleOpenLeafSplit` that pins both the pointer and the absence of write steps in the leaf
   document. Companion minors on files this deliverable edits: `handle-open-leaf.md` lacks the
   `implements:` frontmatter and return contract of a dispatch target.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: the `condense` dispatch names a leaf document with no write step; a test fails if the
     dispatch names `condense.md` again or if the leaf document carries a write verb; the
     `handle-open-leaf.md` frontmatter and return contract match the new leaf's.
5. **`archive-plan` and ledger correctness minors (PLAN-LB-183 landing).** Layer-3 minors on the
   orchestrator script and the ledger layout module, none fails open on an observed input:
   `archive-plan --sweep`'s dry run under-reports a charter move the apply makes; a failed spec
   rollback is reported as "the spec was returned"; the rollback after a row-move conflict is outside
   any `try` and unchecked; a `--set-row` or `--transition` racing `archive-plan` can resurrect a live
   row beside its archived copy (the queue-level and per-row guards do not exclude each other); a
   repeat per-plan call bypasses the unreadable-row guard on the charter move (lead); `--restore` can
   error out half-way with no report (lead). Documentation minors: the generation-marker and
   `truncate history.md` recovery in `condense.md` contradicts "no cited line moves" and append-only;
   `orchestration-model.md` still says relocation needs operator confirmation beside its no-gate
   bullet; the refusal lists in the plan-orchestrator skill document and the four verb workflows omit
   `ambiguous_spec`, `archive_unlistable`, `move_failed`, `row_unreadable` and `already_live`.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: each listed behaviour is either fixed with a test red against the unmodified source
     or, for a lead that does not reproduce, recorded as not reproduced in the landing message; the
     documents agree with the code on the refusal list and on the recovery rule.
6. **`ci_verify.py` bot-only red run (PLAN-LB-177 landing, GitHub half).** A red run where every
   non-passing row is a configured bot returns `needs_triage` with nothing to triage, and
   `ci_complete_precondition.py` still counts bot contexts. Make the bot-only red run read as the
   state it is (no triage owed) in both modules. Companion minor on the same file: the merge-state
   check passes unlisted values. Items 2 and 3 of the landing (a GitLab job with no stage counts as a
   workflow row; a GitLab `when: manual` job reads as failing) are GitLab-only and are NOT in scope;
   leave those lines untouched unless this edit cannot avoid them.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: a fixture whose only non-passing rows are configured bots does not return
     `needs_triage`; a merge-state value outside the listed set is refused; each is red against the
     unmodified source and green after.
7. **Symlinked and unreadable workflow directory (PLAN-LB-174 landing).** The runbook lane reads the
   consumer's workflows to classify a delta as buildable: a symlinked `.github/workflows` directory
   is followed, and an unreadable workflows directory reads as "no workflow". Refuse to follow the
   symlink and report an unreadable directory as `undecidable`, never as "no workflow". Companion
   minor on the same file: the status-line supplement is built before the combined cap check.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: a checkout whose `.github/workflows` is a symlink, and one whose directory cannot be
     listed, each yield an `undecidable` verdict with the cause named, never `buildable` or "no workflow";
     the cap check runs before the supplement is built; each is red against the unmodified source.
8. **Delegating-consumer follow-ups (operator decision 2026-11-30, option 2).** Two follow-ups on the
   same workflow-reading code as deliverable 7: (a) correct the stale `runbook-lane/SKILL.md`
   sentence that promises an architecture fallback the code never takes for an opted-in delegating
   workflow; (b) decide the shape where a caller delegates with `uses:` but carries no literal
   `skip-on-docs-only: true` line, which today reaches the architecture branch, where a docs-only
   delta can carry forward by a rule the CI did not apply. **Check (b) with a test checkout before
   changing the classifier**; if the shape does not reproduce, record that and change the document
   only.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
   - Done-when: the sentence agrees with the code; the no-literal-opt-in shape either has a test red
     against the unmodified source and green after, or is recorded as not reproduced with the test
     checkout's evidence.

## Standing Constraints

- Not in scope, so that a reader does not re-derive it: the BACKLOG entries; the `HIGH` and `ANSWERED
  IN PART` remainders; the Sonar `undecidable` defect (Sonar is not enabled for this project, and the
  PLAN-V2-224 report stays unstaged); the three further documents that issue the review wait calls
  without a Bash-timeout statement (`branch-cleanup.md`, `automated-review-lifecycle.md`,
  `pr-review-operations.md`: minors on files this plan does not edit); the PLAN-LB-179 minors on
  `merge_lock.py`, `_github_pr.py` and `_cmd_loop_back.py` (same reason); the PLAN-LB-171 PR body and
  squash-message remainders and the PLAN-LB-179 worktree removal (operator actions).
- Companion minors ride only in files the deliverable already edits (operator ruling 2026-11-12). A
  minor whose file this plan does not edit stays recorded in `epic.md` and is not fixed here.
- `automatic-review/SKILL.md` is edited against its post-PLAN-LB-181 text (the Bash-timeout
  statements and the section "Result-bearing wait calls and the Bash timeout"); do not weaken or
  reword those statements, and keep `test_review_wait_bash_timeout_statement.py` green.
- Every fix is test-first: the new test is shown red against the unmodified source before the change.
- Documentation follows the repository standards: AsciiDoc where the file is AsciiDoc, no version
  history, no timestamps, cross-references over duplication.
- Review-bot handling follows the standing runbook-lane rules: CodeRabbit is the required reviewer
  and is never moved to optional to clear the gate.

## Claim Labels

- OBSERVED: the re-stamp reads the newest row of the whole shared ledger and rows match on tree hash
  alone — re-read 2026-11-30 at `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py:611`, `:618`, `:659`.
- HYPOTHESIS: the override provenance check at `:727-805` of the same file is two command-line strings
  checked against a closed label and each other — confirm/refute at `_cmd_mark_step.py` § the
  build-verdict override check (verify-at-outline; not re-read since the landing).
- HYPOTHESIS: a red `quality-gate` row followed by a green `module-tests` row at one tree is admitted —
  confirm/refute at `_cmd_mark_step.py` § the tree-hash match (verify-at-outline; whether the gate
  runs later arms after a red one is not shown by reading).
- OBSERVED: the barrier reads an authorization by plan, head and gap class only — re-read 2026-11-30 at
  `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/pre_merge_gate.py:1658-1674` and `:1754-1758`.
- HYPOTHESIS: the merge record names a foreign pending row by count only
  (`pre_merge_gate.py:2580-2581`) and no test drives a foreign `fixed` row through the respond pass
  (`github_pr.py:3661-3681`) — confirm/refute at those ranges (verify-at-outline).
- OBSERVED: `DEFAULT_PLAN_FINALIZE['max_wait_iterations']` is 3 and is admitted under the
  `{source}#await` key — read in this staging run at
  `marketplace/bundles/plan-marshall/skills/manage-config/scripts/_config_defaults.py:1256-1264` and
  `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py:96`.
- OBSERVED: the default of 3 is stated in the phase-6-finalize skill document — read in this staging
  run at `marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md:62`, `:110`, `:1689`.
- HYPOTHESIS: the default is also stated in a `manage-config` document and in a test pin beyond the
  three sites above — confirm/refute with a content search for `max_wait_iterations` across
  `marketplace/` and `test/` (verify-at-outline).
- HYPOTHESIS: `condense.md:42` dispatches its Phase A leaf with the verb document as the leaf's document —
  confirm/refute at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/condense.md` § the dispatch step
  (verify-at-outline).
- HYPOTHESIS: the `archive-plan` rollback, race and report defects at the cited `orchestrator.py` and
  `_orchestrator_ledger.py` lines are as the landing describes — confirm/refute at those files
  (verify-at-outline; two are marked leads in the landing and may not reproduce).
- HYPOTHESIS: a bot-only red run returns `needs_triage` (`ci_verify.py:1364-1440`) and
  `ci_complete_precondition.py` counts bot contexts — confirm/refute at those files (verify-at-outline).
- HYPOTHESIS: the symlinked-directory and unreadable-directory reads are at `runbook_lane.py:1322-1334`,
  `:1357-1364`, `:1323-1326`, `:1358-1361` — confirm/refute at
  `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py` (verify-at-outline; the cites may have drifted).
- OBSERVED: a delegating consumer with a literal `skip-on-docs-only: true` and no `paths-ignore` gets
  every path `buildable` with the delegation named — re-read 2026-11-30 at `runbook_lane.py:1804-1825` and `:2169-2189`.
- OBSERVED: the `runbook-lane/SKILL.md` sentence at `:776-778` promises an architecture fallback the code never takes for an opted-in delegating workflow — re-read 2026-11-30 at `marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md:774-779`.
- HYPOTHESIS: a caller that delegates with `uses:` and carries no literal opt-in line takes the
  architecture branch, because `_footprint_opt_in` reads literal text — confirm/refute with a test
  checkout (verify-at-outline; the orchestrator's reading was not run).
- Verify-first clause: deliverables 1, 2, 5, 6, 7 and 8 rest on HYPOTHESIS claims. The outline settles each against the implementing
  source before it scopes; a refuted claim re-scopes that deliverable, and a deliverable whose defect
  does not reproduce is recorded as such rather than fixed on the landing's word.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py`:611 — build-verdict tie
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md` — build-verdict sentences (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-change-ledger/scripts/_ledger_core.py`:179 — strict reader (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/build-server-client/scripts/build_server.py`:455 — `_latest_job_id_for_plan` (verify-at-outline)
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/pre_merge_gate.py`:1658 — authorization read
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md`:62 — wait default and build-verdict text
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/ci_verify.py`:1364 — bot-only red run (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/ci_complete_precondition.py` — bot contexts (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py`:3661 — foreign fixed row respond pass (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md`:1104 — Branch 5, Branch 1 and Branch C prose (verify-at-outline)
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-config/scripts/_config_defaults.py`:1264 — wait default
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`:1322 — workflow reading (verify-at-outline)
- OBSERVED: `marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md`:776 — delegating-consumer sentence
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/condense.md`:42 — leaf dispatch (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/standards/handle-open-leaf.md` — frontmatter (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/standards/condense-leaf.md` — new leaf document, name and home decided at outline
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md` — refusal lists (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`:2874 — archive-plan rollback (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_orchestrator_ledger.py`:760 — row-guard race (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md`:565 — relocation sentence (verify-at-outline)
- HYPOTHESIS: `test/plan-marshall/manage-status/` — build-verdict and wait-budget tests (verify-at-outline)
- HYPOTHESIS: `test/plan-marshall/phase-6-finalize/` — pre-merge gate, ci_verify and wait-budget contract tests (verify-at-outline)
- HYPOTHESIS: `test/plan-marshall/plan-orchestrator/` — condense leaf and archive-plan tests (verify-at-outline)
- HYPOTHESIS: `test/plan-marshall/runbook-lane/` — workflow-directory and delegating-consumer tests (verify-at-outline)

## Dependencies and Sequencing

- Depends on: PLAN-LB-181 landed (#2069) — met.
- Overlaps with: none; nothing else is staged or running in this epic.
- Adjacent to: the three documents that issue the review wait calls without a Bash-timeout statement
  (`marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup.md`,
  `marketplace/bundles/plan-marshall/skills/workflow-pr-doctor/standards/automated-review-lifecycle.md`,
  `marketplace/bundles/plan-marshall/skills/tools-integration-ci/standards/pr-review-operations.md`) — they stay untouched
  (see Standing Constraints). The Sonar `undecidable` defect shares the workflow-reading code of
  deliverables 7 and 8 and stays untouched.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-184-open-major-defects-correction.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
