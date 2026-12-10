envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=finding
created=2026-12-10T07:37:31Z
revision=1
amended=2026-12-10T07:44:17Z

# Finding: plan-lane landings often arrive without the review-gate and Sonar facts

The lifecycle `emit-landing` step writes `unresolved_review_threads`, `review_body_findings_total`,
`review_body_findings_handled` (and often `sonar_open_new_issues`) as `unknown`, because the manifest has no step that
produces them. `inbox landing-check` then answers `complete: false`, and `analyze` records an Open Defect each time.

Seen on TokenSheriff PLAN-14 (#975), PLAN-18 (#980), PLAN-19 (#982) and PLAN-02 (#986); PLAN-01 (#983) lacked the Sonar
figure only (docs-only PR). PLAN-11 (#987) arrived complete, so some runs do record them; why is not established.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`.
