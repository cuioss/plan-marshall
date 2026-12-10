envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:17Z

# Candidate lesson: made-up `manage-findings` verbs (`qgate query`, `bulk-resolve`)

**Source signal:** script-failure cluster (notation `plan-marshall:manage-findings:manage-findings`, 2 failures)
**Plan:** plan-11-resource-indicators (PR #987, merged as 45c1fd0c)

## What happened

1. Phase 3-outline, 2026-12-09T15:03:39Z, log hash c3533b:
   ```
   exit_code=2 failure_kind=argparse_rejection
   `query` is not a registered verb for `manage-findings qgate`:
   ['add', 'clear', 'list', 'resolve', 'resolve-by-rule', 'resolve-evidenced']
   ```
2. Verification-feedback dispatch (phase 5), 2026-12-09T17:45:42Z, log hash 196c9c:
   ```
   exit_code=2 failure_kind=argparse_rejection
   `bulk-resolve` is not a registered verb for `manage-findings` — use `manage-findings resolve` —
   registered: ['add', 'assessment', 'field', 'get', 'ingest', 'list', 'promote', 'qgate', 'resolve', 'stamp-fix-commit', 'stamp-pr']
   ```

## Observation

In two different phases, the agent guessed a verb name instead of copying it from the script's listed verbs: `query` instead of `list`, and `bulk-resolve` instead of calling `resolve` once per finding. This is the "verb-paraphrase" pattern already named in the persona rules. Both cost one retry each.

## Possible directions (for the orchestrator to classify)

- The verification-feedback workflow resolves several findings at once. Check whether its text suggests a bulk operation, or add one (for example `resolve-by-rule` or a multi-id `resolve`).
- The outline workflow's Q-Gate read step could name `qgate list` word for word.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. Original message `plan-11-resource-indicators-002.md` (sender plan `plan-11-resource-indicators`, 2026-12-10T01:55:01Z).
Possibly related, for dedup: client-framework-aspects-011 / -014 (argparse rejections).
