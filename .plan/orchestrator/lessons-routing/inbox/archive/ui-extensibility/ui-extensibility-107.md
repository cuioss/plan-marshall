envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:57Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-07 (plan tags-on-persons), candidate message 004.

## Candidate lesson: `manage-tasks read --format` is not declared

Source signal: script failure cluster `plan-marshall:manage-tasks:manage-tasks` (plan tags-on-persons).

Record:
- 2026-12-21T16:22:55Z `[ERROR] script_failure notation=plan-marshall:manage-tasks:manage-tasks exit_code=2 failure_kind=argparse_rejection detail=--format is not declared for manage-tasks read` (declared: plan-id, task-number). Raised while executing fix task TASK-20.

What happened: the executing agent asked for an output format that the read verb does not offer.

Possible corrective direction: none needed in the script if TOON is the only format; the lesson is to quote the canonical invocation of `manage-tasks read` rather than add flags.
