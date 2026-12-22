envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:35Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-035, created 2026-12-13T12:26:25Z.

# Candidate lesson: reversal_check rejected --plan-id at the router

- Source: script failure cluster, notation plan-marshall:phase-5-execute:reversal_check (exit 2, argparse_rejection, 2026-12-11T20:27:56Z)

## Observation

reversal_check.py {check} rejected --plan-id plan-03-store-leftovers as unrecognized. The flag was placed where the router does not declare it.

## Possible rule

Pass flags after the check verb only if check declares them; consult reversal_check.py check --help.
