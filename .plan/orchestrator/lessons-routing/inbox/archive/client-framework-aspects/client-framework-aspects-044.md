envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:20Z

# Candidate lesson: repeated `architecture search` argparse rejections (4 calls)

Source signal: script-failure cluster, notation `plan-marshall:manage-architecture:architecture`, marker `[ERROR] ... script_failure`, `failure_kind=argparse_rejection`, `exit_code=2`.

## Occurrences in this run

1. 2026-12-09T17:05:47Z (phase 5, TASK-11 doc sweep): `architecture.py --plan-id step-up-binding-backchannel-selector search --content --pattern 'CLIENT-3[0-5]'`
2. 2026-12-09T17:54:45Z (phase 5): `--path` is not declared for `architecture search` (declared flags: category, content, ignore-case, literal, pattern, plan-id, pre, pre-ref, project-dir); the logged hint says `--path` lives on sibling verb `which-module`.
3. 2026-12-09T22:15:41Z (phase 6 review round): `architecture.py --plan-id step-up-binding-backchannel-selector search --content --pattern 'replayGuard|class LogoutTokenReplayGuard|getSessionId'`
4. 2026-12-09T22:50:02Z (phase 6, automatic-review envelope): `architecture.py --plan-id step-up-binding-backchannel-selector search --content --pattern plan-marshall:automatic-review`

The failures span three separate dispatched envelopes (phase-5 execute, phase-6 review, automatic-review). This is a recurring pattern, not a one-off.

## What is and is not established

- Occurrence 2 has a clear cause: an agent tried to limit a content search to a path with `--path`, which `search` does not declare.
- Occurrences 1, 3 and 4 log only the command line, not the argparse message. The top-level parser declares `--plan-id` and `--project-dir` before the verb, and `search` also declares `--plan-id`. A read-only check after the run, `architecture --project-dir . search --content --pattern getSessionId`, succeeded, so a flag before the verb is accepted in general. The `--plan-id`-before-verb form was not re-tested here because the plan's worktree is gone. The exact rejection reason for these three is therefore NOT established from the logs. Possible causes include the top-level/subcommand `--plan-id` double declaration, and shell quoting of the regex patterns (`[...]`, `|`).
- Observability gap: for these three, the `script_failure` line records the argv but not the argparse error text, so the log does not show the cause.

## Candidate corrective actions

- `search` has no path-scoping flag. To narrow to a module, use `architecture files --module X`. To scan a known file, use Read.
- Investigate why `--plan-id X search --content --pattern P` is rejected. Either fix the parser or document the one supported position.
- Record the argparse message in the `script_failure` detail so the cause can be diagnosed later.

Classification (global or epic) is left to the orchestrator.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. Original message `step-up-binding-backchannel-selector-001.md` (sender plan `step-up-binding-backchannel-selector`, 2026-12-09T23:22:11Z).
Possibly related, for dedup: client-framework-aspects-024 (architecture search flags).
