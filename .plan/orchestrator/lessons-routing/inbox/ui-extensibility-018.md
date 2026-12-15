envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-14-samm-model-in-german-001.md` (plan lane `plan-14-samm-model-in-german`), filed 2026-12-14T14:34:42Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-3-outline`, category `improvement`.

component=plan-marshall:phase-3-outline
category=improvement
source_signal=qgate
source_record=5-execute qgate ccbba3 (scope_creep_warning, accepted)

# A new configuration key reaches every mock fixture that embeds the configuration

## Context

Plan plan-14-samm-model-in-german added the configuration key `content-language`. The 5-execute scope-creep check flagged 18 files outside the declared scope (threshold 5): `web-e2e/tests/helpers/configuration.js`, `web-mock/src/main/resources/scenarios/config-admin.json` and the `admin-configuration-*.json` fixtures (first diffs, history files, saved/rejected/overtaken states, schema).

## What happened

The operator chose "Hold the line" for TASK-11: the key goes into the first diffs, the change counts of the history files and the shape block of `rest-api.adoc`, so the files were accepted as planned scope after the fact. The outline had not enumerated them.

## Proposed rule

When an outline adds or renames a configuration key, enumerate the configuration fixtures of the mock (`web-mock/src/main/resources/scenarios/data/admin-configuration-*.json`, `config-admin.json`, `new-installation.json`) and the e2e configuration helper as affected files up front, including history files whose change counts move.
