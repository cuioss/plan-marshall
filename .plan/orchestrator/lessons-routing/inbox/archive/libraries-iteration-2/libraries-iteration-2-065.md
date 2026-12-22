envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:34Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-030, created 2026-12-13T12:26:03Z.

# Candidate lesson: architecture search rejected with --plan-id before the verb

- Source: script failure cluster, notation plan-marshall:manage-architecture:architecture (exit 2, argparse_rejection, 2026-12-11T11:49:35Z)

## Observation

Invocation: architecture.py --plan-id plan-03-store-leftovers search --content --pattern '\.pseudonym\('. The script does not take --plan-id in that position.

## Possible rule

Do not add --plan-id to architecture calls by rote; check the script's declared flags (search takes --content and --pattern).
