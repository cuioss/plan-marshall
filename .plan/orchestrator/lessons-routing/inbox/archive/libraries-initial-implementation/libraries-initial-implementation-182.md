envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T20:00:57Z

component=plan-marshall:manage-findings
category=anti-pattern
source=script-failure cluster, notation plan-marshall:manage-findings:manage-findings (5 argparse rejections)

# manage-findings called with invented verbs query and pr-comment

## What happened

Five `argparse_rejection` failures (exit 2) across 6-finalize (functional-review, automatic-review follow-up, push):

- top-level `query` (twice): not a verb; top-level verbs are `add, assessment, field, get, ingest, list, promote, qgate,
  resolve, stamp-fix-commit, stamp-pr`.
- `qgate query` (twice): not a verb; `qgate` verbs are `add, clear, list, resolve, resolve-by-rule, resolve-evidenced`.
- top-level `pr-comment`: a finding TYPE was used as a verb.

## Rule

Read findings with `list` (`--type pr-comment --resolution ...`) or `qgate list`; the finding type is a `--type` value,
never a verb. The same invented verb recurred across separate dispatches of one plan, so the canonical read form should
be quoted in the workflows that read findings.
