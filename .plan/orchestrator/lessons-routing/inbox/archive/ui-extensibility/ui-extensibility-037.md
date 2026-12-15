envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-20-leftovers-004.md` (plan lane `plan-20-leftovers`), filed 2026-12-15T08:16:47Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-5-execute`, category `improvement`.

Addendum to the routed `ui-extensibility-008` (the B7 no-progress guard), opposite direction: a leaf left a finished docs-only task `in_progress` beside a running hand-back (`execution.md:255`).

## Candidate lesson: execute leaf returned with a finished task left open beside a build hand-back

**Signal:** script-failure cluster (B7 no-progress reclassification)
**Source record:** decision log 2026-12-14T21:50:12Z, `(plan-marshall:phase-5-execute:no-progress) reclassified voluntary_checkpoint as error - in_progress=1, completed_delta=0, tokens=245038 (TASK-2 edits done but task still open beside the quality-gate running hand-back of TASK-1)`; recovery at 2026-12-14T22:07:53Z.

### What happened

In the first phase-5 envelope, TASK-1's whole-tree quality gate (`verify -Ppre-commit`) was still running on the build server when the leaf returned with a running hand-back. TASK-2 is documentation only and its edits were finished, with asciidoc validate and verify-links run (work log 21:49:19Z). The leaf still left TASK-2 `in_progress` together with TASK-1. The envelope therefore completed no task on about 245k tokens, and the orchestrator reclassified the checkpoint as a no-progress error. The first build job timed out at about 530 s and a re-run succeeded in 896 s on an unchanged tree. The orchestrator then re-dispatched the envelope, which closed TASK-1 and TASK-2 within about two minutes.

### Candidate rule

When an execute leaf hands back a long-running build for one task, it should still close the other tasks whose own verification is already complete (here a docs-only task with its checks run), or say explicitly why they depend on the pending build. Leaving them open makes a productive envelope read as zero progress and costs a recovery round.

### Classification

Left to the orchestrator. It is likely a plan-marshall framework observation (`phase-5-execute` hand-back and task-closure ordering), not an Audit Notary project rule.
