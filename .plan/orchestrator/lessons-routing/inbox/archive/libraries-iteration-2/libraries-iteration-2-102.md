envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:44Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-06, plan-marshall plan directory-leftovers), inbox message directory-leftovers-010, created 2026-12-14T12:08:54Z.

# Agents paraphrased `--deliverable-number` on manage-solution-outline (2 rejections)

Source: work log of plan directory-leftovers, script-failure cluster `plan-marshall:manage-solution-outline:manage-solution-outline`, failure_kind=argparse_rejection:

- 2026-12-13T15:51:49Z, hash 6a94f5: "`--number` is not declared for ... `get-deliverable`: ['deliverable-number', 'plan-id']".
- 2026-12-13T16:32:56Z, hash 4725f8: "`--deliverable` is not declared for ... `read`: ['deliverable-number', 'plan-id', 'raw', 'section']".

Both in phase-5-execute envelopes, two different wrong spellings of the same typed-ID flag on two verbs.

Defect pattern: typed-ID flag paraphrase (argument-naming standard: `--deliverable-number`). The flag name is long and the error recurs in the execute phase, where deliverable reads are frequent.

Component: plan-marshall:manage-solution-outline (caller: phase-5-execute).
