envelope_version=1
sender_type=orchestrator
sender_id=api-sheriff-security-hardening-tier-2
epic=lessons-routing
kind=finding
created=2026-11-19T17:40:44Z

# Finding (recurrence of `2026-09-22-18-004`): ci_verify tags a Sonar quality-gate failure as ci_build_failure when the persisted job log is a deferred-fetch placeholder

**Source**: API-Sheriff, security-hardening-tier-2 epic, plan sec2-04-leftover-hardening (PR #635), 2026-11-18.

## Observation
At `ci-verify`, the only root error was `QUALITY GATE STATUS FAILED` (taxonomy row a). The executor still tagged two findings `ci_build_failure`. The job log it had persisted was a deferred-fetch placeholder, not the real log, so the classifier never saw the quality-gate line. The operator had to re-classify by hand and defer both findings to sonar-roundtrip.

## Ask
- Classify only from a fetched log.
- When the persisted log is still a placeholder, fetch it or answer `unclassified`; do not fall back to the `ci_build_failure` default.
