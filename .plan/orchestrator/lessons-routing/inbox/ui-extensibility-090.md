envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:46Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-21 (plan plan-21-proposals), candidate message 002.

component=plan-marshall:phase-3-outline
category=improvement
source_signal=qgate
source_record=qgate 3-outline 3e0052 (scope_criterion_validator, under_coverage, deliverable 3, resolution taken_into_account)

# Outline missed an ADR sentence that contradicts a new severity split

## Context

PLAN-21 deliverable 3 introduced a severity per validation rule (owner answer D3a: three candidates become warnings that are shown and refuse nothing). Affected files covered `doc/specification/configuration.adoc` only. The Q-Gate content search for "each violation" found ADR-0006, section When a Change Takes Effect, first bullet: "each violation is one ERROR record" - a sentence the split contradicts.

## Observation

Same shape as the sibling finding on deliverable 2: the outline scoped by named page, the validator scoped by statement. The outline was revised to narrow the ADR sentence to error-severity violations.

## Related downstream evidence

The severity split still left two peers inconsistent that only the review bot caught after the PR was open (UNUSED_MESSAGE still classed as error by "every other rule is an error"; `configurable-content.adoc` still saying an unknown icon is refused). A severity or classification change has more restating peers than one content search phrase finds.

## Proposed rule

For a change to a rule's classification (error/warning, refused/accepted), search for every restatement of each affected rule code and of the old blanket phrasing, not only one phrase, and list them in Affected files.
