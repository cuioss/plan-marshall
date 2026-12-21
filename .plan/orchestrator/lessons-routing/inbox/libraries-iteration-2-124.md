envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-21T14:34:04Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-07, plan-marshall plan plan-07-directory-contacts), inbox message plan-07-directory-contacts-007, created 2026-12-21T13:42:13Z.

# Candidate lesson 7/8: script verbs were called with invented or misplaced flags

## What happened

`manage-logging signal-scan` counts 25 script_failure markers (all argparse rejections) across 11 notations: build-maven:maven, manage-architecture:architecture, manage-change-ledger, manage-findings, manage-plan-documents, manage-references, manage-status, manage-tasks, phase-6-finalize:ci_verify, phase-6-finalize:review_support, plan-marshall:phase_handshake. The next call corrected each one. Samples from the work log:

- `build-maven:maven wait`: no such verb (1faf90). The build-server long-poll is not a maven verb.
- `manage-findings query`: no such verb (2f35c4). `manage-findings list --limit`: undeclared flag (6ef3b9).
- `manage-change-ledger ... --plan-id`: the router does not declare it (20f93a).
- `review_support validate --findings-file`: the flag is `--verdict-file` (6a8ecf).
- `ci_verify run`: required `--final-status`, `--provider` and `--wait-outcome` were missing, and then `--wait-outcome` was given an invalid choice (3046bb, 4a7336).

## Evidence

signal-scan: signal_3_count 11, by_class script_failure 25. Work-log hashes 1faf90, 2f35c4, 6ef3b9, 20f93a, 6a8ecf, 3046bb, 4a7336.

## What to do differently

Before the first call of a script verb in a session, take its flags from the script's canonical-invocation block or from `--help`. Never take them from the workflow prose or from the name of a neighbouring verb. Put `--plan-id` only where that script's parser declares it. For `ci_verify run`, map the wait result to the closed choice set (completed, deadline_exceeded) before the call. Tooling: the workflow docs that call `ci_verify run` and `review_support validate` could show the full flag set inline.
