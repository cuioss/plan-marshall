envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-13T20:01:07Z
revision=1
amended=2026-12-13T20:02:49Z

## Correction (orchestrator, 2026-12-13): which lines were re-read

The heading line "re-read by the orchestrator" over-states the re-read. What the orchestrator itself read at `443800fc1`: `platform-runtime/scripts/claude_runtime.py:85-91` (the constant `HARNESS_BASH_TIMEOUT_CEILING_SECONDS = 600`), `platform-runtime/scripts/_claude_runtime_impl.py:338-350` (the method returning it), `automatic-review/SKILL.md:196-203` (the result-bearing wait section and the explicit-timeout rule inside the resolved ceiling), and `manage-execution-manifest/SKILL.md:790-795` (the tier stamp is advisory, sized against the ceiling).

Taken from the grading leaf and not re-read here: the `lessons-archive/INDEX.md` pointers (`:1461`, `:1398`, `:1433`) and the `PLAN-LB-181` plan file. The consumer-side figures (token counts, boundary counts, the 180 s) are as the lesson reports them and were not re-measured.
