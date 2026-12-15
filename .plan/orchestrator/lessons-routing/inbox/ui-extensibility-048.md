envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T12:57:59Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-16-samm-tailoring-concept-007.md` (plan lane `plan-16-samm-tailoring-concept`), filed 2026-12-15T12:17:48Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Suggested component: `plan-marshall:phase-6-finalize` (sonar-roundtrip workflow) / `plan-marshall:workflow-integration-sonar`.

## Candidate lesson: sonar-roundtrip fails and asks the operator on every head of a docs-only PR that CI never analyses

**Signal source:** plan-16-samm-tailoring-concept, phase 6-finalize, step `default:sonar-roundtrip`, both firings (decision-log WARNINGs 10:42:43 and 12:00:29 UTC; step recorded `outcome=failed` before each acceptance).
**Suggested component:** `plan-marshall:phase-6-finalize` (sonar-roundtrip workflow) / `plan-marshall:workflow-integration-sonar`.

### What happened

CI's `build / check-changes` skipped `build / sonar-build` for the docs-only diff, so Sonar has no analysis revision for PR #171 at any head. sonar-roundtrip returned `count_status=undecidable` (`analysis_revision_unavailable`), recorded the step `failed`, and put the decision to the operator. The carry-forward licence did not apply because it needs an analysed revision. After the review-fix commits the same prompt fired again for the new head, and the operator accepted the same answer a second time.

### Suggested rule

When the CI run for the head shows the Sonar job was deliberately skipped by the change filter (a successful `check-changes` and a skipped `sonar-build`), sonar-roundtrip should record a distinct, non-failing outcome (for example `not_analysed_by_ci`) with the count left `unknown`, instead of a failure that needs an operator answer per head. At minimum, an operator acceptance for "docs-only, not analysed" should carry over to later heads whose diff is still docs-only.
