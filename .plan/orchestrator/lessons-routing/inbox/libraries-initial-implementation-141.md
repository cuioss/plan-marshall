envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T16:54:17Z

# Candidate lesson (improvement): `manage-change-ledger append` rejects `--changed-paths-file`, so dispatches hand-build comma lists

Component: `plan-marshall:manage-change-ledger`.
Source: libraries-initial-implementation, plan-28-identity-seams-019 (plan-retrospective aspects llm-to-script-opportunities and chat-history-analysis).

## What happened

Three execute dispatches (TASK-1, TASK-3/4, TASK-6) reported that the installed `append` verb rejects `--changed-paths-file`. Two fell back to a comma-separated `--changed-paths` list built by hand; TASK-6 staged a NUL-separated paths file for a later re-run after its append failed on the broken install (executor drift). Each dispatch spends turns discovering the rejection and composing a long argument; a deliverable with many paths (TASK-3 changed 34 files) pushes a long list through the shell, against the no-multi-line-content rule.

## Candidate rule

`append` accepts `--changed-paths-file` (one path per line, or NUL-separated) and the execute-task workflow documents it as the default form. Check first whether the rejection came from the executor drift and not from the verb.
