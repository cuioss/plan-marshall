envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T12:58:00Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-16-samm-tailoring-concept-008.md` (plan lane `plan-16-samm-tailoring-concept`), filed 2026-12-15T12:17:56Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Suggested component: `plan-marshall:build-maven` / the adaptive-timeout (learned bound) infrastructure.

## Candidate lesson: the learned build timeout (370 s) is too short for the whole-tree quality gate

**Signal source:** plan-16-samm-tailoring-concept, phase 6-finalize, step `default:pre-push-quality-gate`, work-log WARNING 09:30:27 UTC and build-server job 1f271b39 (`job_status=timeout`).
**Suggested component:** `plan-marshall:build-maven` / the adaptive-timeout (learned bound) infrastructure.

### What happened

The whole-tree `verify -Ppre-commit` ran with the learned bound of 370 s and was killed in the web-app typecheck: "a non-finish, not a verdict". It was re-run with an explicit `--timeout 1200` and finished green in 527 s. Later quality-gate jobs in the same run took 4 to 8 minutes as well (daemon ETAs of 207 to 362 s after a 300 s long-poll). The learned bound was therefore below the real duration of the command by a wide margin, and cost one wasted run of about 6 minutes.

### Suggested rule

The learned bound for a canonical should not drop below the observed durations of that canonical on the same project (with headroom for host load), and a timeout of a learned bound should raise the stored bound immediately so the next run does not repeat the non-finish.
