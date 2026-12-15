envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T20:00:56Z

component=plan-marshall:manage-files
category=anti-pattern
source=script-failure cluster, notation plan-marshall:manage-files:manage-files (1 argparse rejection)

# manage-files list called with an invented --recursive flag

## What happened

During the 6-finalize functional-review dispatch, `manage-files list --recursive` was rejected (exit 2): `list`
declares only `dir` and `plan-id`.

## Rule

`manage-files list` is not recursive and has no flag for it; list a subdirectory with `--dir`. Quote flags from the
script's canonical invocation block instead of extrapolating common CLI flags.
