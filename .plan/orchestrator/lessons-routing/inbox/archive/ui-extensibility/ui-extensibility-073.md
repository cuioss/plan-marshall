envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:36Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-06 (plan plan-06-choices-from-catalogs), candidate message 011.

Addendum: Same term in the routed messages `libraries-iteration-2-022`, `libraries-iteration-2-118` (text search only, not compared). Reported by five plans of this epic: PLAN-06, PLAN-07, PLAN-17, PLAN-21, PLAN-23.

## Candidate lesson: script failure plan-marshall:manage-findings:manage-findings

**Context:** The run tried to query findings by a verb the script does not have.

**What happened:** The call failed at least three times with exit code 2 (argparse rejection):
- 2026-12-20T11:43:20Z and 13:10:30Z: `manage-findings qgate query`. The valid `qgate` verbs are add, clear, list, resolve, resolve-by-rule and resolve-evidenced.
- 2026-12-21T09:27:09Z: top-level `manage-findings query`. The valid top-level verbs are add, assessment, bulk-resolve, field, get, ingest, list, promote, qgate, resolve, stamp-fix-commit and stamp-pr.

`manage-findings` has no `query` verb at either level. The same mistake was repeated across phases.

**For future plans:** Read findings with `list` (with `--type`, `--resolution`, `--phase` as needed) or `get`. If agents keep reaching for `query`, either add `query` as an accepted read-verb alias or make the workflow text that leads to it name `list` explicitly.
