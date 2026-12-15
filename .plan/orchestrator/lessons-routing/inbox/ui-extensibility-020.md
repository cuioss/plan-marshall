envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-14-samm-model-in-german-003.md` (plan lane `plan-14-samm-model-in-german`), filed 2026-12-14T14:34:58Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-3-outline`, category `improvement`.

component=plan-marshall:phase-3-outline
category=improvement
source_signal=qgate
source_record=5-execute qgate 201753 (scope_creep_warning, accepted)

# A content variant needs its own fixture variant for the browser sweep

## Context

Plan plan-14-samm-model-in-german added a German variant of the SAMM model. The third 5-execute scope-creep check flagged 31 files: the residual set of finding 1e171c plus `web-mock/src/main/resources/scenarios/data/due-workshop-lifecycle-de.json`.

## What happened

The browser sweep (TASK-15, see the plan's `work/sweep-table.md`) found that the Due view needed a fixture variant in the new content language to show the German model texts. The file was accepted as scope after the fact.

## Proposed rule

When a plan adds a content-language variant, the outline lists the fixture variants each affected view needs in that language (one per scenario data file that embeds model text), so the sweep confirms them rather than discovering them.
