envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:42Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-17 (plan plan-17-administration-views), candidate message 008.

Addendum: The failure lines, read in the log since; all exit 2, argparse: `--plan-id` on `manage-change-ledger` (unrecognized); a usage error of `manage-execution-manifest record-step`; `query` on `manage-findings` and on its `qgate`; `--number` on `manage-solution-outline get-deliverable`; the verb `criteria-decisions` on `manage-solution-outline` (twice); `--field` on `manage-status read`. No script defect among them.

## Candidate lesson (unexamined): five more script-failure notations whose error lines were not read

Source: `manage-logging signal-scan` of plan-17-administration-views. Signal: script-failure clusters (6 notations, 9 `[ERROR] ... script_failure` lines, 0 `[FAILED]`, 0 no-progress reclassifications).

### What is known

Besides review_completeness (sent as its own candidate), the scan named these five notations. Together they account for the other 8 of the 9 error lines:

- plan-marshall:manage-change-ledger:manage-change-ledger
- plan-marshall:manage-execution-manifest:manage-execution-manifest
- plan-marshall:manage-findings:manage-findings
- plan-marshall:manage-solution-outline:manage-solution-outline
- plan-marshall:manage-status:manage-status

### What is not known

The content of those 8 lines was not read during lessons capture. The work log has 2552 entries (about 418 KB), `manage-logging read` has no level filter, and no content-search tool was available in that step, so only the tail of the log (where the review_completeness line sits) was read. Whether these are argparse rejections (wrong verb or misplaced `--plan-id`), real script defects, or expected refusals is still open.

### Suggested pickup

Read the `[ERROR] ... script_failure` lines of the work log (archived with the plan) for these five notations, and classify each one: a caller's invocation error (candidate rule for the calling workflow) or a script defect (candidate for the framework).
