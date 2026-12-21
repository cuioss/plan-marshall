envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:36Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-037, created 2026-12-13T12:26:34Z.

# Candidate lesson: verdict_currency rejected --plan-id at the router

- Source: script failure cluster, notation plan-marshall:phase-6-finalize:verdict_currency (exit 2, argparse_rejection, 2026-12-13T11:07:55Z)

## Observation

verdict_currency.py {classify,changed-paths} rejected --plan-id plan-03-store-leftovers as unrecognized.

## Possible rule

Check whether classify or changed-paths declares --plan-id after the verb before forwarding it; this is the same router-position class as reversal_check and manage-change-ledger in this plan.
