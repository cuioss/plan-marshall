envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T16:54:15Z

# Candidate lesson: a Sonar gate failure was persisted as a generic `ci_build_failure`

Component: `plan-marshall:phase-6-finalize` (ci-verify classification) / `plan-marshall:tools-integration-ci`.
Source: libraries-initial-implementation, plan-28-identity-seams-013 (triage findings c30a92 `build / conclusion` and bfefbf `build / sonar-build` on PR 86 at 1ccc335).

## What happened

ci-verify tagged both failing CI jobs `ci_build_failure`. The real cause was `QUALITY GATE STATUS: FAILED` from SonarCloud; every unit-test and build job had passed. The persisted job log for `build / sonar-build` was a placeholder, so the executor could not see the gate text and fell back to the generic category instead of `ci_sonar_gate`. The triage noticed it by reading the log content and deferred both findings to sonar-roundtrip, so nothing was mis-fixed, but a less careful triage could have treated a quality-gate failure as a build defect.

## Candidate rule

When a CI job log is persisted as a placeholder, the category derived from it is unreliable: mark the finding unclassified (or fetch the real log) rather than defaulting to `ci_build_failure`. The aggregate `build / conclusion` job should inherit the category of the job that made it fail.
