# PLAN-LB-206: The reversal check fails closed on a diff it cannot read, and its docs follow the contract

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-206-reversal-check-fail-closed-diff-parsing.md` and is queued as one row file,
> `queue/PLAN-LB-206.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

`reversal_check.py`, which PLAN-LB-202 shipped to report a task diff that undoes an approved decision, passes
silently when it cannot read the diff: a `diff --git` header it cannot split sets the current block to nothing, every
decision then misses its path, and the run reports checkable and clean with zero reversals. The documented diff recipe
does not pin the path prefixes, so a developer's `diff.mnemonicPrefix` setting is enough to trigger it. This plan makes
the check refuse a diff it cannot read, pins the prefixes in the documented recipe, closes the neighbouring
silent-clean shapes in the same parser, makes the output show each edge it claims to show, and corrects the two skill
documents where they restate the rule, mis-order a list or contradict the repository rules.

## Deliverables

1. Make the diff parser fail closed. A `diff --git` header the parser cannot split into one path is refused with the
   existing unrecognised-diff error, never accepted as "no current file". The same refusal applies to the shapes that
   today parse as clean: a copy block (`copy from` / `copy to`, produced by `-C` or `--find-copies`), a block cut
   mid-hunk or with trailing blocks missing, and a diff line fragmented by a line separator other than a newline
   (`\x0b`, `\x0c`, `\x1c`-`\x1e`, `\x85`, U+2028, U+2029, a lone `\r`) so that no fragment can open a phantom block.
   The `_parse_diff` docstring and the code state the same refusals. Consumer-visible fields with one criterion each:
   the `status`/`error` envelope for each refused shape and its detail text; the edges are `c/` and `w/` mnemonic
   prefixes, `diff.noprefix`, a copy block, a block cut after one hunk, a block cut before any hunk, a content line
   carrying each separator character, and a well-formed multi-block diff that must still parse unchanged.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Make the output show each edge it names. The documentation promises four visible edges: no approved decisions, a
   decision with no checkable form, a diff that touches a decided path without reversing it, and a diff that reverses
   one. Three are visible fields; a decided path the diff does not touch and a decided path the diff touches without
   reversing it both only increment `checkable_count`. Add one field per edge that is missing, so the third edge is
   readable, and state in the field's name which edge it counts. Consumer-visible fields with one criterion each: the
   new count fields in the result envelope, and `checkable_count`, whose meaning must not change; the edges are no
   decisions, only prose decisions, an untouched decided path, a touched-not-reversed path, and a reversal.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Pin the diff recipe and correct the two skill documents. The documented producer command carries explicit
   `--src-prefix=a/ --dst-prefix=b/` (or the equivalent that Git version support allows, decided at outline) so a
   local `diff.mnemonicPrefix` or `diff.noprefix` cannot change the header shape. In the same documents: state the
   three decision sources and the hand-back disposition once, in `execute-task/SKILL.md`, and cross-reference them from
   `workflow.md` where the rule is restated today; replace the inline restatement of the canonical command with the
   cross-reference to the `phase-5-execute/SKILL.md` Canonical invocations section its own rule requires; move the
   reversal-guard paragraph out of the two-item "Guard-before-report ordering" list so the list is whole; use the plain
   `git` form the cwd-pinned context prescribes in place of `git -C {worktree}`; and name, for each of the three
   decision sources, the sanctioned read path (a `manage-*` verb) or state that the leaf reads the one file the skill
   already loads, so no instruction asks for a direct `.plan/` read the hard rule forbids. Consumer-visible fields with
   one criterion each: the recipe command text, the one location of the source list, and the cross-reference targets;
   the edges are a reader following only `workflow.md`, a reader following only `execute-task/SKILL.md`, and a
   repository with `diff.mnemonicPrefix=true` set.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
4. Add the tests. Every refused shape of deliverable 1 has a test that fails against today's parser, including a
   multi-block diff where the unsplittable header is not the first block (the state reset across blocks); the new count
   fields of deliverable 2 each have a test; and a test generates the diff through the documented recipe in a repository
   configured with `diff.mnemonicPrefix=true` and asserts the check reads it. The existing 34 collected tests keep their
   meaning; a test whose assertion the new behaviour changes is rewritten with the reason stated, never deleted.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- The check reports and never reverts, writes or repairs anything; its output stays deterministic for equal input.
- An input the check cannot read is never counted as a pass: the answer is `status: error` at exit 0 with the existing
  error taxonomy, or `not_checkable` for a single decision, never a clean verdict.
- `checkable_count` keeps its current meaning, and a consumer written against today's envelope keeps working: fields
  are added, none is renamed or removed.
- The decisions document format (`{"decisions": [...]}` with `kind`, `path`, `value`) does not change; whether it
  should be backed by a recorded decision form is the operator's open question (L1-1 of the PLAN-LB-202 landing) and is
  not decided here.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: an unsplittable `diff --git` header sets `current = None` and the parser continues without an error —
  read at `marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py` § `_parse_diff` (line 286)
  and § `_diff_git_path` (lines 218-240); `_strip_diff_prefix` (lines 205-207) strips only `a/` and `b/`. The
  `_parse_diff` docstring (lines 258-262) states that a header which cannot be split unambiguously is refused, which the
  code does not do.
- OBSERVED: every decision whose path is absent from `changes` increments `checkable_count` and continues
  (`reversal_check.py:412-416`), so a parser that produced no entries yields a clean verdict with no reversal.
- OBSERVED: only `rename from` / `rename to` is refused (`reversal_check.py:291-295`); `copy from` / `copy to` falls
  through. Truncation is detected only for a header with no following line (`:271-276`, `:288-289`): any following line,
  even blank, sets `block_content`.
- OBSERVED: the parser iterates `text.splitlines()` (`reversal_check.py:278`) over text read with `read_text`
  (`:463`), so the separators `str.splitlines` honours beyond `\n` split a content line.
- OBSERVED: the two edges of the "touched decided path" kinds increment `checkable_count` only (`:413-416` and
  `:438-444`), while `workflow.md:87` states four visible edges.
- OBSERVED: the documented producer is `git -C {worktree} diff --no-renames {task_start_sha}` with no prefix pin
  (`marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md:84`).
- OBSERVED: the three decision sources and the hand-back disposition are stated in
  `marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md:59-65` and again at `workflow.md:79`, `:83` and
  `:86-87`, although `workflow.md:68` says the rule is stated once and not to restate it; the canonical command is
  restated at `workflow.md:74-77`; the reversal-guard paragraph at `workflow.md:108` sits inside the two-item
  "Guard-before-report ordering" list and the next bullet follows it with no blank line; the sources are named only as
  raw `.plan/local/plans/{plan_id}/...` paths at `execute-task/SKILL.md:61-63`.
- HYPOTHESIS: the documented recipe's `git -C {worktree}` conflicts with the cwd-pinned rule of the phase-5 context —
  confirm/refute at outline by reading the persona git-targeting rule the landing cites (`plan-marshall:persona-plan-marshall-agent`);
  if the rule permits `-C` there, drop that single correction and nothing else changes.
- HYPOTHESIS: `git diff --src-prefix=a/ --dst-prefix=b/` restores the `a/` and `b/` headers under
  `diff.mnemonicPrefix=true` and `diff.noprefix=true` on the Git versions the project supports — confirm/refute at
  outline by running it under both settings; `--default-prefix` is the alternative where the Git version has it.
- Verify-first clause: settle at outline whether the fail-closed refusal should be one error code for all unreadable
  shapes or one per shape; the existing taxonomy has `ERROR_DIFF_UNRECOGNIZED` and `ERROR_DIFF_RENAME_SHAPE`. If
  a new code is added, the exit-code section of `workflow.md` and the invocation's registration stay in step.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md`
- OBSERVED: `test/plan-marshall/phase-5-execute/test_reversal_check.py`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/phase-5-execute/SKILL.md` (verify-at-outline: changes only if a new error code or a changed canonical invocation must be registered there)

## Dependencies and Sequencing

- Depends on: none (PLAN-LB-202, which shipped the check, is merged)
- Overlaps with: none observed; the surface is checked against PLAN-LB-200, 201, 203, 204 and 205 by the corpus
  cross-check recorded in `epic.md`
- Adjacent to: the missing invocation point (L2-1 of the PLAN-LB-202 landing — no script, numbered step or finalize-step
  calls the check) and the premise question (L1-1) stay out of this plan on purpose; each needs the operator's decision.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-206-reversal-check-fail-closed-diff-parsing.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
