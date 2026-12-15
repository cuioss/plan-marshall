envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:43Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-02-choices-and-tags-concept-009.md` (plan lane `plan-02-choices-and-tags-concept`), filed 2026-12-14T11:14:58Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store.

## Candidate lesson: no-progress guard reclassifies a legitimate escalate_ask as an error

- Plan: plan-02-choices-and-tags-concept (PR #154)
- Signal source: B7 no-progress reclassification, decision log 9a0b8a (2026-12-14T06:34:29Z); preceding decision 60a2a0 (2026-12-13T22:21:43Z)
- Suggested component: plan-marshall:phase-5-execute (no-progress reclassification of `voluntary_checkpoint`)
- Suggested category: improvement

### What happened

TASK-1 was held at step 17/18 because three inventory rows (incident severity, response action kind, external party kind) could not be decided by the enum-or-catalog criterion; the leaf returned `escalate_ask` with three owner questions (decision 60a2a0). The orchestrator's no-progress check then reclassified the `voluntary_checkpoint` as `error` (in_progress=1, completed_delta=0, tokens=151023), even though the cause was the legitimate escalation, which the operator answered (severity and action kind: module catalog; external kind: organisation catalog). The reclassification counted as a script-failure cluster for `plan-marshall:phase-5-execute` and fed the lessons signal although nothing failed.

### Rule

A return whose termination cause is a pending operator escalation is progress-neutral by design; the no-progress guard should not turn it into an error.

### Suggested correction

Exempt `escalate_ask` returns (or any return that carries a prompt-required envelope) from the no-progress reclassification, the same way `verification_handback` is already exempt from the signal count.
