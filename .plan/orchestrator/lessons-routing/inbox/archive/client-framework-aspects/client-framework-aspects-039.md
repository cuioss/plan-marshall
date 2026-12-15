envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:18Z

# Candidate lesson: `review_support accept-scope` is not a registered verb

**Source signal:** script-failure cluster (notation `plan-marshall:phase-6-finalize:review_support`)
**Plan:** plan-11-resource-indicators (PR #987, merged as 45c1fd0c)
**Phase:** 6-finalize, functional-review author dispatch, 2026-12-09T20:40:06Z, log hash 32e926

## What happened

```
exit_code=2 failure_kind=argparse_rejection
`accept-scope` is not a registered verb for `plan-marshall:phase-6-finalize:review_support`:
['attribution', 'author-verdict', 'domains', 'open-criteria', 'test-integrity', 'validate']
```

## Observation

While running functional-review, the author called a verb named `accept-scope`. The script has no such verb. The name sounds like a scope-acceptance or scope-creep step. In this run, functional-review looped back 4 times before it returned `done`, and a scope-creep finding (e5806a, 6 leftover files from earlier commits) was still waiting for triage at 23:04. The agent was probably looking for a way to accept a scope deviation and found none in the listed verbs.

## Possible directions (for the orchestrator to classify)

- Check whether the functional-review workflow text mentions accepting a scope deviation without naming the verb that does it (maybe `author-verdict` or `attribution`).
- If accepting scope is a real step in the workflow, give it a named verb or document which existing verb does it.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. Original message `plan-11-resource-indicators-004.md` (sender plan `plan-11-resource-indicators`, 2026-12-10T01:55:17Z).
