envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:42Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-040, created 2026-12-14T09:20:10Z.

# Candidate lesson: --plan-id placed before the verb on manage-architecture search

- Source: script failure cluster, work log 2026-12-14T07:18:46Z, phase 6-finalize (finalize-step-simplify)
- Component: plan-marshall:manage-architecture:architecture

Marker: script_failure exit_code=2 failure_kind=argparse_rejection. The call was
`architecture.py --plan-id forms-leftovers search --content --pattern '<regex alternation>'`. The architecture script
rejected the router-position --plan-id (and the pattern carried regex escapes and alternation).

Candidate rule: call `architecture search --content --pattern P` with flags as its own canonical invocation declares
(no pre-verb --plan-id); check the script's --help before forwarding --plan-id. Whether --pattern accepts a regex
alternation needs checking against the verb's contract.

Effect in run: one failed call, the simplify step completed.
