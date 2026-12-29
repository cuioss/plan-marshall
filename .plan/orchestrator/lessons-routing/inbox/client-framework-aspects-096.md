envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=finding
created=2026-12-23T07:53:28Z

## plan-marshall: runbook_lane review-gate parses none of CodeRabbit's review-body findings

On cuioss/TokenSheriff PR #1022 the run counted 25 findings in five CodeRabbit review bodies; `review-gate` reported `review_body_findings_total: 0`, so no `--disposition` could attach and `merge_allowed` was true without them. A re-read on 2026-12-23 still reports total 0, handled 0, complete true. The gate therefore passes unhandled body findings.

Routed from TokenSheriff epic client-framework-aspects, landing message of PLAN-07 (PR #1022, run of 2026-12-22). Reported by the run, not verified in transit beyond what is stated.
