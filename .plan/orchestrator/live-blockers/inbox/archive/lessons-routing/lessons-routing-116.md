envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-13T20:01:09Z
revision=2
amended=2026-12-15T15:14:25Z

> **Restoration note (orchestrator, 2026-12-15).** The 2026-12-13 amend (revision 1) replaced this message's whole body with its correction, so the defect statement was lost from the live message. The body below is RESTORED from the filed source lesson (`lessons-routing/lessons-archive/filed-live-blockers/sweep-2026-12-13/Audit-Notary/2026-12-11-12-001.md`) and the filing row in `lessons-routing/lessons-archive/INDEX.md` § "Sweep 2026-12-13"; the first draft's exact wording is not recoverable on this machine. The revision-1 correction follows verbatim, then the recurrence evidence of the 2026-12-15 drain.

**Severity:** high (operator's word; borderline medium/high)
**Bundle:** plan-marshall (phase-6-finalize `emit-landing`; source: runbook-lane `review-gate`)

**Defect.** The `emit-landing` step writes the `landing-facts` block with `unresolved_review_threads`, `review_body_findings_total` and `review_body_findings_handled` as placeholders and states no source for them, so a lifecycle landing carries them as `unknown` and `orchestrator inbox landing-check` answers `complete: false` at every such landing — each reconciled with an Open Defect and an orchestrator re-read. The facts exist and are cheap: `runbook_lane review-gate --pr-number N` already computes all three.

**Evidence at filing (Audit-Notary `2026-12-11-12-001`):** three consecutive `ui-extensibility` landings (PLAN-10, PLAN-04, PLAN-13, 2026-12-10/11) returned `complete: false` on the review counts.

**Ask:** `emit-landing` reads the PR's `review-gate` verdict (or an equivalent recorded step fact) at emit time and writes the three counts from it, writing `unknown` only when that read fails. A required key that stays `unknown` at every landing is a producer defect, not a degraded read.

## Correction (orchestrator, 2026-12-13): the consumer-side recurrence, and which lines were re-read

**Wrong figure in "The defect" and "Already known".** The first draft said the consumer's epic `quality-improvements` saw this "at PLAN-12 and PLAN-20 to PLAN-23". That is not supported. The archived ledger (`Audit-Notary/.plan/archived-orchestrators/quality-improvements/history.md:82-97`, section "Incomplete landings — the landing-check keys left unknown") records the incomplete landing at least eight times between 2026-12-02 and 2026-12-05 (PLAN-06, -02, -01, -03, -04, -05, the entry counting the PLAN-04 landing as the eighth), and `history.md:698` records it again for PLAN-12 on 2026-12-06 (`plan-12-kit-api-sweep-024.md`: `review_body_findings_total` and `review_body_findings_handled` both `unknown`). The keys left `unknown` varied by landing, among them `unresolved_review_threads`, `review_body_findings_total`, `review_body_findings_handled`, `sonar_open_new_issues` and `effort`. The `ui-extensibility` figures (PLAN-10, PLAN-04, PLAN-13) are the lesson's own, not re-read.

**Re-read by the orchestrator at `443800fc1`:** `phase-6-finalize/standards/emit-landing.md:276` (the line saying the lifecycle producer records none of the review counts yet) and `:299-303` (the three counts as placeholders in the block), `runbook-lane/SKILL.md:1243-1249` (the review numbers are the `review-gate` call's facts, required, never `n/a`), and `runbook-lane/scripts/runbook_lane.py:4909-4911` (the three counts in the verdict). Taken from the grading leaf: the `live-blockers/history.md:610` and `:3550` pointers to the earlier discard.

## Recurrence (2026-12-15 drain): a third consumer repository

`client-framework-aspects-065` (kind finding, TokenSheriff): four plan-lane landings arrived with the review counts `unknown` — PLAN-14 (#975), PLAN-18 (#980), PLAN-19 (#982), PLAN-02 (#986); PLAN-01 (#983) lacked only the Sonar figure (docs-only PR). PLAN-11 (#987) arrived COMPLETE, and why is not established — worth checking which producer filled it, since that run is a working counter-example. The Sonar half is out of scope here (Sonar is not enabled in this repository). Graded `covered` by this filing and archived in `lessons-routing/inbox/archive/client-framework-aspects/`.
