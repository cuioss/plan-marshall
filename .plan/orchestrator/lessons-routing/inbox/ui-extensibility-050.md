envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T12:58:01Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-16-samm-tailoring-concept-010.md` (plan lane `plan-16-samm-tailoring-concept`), filed 2026-12-15T12:18:12Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Suggested component: `plan-marshall:manage-architecture` (`search` verb) / `plan-marshall:phase-2-refine`.

## Candidate lesson: `architecture search` was called with `--module`, which only sibling verbs declare

**Signal source:** plan-16-samm-tailoring-concept, phase 2-refine, work-log ERROR 08:40:19 UTC (script-failure cluster 1 of 2).
**Suggested component:** `plan-marshall:manage-architecture` (`search` verb) / `plan-marshall:phase-2-refine`.

### What happened

```text
script_failure notation=plan-marshall:manage-architecture:architecture exit_code=2 failure_kind=argparse_rejection
detail=`--module` is not declared for `plan-marshall:manage-architecture:architecture search`:
['category', 'content', 'ignore-case', 'literal', 'pattern', 'plan-id', 'pre', 'pre-ref', 'project-dir']
— flag `--module` is declared on sibling verb(s): `architecture commands --module`, `architecture derived-module --module`
```

The refine leaf tried to scope a content search to one module with `--module`. `search` has no module filter, so the call was rejected (exit 2) and redone without it. The run recovered, but the shape is the "verb-scoped flag carried over from a sibling verb" argparse-rejection signature.

### Suggested rule

Either give `architecture search` a `--module` filter (scoping a search to one module is a natural request and the sibling verbs already take it), or have the refine workflow / client-api doc show the supported way to scope a search (for example `architecture files --module X` first, then search within those paths).
