envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T12:57:55Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-16-samm-tailoring-concept-003.md` (plan lane `plan-16-samm-tailoring-concept`), filed 2026-12-15T12:17:17Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Suggested component: `plan-marshall:workflow-integration-git` (commit verb) / `plan-marshall:phase-6-finalize` (push workflow doc).

## Candidate lesson: `git-workflow commit` needs a staged tree and a message, while the push workflow doc says it needs none

**Signal source:** plan-16-samm-tailoring-concept, phase 6-finalize, review-fix loop-back (push re-entry after unified triage). Reported by the main-context orchestrator; the plan work log carries no dedicated line for it, so the orchestrator should confirm the exact call shape against the push workflow doc.
**Suggested component:** `plan-marshall:workflow-integration-git` (commit verb) / `plan-marshall:phase-6-finalize` (push workflow doc).

### What happened

On the loop-back push, the `git-workflow commit` verb refused to run without a staged tree and an explicit message, although the push workflow doc presents the commit as needing neither. The orchestrator had to stage the changes and compose a message by hand before the push could continue.

### Suggested rule

Make the doc and the verb agree: either the push doc states that the caller stages the tree and supplies `--message`, or the verb stages the plan's own changes and derives the message itself when the doc says no input is needed.
