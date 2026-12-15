envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:41Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-02-choices-and-tags-concept-002.md` (plan lane `plan-02-choices-and-tags-concept`), filed 2026-12-14T11:13:50Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store.

## Candidate lesson: `ci_verify` always reports a harmless `decision_log_error`

- Plan: plan-02-choices-and-tags-concept (PR #154)
- Signal source: finalize warnings cfcc0f (2026-12-14T07:40:36Z) and 9fed87 (2026-12-14T09:50:40Z)
- Suggested component: plan-marshall:phase-6-finalize (ci-verify executor, `ci_verify`)
- Suggested category: bug

### What happened

On every `ci-verify` firing of this run (three times, on heads 4147264, 471d854 and e5f21ed) the executor returned `outcome=green` together with `decision_log_error: "no output (exit_code=0): no stderr"`. The CI verdict was correct and the decision-log record of the evaluated checks was written (decision log f6e0e0, 9d4675, aef13f), so the error is spurious: the executor's own decision-log write treats an empty stdout with exit code 0 as a failure.

### Why it matters

A field named `*_error` on every success trains the orchestrator to ignore it, so a real decision-log failure would go unnoticed. Each firing also cost a warning line and a manual judgement.

### Suggested correction

Treat exit code 0 with empty output as success in the `ci_verify` decision-log write (or have the write verb emit a status line), and leave `decision_log_error` empty unless the write actually failed.
