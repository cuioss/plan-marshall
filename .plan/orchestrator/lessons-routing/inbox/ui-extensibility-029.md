envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-05-declared-catalogs-017.md` (plan lane `plan-05-declared-catalogs`), filed 2026-12-15T07:06:51Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:plan-retrospective`, category `bug`.

component=plan-marshall:plan-retrospective
category=bug
confidence=high
source=plan-retrospective (script-failure-analysis)

# Classify the five script-failure candidates 011-015: argparse rejections, not CI states

## Context

Candidates plan-05-declared-catalogs-011..015 name the failing scripts but not the failure lines, and 014/015 guess that the failures were a pending CI or a stale verdict. The retrospective's script-failure analysis classified all 11 non-zero exits from the plan's script-execution log by stderr signature. This message supplies that classification so the pickup does not have to re-read the work log.

## Root cause

All 11 failures were exit-2 argparse rejections, that is, invocation defects in calling workflow text or leaf prompts:

- `phase-6-finalize:verdict_currency classify` (1x): invented flag. stderr reads "unrecognized arguments: --plan-id plan-05-declared-catalogs", so this is not a stale verdict.
- `phase-6-finalize:ci_complete_precondition resolve` (1x): argparse rejection, so this is not a "CI not yet complete" answer.
- `manage-architecture:architecture search` (2x): invented flag (router-level flag placement).
- `manage-findings:manage-findings qgate` (3x): argparse rejection.
- `build-npm:npm resolve-test-scope` (3x): the verb does not exist on build-npm. The TASK-7 decision log confirms "build-npm has no resolve-test-scope verb".
- `manage-logging:manage-logging work` (1x): argparse rejection.

## Proposed action

Treat 011-015 as anti-pattern lessons against the calling workflow text, not as build or CI noise. The strongest ones are the execute-task step that calls `resolve-test-scope` on a non-pyproject build system, and the finalize caller that passes `--plan-id` to `verdict_currency classify`.

## Evidence

- aspect: script_failure_analysis: total_failures 11, unique 6, subtypes invented_flag / argparse_other / invented_subcommand
- decision.log 23:50:45Z (TASK-7): "build-npm has no resolve-test-scope verb"
