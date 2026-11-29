# PLAN-LB-183: A `condense` verb that makes a live epic forward-facing — `epic.md` becomes a digest over a verbatim `history.md`, and the artifacts of terminal plans move into `archive/` under `queue/`, `plans/` and `workstreams/`

epic: live-blockers
workstream: WS-03

> Staged plan spec — one shippable unit of work, ready for `/plan-marshall-runbook-lane` hand-off.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.
> Source: the operator's request of 2026-11-29 after the first manual run (`epic.md` split into `history.md` and a digest). The manual run on this ledger is recorded under Claim Labels; the spec was corrected from it.

## Objective

A live epic only grows. After 177 plans the `live-blockers` ledger holds a 3,624-line `epic.md`, 182 queue rows, 183 spec files and five charters, almost all of them about plans that are shipped, superseded or retired. An orchestrator session reads the front of each, so the live work is buried. The existing `cleanup` verb reviews the spec corpus and its Phase B only RELOCATES a section to `settled.md` by retyping it verbatim, which is not workable at this size; `archive` relocates a whole CLOSED epic. Nothing makes an open epic current.

The outcome is a new orchestrator verb, `condense`, that does it in one reviewed pass: (1) `epic.md` is kept as a forward-facing digest and its full narrative is preserved verbatim as `history.md`; (2) the queue rows, plan specs and workstream charters of terminal work move into `queue/archive/`, `plans/archive/` and `workstreams/archive/`, so each directory lists only live work. The verb keeps every invariant the ledger already checks, and the places that read these directories stay correct (no silent duplicate id, no regressed `seq`).

## Deliverables

1. The verb and its workflow. A router entry `condense` in `plan-orchestrator/SKILL.md` (usage line, verb table, the shared-doc rule) and `workflow/condense.md`. The workflow runs: preconditions (epic phase `orchestrating`; no landing or lifecycle inbox message left for a plan about to be archived; every shipped row carries `pr` and `landing`); Phase A, the `epic.md` snapshot (a `git mv epic.md history.md`, a one-line header on `history.md` that replaces line 1 so no cited line moves, four read-only leaves that classify each section's entries live or closed and draft digests, an orchestrator spot-check of at least three digests against `history.md`, then the orchestrator writes the new `epic.md` with each digest citing `history.md:START-END`); Phase B, the archive pass of deliverable 2; Phase C, `compact`, a decision log line and the resume anchor, and `regenerate-view`. The outline settles whether this is a new verb or a mode of `cleanup` Phase B (the operator asked for "a command"); the default is a new verb that `cleanup` points to, because `cleanup` is a review and this one moves files.
   - Skills: plan-marshall:ref-code-quality, plan-marshall:plan-orchestrator, pm-documents:ref-documentation
   - Persona: documenter
2. The archive pass as a deterministic script verb (the outline names it; working name `orchestrator condense-archive --slug S`, dry run by default, `--apply` to move). It moves, as ONE unit per plan, `queue/{id}.json` and the matching `plans/{spec}` into `queue/archive/` and `plans/archive/`, for every row whose status is terminal (`shipped`, `superseded`, `retired`, `transferred`, `resolved`), and the charter `workstreams/WS-NN-*.md` into `workstreams/archive/` for a workstream that has no live row. It never touches a `staged`, `running`, `parked` or `launched` row or its spec. It refuses a row it must not strand: a `shipped` row without `pr` or `landing` (`shipped_unstamped`), a row with a queued landing message in the epic inbox (`landing_message_pending`); the refusal names the row and the others still move. It uses `git mv` with a filesystem fallback, creates the `archive/` directory on first use (the directory is NOT scaffolded, as with `inbox/archive/`), keeps every file name, is idempotent (`already_archived`), and never overwrites (`archive_conflict`). The report lists, per directory, what moved, what was skipped and why, and what stayed live, over a stated population.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:plan-orchestrator, plan-marshall:manage-status
   - Persona: implementer
3. The readers and the land stay correct once rows are archived. The directories are read flat, so an archived row or spec is invisible, which is right for the live view and wrong for four things the outline fixes. In the ledger layout module: `create_row` (`--add-row`) detects a duplicate id and slug and allocates `seq` from the listed rows only, so an archived id could be re-staged silently and `seq` could regress (code-read, not run); `mutate_row` (`--transition`, `--set-row`) answers `plan_not_found` for an archived id with no hint that the plan exists (run-observed: `available_plans` lists only the six live ids). In `corpus cross-check`: the duplicate-work read (`source_origin_matches`, `file_overlap_matches`) scans the specs it lists, so after the move it compares a new spec with 6 specs and no longer with the 177 finished ones (run-observed: `specs_total` 182 to 6, `candidate_population.corpus_spec` 182 to 6), which loses the check that a new spec re-does shipped work; the launch gate is unaffected because terminal rows were already excluded from it. In `land snapshot`: the pending paths are read with rename detection off, so a move is listed as a delete plus an add (run-observed: `land status` lists 722 pending paths for 177 row moves, 177 spec moves, two charters and the epic files), and the PR body lists one line per path, which passes the size GitHub accepts for a body (about 80 KB for 721 paths by estimate; the land of the manual run needed a hand-written summary; see the claim labels). The outline adds one reader for the archive directories (the pattern is `next_sequence` for `inbox/archive/`), refuses a re-used id or slug with its own code (`plan_id_archived`, `plan_slug_archived`), allocates `seq` above the archived maximum, answers `plan_archived` for a mutation of an archived row, lets the duplicate-work read include `plans/archive/` (and only that read), shows the archived count in the view and the summary, and makes `land snapshot` summarise a path list above a stated size per directory and kind (moves, adds, deletes) instead of one line per path. The outline decides, and records, whether `queue --read` offers an `--include-archived` flag.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:manage-status, plan-marshall:plan-orchestrator
   - Persona: implementer
4. The standard and the neighbouring workflows say what is now true. `orchestration-model.md` (the layout block, the persist contract, the Ledger-Compaction Stage, the Cleanup Contract) names `history.md` as the verbatim record of a live epic as well as the freeze `close` writes; `close.md` appends to an existing `history.md` and never overwrites it; `cleanup.md` Phase B points to `condense` for a section too large to retype; `templates/` and `decompose.md`/`analyze.md` state that a terminal plan's spec and row live under `archive/` and that a pointer must name a live `plans/PLAN-...md` path; `restart-check` and `compact` document that the archive directories are not part of their populations. No statement is duplicated across these documents; each cross-references the home.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, plan-marshall:plan-orchestrator
   - Persona: documenter
5. Tests pin it, written against the unfixed tree first: the dry run moves nothing and reports exactly what `--apply` then moves; a row and its spec move together, never one without the other; a `running`, `staged` and `parked` row and its spec stay; a `shipped_unstamped` row and a `landing_message_pending` row are skipped with their reason and the rest still moves; a workstream charter moves only when no live row names it; a second run is a no-op (`already_archived`); an existing archive file is never overwritten; after `--apply` the invariants hold (`queue_spec_bidirectional` ok, `corpus enumerate` reports no orphan on either side); `--add-row` of an archived id or slug is refused and `seq` stays above the archived maximum; `--set-row` of an archived row answers `plan_archived`; the view and summary carry the archived count. They extend the existing orchestrator test modules and fixtures (the outline names them).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- A pair is never split: a row moves with its spec or not at all, because `corpus enumerate` and the `queue_spec_bidirectional` invariant report a half-move as an orphan and `restart-check` turns it into `not_ready`.
- Nothing is deleted. Every moved file keeps its name and content; `history.md` keeps every line of the old `epic.md` and gains lines only at its end, so a cited `history.md:START-END` stays valid.
- The orchestrator never writes a ledger JSON file by hand: the row moves go through the new script verb, and the narrative files (`epic.md`, `history.md`) through the direct-file-write carve-out.
- An unknown or unreadable status is not terminal: such a row stays live and is named in the report.
- `landings/`, `logs/`, `inbox/` and `settled.md` are out of scope; the `landing` field of a row is a text value that nothing opens, so moving rows does not stale it.
- The runbook lane resolves a spec only from a live `plans/PLAN-...md` path and refuses an archived one (`spec_outside_orchestrator`); that is correct for a terminal plan and stays.
- Scope-bloat note: five deliverables, under the presumptive-split guard of about six; one verb, one layout.
- No change under `.plan/orchestrator/` other than the plan's own inbox message.

## Claim Labels

- OBSERVED (manual run on this ledger, 2026-11-29): `git mv epic.md history.md`, a one-line replacement of line 1 (no cited line moves), and a rewritten `epic.md` passed `compact` (`queue_spec_bidirectional` ok, `relocated_pointer_reachable` ok) and `land status`. Four read-only leaves classified the Queue annotations (121 entries), Decisions (68), Open Defects (60) and Watches (46) in about three minutes each; their digests matched the source on a three-entry spot check. A leaf's "live" is conservative, so some digests describe entries that are in fact closed.
- OBSERVED (leaf-reported from the code at `0.1.2185`, not re-read here): every enumerator of `queue/` and `plans/` is a flat `iterdir` or `glob` (`read_rows`, `_orchestrator_ledger.py:441-451`; `_spec_paths`, `orchestrator.py:2352-2357`); a row is looked up by path (`row_path`, `:186`, `mutate_row`, `:657-673`); `create_row` checks a duplicate id by path (`:636`, `:651`), a duplicate slug and `seq` over the listed rows (`:639-650`); `_categorize` in `_orchestrator_land.py:364-380` maps `queue/archive/...` to 'queue rows' and `plans/archive/...` to 'plan specs'; no code reads a charter and `status.json` lists workstreams as a plain JSON list; the runbook lane refuses a spec nested under another directory (`runbook_lane.py:159`, `:265`).
- OBSERVED (the archive pass run by hand on this ledger, 2026-11-29; moved with `git mv` through absolute globs, because a glob expands against the shell's directory and not `git -C`; the archive directories were created by writing a README into each, since a bare `git mv` needs the destination to exist): 177 rows and 177 specs moved together, the six live ones (178 to 183) and the two live workstream charters (WS-01, WS-03, WS-05 kept; WS-02 and WS-04, which have no live row, moved) stayed. Afterwards: `queue` lists 6 plans; `corpus enumerate` 6 rows and 6 specs with no orphan on either side; `compact` `queue_spec_bidirectional` ok (6 and 6); `resume-summary` has no count divergence and `view_current: true`; `restart-check` `corpus_reconciliation` ready; `corpus verdicts` 6 specs, 32 claims, `blocking_count` 0; `corpus spec-skills` for 183 `emit_allowed: true`; `inbox list` reconciles 6 rows; `queue-view.md` fell from 202 to 28 lines. `queue --set-row PLAN-LB-175 --field pr` answered `plan_not_found` and wrote nothing. `restart-check` reads the `worktree` signal from the primary checkout, so it reported "clean" while 700 ledger paths were pending in the ledger worktree.
- OBSERVED (the land of this run, PR #2058, merge `aaa63d322`): `land snapshot` pushed and returned a body with one line per path, 721 lines (queue rows 356, plan specs 356, the rest 9). It was about 80 KB by estimate, past the 65,536 characters a pull request body may hold, so the orchestrator wrote a body summarised by directory in its place (a deviation from "write the snapshot's body verbatim", recorded in that PR) and the PR was never submitted with the long one: the rejection itself was NOT observed, the size is an estimate. Checks, merge queue and `land resync` then behaved normally (`replayed_commits: 0`, `main_fast_forward: done`), so a rename storm needs no change in `land` apart from the body.
- NOT RUN: `--add-row` of an archived id (it would have created a junk row; the duplicate, slug and `seq` hazards above are from the code).
- Verify-first clause: the outline settles (a) the verb name and whether it is `cleanup` Phase B or its own router entry; (b) the dry-run/`--apply` argument shape; (c) where the archived-id reader lives; (d) whether the `status.json` workstream list keeps an archived workstream.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_orchestrator_ledger.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/close.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/condense.md` (new)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/_orchestrator_inbox.py` (the archived-row reading for `landing_message_pending`)
- HYPOTHESIS: `test/plan-marshall/plan-orchestrator/` and `test/plan-marshall/manage-status/` (the module names are settled at outline)

## Dependencies and Sequencing

- Depends on: none.
- Overlaps with: none staged or running. PLAN-LB-182 (running) edits `manage-status/scripts/_cmd_mark_step.py` and `manage-status.py` (the `mark-step-done` surface), which this plan does not touch; PLAN-LB-179, 180 and 181 are review-wait surfaces.
- Adjacent to: `_orchestrator_land.py` (read, unchanged: a rename into `archive/` already categorises correctly).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-183-condense-verb-forward-facing-ledger.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates and edits NO file under `.plan/orchestrator/` other than its own `inbox/{sender}-{seq}` message.
