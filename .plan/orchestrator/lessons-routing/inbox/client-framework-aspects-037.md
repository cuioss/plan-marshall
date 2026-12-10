envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:17Z

# Candidate lesson: `architecture search` called with `--module`, which only sibling verbs declare

**Source signal:** script-failure cluster (notation `plan-marshall:manage-architecture:architecture`)
**Plan:** plan-11-resource-indicators (PR #987, merged as 45c1fd0c)
**Phase:** 2-refine, 2026-12-09T14:52:05Z, log hash 4e413b

## What happened

The refine phase called `architecture search` with `--module`, and the parser refused it:

```
exit_code=2 failure_kind=argparse_rejection
`--module` is not declared for `plan-marshall:manage-architecture:architecture search`:
['category', 'content', 'ignore-case', 'literal', 'pattern', 'plan-id', 'pre', 'pre-ref', 'project-dir']
— flag `--module` is declared on sibling verb(s): `architecture commands --module`, `architecture derived-module --module`
```

## Observation

`search` covers the whole inventory and has no per-module scope. An agent that wants a module-scoped content search reaches for `--module` because nearby verbs (`files`, `commands`, `derived-module`) take it. Recovery cost one retry; refine still finished at 97.5% confidence.

## Possible directions (for the orchestrator to classify)

- Make the refine workflow's search step name the exact `search` flag set, or point it at `architecture files --module X` followed by a scan inside the files.
- Or give `search` a `--module` filter, since agents keep assuming it exists.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. Original message `plan-11-resource-indicators-001.md` (sender plan `plan-11-resource-indicators`, 2026-12-10T01:54:53Z).
Possibly related, for dedup: client-framework-aspects-024, and the step-up item on the same verb routed with this batch.
