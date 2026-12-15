# PLAN-LB-213: The Java standards state the reused-LogRecord check and the unicode-escape literal rule

epic: live-blockers
workstream: WS-06

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-213-java-logging-reuse-and-unicode-escape-rules.md` and is queued as one row file,
> `queue/PLAN-LB-213.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

Two domain-bundle standards each lack one rule a consumer repository hit. The `LogMessages` documentation guidance has
no rule for reusing an existing `LogRecord` at a new call site, so a new emitting path leaves the holder's Javadoc and
`LogMessages.adoc` stale: the Update Synchronization table covers adding, changing, re-identifying, deleting and
re-prefixing a record, but not a new call site of an unchanged one. And neither `junit-core` nor `java-core` says that
javac translates `\uXXXX` sequences before lexing, including inside string literals, so a test asserting an expected
escaped form with a single backslash silently puts the raw invisible character back into the assertion and inverts the
test. This plan adds the two rules. Both findings are low severity and bundle content.

## Deliverables

1. Add the reused-record row to the `LogMessages` documentation guidance. In `logmessages-documentation.md`, add a row to
   the Update Synchronization table: when a code path starts emitting an existing `LogRecord`, re-check the record's
   Description / when-logged text in the holder and in `LogMessages.adoc`, or state why it stays correct. Consumer-visible
   fields with one criterion each: the new row's trigger, its action and its place beside the existing rows; the edges are
   a reused record at a new path (the row), a record whose description already covers the path (the "state why" answer)
   and the existing five rows (unchanged).
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
2. Add the unicode-escape literal rule to the Java test standards. In `junit-core`, state that a test literal for an
   escaped form or an invisible character is written with a doubled backslash (`"\\u200b"`) or built from a code-point
   constant, never with a single `\u`, because javac translates the escape before lexing, inside string literals too; in
   `java-core`, add a pointer to that rule. Consumer-visible fields with one criterion each: the rule's location (one
   place, `junit-core`), the pointer in `java-core` and one worked example (the six visible characters versus the one
   raw character); the edges are U+200B and U+FEFF, a doubled backslash, a code-point constant and the raw-bidi attack
   literals of `cui-http-testing` (a different rule, referenced, not restated).
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter

## Standing Constraints

- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating; the rule lives once and `java-core` points at it.
- The existing Update Synchronization rows and the `cui-http-testing` attack-literal guidance keep their wording.
- Examples show the visible escape in a fenced code block, never the raw invisible character.

## Claim Labels

- OBSERVED: the Update Synchronization rows sit at `pm-dev-java-cui/skills/cui-logging/standards/logmessages-documentation.md:143`
  and `:149-155` and none covers a reused record at a new code path (leaf reading by the lessons sweep at `4c796d0b8`,
  not re-read by the orchestrator).
- OBSERVED: no rule on `\uXXXX` translation exists in `pm-dev-java/skills/junit-core/` or `java-core/`; the only matches are
  a sanitizer example in `java-security` and `cui-http-testing` (leaf search by the lessons sweep, not re-read by the
  orchestrator).
- OBSERVED: consumer evidence is git-document-repository `plan-05-timestamp-leftovers` (PR 136, `GIT_TIMESTAMP-100`
  described as "authority could not be reached" until code review) and TokenSheriff plan
  `sanitiser-hardening-and-json-escaping` (Q-Gate 446ac6, U+200B and U+FEFF written raw); the figures are the consumers'
  reports.
- HYPOTHESIS: the row belongs in the Update Synchronization table rather than in a separate section — confirm/refute at
  outline by reading `logmessages-documentation.md` § Update Synchronization (verify-at-outline).
- HYPOTHESIS: `junit-core`'s standards document set has one natural home for test-literal rules — confirm/refute at outline
  by reading the `junit-core` standards listing and `SKILL.md`; the reviewing leaf recorded the absence, not the
  location.
- Verify-first clause: the two absences are asserted by a leaf search; re-run the search at outline before adding either
  rule, so a rule that already exists under another wording is cross-referenced instead of duplicated.

## Expected Surface

- OBSERVED: `marketplace/bundles/pm-dev-java-cui/skills/cui-logging/standards/logmessages-documentation.md`
- OBSERVED: `marketplace/bundles/pm-dev-java/skills/junit-core/SKILL.md`
- OBSERVED: `marketplace/bundles/pm-dev-java/skills/java-core/SKILL.md`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none observed; no other live or staged spec declares these files
- Adjacent to: the plan-marshall outline half of the reused-record finding is `lessons-routing-049` and is not filed
  here; the plan-document half of the escape finding (write invisible characters as visible escapes in plan text) was
  graded low and not filed.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-213-java-logging-reuse-and-unicode-escape-rules.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
