envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T16:54:14Z
revision=1
amended=2026-12-04T10:26:37Z

# Candidate lesson: `manage-solution-outline get-deliverable --number` rejected, the flag is `--deliverable-number` (recurred three times)

Component: `plan-marshall:manage-solution-outline` (and the phase-5 / `execute-task` entry prose).
Source: libraries-initial-implementation, plan-26-git-timestamp-hardening-004 (08:50:37Z, start of phase 5) and plan-28-identity-seams-003 (two separate phase-5 dispatches, 08:40:01Z and 09:54:46Z).

## What happened

`get-deliverable` was called with `--number N` three times across two plans, each at a phase-5 execute entry in a fresh dispatch. argparse rejected it (exit 2): the declared flags are `--plan-id` and `--deliverable-number`. The recurrence in fresh dispatches an hour apart shows this is not a one-off slip: something in the phase-5 or `execute-task` prose likely suggests `--number`.

## Candidate rule

The flag is `--deliverable-number` (typed-ID flags are not shortened; the argument-naming standard requires them). Check where the execute-entry workflow names the call and align its wording with the canonical invocation block of `manage-solution-outline`.

## Recurrence (plan-30-docs-restructure-075)

`get-deliverable --number` rejected again four times in separate dispatches (three phase-5-execute envelopes, one finalize functional review).
