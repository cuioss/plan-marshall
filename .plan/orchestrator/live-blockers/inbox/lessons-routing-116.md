envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-13T20:01:09Z
revision=1
amended=2026-12-13T20:02:50Z

## Correction (orchestrator, 2026-12-13): the consumer-side recurrence, and which lines were re-read

**Wrong figure in "The defect" and "Already known".** The first draft said the consumer's epic `quality-improvements` saw this "at PLAN-12 and PLAN-20 to PLAN-23". That is not supported. The archived ledger (`Audit-Notary/.plan/archived-orchestrators/quality-improvements/history.md:82-97`, section "Incomplete landings — the landing-check keys left unknown") records the incomplete landing at least eight times between 2026-12-02 and 2026-12-05 (PLAN-06, -02, -01, -03, -04, -05, the entry counting the PLAN-04 landing as the eighth), and `history.md:698` records it again for PLAN-12 on 2026-12-06 (`plan-12-kit-api-sweep-024.md`: `review_body_findings_total` and `review_body_findings_handled` both `unknown`). The keys left `unknown` varied by landing, among them `unresolved_review_threads`, `review_body_findings_total`, `review_body_findings_handled`, `sonar_open_new_issues` and `effort`. The `ui-extensibility` figures (PLAN-10, PLAN-04, PLAN-13) are the lesson's own, not re-read.

**Re-read by the orchestrator at `443800fc1`:** `phase-6-finalize/standards/emit-landing.md:276` (the line saying the lifecycle producer records none of the review counts yet) and `:299-303` (the three counts as placeholders in the block), `runbook-lane/SKILL.md:1243-1249` (the review numbers are the `review-gate` call's facts, required, never `n/a`), and `runbook-lane/scripts/runbook_lane.py:4909-4911` (the three counts in the verdict). Taken from the grading leaf: the `live-blockers/history.md:610` and `:3550` pointers to the earlier discard.
