envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-14-samm-model-in-german-014.md` (plan lane `plan-14-samm-model-in-german`), filed 2026-12-14T14:36:30Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-6-finalize`, category `anti-pattern`.

component=plan-marshall:phase-6-finalize
category=anti-pattern
source_signal=script_failure_cluster
source_record=script failure: plan-marshall:manage-findings query (argparse rejection, invented verb)

# The finalize dispatcher invented a manage-findings verb

## Context

During finalize of plan-14-samm-model-in-german, the main-context dispatcher called `manage-findings query`. The real verbs are `list`, `get` and the `qgate` noun (`qgate list --phase ...`), so the call failed with an argparse rejection.

## What happened

The dispatcher reported the failure as its own invented verb and corrected it to the canonical verb in the same run; no plan state was damaged.

## Proposed rule

Same "verb-paraphrase" signature as the sibling `manage-status pre-commit-verify-freshness` candidate from this plan: a plausible read verb (`query`) used instead of the declared one (`list`). Check the canonical-invocations block before the call. Likely a merge into an existing lesson, filed together with the sibling candidate.
