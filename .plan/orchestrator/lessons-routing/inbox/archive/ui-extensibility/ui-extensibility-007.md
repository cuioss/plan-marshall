envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:43Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-02-choices-and-tags-concept-008.md` (plan lane `plan-02-choices-and-tags-concept`), filed 2026-12-14T11:14:49Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store.

## Candidate lesson: `manage-config build-decision` called with `--canonical`

- Plan: plan-02-choices-and-tags-concept (PR #154)
- Signal source: script-failure cluster, work log a6d288 (2026-12-14T09:30:16Z), `failure_kind=argparse_rejection`, exit 2
- Suggested component: plan-marshall:manage-config (caller: phase-6-finalize pre-push-quality-gate re-fire after loop-back)
- Suggested category: anti-pattern

### What happened

When the pre-push quality gate re-fired (HEAD advanced to 1a12ee8), a call to `manage-config build-decision` passed `--canonical`. The executor rejected it: "`--canonical` is not declared for `plan-marshall:manage-config:manage-config build-decision`: ['apply', 'command', 'field', 'plan-id']". The caller carried over the `--canonical` flag of the build wrapper (`maven run --canonical quality-gate`) to the decision verb, which names the command through `--command` instead.

### Rule

`build-decision` takes `--command` (plus `--plan-id`, `--field`, `--apply`); `--canonical` belongs to the build-system `run` verb only. Quote the flag set from the script's canonical-invocation block.

### Suggested correction

Where the pre-push gate workflow shows the `build-decision` call beside the build `run` call, make the different flag names explicit so the canonical name is not copied across.
