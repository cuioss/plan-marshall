envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:11:44Z

## Candidate lesson: pre_merge_gate merge rejects --conflict-merge-route

Source: script-failure cluster `plan-marshall:phase-6-finalize:pre_merge_gate` (plan plan-24-incident-report-leftovers, work log 2026-12-19T13:51:18Z, hash e4754e).

### What happened

In branch-cleanup, after the pre-merge ADR gate and the review barrier both reported clean, the merge call
failed:

```text
script_failure notation=plan-marshall:phase-6-finalize:pre_merge_gate exit_code=2
failure_kind=argparse_rejection
detail=`--conflict-merge-route` is not declared for `plan-marshall:phase-6-finalize:pre_merge_gate merge`:
['admin-merge-on-stuck-state', 'delete-branch', 'plan-id', 'pr-number', 'project-dir', 'route', 'strategy']
```

The merge then went through: PR #178 was enqueued through the merge queue and confirmed merged. So the
rejected flag cost one retry and did not block the run.

### Candidate rule

`pre_merge_gate merge` declares `--route`, not `--conflict-merge-route`. Either the branch-cleanup workflow
prose names a flag the script does not declare (doc/script drift), or the caller invented the flag from the
surrounding prose. Callers must take the flag names from the verb's declared set.

### Classification hint

plan-marshall defect, component `plan-marshall:phase-6-finalize` (branch-cleanup workflow and/or the
`pre_merge_gate` script). Recurrence signature: verb-paraphrase of a flag name. Classification is left to the
orchestrator.
