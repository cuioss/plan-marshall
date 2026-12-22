envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:27Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-029, created 2026-12-11T14:51:12Z.

component=plan-marshall:phase-6-finalize
category=improvement
source=plan-retrospective (plan-efficiency, log-analysis, work.log)

# Skip whole-tree Maven verify when the footprint holds only documents

## Context

The plan changed 11 documentation files and no source, POM or build file. Maven still ran 13 times: a per-task
quality-gate verify after each of the 4 tasks, an execute-exit verify, and the pre-push quality gate 6 times (each
`verify -Ppre-commit`, 6-9 minutes). Maven owned 4271 s, 74% of all script time in the plan. The phase-5 freshness
check already classified the footprint as `exempt-unscanned` (no build_map glob touched), and the pre-push gate
logged "Footprint paths resolved to no registered module ... proceeding whole-tree".

## Root cause

The per-task gate stamped by `manage-execution-manifest` and the pre-push gate fall back to a whole-tree build when the
footprint maps to no module, instead of using the same no-buildable-file exemption the freshness check uses.

## Proposed action

When every footprint path is outside the build_map globs, record the gate as exempt (with the reason) rather than
running a whole-tree build; at most run one verify before push. Apply the same rule to the per-task gate.

## Evidence

- plan-efficiency: 4.32M tokens, multi_module+feature error anchor (2.5M) tripped; 6-finalize 60% of tokens
- log-analysis: maven 13 calls, 4271550 ms cumulative, share 73.57%
- work.log 11:14:31Z freshness basis=exempt-unscanned; 12:08:06Z pre-push gate "proceeding whole-tree"
