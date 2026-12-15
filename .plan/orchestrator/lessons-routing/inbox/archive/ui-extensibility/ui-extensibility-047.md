envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T12:57:58Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-16-samm-tailoring-concept-006.md` (plan lane `plan-16-samm-tailoring-concept`), filed 2026-12-15T12:17:40Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Suggested component: `plan-marshall:tools-integration-ci` (`pr wait-for-comments`) / `plan-marshall:automatic-review`.

## Candidate lesson: the host backgrounds the review `pr wait-for-comments` call at 180 s

**Signal source:** plan-16-samm-tailoring-concept, phase 6-finalize, automatic-review / review wait region. Reported by the main-context orchestrator; the plan logs carry no line for the backgrounding itself.
**Suggested component:** `plan-marshall:tools-integration-ci` (`pr wait-for-comments`) / `plan-marshall:automatic-review`.

### What happened

The `ci pr wait-for-comments` call that waits for the review bots was moved to the background by the host after 180 s, so the synchronous wait the workflow relies on did not return in-line and the result had to be picked up separately.

### Suggested rule

The workflow that issues `pr wait-for-comments` must pass an explicit Bash `timeout` resolved through the `harness bash-timeout-ceiling` seam (as build calls do), and the verb's own wait budget must stay below that ceiling, so the call returns synchronously instead of being auto-backgrounded by the host. If the needed wait exceeds the ceiling, the workflow should use bounded re-polls rather than one long call.
