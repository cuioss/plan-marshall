envelope_version=1
sender_type=plan
sender_id=rb-lb-183-condense-verb-forward-facing-ledger
epic=live-blockers
kind=landing
created=2026-11-30T00:30:58Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-183-condense-verb-forward-facing-ledger
epic=live-blockers
pr=#2064
merge_state=merged
cleanup_owed=false
deliverables_total=8
deliverables_done=8
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2183
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=45
review_body_findings_handled=45
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

# Landing — PLAN-LB-183: ledger hygiene (archive on landing, `condense`, `history.md`)

Merged as #2064, merge commit `ebb110e3f17575f91ad404b43bd856e4dff4af3a`. The runner is the runbook lane;
the spec was read from the shared ledger worktree (`spec_source: ledger_worktree`, no `spec_differ`).

## 1. Deliverables

| # | Verdict | Test / artefact | order | failing run | commit |
|---|---|---|---|---|---|
| D1 workflows | met | `test_cleanup_contract.py` (router closure, usage/table, fourteen-verb enumeration), `test_orchestrator_dispatch_workflow_pin.py` (ten-entry index) | none | — | 24c3645b0, 1c2392a39, 1bab12652 |
| D2 archive verb | met | `test_orchestrator_archive_plan.py::TestPerPlanForm`/`TestPairInvariant`/`TestLiveRowsStay`/`TestSweepRefusals`/`TestCharterMove`/`TestIdempotenceAndConflicts`/`TestRestore` | mutation-after | base `3a1c454ed`, log `.plan/local/plans/NO_PLAN/build-results/plan-marshall/plan-orchestrator/python-2026-11-29-151357.log` | 42fbbe55c, 6065a83fd, 1c6263e94, 13d9ce42c, 681d8288e |
| D3 readers | met | `::TestReaders`, `::TestArchivedCount`; `test_orchestrator_queue_view.py`, `test_orchestrator_ledger_cross_machine_merge.py` | mutation-after | same base run | 42fbbe55c, 6065a83fd, 1c6263e94, 13d9ce42c |
| D4 standard/workflows | met | `test_cleanup_contract.py`, `test_orchestrator_direct_path_contract.py`, `test_handle_open_contract.py`; plugin-doctor `analyze_historical_prose_in_skills` 0 findings | none | — | 24c3645b0, 1c2392a39, 1bab12652 |
| D5 compact target | met | `::TestCompactPointerTargets`, `test_orchestrator_compact.py::TestPointerReachability` | mutation-after | same base run | 42fbbe55c, 6065a83fd |
| D6 restart signal | met | `::TestRestartCheckStoreCheckout`, `test_orchestrator_restart_check_signals.py` | mutation-after | same base run | 42fbbe55c |
| D7 leaf split | met | `::TestHandleOpenLeafSplit`, `test_handle_open_contract.py::TestDispatchPin` | none | — | 24c3645b0 |
| D8 tests | met, one shortfall stated | `test_orchestrator_archive_plan.py`, `test_orchestrator_archive_plan_probe.py` (3 tests) | mutation-after | same base run | d664d1a2a, e225f36c6, 9201bd5eb, 6dbb0a736, 1c6263e94, 13d9ce42c |

**The `mutation-after` failing run.** The committed probe failed all three tests in a detached worktree at
the base sha `3a1c454ed` (the plan's fix reverted in that tree): `archive-plan` undeclared, no archived-row
resolver, no `plan_archived` answer. Full output:
`.plan/local/plans/NO_PLAN/build-results/plan-marshall/plan-orchestrator/python-2026-11-29-151357.log`
(3 failed); the same probe passes at the head. The base tree was removed with `git worktree remove` after a
clean `status --porcelain`.

**Shortfall, stated rather than relabelled.** The D8 module was authored alongside the implementation, so
its failing evidence is the base-tree run above and the order is `mutation-after`, not `test-first`.

**Per-head test runs.** `module-tests plan-marshall/plan-orchestrator` at `7e897bd4` (1763 passed, one fixed
after), at `5a052eda` (1774), at `13d9ce42c` (1778), and the whole tree via `verify` at `9201bd5eb`,
`1fab12652`, `681d8288e`, `13d9ce42c` and the merge head `05b79f2db`.

## 2. Personas and skills

Per step: `persona-implementer` for the script work (D2, D3, D5, D6), `persona-documenter` for the
workflow/standard text (D1, D4, D7), `persona-module-tester` for D8, `persona-code-reviewer` for every
self-review round and for triaging every PR comment.

Per deliverable, the spec's declared skills (all present, none added for surface drift — every touched
path sat in `plan-marshall` and its ledger layout module): D1/D4/D7
`plan-marshall:ref-code-quality, plan-marshall:plan-orchestrator, pm-documents:ref-documentation`; D2/D5/D6
`plan-marshall:ref-code-quality, pm-dev-python:python-core, plan-marshall:plan-orchestrator` (+
`plan-marshall:manage-status` for D2); D3 as declared; D8 `…, pm-dev-python:pytest-testing`.
`skills added: none, reason: no path fell outside the declared surface.`

## 3. Hypotheses

- **D1** condense is a new router entry, not a cleanup Phase B mode — **confirmed**: the spec's default is
  implemented and `cleanup.md` points at `condense.md`.
- **D2** `archive-plan` is a new deterministic verb over `queue/` + `plans/` — **confirmed** against
  `_orchestrator_ledger.read_rows` and `orchestrator._spec_paths`.
- **D3** live readers are flat, so an archived row/spec is invisible to them — **confirmed**:
  `read_rows` lists `queue/*.json` only and `_spec_paths` globs `plans/PLAN-*.md` non-recursively.
- **D5** `relocated_pointer_reachable` resolved only `settled.md` — **confirmed** at the pre-change regex
  (one target, one file).
- **D6** the worktree signal ran git in the process cwd — **confirmed**: `_git_read` composed
  `['git', *argv]` with no `-C`.
- **D7** `handle-open.md` served both the verb and the analysis leaf — **confirmed**: the dispatch bullet
  named the verb doc as the leaf's document, and that doc carries the operator walk.
- **D8** "written against the unfixed tree first" — **refuted as a description of this run**; see the
  shortfall above.

## 4. Findings

Self-review (all closed; see the PR body for the round-by-round list): round 1 — 13 findings including a
blocking one (the per-plan form could archive a live row); round 2 — 7; round 3 — 2; rounds 4 and 5
(operator-authorised) — 1 then none.

CodeRabbit, first review on `1fab1265`: 9 inline Major + 20 Minor body findings, all fixed in `1c6263e94`
(three disposed with a stated reason: the probe's declaration-only scope, the terminal-title enumeration
being a test-checked mirror, and `condense`'s Phase A staying a direct-file-write judgement act). CodeRabbit,
second review on `681d8288e`: 16 further findings, fixed in `13d9ce42c`/`681d8288e`. Every thread was
answered with the commit or the reason and then resolved; the gate's read on the merge head reported 0
unresolved threads and 45/45 body findings disposed.

CI: one `verify / verify` run failed on
`test/plan-marshall/tools-script-executor/test_executor_recovery.py::test_the_printed_command_recovers_the_executor`
with a 300 s `pytest-timeout` — a module this plan does not touch; re-run, green.

## 5. Reviewers

| Reviewer | Requirement | Outcome | Head | History |
|---|---|---|---|---|
| `coderabbit` | required | reviewed | `1fab1265` (marker-bearing summary, `kind=reviewed`) and `681d8288e` | triggered 17:55 (refused, review limit), re-triggered 19:44 after the 90-minute window (review delivered 19:53), second incremental review on the fix commit |
| `sourcery` | optional | refused | — | refused on PR size (150,000 diff characters), per-PR hard quota; optional, gates nothing |

The `review_complete_after_handling` exemption applied: the qualifying review is on record, so no
re-trigger was posted for the later heads.

## 6. Operator questions

1. "The self-review round limit (3 rounds) is reached. Round 3 reported 2 open items … and I have FIXED
   both, but no review round has seen the fixes … How should the run proceed?" — options: {run a 4th review
   round (**Recommended**), proceed and record `budget-exhausted`}; selected **"Run a 4th review round"**.
2. "Round 4 reported 1 open item — a documentation contradiction my own N-B fix introduced … Run one more
   confirmation round, or proceed?" — options: {run a 5th confirmation round (**Recommended**), proceed and
   record `budget-exhausted`}; selected **"Run a 5th confirmation round"**.

No free-text operator messages.

## 7. Rule check

- **Guard**: `guard: present` on this harness. The guard refused four calls in this run, all by the run's own
  session: a shell-chained `grep … | head` (R1), a `mv` for the leaf document (R2 — replaced by `git add`
  then `git mv`), a stray `python3 -m`-shaped tool path (R5), and one `|| true` chaining attempt (R1). None
  was re-attempted in the refused form.
- **Shell file operations**: one `date -u` (a read, outside the file tools' domain), `git worktree remove`,
  `git add`/`mv`/`merge`, and executor-routed builds. No `cat`/`grep`/`find`/`ls`.
- **Reads outside the repository root**: two — the build daemon's `job-logs/*.log` paths the build result
  names (the build gate instructs opening them), and one harness-written shell-output file used to read a
  truncated CI review listing. Nothing credential-bearing or config-directory was read.
- **Restarts**: one server restart mid-run (after the 6th rate-window wait). The lane text was re-read, the
  progress file was read, and the run resumed at the rate-window wait.
- **Re-dispatches**: the self-review was re-dispatched on the same child session for rounds 2–5 (each round
  reviewed only the diff since the prior review). One stray `execution-context` dispatch with a placeholder
  prompt failed its contract check (`missing required field name`) and did nothing.
- **`executor-skew`**: `not_applicable` — the lane text lives in a source checkout, answered and recorded,
  never asked about.
- **Spec read**: `spec_source: ledger_worktree`, no `spec_differ` marker.
- The `git commit` trailer was typed wrong once (`noreply@cuioss.com`) and corrected with `--amend` before
  the push, so every pushed commit carries exactly `Co-Authored-By: plan-marshall <noreply@cuioss.de>`.

## 8. Build server

Setup preflight: `ready`. Every build was submitted with the default routing and the daemon re-ran the
worktree's own executor: `mechanism: daemon_longpoll` for all of them, `in_process_fallback` for none, no
fallback (`degraded`) entry and no launch-fault retry. No job was `killed`. Several builds waited in the
queue behind other worktrees (`queued_seconds` up to ~950) — the per-directory serialization the daemon
enforces, not a degradation. Local `verify` totals: 34,641 passed / 1 environment timeout (the unrelated
executor test, green on re-run in CI and locally).

## 9. Residue

- The D8 evidence is `mutation-after`, not `test-first`: the module was authored with the implementation.
- `condense` and the archive-on-landing step are workflow instructions, so their execution is the
  orchestrator's judgement; the script half (`archive-plan`, the readers, the pointer invariant, the restart
  signal) is what the tests pin.
- Two CodeRabbit findings were disposed with a stated reason rather than a code change: `condense`'s
  Phase A marker stays prose by design, and the terminal-title verb enumeration stays an enumerated list
  because a contract test asserts it set-equal to the router table.
- `sourcery` could not review this PR at its size; it is optional.
- `cleanup_owed=false`: the base-evidence worktree was removed and the branch pruned locally and remotely.
