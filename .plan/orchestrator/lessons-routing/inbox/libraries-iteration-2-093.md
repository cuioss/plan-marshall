envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:41Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-039, created 2026-12-14T09:20:07Z.

# Candidate lesson: invented qgate verb "query" on manage-findings

- Source: script failure cluster, work log 2026-12-14T05:25:05Z, phase 6-finalize (functional-review author)
- Component: plan-marshall:manage-findings:manage-findings

Marker: script_failure exit_code=2 failure_kind=argparse_rejection. `query` is not a registered verb for
`manage-findings qgate`; registered verbs are add, clear, list, resolve, resolve-by-rule, resolve-evidenced.

Candidate rule: the functional-review author lists Q-Gate findings with `qgate list` (with --phase and optional
--resolution); never paraphrase it as `query`.

Effect in run: one failed call, the review completed.
