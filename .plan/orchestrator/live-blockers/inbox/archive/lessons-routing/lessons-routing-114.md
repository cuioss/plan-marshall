envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-13T20:01:07Z
revision=2
amended=2026-12-15T15:14:23Z

> **Restoration note (orchestrator, 2026-12-15).** The 2026-12-13 amend (revision 1) replaced this message's whole body with its correction, so the defect statement was lost from the live message. The body below is RESTORED from the filed source lesson (`lessons-routing/lessons-archive/filed-live-blockers/sweep-2026-12-13/Audit-Notary/2026-12-06-19-010.md`) and the filing row in `lessons-routing/lessons-archive/INDEX.md` § "Sweep 2026-12-13"; the first draft's exact wording is not recoverable on this machine. The revision-1 correction follows verbatim, then the recurrence evidence of the 2026-12-15 drain.

**Severity:** high
**Bundle:** plan-marshall (platform-runtime; consumers automatic-review, manage-execution-manifest tier decision)

**Defect.** `harness bash-timeout-ceiling` resolves 600 s for the Claude target, while the host moves a synchronous, result-bearing Bash call to the background after about 180 s, whatever explicit timeout the call carries. Workflows size their waits, and the execution tier decides leaf-runnable versus orchestrator-tier, against the resolved 600 s, so any call between ~180 s and 600 s leaves the synchronous path the workflows rely on: builds become verification hand-backs after a 180 s loss, and the automatic-review settle wait returns `result_bearing_wait_backgrounded`.

**Evidence at filing (Audit-Notary `2026-12-06-19-010`, five plans):** plan-12-kit-api-sweep (four leaves, timeouts 240000–408000 ms); dialog-save-shortcut (execute needed 8 dispatches, 7 of 10 boundaries `verification_handback`); asciidoc-preview-tables; plan-13-user-name-links-profile (an automatic-review dispatch returned `result_bearing_wait_backgrounded`, 228,065 tokens for nothing); plan-09-risk-draft-for-every-origin (per_task builds at 300/548/591 s backgrounded at 180 s; 6 of 9 execute boundaries hand-backs; one quality gate re-resolved to `orchestrator` tier only after it was killed).

**Ask:** measure the real foreground threshold and have the seam return it; size result-bearing waits as ceiling minus margin; resolve `execution_tier` against that window (or submit builds to the build server and return a job id under it), so a build above the window is orchestrator-tier from the start. `PLAN-LB-181` (explicit Bash timeouts on the wait verbs) shipped and does not cover the ceiling itself.

## Correction (orchestrator, 2026-12-13): which lines were re-read

The heading line "re-read by the orchestrator" over-states the re-read. What the orchestrator itself read at `443800fc1`: `platform-runtime/scripts/claude_runtime.py:85-91` (the constant `HARNESS_BASH_TIMEOUT_CEILING_SECONDS = 600`), `platform-runtime/scripts/_claude_runtime_impl.py:338-350` (the method returning it), `automatic-review/SKILL.md:196-203` (the result-bearing wait section and the explicit-timeout rule inside the resolved ceiling), and `manage-execution-manifest/SKILL.md:790-795` (the tier stamp is advisory, sized against the ceiling).

Taken from the grading leaf and not re-read here: the `lessons-archive/INDEX.md` pointers (`:1461`, `:1398`, `:1433`) and the `PLAN-LB-181` plan file. The consumer-side figures (token counts, boundary counts, the 180 s) are as the lesson reports them and were not re-measured.

## Recurrence (2026-12-15 drain): seven more messages, three consumer repositories

Each reports the host backgrounding a result-bearing call at about 180 s despite a larger explicit timeout; graded `covered` by this filing and archived in `lessons-routing/inbox/archive/{sender}/`:

- `ui-extensibility-012` (Audit-Notary): two per-plan timeout overrides, two `result_bearing_wait_backgrounded` passes, three execute hand-backs.
- `ui-extensibility-023` (Audit-Notary): `automatic-review/SKILL.md:202` clamps to the 600 s seam ceiling, so the 180 s default plus margin is admitted and then backgrounded.
- `ui-extensibility-032`, `ui-extensibility-047` (Audit-Notary): the settle wait `--timeout 180` and `ci pr wait-for-comments` backgrounded at 180 s.
- `libraries-initial-implementation-196` (git-document-repository, docs-currency, PR 111): a per_task module-tests leaf (552 s resolved) and the review wait verbs backgrounded at ~180 s.
- `client-framework-aspects-026` (TokenSheriff PLAN-16 #977, PLAN-17 #978): `pr wait-for-comments --timeout 180` with a 240 s Bash timeout backgrounded, each logged as a contract violation.
- `client-framework-aspects-040` (TokenSheriff plan-11-resource-indicators, 2026-12-09): the same, as a side note.

Re-read by the orchestrator at `4c796d0b8`: nothing new; the cited lines above are unchanged in substance. The recurrences rest on the consumers' reports.
