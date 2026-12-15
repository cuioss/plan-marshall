envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:21Z

# Candidate lesson: `ci checks wait --head` argparse rejection

Source signal: script-failure cluster, notation `plan-marshall:tools-integration-ci:ci`, marker `[ERROR] ... script_failure`, `failure_kind=argparse_rejection`, `exit_code=2`.

## Occurrence

2026-12-09T22:40:49Z, phase 6, the `ci-verify` step right after the second push (HEAD 68b4ab99):

> `--head` is not declared for `plan-marshall:tools-integration-ci:ci checks wait`: ['adaptive', 'dispatch', 'error-style', 'interval', 'pr-number', 'scope', 'timeout'] — flag `--head` is declared on sibling verb(s): `plan-marshall:tools-integration-ci:ci checks status --head`

## Shape

An agent tried to pin the CI wait to a specific commit with `--head` on `checks wait`. Only `checks status` declares `--head`. `checks wait` waits on the PR (`--pr-number`) as a whole. The step recovered and completed `done` at 22:49:53Z.

The intent was reasonable: right after a push, an agent wants to make sure it waits on the NEW head's checks, not the previous head's checks that are already green. `checks wait` cannot express that intent, so agents reach for the sibling flag.

## Candidate corrective actions

- Rule: `checks wait` takes no `--head`. To bind to a head, poll `checks status --head {sha}`, or confirm the reported head after `checks wait` returns.
- Possible tooling gap: consider whether `checks wait` should accept `--head` so a post-push wait cannot return on stale green checks from the previous head.

Classification (global or epic) is left to the orchestrator.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. Original message `step-up-binding-backchannel-selector-002.md` (sender plan `step-up-binding-backchannel-selector`, 2026-12-09T23:22:19Z).
