envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T16:54:13Z

# Candidate lesson: a plugin cache update during a run breaks the worktree executor (ModuleNotFoundError on a private helper)

Component: `plan-marshall:build-maven` (also `plan-marshall:manage-architecture`, `plan-marshall:tools-script-executor`).
Source: libraries-initial-implementation, plan-26-git-timestamp-hardening-001 and plan-28-identity-seams-001 (two plans, same day).

## What happened

The plan-marshall plugin cache moved to 0.1.2210 while a plan was in phase 5. The worktree executor was generated against 0.1.2149 (plan-26 also saw 0.1.2191), so every `plan-marshall:build-maven:maven run` call failed before reaching Maven:

```
File ".../plan-marshall/0.1.2210/skills/build-maven/scripts/maven.py", line 20, in <module>
  from _build_check_warnings import create_check_warnings_handler
ModuleNotFoundError: No module named '_build_check_warnings'
```

plan-26: three `script_internal_failure` log lines, the architecture verbs failed the same way (`_module_aggregation`), and the TASK-3 dispatch returned `build_executor_broken` without verifying. plan-28: three failed `verify -Ppre-commit` gates for TASK-6 and a verification hand-back on a task whose code was already green. Recovery in both: `generate_executor recover` in the worktree. In plan-26 the main checkout's executor was not recovered at that point.

## Candidate rule

When a build or architecture script fails with `ModuleNotFoundError` for a private `_*` helper of the plugin, compare the executor version with the installed plugin version; if they differ, run `generate_executor recover` and re-run, instead of retrying or debugging the build. Recover the executor in every checkout that runs scripts (worktree and main checkout). A version-drift check at phase entry (installed vs executor version) would catch this before the first failure.
