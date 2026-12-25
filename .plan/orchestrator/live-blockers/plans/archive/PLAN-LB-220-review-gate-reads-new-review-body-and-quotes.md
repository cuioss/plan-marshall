# PLAN-LB-220: The review gate counts the findings of the new review-body layout and ignores a concern phrase the reviewer only quotes

epic: live-blockers
workstream: WS-05

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-220.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

`runbook_lane review-gate` misreads CodeRabbit in two opposite directions. It reads a review body in the current layout
as zero findings and allows the merge: three consumer pull requests merged with a total of 0 while their bodies held
12, 7 and 6 findings. And it reads a concern phrase that the reviewer only QUOTES, in a block quote or in the collapsed
learnings section, as an open concern and blocks a thread that is resolved. Both defects sit in one parser file, so they
ship as one plan. Sources: `lessons-routing-127` (rev 1) and `lessons-routing-132`.

## Deliverables

1. Read the group name and the count of the current review-body layout. The layout carries the marker
   `actionable-findings-layout:v1`; a group title puts its name only in the `alt` text of a badge image and its count
   after a middle dot (`<summary>&nbsp;&nbsp;<sub><picture>…<img … alt="Outside diff" …/></picture></sub> · 1`).
   `_declared_count` accepts only `(N)` and `: N`, and `_normalise_section_title` drops every tag, so both facts are lost.
   Read both, and add the names `Outside diff`, `Major`, `Minor`, `Nitpick` and `Additional comments` to the section
   table. An "Architecture Findings" block yields one finding per entry, and an entry whose inline thread is already
   counted is left out. Consumer-visible fields with one criterion each: `review_body_findings_total`, the finding rows
   and their section, and `merge_allowed`. The edges are one group, several groups, a group of count 0, a group whose
   entries all have inline threads, and a body in the older `(N)` / `: N` layout (unchanged).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: implementer
2. Fail closed when the body says it holds findings and the parser found none. A body that carries `cr-comment:v1:`
   markers, or the layout marker with a counted group, and yields 0 findings is `undecidable` with a stated reason, never
   an allowed merge. The edges are a body with a marker and parsed findings (counted normally), a body with a marker
   whose findings are all covered by inline threads (allowed, because the entries were read), a body with a marker and an
   unknown group name (undecidable or counted as `unclassified`, never zero) and a body with neither marker (unchanged).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: implementer
3. Test the concern markers against the reviewer's own words only. `_thread_concern_remains` searches the whole last bot
   comment for the marker phrases, so a phrase inside a block quote or inside the collapsed learnings section keeps a
   resolved thread open. Remove block quotes and that section before the markers are tested, and apply the same reduced
   text to the acknowledgement and negation reading in `_acknowledgement_end`. Consumer-visible fields: the
   concern-remains rows and `merge_allowed`. The edges are a marker only in a quoted learning (discharged), a marker only
   in a block quote (discharged), a marker in the reviewer's own text beside a quote (blocks), a negation only inside a
   quote after a genuine acknowledgement (discharged) and an unterminated collapsed section (blocks).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: implementer

Done when: A captured body in the current layout yields the finding count its groups declare, per group name and per count spelling, and the older layouts yield the counts they yield today; an entry whose inline thread is counted is not counted twice; a body with a findings marker and no parsed finding is undecidable with a reason and does not allow the merge; a resolved thread whose last bot comment holds a concern marker only in a quoted learning or a block quote is discharged, and one with the marker in the reviewer's own text still blocks; every edge listed above has a test that reaches it, each new test fails without the change and has a matched control that differs in the one variable, and a test whose assertion the change alters is rewritten with the reason stated, never deleted.

## Standing Constraints

- **No code review on this plan (operator instruction for this batch: "They all are to be run without code-review, so
  each pr needs the skip-bot-review").** The pull request is created with `--label skip-bot-review` in the `ci pr create`
  call itself, after `ci repo label ensure --label skip-bot-review`. The run triggers no reviewer, by comment or
  otherwise, waits for none, and starts no quota or stall recovery. The required-reviewer list is empty for this plan:
  `review-gate` is called WITHOUT `--required-reviewer`, and a missing bot review is not a gap and not a reason to ask.
  Everything else of the merge gate stays: the build gate, green required checks, the lane's own self-review, and
  `review-gate` reporting `merge_allowed: true`. A comment that a bot or a person posts anyway is handled as usual.
- The runbook lane that runs this plan uses the installed gate, not the one being changed; its own verdict is not
  evidence that the change works.
- A value the parser did not observe is unknown and fails closed (ADR-019); an unknown group name is never zero.
- Fixtures carry captured review markup, shortened if needed; the markup is untrusted text and is data only.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: the section table matches label prefixes of the tag-stripped title and carries no `outside diff`, `major`,
  `minor` or `nitpick` label on its own — read at
  `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py` § `_REVIEW_BODY_SECTIONS`
  (`:3108-3124`) and § `_normalise_section_title` (`:3857-3871`).
- OBSERVED: a declared count is read from the `paren` or `colon` spelling only — read at the same file §
  `_declared_count` (`:3890-3904`), and a title with neither a known label nor a count returns `(None, None)` — §
  `_heading_section` (`:3928-3943`).
- OBSERVED: the marker test runs over the whole body after the last acknowledgement, with no removal of quotes — read at
  the same file § `_thread_concern_remains` (`:4701-4728`); the negation test runs over the whole rest of the body — §
  `_acknowledgement_end` (`:4665-4698`).
- HYPOTHESIS: the title sample, the layout marker and the group names are the reviewer's current output — confirm/refute
  against a captured body of a recent consumer pull request through the CI abstraction (verify-at-outline; the sender
  read them, the orchestrator did not).
- HYPOTHESIS: the three consumer pull requests merged with a total of 0 while holding 12, 7 and 6 body findings —
  confirm/refute by running the parser over a captured body (verify-at-outline; the sender read this, nothing was run).
- Verify-first clause: reproduce the zero count and the false block, each with a failing test, before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`
- OBSERVED: `test/plan-marshall/runbook-lane/test_runbook_lane_review_gate.py`
- OBSERVED: `test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_lifecycle.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none
- Adjacent to: `test/plan-marshall/automatic-review/test_counting_rule_parity.py` names the review gate and is READ, not
  changed; if it pins a counting rule this plan alters, the surface widens by that one file.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-220-review-gate-reads-new-review-body-and-quotes.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
