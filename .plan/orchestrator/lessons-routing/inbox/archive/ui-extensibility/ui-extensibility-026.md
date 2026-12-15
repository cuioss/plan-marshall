envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-05-declared-catalogs-003.md` (plan lane `plan-05-declared-catalogs`), filed 2026-12-15T07:01:18Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-5-execute`, category `improvement`.

## Candidate lesson: scope-creep check re-raises the same already-accepted residual set

- Source: Q-Gate finding 972ba4, phase 5-execute, rule scope_creep_warning, severity warning
- Resolution in run: accepted

### What happened

The third scope-creep finding listed 15 files, the same set as the earlier findings 0a3c4f and 50c3ee (already
accepted), plus doc/concepts/choices-and-catalogs.adoc, Select.svelte, i18n/catalogue.test.ts and
views/catalogs/ServiceNeeds.svelte. None of TASK-13's own files was among them. The check reports the cumulative
residual set each time, so an accepted widening is raised again at every later firing and must be re-accepted.

### Possible lesson

Two angles for the orchestrator to weigh:
1. Outline: the declared footprint missed the descriptor's reach into components, views, a test and six scenario
   files; an outline for a cross-cutting contract change should derive its footprint from the consumers.
2. Tooling (plan-marshall:phase-5-execute scope_creep_check): consider subtracting files already covered by an
   accepted scope-creep finding, so a later firing reports only the new delta.
