envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:38Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-06 (plan plan-06-choices-from-catalogs), candidate message 015.

Addendum: The failure line, read in the log since: `--field` is not declared for `manage-tasks read` (exit 2, argparse). An invocation error, unrelated to the step intents.

## Candidate lesson: script failure plan-marshall:manage-tasks:manage-tasks

**Context:** This run created 26 tasks, including fix tasks TASK-15, 16, 19 and 26 added during verification triage. Several tasks were re-scoped with `update-step` (for example the TASK-2 read to write-replace change for finding ec0a04). The failure scan lists `manage-tasks` as a notation with a `script_failure` line during 5-execute.

**What happened:** This step did not find the failure line itself; the work log is dominated by repeated build-server wait lines. The decision log shows that the TASK-4 survey moved files to the mutation list while TASK-4 steps 7 to 9 "still read as read steps in the task record". This suggests the step intents were not updated after the survey decision, and it may be related.

**For future plans:** The orchestrator should read the failure line for this notation to classify it (argparse misuse or script defect). When a survey step changes a file from read to write, update the step intent with `manage-tasks update-step` straight away, using the verb and flags from the canonical invocation block.
