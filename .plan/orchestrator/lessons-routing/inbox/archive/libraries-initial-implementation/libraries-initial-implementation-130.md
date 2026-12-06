envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T16:54:14Z
revision=2
amended=2026-12-04T10:26:37Z

# Candidate lesson: invented verb `manage-findings qgate query` (recurred in two plans)

Component: `plan-marshall:manage-findings`.
Source: libraries-initial-implementation, plan-26-git-timestamp-hardening-003 (2026-11-30 08:42:13Z, after the phase-3 Q-Gate validation) and plan-28-identity-seams-002 (2026-11-30 08:26:12Z, phase 3-outline revision).

## What happened

Both plans called `manage-findings qgate query`. argparse rejected it (exit 2, `argparse_rejection`): the registered `qgate` verbs are `add, clear, list, resolve, resolve-by-rule, resolve-evidenced`. The read verb is `list` (with `--phase`, `--resolution`, `--source`). This is the verb-paraphrase signature of the existing "never invent script subcommands" rule.

## Candidate rule

Read Q-Gate findings with `manage-findings qgate list --plan-id P --phase PH [--resolution pending]`; there is no `query` verb. Two plans on one day making the same invention suggests the phase-3 prose or an example names `query`; align it with the canonical invocation block.

## Recurrence (plan-27-forms-stages-011)

A third plan: `ci-verify` called a verb `query` on `manage-findings` (registered: add, assessment, field, get, ingest, list, promote, qgate, resolve, stamp-fix-commit, stamp-pr), and `lessons-capture` called `qgate list --plan-id P` without `--phase`, which `qgate list` requires, so reading the Q-Gate findings of all phases takes one call per phase (2-refine, 3-outline, 4-plan, 5-execute, 6-finalize). The lessons-capture workflow names the Q-Gate population "across phases" without stating that the read is per phase, which invites the omission. Use `list` (with `--type` and `--resolution`) for plan findings; there is no `query` verb.

## Recurrence (plan-30-docs-restructure-074)

The invented verb `manage-findings qgate query` again, twice (2026-12-02T19:04:20Z in outline, 2026-12-03T15:52:00Z in finalize); the registered verb is `list`.
