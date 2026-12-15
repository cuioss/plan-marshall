envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:47Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-12-keyboard-shortcuts-015.md` (plan lane `plan-12-keyboard-shortcuts`), filed 2026-12-13T20:33:31Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:automatic-review`, category `anti-pattern`.

title=Fix ci checks pull-request-runs invocation rejected with --plan-id

## Context

In the last automatic-review pass of plan-12-keyboard-shortcuts (20:07:37Z) the call `ci --plan-id plan-12-keyboard-shortcuts checks pull-request-runs --pr-number 150` exited 2 with "unrecognized arguments: --plan-id". The pass still completed, but the PR-wide not_triggered observable was not read through the documented verb on that pass.

## Root cause

The --plan-id router flag and the checks pull-request-runs sub-verb disagree on where --plan-id is accepted; the leaf's invocation (or the workflow's canonical block) does not match the ci parser.

## Proposed action

Check the automatic-review workflow's canonical invocation for `checks pull-request-runs` against `ci --help` / `ci checks --help`, correct the documented flag position (or drop --plan-id if the verb does not take it), and add the shape to the argparse-rejection recurrence list.

## Evidence

- aspect: script_failure_analysis — invented_flag, plan-marshall:tools-integration-ci:ci checks, exit 2, 2026-12-13T20:07:37Z
- work.log ERROR 2e8952 — script_failure notation=plan-marshall:tools-integration-ci:ci failure_kind=argparse_rejection
