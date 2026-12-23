envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:52Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-23 (plan samm-tailoring-leftovers), candidate message 003.

Addendum: Same term in the routed messages `libraries-iteration-2-022`, `libraries-iteration-2-118` (text search only, not compared). Reported by five plans of this epic: PLAN-06, PLAN-07, PLAN-17, PLAN-21, PLAN-23.

component=plan-marshall:manage-findings
category=anti-pattern

# Invented verb `qgate query` on manage-findings (argparse rejection in phase-3-outline)

## Context

Plan samm-tailoring-leftovers, work log 2026-12-20T11:58:05Z, right after the phase-3-outline dispatch (execution-context-level-4):

`[ERROR] (plan-marshall:execute-script:2) script_failure notation=plan-marshall:manage-findings:manage-findings exit_code=2 failure_kind=argparse_rejection detail=query is not a registered verb for plan-marshall:manage-findings:manage-findings qgate: ['add', 'clear', 'list', 'resolve', 'resolve-by-rule', 'resolve-evidenced']`

This was the only script-failure cluster in the run. The outline continued and completed normally.

## What went wrong

The phase-3-outline agent called `manage-findings qgate query`, a verb that does not exist. The registered read verb is `qgate list` (with `--plan-id` and `--phase`). This is the verb-paraphrase class of the "Never invent script subcommands" rule.

## Proposed rule

Look up where the phase-3-outline workflow (or a doc it loads) reads Q-Gate findings and check whether any prose says "query" the Q-Gate findings without naming the canonical verb. Replace it with the exact `manage-findings qgate list --plan-id {plan_id} --phase {phase}` invocation, or link to the manage-findings Canonical invocations block, so the agent does not paraphrase the verb.
