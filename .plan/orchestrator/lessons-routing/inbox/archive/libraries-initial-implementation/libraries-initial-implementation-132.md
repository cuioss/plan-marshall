envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T16:54:14Z
revision=1
amended=2026-12-02T16:18:05Z

# Candidate lesson: a whole-tree `verify -Ppre-commit` outlives the wrapper's learned timeout and the harness default

Component: `plan-marshall:build-maven` (build wrapper) and the execute-task Bash timeout rule.
Source: libraries-initial-implementation, plan-26-git-timestamp-hardening-005 and plan-28-identity-seams-016.

## What happened

- plan-26, TASK-1, 09:08:46Z: the per-task quality gate `verify -Ppre-commit` was stopped by the wrapper at its learned timeout of about 302 s ("status timeout, 1677 tests passed, no verdict, tree unchanged"). The wrapper then resolved the gate to `execution_tier=orchestrator` (learned whole-tree time 693 s, module git-timestamp unmeasured), so every later task handed `verify:quality-gate` back to the orchestrator. The repository is a five-module reactor with a concurrency test and a child-JVM transport test.
- plan-28, TASK-9, 10:54:34Z: the same whole-tree gate ran with a Bash timeout below its run time (3 to 4 minutes); the harness moved the call to the background after 180 s and the dispatch lost the synchronous return path for a result it needed (recovered, final sweep green, 2508 tests).

## Candidate rule

For a whole-tree `verify -Ppre-commit` do not rely on the wrapper's default learned timeout or the harness default: pass the explicit timeout that covers the measured whole-tree duration (`timeout: 600000`, or the architecture-resolved `bash_timeout_seconds * 1000`), and run it once at the orchestrator tier. A run that times out returns no verdict (neither pass nor fail) and must not be retried with the same timeout. Option: seed the learned duration for this command so the first per-task attempt routes to the orchestrator tier at once.

## Recurrence (plan-16-directory-login-lifecycle-004)

The whole-tree build wrapper of plan-16-directory-login-lifecycle again defaulted to a 300 s timeout, which the full reactor `verify` of this repository exceeds; passing `--timeout 540` kept the run inside the 600 s Bash ceiling. The default should be learned or set above the repository's own full-verify time, and the plan's task text should name the explicit timeout for a whole-tree build.
