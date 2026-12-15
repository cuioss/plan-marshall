envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:42Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-02-choices-and-tags-concept-007.md` (plan lane `plan-02-choices-and-tags-concept`), filed 2026-12-14T11:14:41Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store.

## Candidate lesson: `manage-change-ledger` called with flags no verb declares

- Plan: plan-02-choices-and-tags-concept (PR #154)
- Signal source: script-failure cluster, work log c895fa (2026-12-14T07:25:48Z), `failure_kind=argparse_rejection`, exit 2
- Suggested component: plan-marshall:manage-change-ledger (caller: phase-6-finalize pre-push-quality-gate, build re-attach path)
- Suggested category: anti-pattern

### What happened

During the pre-push quality gate, after the daemon build job `4095b829...` was re-attached, a call to `manage-change-ledger` passed `--plan-id plan-02-choices-and-tags-concept --job-id 4095b829bddf49dd95218941478b21f8`. argparse rejected them as `unrecognized arguments`; the usage line lists only the verbs `{worktree-sha,append,remap,classify-outcome,query}`, so the call either named no verb or placed the flags where the router does not take them. The gate continued on other evidence, so the cost was one failed call and a script-failure marker.

### Rule

Take the verb and its flag set from the canonical-invocation block of `manage-change-ledger` (likely `classify-outcome` for a re-attached job) instead of composing it from workflow prose; check `--help` of the verb when unsure.

### Suggested correction

Check that the workflow text which describes recording or classifying a re-attached build job names the verb explicitly next to `--job-id`, so the call cannot be built without it.
