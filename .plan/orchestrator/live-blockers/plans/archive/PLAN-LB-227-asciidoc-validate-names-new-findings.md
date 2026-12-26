# PLAN-LB-227: asciidoc validate can report only the findings a change introduced

epic: live-blockers
workstream: WS-06

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-227.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

`asciidoc validate` lists every finding in the files it reads. In a repository with old findings a plan cannot tell which
ones its own change added, so it either triages old debt or waves the whole list through. A baseline option compares with a
git ref and reports the new ones. Source: `lessons-routing-135` (a domain item, low severity, filed under the standing rule
for domain bundles).

## Deliverables

1. Add `--baseline-ref REF` to `asciidoc validate`. With it, the verb validates each file as it stands and as it stood at the
   ref, and reports only the findings that are new, beside the total count and the new count. A finding is matched by its file,
   its type and its content, not by its line number, so an old finding that moved is not new; two equal findings are matched by
   count. A file that did not exist at the ref has only new findings. A file that could not be read at the ref is named, and
   its findings are reported as undecided, never as clean and never dropped. Without the option nothing changes.
   Consumer-visible fields with one criterion each: `status`, the reported findings, the total count, the new count and the
   list of files unreadable at the ref. The edges are no new finding beside old ones, one new finding, an old finding moved by
   an insertion, a duplicated finding, a new file, a renamed file (settle at outline and document), an unknown ref (an error,
   nothing reported) and a path outside a git repository (an error).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: implementer
2. Document the option in `ref-asciidoc/SKILL.md`: the argument, the added fields, the matching rule, and that old findings
   stay visible in the total.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter

Done when: `asciidoc validate --baseline-ref REF` reports exactly the findings absent at the ref together with the total and the new count, an old finding whose line moved is not reported as new, and a second copy of an old finding is; a file unreadable at the ref is named and makes the answer something other than clean; an unknown ref and a path outside a repository are errors; the output without the option is unchanged; each edge has a test, each test of a changed behaviour fails without the change, and each has a matched control that differs in the one variable (a control and a pin of unchanged behaviour pass before the change too).

## Standing Constraints

- **No code review on this plan (operator instruction for this batch: "They all are to be run without code-review, so
  each pr needs the skip-bot-review").** The pull request is created with `--label skip-bot-review` in the `ci pr create`
  call itself, after `ci repo label ensure --label skip-bot-review`. The run triggers no reviewer, by comment or
  otherwise, waits for none, and starts no quota or stall recovery. The required-reviewer list is empty for this plan:
  `review-gate` is called WITHOUT `--required-reviewer`, and a missing bot review is not a gap and not a reason to ask.
  Everything else of the merge gate stays: the build gate, green required checks, the lane's own self-review, and
  `review-gate` reporting `merge_allowed: true`. A comment that a bot or a person posts anyway is handled as usual.
- The ref is untrusted input: git is called with an argument list and the ref cannot be read as an option.
- The verb reads the old content from git and never touches the working tree or the index.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: `validate` takes `--path`, `--format` and `--ignore` only — read at
  `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/asciidoc.py` (`:51-60`).
  - verdict: corroborated | checked_at: 41260903e | by: live-blockers/cleanup | rescoped: n/a | evidence: asciidoc.py validate subparser takes --path, --format and --ignore; file unchanged since staging
- OBSERVED: the verb answers `non_compliant` on any error or warning in the files read, with totals over all of them — read at
  `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_validate.py` § `cmd_validate` (`:126-163`).
  - verdict: corroborated | checked_at: 41260903e | by: live-blockers/cleanup | rescoped: n/a | evidence: cmd_validate answers non_compliant when total errors or total warnings are not zero over all files read
- HYPOTHESIS: `check_file_compliance` can be split so that it checks content that is not on disk — confirm/refute at the same
  file (`:79-123`) (verify-at-outline).
  - verdict: corroborated | checked_at: 41260903e | by: live-blockers/cleanup | rescoped: n/a | evidence: check_file_compliance reads the file in its first line and works on the content string alone afterwards, so the check can be split from the read

## Expected Surface

- OBSERVED: `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/asciidoc.py`
- OBSERVED: `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_validate.py`
- OBSERVED: `marketplace/bundles/pm-documents/skills/ref-asciidoc/SKILL.md`
- OBSERVED: `test/pm-documents/ref-asciidoc/test_asciidoc.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none
- Adjacent to: the callers of `asciidoc validate` in `recipe-doc-verify` and `ref-documentation` keep the call without the
  option; whether one of them should use it is not part of this plan.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-227-asciidoc-validate-names-new-findings.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
