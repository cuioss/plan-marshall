envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T21:30:50Z
revision=2
amended=2026-12-01T09:41:56Z

# Candidate lesson (bug): `get-deliverable` called with `--number` instead of `--deliverable-number`

Component: `plan-marshall:manage-solution-outline`.
Source: libraries-initial-implementation, plan-25-git-store-pinned-release-006 (script-failure cluster of the run, work-log entry 6a94f5).

## What happened

At the start of phase 5 a call to `manage-solution-outline get-deliverable` passed `--number`. The parser declares only `--deliverable-number` and `--plan-id`, so the call was an argparse rejection (exit code 2, `failure_kind=argparse_rejection`). It was the run's only script-failure cluster.

## Candidate rule

Take the flag names of `get-deliverable` from its canonical invocation: `--plan-id {plan_id} --deliverable-number {n}`. This is the verb-paraphrase class of the typed-ID flag rule. If the phase-5 workflow text that drove the call names `--number`, correct that text.

## Recurrence (plan-29-forms-hardening-2-011, phase-5-execute envelope 2)

The same rejection recurred one plan later: `manage-solution-outline get-deliverable --number ...` at 2026-11-30T18:27:31Z (exit code 2, `failure_kind=argparse_rejection`). The same plan also called `manage-findings qgate query` twice (registered verbs: add, clear, list, resolve, resolve-by-rule, resolve-evidenced; correct form `qgate list`), and `architecture search --path` (declared only on `which-module`), see the candidate on invented flags and verbs. Two plans in a row means the phase-5 workflow text or the model's habit drives it, not chance: a bare `--number` or `--id` is never a declared alias.

## Recurrence 3 (plan-24-git-core-hardening-006, phase-5-execute)

The same invented `--number` recurred inside one plan: `manage-solution-outline get-deliverable --number` was rejected on two separate execute re-entries (2026-11-30T18:16:51Z and 20:08:58Z; `--number` is not declared, the declared flags are `deliverable-number` and `plan-id`). Three plans in a row now: whichever phase-5-execute prose or prompt suggests the short form should name `--deliverable-number` explicitly, and a re-entry should not rebuild the call from memory.
