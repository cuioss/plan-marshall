# PLAN-LB-207: A refused reversal check hands the task back, and the diff recipe and its tests close the remaining silent-clean edges

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-207-reversal-check-error-disposition-and-recipe-hardening.md` and is queued as one row file,
> `queue/PLAN-LB-207.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

PLAN-LB-206 made `reversal_check.py` refuse a diff it cannot read, and the refusal reaches the leaf as `status: error`
on stdout at exit 0. No document says what the leaf does then: `execute-task/SKILL.md` states a disposition only for a
reported reversal and for a `not_checkable` decision, and `workflow.md` says only to keep the envelope. A leaf that
proceeds to the closing `finalize-step` on a refused diff counts an unreadable input as a pass, which is the silent
pass the earlier plan set out to close. This plan states the hand-back for `status: error`, closes the three edges of
the documented recipe and the checker that still read as a clean verdict, and repairs the tests that do not bear the
property they name.

## Deliverables

1. State the hand-back for a refused diff, once. In `execute-task/SKILL.md` § Approved-Decision Binding Contract, add
   the disposition for a `status: error` from the check: the diff is unreadable, so the task stays not-done and hands
   back with the envelope's `error` and `detail`, never a pass and never a `not_checkable` reading; and cross-reference
   it from `workflow.md` § Reversal Check where that section says to preserve the stdout envelope. Consumer-visible
   fields with one criterion each: the new sentence's location (one place), the cross-reference target, and the three
   reported outcomes the contract then names (a reversal, a `not_checkable` decision, a `status: error`); the edges are
   a reader following only `workflow.md`, a reader following only `execute-task/SKILL.md`, and a refusal the
   repository can actually hit (a form feed or U+2028 in a hunk).
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
2. Close the recipe's remaining silent edges in the documents. In `workflow.md` § Reversal Check: pin `--no-color` in the
   producer command so a `color.ui=always` setting cannot change the line shape; state that the leaf checks the
   producer's own exit status before running the check, and that a non-zero exit stops the task and hands back (an
   empty diff file written by a failed `git diff` otherwise reads as a clean verdict with every decision untouched); and
   keep the recipe's flag list stated once beside its one copy. In `execute-task/SKILL.md`: replace the leftover
   pointer to the `git -C` rule at the end of the Enforcement section with the plain-`git` statement, and name, for the
   criteria snapshot's state (`frozen` / `present` / `tampered` / `deleted`) and the "no freeze recorded" test, the
   sanctioned read that reports it, or state that no verb reports it and what the leaf does instead (settled at
   outline). Consumer-visible fields with one criterion each: the recipe command text, the producer-exit-status
   sentence, the plain-`git` statement, and the snapshot-state read; the edges are a repository with
   `color.ui=always`, an unknown `{task_start_sha}` (git exit 128), and a plan with a deleted snapshot.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
3. Make a directory decision readable or refused. A `path_preserved` decision whose `path` names a directory is looked
   up in a map keyed by file path, never matches, and counts as an untouched path with `status: success`, a silent pass
   whose field name claims the path was not touched, even when the diff deletes every file under it. Settle at outline
   whether the check treats such a path as a prefix (a deletion of every file under it is a reversal) or reports the
   decision `not_checkable`; either way the answer is never a pass, `checkable_count` keeps its meaning and no field is
   renamed or removed. State the chosen reading in the module docstring and in `workflow.md`'s decision-path sentence.
   Consumer-visible fields with one criterion each: the result envelope's counts and `not_checkable` list, and
   `untouched_decided_path_count`; the edges are a directory path with every file deleted, a directory path with one
   file changed, a directory path the diff does not touch, a path that is a file, and a trailing-slash spelling.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
4. Repair the tests that do not bear the property they name, and cover deliverables 2 and 3. Each item has a test that
   fails when the behaviour it names is removed: the separator-refusal test exercises a fragment that is NOT the last
   line, so the old parser's phantom block would swallow a later reversal and the refusal is the only thing that
   prevents the silent clean; the `+++` file-header path-mismatch refusal is reached by a fixture whose `---` line
   matches, so the `+++` branch decides; the copy-block refusal and the mnemonic-prefix refusal each have a
   single-variable well-formed control (the same change without `-C`, and the same block with only the prefix
   changed); `test_each_edge_has_its_own_count` tells the no-decisions edge from the prose-only edge by also asserting
   `decisions_count` and `not_checkable`; the recipe test reads the flag list from `workflow.md` instead of
   hard-coding its own copy, so a drift in the document turns it red; and the new directory behaviour of deliverable 3
   has a test per edge with a matched control. A test whose assertion the change alters is rewritten with the reason
   stated, never deleted; the existing tests keep their meaning. Consumer-visible fields with one criterion each: each
   named test and its matched control; the edges are the five items above and the directory edges of deliverable 3.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- The check reports and never reverts, writes or repairs anything; its output stays deterministic for equal input.
- An input the check cannot read is never counted as a pass: the answer is `status: error` at exit 0 with the existing
  error taxonomy, or `not_checkable` for a single decision, never a clean verdict. A refusal is handed back, never
  proceeded past.
- `checkable_count` keeps its current meaning, and a consumer written against today's envelope keeps working: fields
  are added, none is renamed or removed.
- The decisions document format (`{"decisions": [...]}` with `kind`, `path`, `value`) does not change; whether it
  should be backed by a recorded decision form is the operator's open question (L1-1 of the PLAN-LB-202 landing) and is
  not decided here, nor is the missing invocation point (L2-1 of the same landing).
- The separator refusal (a diff line carrying a line separator other than a newline is refused) stays as shipped; the
  operator accepted that trade-off in PLAN-LB-206 and dropping it is a separate decision.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: no document states the leaf's disposition on `status: error` from the check — `execute-task/SKILL.md:67`
  states only a reversal (hand back) and a `not_checkable` decision (confirm by reading), and `workflow.md:86` says only
  to preserve the stdout envelope and never branch on the exit code; `execute-task/SKILL.md:62` says "stops the task and
  hands back" for an unreadable decision source, not for a refused diff (at `5ddbb6ce4`).
- OBSERVED: the recipe `git diff --no-renames --no-ext-diff --no-textconv --full-index --submodule=short
  --src-prefix=a/ --dst-prefix=b/ {task_start_sha} > {diff_file}` carries no `--no-color` and names no exit-status check
  (`marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md:79`), and an empty diff text is not
  refused: the no-header refusal fires only when `text.strip()` is non-empty
  (`marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py:671-675`), so every decision falls to
  the untouched edge with `status: success` (`:776-781`).
- OBSERVED: a decision `path` is looked up exactly in a map keyed by file path (`reversal_check.py:773-776`), so a
  directory path never matches.
- OBSERVED: `execute-task/SKILL.md:30` states the plain-`git` form for a cwd-pinned context while `:44` still sends the
  reader to `worktree-handling.md` for the "`git -C` rule".
- OBSERVED: `execute-task/SKILL.md:62` names the snapshot states `frozen` / `present` / `tampered` / `deleted` and a "no
  freeze recorded in its status" test, and names no verb that reports them; the named read, `manage-files read`, returns
  the raw JSON only.
- OBSERVED: the separator test (`test/plan-marshall/phase-5-execute/test_reversal_check.py:757-765`) places the fragment
  on the last line, so the pre-merge parser already returned `diff_unrecognized` for it; the `+++` mismatch branch
  (`reversal_check.py:651-657`) is not reached by `_MISMATCHED_FILE_HEADER_DIFF` (`test:594-596`), whose `---` line trips
  `:636-640` first; `_COPY_DIFF` (`test:579`) has no well-formed control; the `no-decisions` and `prose-only` cases both
  expect `(0, 0, 0, 0)` (`test:501-502`) and the test body asserts only the four counts (`:541-547`); the recipe test
  builds its flag list from a hard-coded copy (`test:1004-1014`).
- HYPOTHESIS: the snapshot state is reported by a `manage-*` verb the document can name — confirm/refute at outline by
  reading `manage-solution-outline` and `manage-status` for a criteria-snapshot state read; if none exists, deliverable 2
  states what the leaf does in its place and nothing else changes.
- HYPOTHESIS: a directory-prefix match is safe for `line_preserved` and `line_absent` decisions as well as for
  `path_preserved` — confirm/refute at outline by reading the evaluation in `reversal_check.py` (`:770-817`) and the
  decision kinds' documentation; if not, the directory answer is `not_checkable` for the line kinds and a prefix reading
  only for `path_preserved`.
- Verify-first clause: settle at outline, before scoping deliverable 3, whether a directory `path_preserved` decision is
  best read as a prefix or reported `not_checkable`; the choice must keep `checkable_count`'s meaning and add no
  renamed field.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py`
- OBSERVED: `test/plan-marshall/phase-5-execute/test_reversal_check.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: PLAN-LB-217 declares the same files (`execute-task/SKILL.md`, `phase-5-execute/standards/workflow.md`,
  `reversal_check.py`, `test_reversal_check.py`) and is sequenced after this plan by its own dependency line.
  PLAN-LB-206, which shipped the refusal, is merged.
- Adjacent to: the premise question (L1-1) and the missing invocation point (L2-1) of the PLAN-LB-202 landing, and the
  separator refusal's strictness (L1-1 of the PLAN-LB-206 landing), stay out of this plan on purpose; each needs the
  operator's decision.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-207-reversal-check-error-disposition-and-recipe-hardening.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
