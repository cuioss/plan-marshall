envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T11:28:58Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan plan-02-core-leftovers, PR 137), inbox message plan-02-core-leftovers-006.
Same defect as the forwarded plan-05-timestamp-leftovers-003 (a second plan hit it).

component=plan-marshall:manage-findings
category=anti-pattern
source=script-failure cluster plan-marshall:manage-findings:manage-findings (work log c3533b at 13:47:09Z, ceaf40 at 17:57:10Z; both exit 2, argparse_rejection)

# Agents invent a `query` verb on manage-findings (both top level and under `qgate`)

## Observation

Twice in this plan an agent called a non-existent `query` verb on manage-findings:

- phase-3-outline Q-Gate re-entry: `manage-findings qgate query ...` — registered `qgate` verbs are
  `add, clear, list, resolve, resolve-by-rule, resolve-evidenced`.
- phase-6-finalize functional-review: `manage-findings query ...` — registered top-level verbs are
  `add, assessment, field, get, ingest, list, promote, qgate, resolve, stamp-fix-commit, stamp-pr`.

Both calls were rejected by argparse (exit 2); the agents recovered with `list`. Same verb-paraphrase signature
in two different phases suggests a workflow text or habit that says "query the findings".

## Rule

Read findings with `list` (filtered) or `get`; there is no `query` verb at either level. Check the phase-3
Q-Gate re-entry and the functional-review workflow texts for prose that invites `query`.
