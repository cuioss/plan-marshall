# PLAN-LB-225: resolve-workflow reads a bare skill notation as that skill's SKILL.md

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-225.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

Finalize steps that are skills are named by a bare notation, such as `plan-marshall:plan-retrospective` and
`plan-marshall:automatic-review`. When the dispatcher forwards that notation as the `workflow` field, `resolve-workflow`
answers `workflow_not_found` and the dispatched leaf stops. The verb learns the bare form, so every caller is served and no
per-step table row is needed. Source: `lessons-routing-131` (rev 1).

## Deliverables

1. Read `{bundle}:{skill}` as `{bundle}:{skill}/SKILL.md`. The verb resolves the bare form through the same two probes in
   the same order and returns the same payload; `notation` stays the value the caller passed. Consumer-visible fields with
   one criterion each: `status`, `path`, `source`, the probes, and `error` with its `detail`, whose text names both accepted
   forms. The edges are a bare form present in the worktree, a bare form present only in the installed copy, a bare form of
   a skill that does not exist (`workflow_not_found`, with the probes named), an empty or path-like skill segment (`b:`,
   `b:..`, `/abs:s`; refused as today) and every explicit form (unchanged). The existing test that lists `b:s` as malformed
   is rewritten with the reason stated.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: implementer
2. Prove the reported steps resolve. A test takes every bundle-prefixed step of the finalize dispatch roster that names a
   skill and resolves the notation as the roster writes it, against this repository's own tree. It derives the steps from
   the roster and fails when it derives none.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester
3. State the accepted forms where the addressing convention is defined: `ext-point-execution-context-workflow.md` and the
   verb's section in `extension-api/SKILL.md`.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter

Done when: `resolve-workflow` returns the path of a skill's SKILL.md for the bare notation from the worktree and from the installed copy, and answers `workflow_not_found` with the probes named for a bare notation whose skill does not exist; path-like and empty segments are refused as they are today and every explicit form resolves as it does today; every bundle-prefixed skill step of the finalize roster resolves as written, in a test that fails on an empty derivation; both documents name the bare form; each test of a changed behaviour fails without the change, and each has a matched control that differs in the one variable (a control and a pin of unchanged behaviour pass before the change too).

## Standing Constraints

- **No code review on this plan (operator instruction for this batch: "They all are to be run without code-review, so
  each pr needs the skip-bot-review").** The pull request is created with `--label skip-bot-review` in the `ci pr create`
  call itself, after `ci repo label ensure --label skip-bot-review`. The run triggers no reviewer, by comment or
  otherwise, waits for none, and starts no quota or stall recovery. The required-reviewer list is empty for this plan:
  `review-gate` is called WITHOUT `--required-reviewer`, and a missing bot review is not a gap and not a reason to ask.
  Everything else of the merge gate stays: the build gate, green required checks, the lane's own self-review, and
  `review-gate` reporting `merge_allowed: true`. A comment that a bot or a person posts anyway is handled as usual.
- The location restriction stays: a bare notation reaches `SKILL.md` and nothing else, and a reference document is still
  not dispatchable.
- `phase-6-finalize/SKILL.md` and `dispatch-inline-split.md` are read, not changed.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: a notation without a path part returns `None` from the parser and `workflow_not_found` from the verb — read at
  `marketplace/bundles/plan-marshall/skills/extension-api/scripts/extension_api.py` § `parse_workflow_notation`
  (`:229-243`) and § `resolve_workflow` (`:281-295`).
- OBSERVED: the roster names `plan-marshall:plan-retrospective` and `plan-marshall:automatic-review` without a path — read at
  `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/dispatch-inline-split.md`; the dispatch table in
  `phase-6-finalize/SKILL.md` carries a path for `automatic-review` (`:684`) and no row for the retrospective.
- OBSERVED: `test/plan-marshall/extension-api/test_extension_api_resolve_workflow.py` lists `b:s` among the malformed
  notations (`:113-126`).
- HYPOTHESIS: the two steps were dispatched with the bare notation in real runs — the sender ran the verb with it and read
  the answer; the orchestrator did not (verify-at-outline by running the verb).
- Verify-first clause: run the verb with both notations and record the answer before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/extension-api/scripts/extension_api.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/extension-api/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/extension-api/standards/ext-point-execution-context-workflow.md`
- OBSERVED: `test/plan-marshall/extension-api/test_extension_api_resolve_workflow.py`
- OBSERVED: `test/plan-marshall/extension-api/test_execution_context_workflow_resolution.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none
- Adjacent to: a `project:` step (`project:finalize-step-plugin-doctor/SKILL.md`) does not resolve either, because the verb
  never looks in the project's own skill directory. The sender read this and did not run it. It needs a third probe and a
  decision about its order, so it is out of scope and stays recorded in the epic.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-225-resolve-workflow-reads-a-bare-skill.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
