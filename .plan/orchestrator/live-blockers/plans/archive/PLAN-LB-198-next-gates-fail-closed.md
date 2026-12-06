# PLAN-LB-198: the three `next` gates that still fail open fail closed

epic: live-blockers
workstream: WS-03

> Staged plan spec — one shippable unit of work, ready for hand-off.
> Source: the PLAN-LB-196 landing (#2098, merge `9340b6a7d`, `landings/PLAN-LB-196.md`), its three layer-3 majors, each re-read against HEAD `17da6d289` before staging. Recorded in `epic.md` § Open Defects.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

`next` admits or sequences a candidate from three reads, and each of the three still answers "clear" when it could not look. `emit-state` reports `outstanding_emit: false` when the decision log does not exist, so on a fresh clone or a recreated ledger worktree `next` skips the operator question and counts too many free slots. `corpus append-deliverable` writes `skills` and `persona` into the spec without a line-separator check, so a newline in either injects spec lines, including a `## Dependencies and Sequencing` heading that can flip the dependency gate to admitted. The dependency reader recognises one exact heading, so a declaration under another heading, below a subheading or written as a paragraph reads `absent` and admits a spec whose dependency has not shipped. Make each of the three refuse or report `unknown`/`unreadable` instead of clear (ADR-019).

## Deliverables

1. `emit-state` stops reading an absent decision log as no outstanding emit: with the log absent and at least one `staged` row in the queue it reports `outstanding_emit: unknown` with a reason naming the absent log; with the log absent and no `staged` row there is nothing that could be outstanding and it reports `false`. A present log keeps today's behaviour, and the SKILL.md `emit-state` paragraph and `orchestrate.md` Step 4 state the absent-log case beside the unreadable-log case.
   - Skills: pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: implementer
2. `corpus append-deliverable` refuses a `skills` entry or a `persona` that contains a line separator, with the same shape of refusal it gives `title` and `done_when` (`splitlines() != [value]`), before anything is written, and the interpolation of both into the spec keeps the new item inside its own list block.
   - Skills: pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: implementer
3. The dependency reader never reads a declaration it did not resolve as `absent`: a `Depends on` declaration under a heading other than `## Dependencies and Sequencing`, below a `###` subheading of that section, or as a paragraph (`**Depends on:** PLAN-X`) is either read into plan ids or reported `unreadable`, so `corpus dependencies` answers `indeterminate` and `next` sequences the spec; a spec with no such declaration anywhere still reads `absent`.
   - Skills: pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: implementer
4. Tests pin each of the three: an absent log with and without a staged row, a present log unchanged; a newline and a U+2028 in `skills` and in `persona`, a refused file leaving the spec byte-identical; a declaration under `## Dependencies`, under `## Sequencing`, under a `###` subheading and as a bold paragraph, and a spec with none. The existing `test_no_decision_log_reads_as_no_outstanding_emit` is replaced by the new contract, not left beside it.
   - Skills: pm-dev-python:pytest-testing, pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: module-tester

Done when: with no decision log and one `staged` row, `emit-state` reports `outstanding_emit: unknown` with a non-empty `outstanding_emit_reason`, fails at `17da6d289`; with no decision log and no `staged` row it reports `false`, holds at `17da6d289`; a staged JSON file whose `persona` or one `skills` entry carries a newline is refused and the spec bytes are unchanged, fails at `17da6d289`; a spec declaring `- Depends on: PLAN-LB-001` under `## Dependencies` reports `dependency_status` of `parsed` or `unreadable` and `corpus dependencies` never reports it `admitted` while PLAN-LB-001 is not `shipped`, fails at `17da6d289`; a spec with no `Depends on` text anywhere still reports `absent` and admits, holds at `17da6d289`.

## Standing Constraints

- ADR-019: an input the gate could not read or resolve is reported `unknown`, `unreadable` or `indeterminate` and never as clear; a count or verdict carries the population it was computed over.
- The three fixes close the read, not the data: no existing spec is edited and no queue row is touched by this plan.
- The reader stays the marketplace's single reader of a spec's dependency declaration (`plan-marshall:script-shared`'s `epic_spec_parser`); `corpus dependencies`, `corpus enumerate` and `next` keep consuming it and gain no second parser.
- A spec carrying a valid `- Depends on:` bullet under `## Dependencies and Sequencing` reads exactly as before.
- Result fields that exist today keep their names and meaning; a new field is added beside them.

## Claim Labels

- OBSERVED: an absent decision log returns an empty emit-id list and `emit_log_state: absent`, and `cmd_emit_state` then reports `outstanding_emit: false` — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py` § `_read_emit_records` (`if not log_path.exists(): return [], EMIT_LOG_ABSENT, ''`) and § `cmd_emit_state` (the `else: outstanding = EMIT_STATE_FALSE` arm)
  - verdict: corroborated | checked_at: fdf17d43c40afc645acff6c37fe85dc3dd8d4dfb | by: live-blockers/analyze | rescoped: n/a | evidence: Base run 17da6d289 failed 'false' == 'unknown' (build log python-2026-12-05-111457.log, read); merged code returns EMIT_LOG_ABSENT with a reason at orchestrator.py:8508-8513 and cmd_emit_state now reads it at 8576-8580 (re-read)
- OBSERVED: `append-deliverable` checks `title`, `done_when` and every surface path for a line separator and checks `skills` and `persona` only for non-blank, then interpolates both into the item lines — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py` § the staged-file reader (`invalid_skills`, `invalid_persona`) and § `cmd_corpus_append_deliverable` (`- Skills:` / `- Persona:` item lines)
  - verdict: corroborated | checked_at: fdf17d43c40afc645acff6c37fe85dc3dd8d4dfb | by: live-blockers/analyze | rescoped: n/a | evidence: Base run 17da6d289 accepted a newline in persona and in a skills entry (assert 'success' == 'error', python-2026-12-05-111614.log, read); the merged guard is at orchestrator.py:5828-5840 (re-read)
- OBSERVED: the dependency reader locates one heading, `## Dependencies and Sequencing` (case-insensitive), and returns `absent` when it is missing or holds no `Depends on` bullet — read at `marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py` § `DEPENDENCIES_HEADING_RE` and § `_read_dependencies`
  - verdict: corroborated | checked_at: fdf17d43c40afc645acff6c37fe85dc3dd8d4dfb | by: live-blockers/analyze | rescoped: n/a | evidence: Base run 17da6d289 read declarations under another heading, a subheading and a bold paragraph as absent (assert 'absent' in ('parsed','unreadable'), python-2026-12-05-111734.log, read); DEPENDENCIES_HEADING_RE and the single-heading read are in epic_spec_parser.py _read_dependencies (re-read at 1073-1099)
- HYPOTHESIS: the log lives under the git-ignored `logs/`, so a fresh clone or a recreated ledger worktree has none — confirm/refute at `marketplace/bundles/plan-marshall/skills/manage-logging/scripts/plan_logging.py` § `get_log_path` and the repository `.gitignore` (verify-at-outline)
  - verdict: corroborated | checked_at: fdf17d43c40afc645acff6c37fe85dc3dd8d4dfb | by: live-blockers/analyze | rescoped: n/a | evidence: .gitignore:58 ignores .plan/orchestrator/*/logs/ (re-read); the decision log lives under that tree per plan_logging.py (module docstring, read by the layer-3 leaf)
- HYPOTHESIS: the section span ends at the next `##` heading, so a `###` subheading stays inside it and the bullet scan sees bullets below it — confirm/refute at `marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py` § `_section_span` and `_iter_bullets` (verify-at-outline)
  - verdict: contradicted | checked_at: fdf17d43c40afc645acff6c37fe85dc3dd8d4dfb | by: live-blockers/analyze | rescoped: yes | evidence: epic_spec_parser.py:603 (re-read) ends the section span at _HEADING_RE, any level 1-6, so a ### subheading ENDS the span rather than staying inside it; the lane re-scoped D3 (a subheading declaration is a stray declaration and reads unreadable), as the spec's Verify-first clause directs
- HYPOTHESIS: a newline in `skills` or `persona` can inject a `## Dependencies and Sequencing` heading that changes the dependency verdict of the spec the verb just wrote — confirm/refute by running the verb over a fixture spec with such a `persona` at outline (verify-at-outline)
  - verdict: corroborated | checked_at: fdf17d43c40afc645acff6c37fe85dc3dd8d4dfb | by: live-blockers/analyze | rescoped: n/a | evidence: _section_span takes the FIRST matching heading (epic_spec_parser.py:596-599, re-read) and Deliverables precede Dependencies in the template, so an injected persona heading wins; base run 17da6d289 returned success for the injected persona (python-2026-12-05-111614.log, read)
- Verify-first clause: settle at outline whether deliverable 3 reads the extra shapes into plan ids or reports them `unreadable`; the choice must not let a declaration the reader found admit a spec whose dependency has not shipped. A refutation of the `_section_span` hypothesis re-scopes deliverable 3.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md`
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_append_deliverable.py`
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_queue_view.py`
- OBSERVED: `test/plan-marshall/script-shared/test_epic_spec_parser.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none (the only live plan, PLAN-LB-197, declares `pm-documents` paths only)
- Adjacent to: the PLAN-LB-196 minors on the same files (the append verb writing column 0 into an indented list, the case-sensitive rewrite upgrade, `max_shared_file_count` as a float) stay unstaged under the focus rule; the PLAN-LB-195 profile-verb minors in `orchestrator.py` stay unstaged

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-198-next-gates-fail-closed.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. See
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
