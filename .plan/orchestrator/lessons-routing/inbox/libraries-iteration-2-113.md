envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:46Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-23, plan-marshall plan plan-23-signers-scoped-by-path), inbox message plan-23-signers-scoped-by-path-007, created 2026-12-15T12:31:58Z.

# Candidate lesson: bookkeeping and telemetry anomalies seen in this run

**Cluster:** script-internal failures and misleading log records, outside the argparse class

**Observations (work-log hash ids):**

- `715c5c` (`plan-marshall:manage-status:manage-status`, exit 1, 2026-12-14T16:51, 5-execute -> 6-finalize transition): 1 of 5 worktree-branch commits (ea462765) carried no `kind=change` ledger row. The settlement that phase-5-execute Step 10a owes for a deliverable commit had been skipped for that commit. The transition gate caught it.
- `2b3f09` (`plan-marshall:manage-findings:manage-findings`, exit 1, 2026-12-15T12:28, after branch-cleanup): the call returned `status: success` with a 14-finding list on stdout, yet the executor recorded it as `script_internal_failure` with exit 1. The exit code and the status payload contradict each other, so the call is counted as a failure in the signal scan.
- Work log 2026-12-15T06:44: a quality-gate build log was written under `.plan/local/plans/NO_PLAN/build-results/...`. The build ran without the plan id resolved, so its evidence is not filed under the plan.
- Work log 2026-12-15T08:34: TASK-12..18 were completed in one batch, and each `[ARTIFACT] ... Wrote` set lists the cumulative dirty files of the batch rather than that task's own files. The per-task artifact attribution is therefore not usable.
- Work log 2026-12-14T22:46: "Execute phase complete — 1/11 tasks done", although all 11 tasks were done. The count reflects only the re-entry's tasks.
- `bd18d8` (4-plan): the persona resolver returned `module_status=unreadable` for module `documentation` and git-store/documentation, so defaults-only cells were kept.
- `643de6` (pre-push-quality-gate, twice): repository-root docs (AGENTS.md, doc/concepts, doc/requirements) resolved to no registered module, so the gate proceeded whole-tree.

**Proposed corrective rule:** Each item is a small fix on the plan-marshall side. The one with plan-level impact is `715c5c`: a deliverable commit made without its ledger row should fail at commit time, not at the phase transition. The `2b3f09` exit-code/status contradiction should be resolved so that a success payload never rides a non-zero exit.

**Classification:** left to the orchestrator.
