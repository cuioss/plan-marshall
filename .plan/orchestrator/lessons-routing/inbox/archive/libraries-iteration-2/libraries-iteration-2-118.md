envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-17T13:51:38Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-21, plan-marshall plan binary-content-streaming), inbox message binary-content-streaming-006, created 2026-12-17T12:05:56Z.

# Script calls with made-up verbs and misplaced flags (7 failure clusters, 18 failures)

Component: plan-marshall (script invocation discipline in finalize envelopes)

What happened: signal-scan counted 18 script_failure markers across 7 notations, nearly all argparse rejections. Examples from the log:
- `manage-findings query` and `manage-findings qgate query` (no `query` verb; the read verb is `list`), twice.
- `architecture --plan-id ... search --content ...` (`--plan-id` placed before the verb, where the parser does not accept it), twice in one code review.
- `manage-change-ledger ... --plan-id` (that script does not declare `--plan-id`).
- `review_support validate --findings-file` (the flag is `--verdict-file`).
- `review_support accept-scope` (verb not registered; see the separate candidate).
- One `manage-status` failure was not an argparse error: a worktree commit carried no `kind=change` ledger row, so its row had to be appended by hand.

Corrective rule: before the first call of a script verb in an envelope, take the verb and flag names, and the position of `--plan-id`, from the script's canonical-invocation block or `--help`, never from memory. A commit made outside the phase-5 settlement owes its change-ledger row at the time of the commit.
