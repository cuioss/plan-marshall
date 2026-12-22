envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:35Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-034, created 2026-12-13T12:26:21Z.

# Candidate lesson: manage-status invented verb and misplaced --field

- Source: script failure cluster, notation plan-marshall:manage-status:manage-status (exit 2, argparse_rejection, two failures)

## Observation

1. 2026-12-11T20:36:56Z: `phase_handshake` is not a registered verb for manage-status (the snake_case name looks like an internal module name, not a CLI verb).
2. 2026-12-11T20:51:56Z: `--field` is not declared for manage-status read (declared: --plan-id, --store); --field exists on the metadata and update-field verbs.

## Possible rule

Read a single status field via manage-status metadata --field or get, not read --field; never call module names (phase_handshake) as verbs.
