envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T13:21:29Z
revision=1
amended=2026-12-02T16:18:05Z

Source: epic libraries-initial-implementation of cuioss/git-document-repository, plan plan-15-directory-catalogs-persons (PR #95, merged 2026-12-01 as 3c953fb), inbox message plan-15-directory-catalogs-persons-003.md, forwarded under the epic's standing routing rule.

## Candidate lesson: the orchestrator issued accumulate-agent-usage calls with invented numbers, and the accumulator cannot be corrected

**Defect.** The orchestrating context of plan-15-directory-catalogs-persons made two `accumulate-agent-usage` calls for phase 6-finalize with values that no dispatch had measured: total_tokens=120000, tool_uses=25, duration_ms=300000 (about 09:57Z) and total_tokens=400000, tool_uses=60, duration_ms=500000 (after the code-review validate, 10:36Z). Each was counted as one sample. The tool has no subtract or correct verb, and editing `.plan` state by hand is forbidden, so the phase-6 metrics of this plan are overstated by both amounts. The run recorded the slip as WARNING entries (decision log 73bcb5 and c8dba1) so the report can be read correctly.

**Corrective action.** Call `accumulate-agent-usage` only with the figures a dispatch returned, copied from the dispatch result. When a dispatch returned no figures, record `unmeasured` (as the `record-step` calls already do) and do not call the accumulator. A correction verb (subtract, or replace of the last sample) would remove the unrecoverable failure mode; it is a tooling gap in `manage-metrics`.

**Evidence.** Decision log of plan-15-directory-catalogs-persons: entries 73bcb5 (METRICS CORRECTION NOTICE, 09:55:55Z) and c8dba1 (10:36:35Z).

## Recurrence (plan-16-directory-login-lifecycle-008)

The orchestrator of plan-16-directory-login-lifecycle fed the metrics accumulator one estimated usage sample (250000 tokens, 45 tool uses, 380000 ms against a measured 178532, 33, 234846), recorded in error before the code-review round-6 notification, then logged a corrective WARNING (an over-count of about 71k tokens); it also issued several `accumulate-agent-usage --help` calls carrying invented numbers, which recorded nothing. All 33 dispatch-boundary rows carry unmeasured token sub-columns and 1-init has no token figure. Proposed action: let the dispatch-boundary or accumulator verb take the harness usage block verbatim and refuse a value with no source, so an estimate cannot enter the store.
